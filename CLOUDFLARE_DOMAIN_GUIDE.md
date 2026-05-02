# 🌐 Cloudflare Domain Hookup — Step-by-Step

The cheapest way to get `shieldtosuit.app` (or `.com`, `.org`, etc) live on the internet, with free SSL,
free CDN, free DDoS protection, and no upsells. **Total cost: ~$8-12/year for the domain itself.**

---

## 📋 What you'll have when you're done

✅ Your custom domain (e.g., `shieldtosuit.app`) loads your landing page
✅ `shieldtosuit.app/landing` shows the hero with logo + signup form
✅ The Expo web app runs at `app.shieldtosuit.app` for users who add to home screen
✅ Free HTTPS (the green padlock) — Cloudflare auto-issues SSL
✅ Email forwarding so `hello@shieldtosuit.app` lands in your Gmail inbox (FREE on Cloudflare)
✅ Worldwide CDN — page loads in ~50ms anywhere on Earth
✅ NO recurring costs beyond the $8-12/year domain renewal

---

## 🛒 Step 1 — Buy the domain at Cloudflare (5 min)

Cloudflare sells domains **at-cost** (zero markup). They're the cheapest legitimate registrar in the world.

1. Sign up: https://dash.cloudflare.com/sign-up *(free, no credit card to register)*
2. After login, go to https://dash.cloudflare.com/domains/register
3. Search for `shieldtosuit` — try `.app`, `.com`, `.org`, `.io`
   - `.app` is best for an app brand. Costs ~$14/yr at Cloudflare.
   - `.com` is most familiar. ~$10/yr.
   - `.org` ~$11/yr.
4. Add to cart → checkout. Cloudflare takes credit/debit. **No "domain privacy" fee** — it's included free.
5. After purchase, the domain shows up in your Cloudflare dashboard automatically. No DNS migration needed because you bought it through them.

> 🛡️ **Tip:** Buy 1 year first. You can renew anytime later. Don't lock in 5 years upfront.

---

## 🔌 Step 2 — Point the domain at your Expo / FastAPI host

You'll do this **once** per environment. Pick A, B, or C based on where your app lives:

### Option A — Your app is on Emergent (current setup)
Your backend currently runs at the Emergent preview URL. To use a custom domain:

1. In Emergent, click your project → **Deploy** tab → check the deployed URL (e.g., `https://shield-to-suit.emergentagent.com`).
2. In Cloudflare dashboard, open your domain → **DNS → Records** → **Add record**:
   - **Type:** CNAME
   - **Name:** `@` (means root: `shieldtosuit.app`)
   - **Target:** `shield-to-suit.emergentagent.com` *(your Emergent deploy URL)*
   - **Proxy status:** Proxied (orange cloud) — gives you free SSL + DDoS
3. Add a second CNAME for the app subdomain:
   - **Name:** `app`
   - **Target:** same Emergent URL
   - **Proxied** ✅
4. Wait 60 seconds. Visit `shieldtosuit.app/landing` — should load.

### Option B — Self-host on a VPS (Digital Ocean / Linode / Hetzner)
1. Spin up a $4/mo droplet (or Hetzner $4.50/mo CX22 for cheap RAM)
2. Install Docker + docker-compose, run your FastAPI + Mongo + Expo web build
3. In Cloudflare DNS, add A record pointing `@` and `app` to the VPS public IP
4. Keep proxy ON for free SSL.

### Option C — Static landing page only (Cloudflare Pages — completely free)
If you just want the landing page on a custom domain (and the actual app stays on Emergent):

1. Cloudflare dashboard → **Workers & Pages** → **Create application** → **Pages** → **Direct upload**
2. Drop `landing-page.html` (rename to `index.html`) onto the page
3. Cloudflare gives you `shieldtosuit-landing.pages.dev` instantly
4. Click **Custom domains** → Add `shieldtosuit.app`. Cloudflare auto-wires DNS (since you bought the domain there). 30 seconds → live.
5. The form on the landing page already POSTs to your Emergent backend via `/api/early-access`.
   - **Important:** Add `<meta name="api-base" content="https://your-emergent-backend.com">` inside `<head>` of the HTML BEFORE deploying so the form knows where to send.

✅ This is the cheapest, fastest combo: **landing on Cloudflare Pages + app on Emergent, both behind shieldtosuit.app**.

---

## 📧 Step 3 — Free email forwarding (`hello@shieldtosuit.app` → your Gmail)

This is huge. You get a professional inbox without paying Google Workspace's $7/user/month.

1. In Cloudflare dashboard → your domain → **Email → Email Routing**
2. Click **Get started** — Cloudflare auto-adds the MX records for you
3. Go to **Custom addresses** → **Create address**:
   - **Custom address:** `hello`  *(makes `hello@shieldtosuit.app`)*
   - **Action:** Send to an email
   - **Destination:** your real Gmail
4. Cloudflare sends a verification email to your Gmail. Click the link.
5. Repeat for `support`, `noreply`, `recruiter`, etc — unlimited free aliases.

Now `hello@shieldtosuit.app` lands in your Gmail and you can reply from it (after step 4 below).

### Reply from `hello@shieldtosuit.app` in Gmail (so users see the right address)

1. In Gmail → Settings → Accounts → "Send mail as" → "Add another email address"
2. Email: `hello@shieldtosuit.app` · Treat as alias: ✅
3. SMTP server: `smtp.gmail.com` · Port: 587 · TLS · Use your Gmail App Password
4. Confirm and you're done. When users reply to your email, they see `hello@shieldtosuit.app` even though it's your Gmail.

---

## 📨 Step 4 — Wire the app to send from your domain (after Brevo/SMTP works)

Once you have an email provider set up (Brevo / Gmail / etc), update `/app/backend/.env`:
```
FROM_EMAIL=hello@shieldtosuit.app
FROM_NAME=Shield To Suit
PUBLIC_APP_URL=https://shieldtosuit.app
```

Then in your email provider's dashboard, **add `hello@shieldtosuit.app` as a verified sender**. Most providers
let you do this with a DNS TXT record (which Cloudflare adds in 1 click) — proving you own the domain.

For Brevo specifically:
- Senders & IP → Senders → Add a sender
- Email: `hello@shieldtosuit.app`
- They give you a TXT and DKIM record
- Add both in Cloudflare DNS → Records (just paste the value Brevo gives)
- Wait 10 min, click "Verify" in Brevo. Done.

---

## 🛡️ Step 5 — Hardening (5 min, 100% free)

In Cloudflare:
- **SSL/TLS** → set to **Full (strict)** — encrypts the connection from CF to your origin
- **Security** → **Settings** → enable **Bot Fight Mode** (free, blocks scrapers)
- **Speed** → **Optimization** → enable **Auto Minify** (CSS/JS/HTML)
- **Caching** → **Configuration** → set Browser Cache TTL to 4 hours

These are all free. They make your app faster AND harder to attack.

---

## 💰 Total cost breakdown (12 months)

| Item | Cost | Yearly |
|---|---|---|
| Cloudflare domain registration | ~$10/yr | **$10** |
| Cloudflare Pages (landing) | $0 | **$0** |
| Cloudflare Email Routing | $0 | **$0** |
| Cloudflare DNS / SSL / DDoS | $0 | **$0** |
| Cloudflare Bot Fight Mode | $0 | **$0** |
| **TOTAL** | | **~$10/year** |

That's it. No surprise upcharges. The next bill is in 365 days.

---

## 🚨 Common gotchas

- ❌ **Don't enable "Always Use HTTPS"** until you've verified `https://shieldtosuit.app/landing` loads.
  Otherwise you can lock yourself out during the 60-sec DNS propagation.
- ❌ **Don't buy from GoDaddy.** They charge $20/yr base + $15/yr "privacy fee" + email upsells. Cloudflare is half the price with no upsells.
- ❌ **Don't add domain to Cloudflare.** If you bought the domain at Cloudflare, it's already wired. The "Add a Site" wizard is for migrating domains from GoDaddy/Namecheap.
- ✅ **Do enable 2FA on your Cloudflare account.** If someone hacks Cloudflare, they own all your domains and DNS. 2FA is one click in account settings.

---

## ⏱️ Total time

If your hands are fast: **15 minutes** end-to-end (buy domain + DNS + email forwarding + landing page deploy).

If you take your time and read every screen: **45 minutes**.

Worth every second.
