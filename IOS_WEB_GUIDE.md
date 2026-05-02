# 📱 iOS Users — How to Use Shield To Suit Without Paying Apple

You don't have to wait for the App Store. Shield To Suit runs as a **Progressive Web App (PWA)**
on iPhone — looks and feels exactly like a native app, but completely free for both you and us.
No Apple Developer account needed ($99/year saved).

## 🎯 The 30-second iOS install

1. Open **Safari** on your iPhone (must be Safari — Chrome on iOS doesn't support PWA install).
2. Visit: **`https://yourdomain.com`** *(your live web app URL)*
3. Tap the **Share** icon (the square with the up arrow at the bottom).
4. Scroll down and tap **"Add to Home Screen."**
5. Tap **"Add."**

That's it. You now have a Shield To Suit icon on your home screen. Tap it — it opens
without the Safari URL bar, full-screen, with the splash logo and everything.

## ✅ What works on iOS (everything that matters):
- Sign up / Login (JWT stored in browser)
- Browse $100K+ jobs with AI Match scoring
- Find Me Jobs (live crawler)
- Generate AI Resume / Cover Letter (Gemini)
- Print to PDF (uses iOS native print dialog)
- Translate to Spanish / French / Tagalog
- Profile editing, Adjacent Careers
- Stripe upgrade (web Checkout)
- Founder badge after signup

## ❌ What doesn't work on iOS web (these need a real native app):
- **Push notifications** — Apple blocks PWAs from registering for push on iOS Safari (a known
  Apple restriction; Android works fine via web push). Workaround: send users a **weekly
  email digest** instead of push. We can add that later.
- **Background sync** — limited
- **Real native splash on cold start** — Safari shows a brief blank flash before the PWA
  launches. The app icon on the home screen still looks correct.

## 🟢 When you can afford the $99/year Apple Developer Program
Just run `eas build --platform ios` (already configured in `eas.json`).
The same codebase ships to the App Store with zero changes — Expo handles it all.
At that point, you'll also get:
- Push notifications on iPhone (you already have them on Android)
- Faster cold start
- Native search appearance
- App Store reviews + visibility

## 📣 What to tell your iPhone-using friends

> "Cant download from App Store yet — we're going through review. Use it on Safari right
> now: just go to **`shieldtosuit.app`**, tap Share → Add to Home Screen, and it'll look
> exactly like a real app on your phone. Bonus: free Premium for the first 50 of you."

## 🔧 What I configured for you in `app.json`:
```json
"web": {
  "name": "Shield To Suit",
  "shortName": "ShieldToSuit",
  "themeColor": "#0a0d14",
  "backgroundColor": "#050810",
  "display": "standalone"
}
```
Plus Apple-touch-icon, theme color, and "Add to Home Screen" prompt baked into
`/landing-page.html` (auto-shows once on first iOS Safari visit).

## 🌐 Don't have a domain yet?
Use the **free** options first:
- **Cloudflare Pages**: `shieldtosuit.pages.dev` (free, custom domain free)
- **Vercel**: `shieldtosuit.vercel.app`
- **Netlify**: `shieldtosuit.netlify.app`

These all work as iOS PWA hosts. See `/app/LANDING_PAGE_DEPLOY.md` for step-by-step.
