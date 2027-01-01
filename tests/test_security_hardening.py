"""Security hardening tests: health headers and Attio object-type allowlist."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openclaw.integrations.attio.actions import AttioNoteAction, AttioSearchAction


@pytest.mark.asyncio
async def test_health_sets_security_headers():
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer

    from openclaw.health import _handle_health, _security_headers_middleware

    app = web.Application(middlewares=[_security_headers_middleware])
    app.router.add_get("/health", _handle_health)
    async with TestClient(TestServer(app)) as client:
        resp = await client.get("/health")
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert resp.headers["X-Frame-Options"] == "DENY"
        assert "default-src 'none'" in resp.headers["Content-Security-Policy"]


@pytest.mark.asyncio
async def test_attio_search_rejects_unknown_object_type():
    action = AttioSearchAction(api_key="test-key")
    result = await action.run("widgets acme", dry_run=True)
    assert result.success is False
    assert "Unsupported object type" in (result.error or "")


@pytest.mark.asyncio
async def test_attio_note_rejects_unknown_object_type():
    action = AttioNoteAction(api_key="test-key")
    result = await action.run("widgets abc-123 Title | Body", dry_run=True)
    assert result.success is False
    assert "Unsupported object type" in (result.error or "")


@pytest.mark.asyncio
async def test_attio_search_allows_companies_in_dry_run():
    action = AttioSearchAction(api_key="test-key")
    result = await action.run("companies acme", dry_run=True)
    assert result.success is True
