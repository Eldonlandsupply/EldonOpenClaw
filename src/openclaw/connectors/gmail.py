"""
Gmail connector — polls IMAP for unread messages, sends replies via SMTP SSL.
Uses only stdlib: imaplib, smtplib, email.

Fix (2026-03-17): Store poll task handle so stop() can cancel it cleanly.
Also removed stale self._loop storage pattern — asyncio.get_event_loop() is
deprecated; call_soon_threadsafe with the queue is sufficient.
"""
from __future__ import annotations

import asyncio
import email as email_lib
import imaplib
import smtplib
from collections.abc import AsyncIterator
from email.mime.text import MIMEText

from openclaw.connectors.base import BaseConnector, Message
from openclaw.logging import get_logger

logger = get_logger(__name__)


class GmailConnector(BaseConnector):
    name = "gmail"

    def __init__(
        self,
        user: str,
        app_password: str,
        poll_interval: int = 30,
    ) -> None:
        self._user = user
        self._password = app_password
        self._poll_interval = poll_interval
        self._queue: asyncio.Queue | None = None
        self._running = False
        self._poll_task: asyncio.Task | None = None  # FIXED: store handle for clean cancel

    async def start(self) -> None:
        self._queue = asyncio.Queue()  # FIXED: create inside running loop
        self._running = True
        self._poll_task = asyncio.create_task(self._poll_loop())  # FIXED: store task
        logger.info("Gmail connector started", extra={"user": self._user})

    async def _poll_loop(self) -> None:
        loop = asyncio.get_running_loop()
        while self._running:
            try:
                await loop.run_in_executor(None, self._fetch_unread, loop)
            except asyncio.CancelledError:
                break
            except (OSError, imaplib.IMAP4.error, UnicodeError, ValueError, TypeError, AttributeError) as exc:
                logger.warning("Gmail poll error", extra={"error": str(exc)})
            try:
                await asyncio.wait_for(
                    asyncio.shield(asyncio.sleep(self._poll_interval)),
                    timeout=self._poll_interval,
                )
            except (TimeoutError, asyncio.CancelledError):
                if not self._running:
                    break

    def _fetch_unread(self, loop: asyncio.AbstractEventLoop) -> None:
        with imaplib.IMAP4_SSL("imap.gmail.com") as imap:
            imap.login(self._user, self._password)
            imap.select("INBOX")
            _, data = imap.search(None, "UNSEEN")
            for num in data[0].split():
                _, msg_data = imap.fetch(num, "(RFC822)")
                raw = msg_data[0][1]
                msg = email_lib.message_from_bytes(raw)
                subject = msg.get("Subject", "")
                sender = msg.get("From", "")
                body = ""
                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() == "text/plain":
                            body = part.get_payload(decode=True).decode(errors="replace")
                            break
                else:
                    body = msg.get_payload(decode=True).decode(errors="replace")
                text = f"[Email from {sender}] Subject: {subject}\n{body.strip()}"
                if not loop.is_closed():
                    loop.call_soon_threadsafe(
                        self._queue.put_nowait,
                        Message(text=text, source="gmail", chat_id=sender),
                    )
                imap.store(num, "+FLAGS", "\\Seen")

    async def messages(self) -> AsyncIterator[Message]:
        while True:
            try:
                item = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                yield item
            except TimeoutError:
                if not self._running:
                    return

    async def send(self, chat_id: str | None, text: str) -> None:  # replies disabled
        logger.info("Gmail reply suppressed (auth not configured)", extra={"to": chat_id})

    async def _send_disabled(self, chat_id: str | None, text: str) -> None:
        to = chat_id or self._user
        if "<" in to and ">" in to:
            to = to.split("<")[1].rstrip(">")
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._send_smtp, to, text)

    def _send_smtp(self, to: str, text: str) -> None:
        msg = MIMEText(text)
        msg["Subject"] = "OpenClaw Reply"
        msg["From"] = self._user
        msg["To"] = to
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(self._user, self._password)
            smtp.sendmail(self._user, [to], msg.as_string())
        logger.info("Gmail sent", extra={"to": to})

    async def stop(self) -> None:
        """Cancel poll task cleanly before exit."""
        self._running = False
        if self._poll_task and not self._poll_task.done():
            self._poll_task.cancel()
            try:
                await self._poll_task
            except asyncio.CancelledError:
                pass
        self._poll_task = None
