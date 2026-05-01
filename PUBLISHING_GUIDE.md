# Publishing Shield To Suit to Google Play Store — Step by Step

## Prerequisites
- [ ] **GitHub account** (free) — sign up at github.com
- [ ] **Google Play Developer account** ($25 one-time fee) — play.google.com/console/signup
- [ ] **Computer** (Mac, Windows, or Linux) with internet
- [ ] **Node.js installed** on that computer (download from nodejs.org)
- [ ] **EAS CLI installed**: `npm install -g eas-cli` (free)
- [ ] **Expo account** (free) — expo.dev/signup

## Step 1: Save Project to GitHub from Emergent
1. In the Emergent dashboard, click **"Save to GitHub"** (top right area)
2. Connect your GitHub account if prompted
3. Choose a repo name like `shield-to-suit`
4. Click Save → Emergent pushes the full source

## Step 2: Clone Locally
```bash
git clone https://github.com/YOUR-USERNAME/shield-to-suit.git
cd shield-to-suit/frontend
yarn install
```

## Step 3: Login to Expo
```bash
eas login
# Enter your Expo account credentials
```

## Step 4: Configure EAS Build
```bash
eas build:configure
# Choose: Android
# This creates eas.json
```

## Step 5: Build the AAB (Android App Bundle)
```bash
eas build --platform android --profile production
# Wait ~15-25 minutes for the build to finish (free tier)
# Download the .aab file from the URL EAS gives you
```

## Step 6: Set Up Play Console
1. Go to https://play.google.com/console
2. Pay $25 one-time developer fee (only needed once)
3. Click **"Create App"**
4. Fill in:
   - App name: `Shield To Suit`
   - Default language: English (US)
   - Type: App (not game)
   - Free or paid: **Free**
   - Confirm declarations

## Step 7: Fill Out Store Listing
Use the content from `/app/PLAY_STORE_LISTING.md`:
- Short description
- Full description
- App icon (already in `/app/frontend/assets/images/icon.png`)
- Feature graphic (need to design — I can help)
- Screenshots (take on your phone — list in PLAY_STORE_LISTING.md)
- Category: Business
- Tags: Career, Resume Builder, Job Search, Law Enforcement, Public Safety

## Step 8: Privacy Policy
1. Host `/app/PRIVACY_POLICY.md` somewhere public:
   - Easiest free options: GitHub Pages, Netlify Drop, Cloudflare Pages
   - Convert markdown to HTML, paste into a hosted page
2. Paste the public URL into Play Console > Privacy Policy field

## Step 9: Data Safety
Fill out the data safety section using the table in `PLAY_STORE_LISTING.md`.

## Step 10: Content Rating
Complete the IARC questionnaire (10 minutes) using the answers in `PLAY_STORE_LISTING.md`.
Expected rating: **Everyone**

## Step 11: Upload AAB
1. In Play Console > Production track > Create new release
2. Upload the `.aab` file you downloaded from EAS
3. Add release notes: `Initial launch — AI-powered $100K+ public safety career finder`

## Step 12: Submit for Review
- Click **"Send for review"**
- Google review takes typically **1–7 days**
- You'll get email when approved
- App goes live on Play Store!

---

## Backend Hosting (Important!)

The app's backend (FastAPI + MongoDB) currently runs on Emergent's preview environment. For a production Play Store launch, you need a stable backend URL that won't go offline.

**Options:**
1. **Keep using Emergent's hosted backend** — Click the **Deploy** button (50 credits/month) to get a stable production URL
2. **Self-host on Railway / Render** — Free tier available, point your `EXPO_PUBLIC_BACKEND_URL` to it
3. **Self-host on a VPS** ($5/month DigitalOcean droplet)

After choosing, update `EXPO_PUBLIC_BACKEND_URL` in `/app/frontend/.env` to your production URL, rebuild the AAB, and re-upload.

---

## Common Costs Summary

| Item | Cost | Frequency |
|---|---|---|
| GitHub | $0 | Free forever |
| Expo / EAS Build | $0 | Free tier covers most launches |
| Google Play Developer | $25 | One-time, lifetime |
| Production backend (Emergent Deploy) | 50 credits | Monthly |
| Apple Developer (if iOS later) | $99 | Yearly |

**Bare minimum to publish on Android: $25 one-time.**
