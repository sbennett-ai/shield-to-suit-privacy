# Premium Subscription — Implementation Notes

## Pricing
- **Premium Monthly**: $4.99/month — unlimited AI resume + cover letter generations
- Free tier: 3 lifetime AI generations

## How It Works
1. User taps "Generate Resume" → if free limit hit, paywall modal appears
2. User taps "Upgrade Now" → Stripe Checkout opens in in-app browser
3. Test card: `4242 4242 4242 4242`, any future date, any CVC, any ZIP
4. After payment, app polls `/api/payments/status/{session_id}` every 2.5s
5. On `payment_status === "paid"`, user is upgraded → `is_premium = true`
6. Stripe webhook (`/api/webhook/stripe`) provides redundant confirmation server-side

## Backend Endpoints Added
- `POST /api/payments/checkout` — creates Stripe session for `premium_monthly`
- `GET /api/payments/status/{session_id}` — polls and upgrades user on success
- `POST /api/webhook/stripe` — Stripe webhook handler

## MongoDB Collections
- `payment_transactions` — created BEFORE Stripe redirect with `payment_status: "initiated"`, updated to `"paid"` on success
- `users.is_premium` — flipped to `true` when payment confirmed
- `users.generation_count` — incremented after each AI generation

## Going to Production (Real Stripe Keys)
Currently uses Emergent's test key (`sk_test_emergent`). To accept real payments:

1. Create Stripe account at https://dashboard.stripe.com/register
2. Get your live secret key from Dashboard → Developers → API keys
3. Replace `STRIPE_API_KEY` in `/app/backend/.env` with `sk_live_...`
4. In Stripe Dashboard → Developers → Webhooks → Add endpoint:
   - URL: `https://YOUR-PRODUCTION-DOMAIN/api/webhook/stripe`
   - Events: `checkout.session.completed`, `checkout.session.expired`
5. Deploy backend to a stable host (Emergent Deploy or Railway/Render)

## Important: iOS App Store Restrictions
Apple does NOT allow Stripe (or any non-Apple payment) for digital goods inside iOS apps. For iOS:
- Use Apple's StoreKit / In-App Purchase (30% Apple cut)
- OR mark the iOS build as "free" with no digital goods, sell premium via web only

For Android, Stripe works perfectly — Google allows external payment processors as of 2024.

## Files Changed
- `/app/backend/server.py` — added Stripe imports, models, gating, 3 endpoints
- `/app/backend/.env` — added `STRIPE_API_KEY=sk_test_emergent`
- `/app/frontend/src/Paywall.tsx` — new paywall modal component
- `/app/frontend/src/auth.tsx` — added `refreshUser`, `is_premium`, generation fields
- `/app/frontend/app/(tabs)/profile.tsx` — subscription status box + Upgrade button
- `/app/frontend/app/job/[id].tsx` — paywall trigger when limit reached
