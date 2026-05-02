# Shield To Suit — Post-Launch Feature Backlog

## 🔍 Location Search on Jobs Page (requested by user — May 2026)
**Status:** NOT BUILT — deferred to post-launch.

### Option A (Simple, recommended)
- Add a text input at top of `/app/frontend/app/(tabs)/jobs.tsx`
- Filters the existing `jobs` array by `job.location.toLowerCase().includes(search.toLowerCase())`
- No backend changes needed
- Estimated: 15 min, ~5 credits

### Option B (Fancy)
- Text search + State dropdown (50 US states)
- "Near Me" button using `expo-location` GPS → filters by distance (Haversine)
- Requires `expo-location` permissions in `app.json` (already declared? check)
- Estimated: 30 min, ~10 credits

### Where to add it
- File: `/app/frontend/app/(tabs)/jobs.tsx`
- Add after `<View style={styles.toolRow}>` and before the FlashList
- Filter logic in the `filtered` memo, alongside category filter

---

## Other features mentioned but deferred
- Live USAJobs integration (waiting on user's API key email)
- Stripe live keys swap (waiting on user activating Stripe payouts)
- Apple App Store deployment ($99/yr, user declined for now)
- Reddit/TikTok marketing posts (drafts ready in chat history)
