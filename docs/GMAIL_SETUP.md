# ORYON Free Gmail Setup Guide (Step-by-Step)

Everything uses **your own free Google Cloud project** and **your own local MCP server** (`oryon-mail-mcp`, stdio only). Zero paid APIs or third-party mail connectors.

## Step 1: Create a Free Google Cloud Project & Enable Gmail API
1. Open [Google Cloud Console](https://console.cloud.google.com/).
2. Click **Select a project -> New Project**, name it e.g. `ORYON-Personal-Mail`, and click **Create**.
3. Go to **APIs & Services -> Library**, search for **Gmail API**, and click **Enable**.

## Step 2: Configure OAuth Consent Screen & Escape the 7-Day Token Expiry Trap
1. Go to **Google Auth platform -> Branding / Audience** (or **APIs & Services -> OAuth consent screen**).
2. Choose **External** user type and fill in your app name (`ORYON Mail`) and your support/developer email.
3. Add the test Gmail address under **Test users** first if keeping in Testing.
4. **CRITICAL (7-day refresh token expiry trap):**
   - An External app left in **Testing** mode issues refresh tokens that automatically expire every **7 days**.
   - For personal long-lived access, switch Publishing Status from **Testing** to **In production** (**Publish App**).
   - Personal single-user accounts do **not** require Google verification audit; when signing in later, Google displays *"Google hasn't verified this app"* — click **Advanced -> Go to ORYON Mail (unsafe)** to authorize your own account. Tokens then last until revoked, password change, or 6 months of inactivity.

## Step 3: Create Desktop OAuth Client & Download Credentials
1. Go to **Clients -> Create Client -> Application type: Desktop app**.
2. Download the JSON file and save it as:
   `data/mail/client_secret.json` (excluded from git by `.gitignore`).

## Step 4: Authorize via Loopback + PKCE (`oryon mail auth`)
Run in your terminal (starts in safe `drafts` mode by default):

```bash
oryon mail auth
```
- Uses loopback redirect on `127.0.0.1` with PKCE (`access_type=offline`, `prompt=consent`).
- Saves the refresh token into your OS **Secret Service keyring** (GNOME Keyring / Windows Credential Locker), or an encrypted `chmod 600` file fallback.
- If `invalid_grant` ever occurs (e.g., password reset or revocation), ORYON stops the watcher cleanly, notifies you on the HUD + by voice, and invites you to re-run `oryon mail auth`.
