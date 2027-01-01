# Security Policy

## Supported versions

Security fixes are applied to the default branch (`main`) of this repository.

## Reporting a vulnerability

Please report suspected vulnerabilities privately. Do **not** open a public GitHub issue, pull request, or discussion that includes exploit details, credentials, or customer data.

Email the repository owner (Matt Tynski / Eldon Land Supply) with:

- A short description of the issue and affected component
- Steps to reproduce, if known
- Impact and any suggested mitigation

If a report includes a live credential, name the credential type, file, and commit only. Do not paste the secret value.

We will acknowledge receipt and work on a fix or mitigation. Please give us a reasonable window to remediate before any public disclosure.

## Secret handling

- Never commit `.env`, `openclaw.env`, private keys, API tokens, or customer data.
- If a secret is committed, treat it as compromised: rotate it at the provider, then remove it from git history.
- GitHub secret scanning is enabled on this repository; still rotate any credential that appears in history.

## Scope notes

This policy covers the code in this repository. Runtime secrets belong in the host environment file, not in git.
