# Quick Screenshot Guide for App Stores

## Your Privacy Policy is LIVE

**Public URL** (use this in Play Store + App Store):
```
https://public-safety-jobs.preview.emergentagent.com/api/privacy
```

⚠️ **Note:** This URL is tied to your Emergent preview environment. When you deploy to production via the **Emergent Deploy button**, you'll get a permanent custom domain — update the privacy URL in your store listings to that domain.

For an even more permanent option, drop `/app/privacy-policy.html` into **Netlify Drop** (https://app.netlify.com/drop) — instant free hosting with a permanent URL like `silly-name-123.netlify.app/privacy-policy.html`.

---

## Taking Screenshots on Your Phone (the easy way)

Apple and Google **require** screenshots taken from real devices/simulators — they verify this. Here's the fastest path:

### Method 1: Your Own Phone (5 minutes)
Open the app on Expo Go, then for each screen below:
1. Hit your phone's screenshot shortcut (usually **Power + Volume Down** on Android, **Side + Volume Up** on iPhone)
2. Save to gallery
3. Email/AirDrop to your computer for upload to the store console

### Required Screens to Capture (8 total)

| # | Screen | What to show | Tip |
|---|---|---|---|
| 1 | **Splash** | Your logo + SHIELD TO SUIT branding | First few seconds of app launch |
| 2 | **Login** | Logo + email/password form | Pre-fill admin email but mask password |
| 3 | **Jobs list** | All 12 jobs with blue/red color coding | Make sure FBI Special Agent is visible |
| 4 | **Job detail** | FBI Special Agent open, salary $102K-$160K visible | Best-looking high-salary listing |
| 5 | **AI generation** | Right after tapping "TAILOR RESUME", spinner showing | Quick screenshot before it finishes |
| 6 | **Generated resume** | Show ATS bar (90%+) + clean white doc | Most impressive screen |
| 7 | **Print/Share** | Tap PRINT, capture the system print dialog | Shows printable functionality |
| 8 | **Profile** | Filled-in profile + Premium badge or Upgrade button | Shows monetization |

### Method 2: iOS Simulator on Mac (free, exact dimensions)
```bash
# On a Mac with Xcode installed:
open -a Simulator
# Choose Device > iPhone 16 Pro Max
# Open Expo Go in simulator, scan QR
# Cmd+S in simulator to save screenshot to Desktop
```
Simulator screenshots are exactly 1290×2796 — the precise size Apple wants for the 6.9" display class.

### Method 3: Android Studio Emulator (free, exact dimensions)
```bash
# Install Android Studio
# Tools > Device Manager > Create new Pixel 8 Pro device
# Run emulator, install Expo Go from Play Store inside it
# Use the camera icon on the emulator toolbar to capture
```

---

## Image Editing Tips (zero-cost)

- **Resize/crop**: macOS Preview, Windows Photos, or https://squoosh.app (free, browser-based)
- **Add text overlays**: https://www.canva.com (free templates for "App Screenshots")
- **Mockup phone frames** (optional): https://mockuphone.com (drop your screenshot in, get phone frame)

---

## Pro Tip: Take Screenshots with FAKE data first

Apple will reject screenshots that look "boring" or empty. So:
1. Sign up with a fake polished name like "Marcus Reynolds"
2. Add a believable headline: "8-yr Patrol Sergeant • POST Cert • EMT-B"
3. Add 4-5 skills, 2 educations, 1 experience entry
4. Then generate one resume so the screenshots look *full and real*

---

## Final Submission Checklist

Once screenshots are ready:

### Google Play Console
- [ ] Privacy URL: `https://public-safety-jobs.preview.emergentagent.com/api/privacy` (or your Netlify URL)
- [ ] Feature graphic: `/app/PLAY_STORE_FEATURE_GRAPHIC.png`
- [ ] App icon: `/app/frontend/assets/images/icon.png`
- [ ] At least 3 screenshots (8 recommended)
- [ ] Listing copy from `/app/PLAY_STORE_LISTING.md`

### Apple App Store Connect
- [ ] Same privacy URL
- [ ] App icon embedded in build (already configured in app.json)
- [ ] At least 3 screenshots per device size (6.9", 6.5", iPad if applicable)
- [ ] Listing copy from `/app/IOS_APP_STORE_GUIDE.md`
- [ ] Demo account in Review Notes: `admin@publicsafety.app` / `Admin@2026`

You're ready to submit! 🚀
