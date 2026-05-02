# 🆓 FREE Job Source Setup — Optional but HIGHLY recommended

The app now pulls **live** $100K+ public-safety jobs from the internet — for free.

## ✅ Working out of the box (no setup needed):
- **The Muse** — government / federal contractor roles
- **Remotive** — security / intel / cyber investigator roles
- 12 hand-curated seed jobs (LAPD, FBI, FDNY, DEA, etc.)

## 🚀 Optional: Unlock THOUSANDS more jobs (5-minute, one-time setup, FREE forever)

### USAJobs.gov — Federal LE / Fire / EMS firehose

This is the BIG one. USAJobs.gov is the U.S. Government's official jobs board.
Their API key is **100% free, no credit card, no recurring cost ever**.

**Steps:**
1. Go to https://developer.usajobs.gov/apirequest/
2. Fill out the 1-page form with your email (`shieldtosuit@yourdomain.com`)
3. Check your email — you'll get an API key in seconds
4. Open `/app/backend/.env` and add these two lines:

   ```
   USAJOBS_API_KEY=YOUR_KEY_FROM_EMAIL_HERE
   USAJOBS_USER_AGENT=your_email@example.com
   ```

5. Restart backend: `sudo supervisorctl restart backend`

That's it. You'll instantly have **thousands** of $100K+ federal jobs feeding into the app every time someone hits "Find Me Jobs."

### Adzuna — UK/US private-sector search (also free; 1,000 calls/month)
1. Go to https://developer.adzuna.com
2. Register (free)
3. Add to `.env`:
   ```
   ADZUNA_APP_ID=your_id
   ADZUNA_APP_KEY=your_key
   ```

## Why I'm not using paid APIs
- Indeed Publisher API: **$0.30 per click** — they want a kickback every time a user taps "apply"
- LinkedIn Jobs API: requires a $5,000+/month enterprise contract
- ZipRecruiter: paid affiliate program

You said "no recurring contracts." I built it that way. Every source above is FREE forever.

## How the AI Match score works
For each job in the database, we compare the candidate profile (skills, certifications,
education, experience bullets) against the job requirements + description using a
keyword-overlap heuristic. **No LLM cost** — runs in milliseconds, free, deterministic.

The score appears as a colored badge on each job card:
- 🟢 80%+ — Strong match
- 🟡 65-79% — Adjacent fit (transferable skills)
- ⚪ <65% — Stretch role
