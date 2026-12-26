# Privacy Policy — ORYON Mail

**Last updated:** 2026-12-26

ORYON Mail is a personal, single-user local desktop assistant created by Ahmad Shajahan.

## Data Accessed
- When explicitly authorized by the owner via Google OAuth 2.0 (loopback PKCE flow), ORYON reads Gmail message metadata/content and creates drafts (or sends messages only after explicit owner confirmation) using the Gmail API.

## How Data Is Used & Stored
- All processing happens locally on the owner's computer.
- OAuth refresh tokens are stored exclusively in the local OS keyring (Windows Credential Locker / Secret Service) and are never committed to source control.
- `client_secret.json` and local databases are excluded via `.gitignore`.
- No Gmail data is sold, shared with third parties, used for advertising, or sent to external servers beyond the owner's own Google Cloud project API calls.

## Revocation & Deletion
- Access can be revoked at any time from [Google Account Permissions](https://myaccount.google.com/permissions) or locally via `python core/cli.py mail reset`.

## Contact
- Developer contact: `ahmadshajahan3000@gmail.com`
