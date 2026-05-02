# 🚀 Deploy the Shield To Suit Landing Page — 100% FREE Options

The landing page (`/app/landing-page.html`) is fully wired to your backend via `/api/early-access`.
Below are 3 FREE hosts. **No credit card. No subscription. No "free trial that bills you in 30 days."**

---

## Option 1 — Cloudflare Pages (RECOMMENDED, fastest, free SSL, custom domain)

1. Push `landing-page.html` to a GitHub repo (private is fine).
2. Go to https://dash.cloudflare.com → Workers & Pages → Create → Pages → "Connect to Git"
3. Pick your repo. Build settings:
   - **Build command:** *(leave blank)*
   - **Build output directory:** `/` (or whatever folder contains `landing-page.html`)
4. Click Deploy.
5. Add `<meta name="api-base" content="https://YOUR-BACKEND-URL">` inside `<head>` of the HTML BEFORE deploying — replace `YOUR-BACKEND-URL` with your live API host (e.g. `https://api.shieldtosuit.com`). The form posts to that URL.
6. Custom domain: in Pages → Custom domains → add `shieldtosuit.com`. Cloudflare auto-issues SSL.

✅ Free forever. Unlimited bandwidth. Worldwide CDN.

---

## Option 2 — GitHub Pages

1. Create repo `shieldtosuit/landing` (public)
2. Drop `landing-page.html` in as `index.html`
3. Settings → Pages → Source: `main` branch, root folder
4. Wait 1-2 min, your URL is `https://shieldtosuit.github.io/landing/`
5. Custom domain: same Settings page → enter `shieldtosuit.com` and add a `CNAME` DNS record at your registrar pointing to `shieldtosuit.github.io`.

✅ Free. Auto-deploys on `git push`.

---

## Option 3 — Netlify Drop (zero-config, drag-and-drop)

1. Go to https://app.netlify.com/drop
2. Drag `landing-page.html` onto the page.
3. Netlify gives you `https://random-name.netlify.app` immediately.
4. Click "Site settings" → rename to `shieldtosuit.netlify.app` (free).
5. Add custom domain (free, free SSL).

✅ Free 100GB bandwidth/month. Forever.

---

## CRITICAL: Set the API base URL

Before deploying, edit `landing-page.html` and add ONE line inside `<head>`:

```html
<meta name="api-base" content="https://your-backend.example.com">
```

Replace with the public URL of your FastAPI backend.
The form will then post to `https://your-backend.example.com/api/early-access`.

If you skip this step, the form will POST to whatever domain serves the page — which only works
if you're hosting the page from the same backend (e.g. `/api/landing`).

---

## Verifying it works

After deploying, visit your landing page in a browser. Submit the form with your own email.
Then in your backend (or via curl):

```bash
curl https://YOUR-BACKEND/api/early-access/count
# should show {"signups": 1, "founders_left": 99}
```

You can also pull the full waitlist as CSV (admin login required):

```bash
curl -H "Authorization: Bearer ADMIN_TOKEN" https://YOUR-BACKEND/api/agency/early-access.csv > waitlist.csv
```

---

## Marketing the launch

Post the landing page URL to:
- **Reddit**: r/ProtectAndServe, r/AskLE, r/firefighters, r/ems
  - "Built this for us — $100K+ jobs only, AI resume tailoring, founders get free Premium"
- **TikTok**: 15-sec video showing the Match % screen and Find Me Jobs button
- **Facebook groups**: "Police K-9 Network", "FDNY Brothers", "Off-Duty Cops"
- **LinkedIn**: post in agency alumni groups; do NOT post on the public LinkedIn feed (your LE friends don't trust LinkedIn either)

Ask 5 cop friends to sign up + share — that's your first 100 founders sorted in a weekend.
