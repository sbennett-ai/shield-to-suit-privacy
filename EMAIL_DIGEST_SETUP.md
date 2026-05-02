# 📬 Weekly Email Digest — FREE Setup (5 minutes)

The app sends each user 3 top job matches every week with the Shield To Suit logo + your branding.
Works with **any** SMTP provider — pick whichever is cheapest for you.

## ✅ Cheapest free options (no credit card)

### Option A — Gmail (RECOMMENDED if you have a personal Gmail or Google Workspace)
- **Cost:** $0
- **Limit:** 500 emails/day from a Gmail account, 2,000/day from Google Workspace
- **Setup:** uses an "App Password" (NOT your normal Gmail password)

**Steps:**
1. Turn on 2-Step Verification: https://myaccount.google.com/security
2. Generate an App Password: https://myaccount.google.com/apppasswords
   - "Select app": Mail · "Select device": Other (name it "Shield To Suit")
   - Copy the 16-character password it shows you (e.g., `abcd efgh ijkl mnop`)
3. Edit `/app/backend/.env`:
   ```
   SMTP_HOST=smtp.gmail.com
   SMTP_PORT=587
   SMTP_USER=your@gmail.com
   SMTP_PASSWORD=abcdefghijklmnop      # paste the 16-char app password (no spaces)
   FROM_EMAIL=your@gmail.com
   FROM_NAME=Shield To Suit
   PUBLIC_APP_URL=https://yourdomain.app
   ```
4. Restart backend: `sudo supervisorctl restart backend`

### Option B — Brevo (formerly Sendinblue) — best if you don't want Gmail
- **Cost:** $0 forever
- **Limit:** 300 emails/day free forever
- **Setup:** signup → SMTP & API → Get my SMTP key
- Use:
  ```
  SMTP_HOST=smtp-relay.brevo.com
  SMTP_PORT=587
  SMTP_USER=<your-brevo-login-email>
  SMTP_PASSWORD=<the-smtp-key-they-give-you>
  FROM_EMAIL=hello@shieldtosuit.app    # MUST be a verified sender in Brevo
  FROM_NAME=Shield To Suit
  ```

### Option C — ProtonMail Bridge (privacy-focused)
- **Cost:** $0 (Free tier supports SMTP if upgraded; ProtonMail Mail Plus $4/mo gives full SMTP)
- Run ProtonMail Bridge on your dev machine, point SMTP to localhost.
- Skip this unless you specifically want ProtonMail.

### Option D — Your own domain (e.g., GoDaddy, Namecheap, Cloudflare Email Routing)
- If you already pay for a domain that includes email forwarding, ask the registrar for SMTP.
- Cloudflare Email Routing is free but does NOT support outbound SMTP — receiving only.

---

## How it works once configured

1. **Each user has an "Email Digest" toggle** on their Profile (default ON).
2. Once a week, you (admin) call:
   ```bash
   curl -X POST https://your-backend/api/email/digest \
     -H "Authorization: Bearer ADMIN_TOKEN"
   # Response: {"sent": 47, "skipped": 3, "failed": 0}
   ```
3. Or set up a free weekly cron via **GitHub Actions** (FREE 2,000 minutes/month):
   ```yaml
   # .github/workflows/weekly-digest.yml
   on:
     schedule: [{ cron: '0 14 * * 1' }]   # Monday 9am ET
   jobs:
     send:
       runs-on: ubuntu-latest
       steps:
         - run: |
             TOKEN=$(curl -s -X POST $BACKEND/api/auth/login \
               -H "Content-Type: application/json" \
               -d "{\"email\":\"$ADMIN_EMAIL\",\"password\":\"$ADMIN_PASSWORD\"}" \
               | jq -r .access_token)
             curl -X POST $BACKEND/api/email/digest -H "Authorization: Bearer $TOKEN"
         env:
           BACKEND: ${{ secrets.BACKEND }}
           ADMIN_EMAIL: ${{ secrets.ADMIN_EMAIL }}
           ADMIN_PASSWORD: ${{ secrets.ADMIN_PASSWORD }}
   ```

## API reference (admin only)

| Endpoint | Description |
|---|---|
| `GET /api/email/status` | Returns whether SMTP is configured |
| `GET /api/email/preview` | Returns a live HTML preview in your browser |
| `POST /api/email/test` | Sends a sample digest to your own admin email |
| `POST /api/email/digest` | Blasts the digest to every opted-in user |
| `PUT /api/auth/email-prefs` | User toggles their own opt-in (`{"email_digest_opt_in": false}`) |
| `GET /api/email/unsubscribe?u=USER_ID` | Public 1-click unsubscribe (works without login) |

## What the email looks like
- Logo + "SHIELD TO SUIT" header
- Heading: "<First name>, here are your top 3 matches this week."
- 3 ranked job cards (color-coded match % badge)
- "OPEN THE APP →" button that deep-links to the web/native app
- Unsubscribe link (auto-opt-out)

You can preview it live at `GET /api/email/preview` (admin-only) — paste into a browser tab.
