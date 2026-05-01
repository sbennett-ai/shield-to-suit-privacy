# Apple App Store Listing Kit — Shield To Suit

## Prerequisites
- **Apple Developer Account** — $99/year — https://developer.apple.com/programs/
- **Mac with Xcode** OR EAS Build for iOS (Mac not strictly required if using EAS)
- All the same EAS setup from `PUBLISHING_GUIDE.md`

## Build Command
```bash
eas build --platform ios --profile production
# Sign in with your Apple Developer credentials when prompted
# EAS handles certificates and provisioning profiles automatically
```

This produces an `.ipa` file ready to upload to App Store Connect.

---

## App Store Connect — Listing Fields

### App Name (max 30 characters)
**Shield To Suit**

### Subtitle (max 30 characters)
**$100K+ Public Safety Careers**

### Promotional Text (max 170 characters, can be updated anytime)
```
Discover senior law enforcement, fire, EMS, and federal agent jobs paying $100K+. AI builds your tailored, ATS-optimized resume in seconds.
```

### Description (max 4000 characters)
Use the same description from `PLAY_STORE_LISTING.md` — it's already polished and works for both stores.

### Keywords (max 100 characters, comma-separated, no spaces)
```
career,resume,job,police,fire,ems,fbi,dea,law,enforcement,public,safety,ats,builder
```

### Support URL (required)
Your website OR a public GitHub Pages link, e.g. https://yourname.github.io/shield-to-suit/support

### Marketing URL (optional)
Same as Support URL or your landing page

### Privacy Policy URL (required)
The hosted version of `/app/privacy-policy.html` (e.g. on Netlify or GitHub Pages)

---

## Categories
**Primary:** Business
**Secondary:** Productivity

---

## Age Rating Questionnaire
Apple asks similar questions to Google. Your answers should yield **17+** (Apple's mandatory minimum for any app that collects personal info / has user accounts) — or **4+** if you classify resume content as non-mature professional content. Most professional career apps end up at **4+**.

---

## App Privacy (mandatory disclosure)

In App Store Connect, declare the following data types:

### Data Used to Track You
**None** — Shield To Suit does not track users across other apps or websites.

### Data Linked to You
| Type | Purpose |
|---|---|
| Email Address | App Functionality (sign-in) |
| Name | App Functionality (resume generation) |
| Phone Number | App Functionality (resume contact) |
| Physical Address | App Functionality (resume contact) |
| User Content (uploaded files) | App Functionality |
| User Content (resumes/cover letters) | App Functionality |
| User ID | App Functionality (account identification) |

### Data Not Linked to You
**None**

---

## Required Screenshots

iOS requires screenshots in MULTIPLE device sizes:

### iPhone 6.9" Display (mandatory)
- Resolution: **1290 × 2796 pixels**
- Min 3, max 10 screenshots
- Take on iPhone 16 Pro Max or use iOS Simulator

### iPhone 6.5" Display (recommended)
- Resolution: **1284 × 2778 pixels**
- Same content scaled

### iPad 13" Display (only if your app supports iPad)
- Resolution: **2064 × 2752 pixels**
- We have `supportsTablet: true` in app.json so iPad screenshots ARE required

**Pro tip:** Use the iOS Simulator on a Mac to easily produce all 3 sizes — `Device → iPhone 16 Pro Max`, `iPhone 15 Plus`, `iPad Pro (M4)` then Cmd+S each screen.

### Screenshot subjects (same as Play Store):
1. Splash screen with logo
2. Login screen
3. Jobs list (showing color-coded cards)
4. Job detail with FBI Special Agent (premium feel)
5. AI generation in progress
6. Generated resume with ATS score
7. Print/share PDF screen
8. Profile screen partially filled

---

## App Preview Video (optional but boosts conversion)
- Length: 15–30 seconds
- Resolution matching screenshot sizes above
- Show: launch → browse jobs → tap one → generate AI resume → print
- Apple requires "App Preview" badge somewhere in the video

---

## In-App Purchases (for Premium tier)

If/when you enable the **Premium subscription** ($4.99/month for unlimited AI generations):

1. App Store Connect → Your App → Features → In-App Purchases → +
2. Type: **Auto-Renewable Subscription**
3. Reference Name: `Shield To Suit Premium`
4. Product ID: `com.shieldtosuit.app.premium.monthly`
5. Subscription Group: `Premium Access`
6. Price Tier: $4.99/month (Tier 5)
7. Localized name: "Premium Access"
8. Description: "Unlimited AI-tailored resumes and cover letters per month"

**Note:** Apple takes 30% the first year, 15% after a subscriber renews for 12 months. Stripe via web links is NOT allowed for in-app digital goods on iOS — you must use StoreKit. (Stripe is fine for the Android version though.)

---

## Submission Checklist

- [ ] Apple Developer account active ($99 paid)
- [ ] Bundle ID `com.shieldtosuit.app` registered in Apple Developer portal
- [ ] App created in App Store Connect
- [ ] All listing fields filled
- [ ] Screenshots uploaded for all required device sizes
- [ ] Privacy Policy URL hosted and live
- [ ] App Privacy questionnaire completed
- [ ] Age rating questionnaire completed
- [ ] Pricing set to Free
- [ ] Build uploaded via EAS or Xcode (`.ipa` file processed by App Store Connect)
- [ ] TestFlight build optionally tested with internal testers
- [ ] Click "Submit for Review"

**Apple review timeline:** typically **24–72 hours** (faster than Google for first-time apps).

---

## Reasons Apple Might Reject (Common Pitfalls)

1. **No demo account provided** — In Review Notes, give them: `admin@publicsafety.app` / `Admin@2026` so they can sign in
2. **Missing privacy policy** for an account-based app — required, no exceptions
3. **Crash on launch** on iPhone — test thoroughly with TestFlight first
4. **Misleading metadata** — don't claim affiliations with FBI/LAPD etc. — keep wording about "discovering jobs at" not "official"
5. **Insufficient functionality** — ours is fine (real value: AI resumes, real apply links)

---

## After Approval

- App goes live within minutes of approval
- Update releases use the same flow: bump version in `app.json`, run `eas build --platform ios`, upload, submit for review (~24h for updates)
- Monitor crashes and reviews in App Store Connect → Analytics
