"""
Backend test suite for Shield To Suit (Public Safety Job Finder).
Targets the external REACT/EXPO BACKEND URL so we exercise the production-like path.
"""
import os
import time
import json
import sys
import requests

BASE = "https://public-safety-jobs.preview.emergentagent.com"
API = f"{BASE}/api"

ADMIN_EMAIL = "admin@publicsafety.app"
ADMIN_PW = "Admin@2026"

results = []


def record(name, ok, detail=""):
    results.append({"name": name, "ok": ok, "detail": detail})
    marker = "PASS" if ok else "FAIL"
    print(f"[{marker}] {name} :: {detail[:400]}")


def auth_header(tok):
    return {"Authorization": f"Bearer {tok}"}


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    return r


def signup(email, pw, name="Paywall Tester"):
    r = requests.post(
        f"{API}/auth/signup",
        json={"email": email, "password": pw, "full_name": name},
        timeout=30,
    )
    return r


# ============================================================
# Regression checks
# ============================================================
def test_regression_auth_and_jobs():
    # Admin login
    r = login(ADMIN_EMAIL, ADMIN_PW)
    if r.status_code != 200:
        record("admin login", False, f"{r.status_code} {r.text}")
        return None
    admin_tok = r.json()["access_token"]
    admin_user = r.json()["user"]
    record(
        "admin login",
        True,
        f"is_premium={admin_user.get('is_premium')} jobs_tailored={admin_user.get('jobs_tailored')} free_jobs_left={admin_user.get('free_jobs_left')} language={admin_user.get('language')}",
    )

    # /auth/me
    r = requests.get(f"{API}/auth/me", headers=auth_header(admin_tok), timeout=30)
    record("GET /auth/me (admin)", r.status_code == 200, f"{r.status_code} {r.text[:200]}")

    # GET /jobs
    r = requests.get(f"{API}/jobs", timeout=30)
    ok = r.status_code == 200 and isinstance(r.json(), list) and len(r.json()) >= 12
    record("GET /jobs >= 12 seed", ok, f"status={r.status_code} count={len(r.json()) if r.ok else 'n/a'}")

    # GET /profile
    r = requests.get(f"{API}/profile", headers=auth_header(admin_tok), timeout=30)
    record("GET /profile", r.status_code == 200, f"{r.status_code}")

    # PUT /profile
    r = requests.put(
        f"{API}/profile",
        headers=auth_header(admin_tok),
        json={
            "full_name": "Admin Owner",
            "headline": "Chief of Public Safety Operations",
            "summary": "Decorated command-level law enforcement leader.",
            "skills": ["firearms qualification", "incident command", "investigations", "leadership", "crisis negotiation"],
            "certifications": ["POST Certification", "FLETC", "NREMT"],
            "experience": [
                {"title": "Police Lieutenant", "agency": "LAPD", "bullets": "Managed watch of 35 officers; reduced response time 22%"},
            ],
            "education": [{"school": "UCLA", "degree": "BA", "field": "Criminal Justice", "year": 2010}],
        },
        timeout=30,
    )
    record("PUT /profile", r.status_code == 200, f"{r.status_code}")

    return admin_tok


# ============================================================
# 1. Live Job Crawler
# ============================================================
def test_jobs_refresh(admin_tok):
    r = requests.post(f"{API}/jobs/refresh", headers=auth_header(admin_tok), timeout=90)
    if r.status_code != 200:
        record("POST /jobs/refresh", False, f"{r.status_code} {r.text[:400]}")
        return
    data = r.json()
    shape_ok = (
        isinstance(data, dict)
        and "fetched" in data and isinstance(data["fetched"], int)
        and "inserted" in data and isinstance(data["inserted"], int)
        and "sources" in data and isinstance(data["sources"], dict)
        and all(k in data["sources"] for k in ["themuse", "remotive", "usajobs", "adzuna"])
    )
    record("POST /jobs/refresh shape", shape_ok, json.dumps(data)[:400])

    # After refresh GET /jobs should still be >= 12
    r = requests.get(f"{API}/jobs", timeout=30)
    ok = r.status_code == 200 and len(r.json()) >= 12
    record("GET /jobs after refresh >= 12", ok, f"count={len(r.json()) if r.ok else 'n/a'}")


# ============================================================
# 2. Job Matches
# ============================================================
def test_jobs_matches(admin_tok):
    r = requests.get(f"{API}/jobs/matches", headers=auth_header(admin_tok), timeout=60)
    if r.status_code != 200:
        record("GET /jobs/matches", False, f"{r.status_code} {r.text[:400]}")
        return
    arr = r.json()
    if not isinstance(arr, list) or not arr:
        record("GET /jobs/matches", False, f"not list or empty: {str(arr)[:200]}")
        return
    sample = arr[0]
    shape_ok = (
        "job" in sample and "match_score" in sample and "reason" in sample
        and isinstance(sample["match_score"], int)
        and 0 <= sample["match_score"] <= 100
        and isinstance(sample["reason"], str)
    )
    scores = [m["match_score"] for m in arr]
    sorted_ok = scores == sorted(scores, reverse=True)
    record("GET /jobs/matches shape", shape_ok, f"first={sample.get('match_score')} reason={sample.get('reason')[:80]}")
    record("GET /jobs/matches sorted desc", sorted_ok, f"top5={scores[:5]} bot5={scores[-5:]}")


# ============================================================
# 3. Find Me Jobs
# ============================================================
def test_find_me_jobs(admin_tok):
    r = requests.post(f"{API}/jobs/find-me-jobs", headers=auth_header(admin_tok), timeout=120)
    if r.status_code != 200:
        record("POST /jobs/find-me-jobs", False, f"{r.status_code} {r.text[:400]}")
        return
    data = r.json()
    ok = (
        isinstance(data, dict)
        and "refreshed" in data and isinstance(data["refreshed"], int)
        and "matches" in data and isinstance(data["matches"], list)
        and len(data["matches"]) > 0
    )
    record(
        "POST /jobs/find-me-jobs",
        ok,
        f"refreshed={data.get('refreshed')} matches_count={len(data.get('matches', []))}",
    )
    if data.get("matches"):
        first = data["matches"][0]
        record(
            "find-me-jobs match shape",
            "job" in first and "match_score" in first and "reason" in first,
            f"sample keys={list(first.keys())}",
        )


# ============================================================
# 4. Per-Job Paywall
# ============================================================
def test_paywall():
    ts = int(time.time())
    email = f"paywall_test_{ts}@cop.com"
    pw = "Test@2026"
    r = signup(email, pw, "Paywall Tester")
    if r.status_code != 200:
        record("paywall signup", False, f"{r.status_code} {r.text}")
        return
    tok = r.json()["access_token"]
    user = r.json()["user"]
    record("paywall signup", True, f"email={email} jobs_tailored={user.get('jobs_tailored')} free_jobs_left={user.get('free_jobs_left')}")

    # Setup a simple profile so Gemini gets real content (not strictly required)
    requests.put(
        f"{API}/profile",
        headers=auth_header(tok),
        json={
            "full_name": "Paywall Tester",
            "headline": "Experienced Patrol Officer",
            "summary": "10 years sworn officer with investigations experience.",
            "skills": ["patrol", "investigations", "POST", "firearms"],
            "certifications": ["POST Certification"],
            "experience": [{"title": "Police Officer", "agency": "LAPD", "bullets": "Patrol, arrests, reports"}],
        },
        timeout=30,
    )

    # Grab 4 distinct job ids
    jobs = requests.get(f"{API}/jobs", timeout=30).json()
    if len(jobs) < 4:
        record("paywall jobs available", False, f"only {len(jobs)}")
        return
    job_ids = [j["id"] for j in jobs[:4]]

    # Generate resume for first 3 jobs
    for i, jid in enumerate(job_ids[:3], start=1):
        r = requests.post(
            f"{API}/ai/generate-resume",
            headers=auth_header(tok),
            json={"job_id": jid},
            timeout=180,
        )
        record(f"generate-resume #{i} new job", r.status_code == 200, f"status={r.status_code} {r.text[:200]}")

    # /auth/me should show jobs_tailored=3 free_jobs_left=0
    me = requests.get(f"{API}/auth/me", headers=auth_header(tok), timeout=30).json()
    ok = me.get("jobs_tailored") == 3 and me.get("free_jobs_left") == 0
    record("auth/me after 3 jobs", ok, f"jobs_tailored={me.get('jobs_tailored')} free_jobs_left={me.get('free_jobs_left')}")

    # 4th unique job → must 402
    r = requests.post(
        f"{API}/ai/generate-resume",
        headers=auth_header(tok),
        json={"job_id": job_ids[3]},
        timeout=60,
    )
    detail = ""
    try:
        detail = r.json().get("detail", "")
    except Exception:
        detail = r.text
    ok = r.status_code == 402 and "Free limit reached" in detail
    record("4th NEW job → 402", ok, f"status={r.status_code} detail={detail[:200]}")

    # Regenerating on an ALREADY tailored job (1st one) must NOT 402
    r = requests.post(
        f"{API}/ai/generate-resume",
        headers=auth_header(tok),
        json={"job_id": job_ids[0]},
        timeout=180,
    )
    record("regenerate same job → NOT 402", r.status_code == 200, f"status={r.status_code} {r.text[:200]}")

    # Cover letter paywall: same logic
    # Cover letter on already-tailored job should succeed (regeneration)
    r = requests.post(
        f"{API}/ai/generate-cover-letter",
        headers=auth_header(tok),
        json={"job_id": job_ids[0]},
        timeout=180,
    )
    record("cover-letter same job → NOT 402", r.status_code == 200, f"status={r.status_code} {r.text[:200]}")

    # Cover letter on new (4th) job should 402
    r = requests.post(
        f"{API}/ai/generate-cover-letter",
        headers=auth_header(tok),
        json={"job_id": job_ids[3]},
        timeout=60,
    )
    detail = ""
    try:
        detail = r.json().get("detail", "")
    except Exception:
        detail = r.text
    ok = r.status_code == 402 and "Free limit reached" in detail
    record("cover-letter 4th NEW job → 402", ok, f"status={r.status_code} detail={detail[:200]}")

    return tok


# ============================================================
# 5. Translation
# ============================================================
def test_translation(admin_tok):
    sample = "Police Officer with 10 years of experience"

    # Spanish
    r = requests.post(
        f"{API}/translate",
        headers=auth_header(admin_tok),
        json={"text": sample, "target_language": "es"},
        timeout=60,
    )
    ok = r.status_code == 200 and r.json().get("language") == "es" and r.json().get("translated") and r.json().get("translated") != sample
    record("translate es", ok, f"status={r.status_code} out={r.json().get('translated','')[:120] if r.ok else r.text[:200]}")

    # French
    r = requests.post(
        f"{API}/translate",
        headers=auth_header(admin_tok),
        json={"text": sample, "target_language": "fr"},
        timeout=60,
    )
    ok = r.status_code == 200 and r.json().get("language") == "fr" and r.json().get("translated")
    record("translate fr", ok, f"status={r.status_code} out={r.json().get('translated','')[:120] if r.ok else r.text[:200]}")

    # Tagalog
    r = requests.post(
        f"{API}/translate",
        headers=auth_header(admin_tok),
        json={"text": sample, "target_language": "tl"},
        timeout=60,
    )
    ok = r.status_code == 200 and r.json().get("language") == "tl" and r.json().get("translated")
    record("translate tl", ok, f"status={r.status_code} out={r.json().get('translated','')[:120] if r.ok else r.text[:200]}")

    # English no-op
    r = requests.post(
        f"{API}/translate",
        headers=auth_header(admin_tok),
        json={"text": sample, "target_language": "en"},
        timeout=30,
    )
    ok = r.status_code == 200 and r.json().get("translated") == sample and r.json().get("language") == "en"
    record("translate en (no-op)", ok, f"status={r.status_code} out={r.json().get('translated','')[:120] if r.ok else r.text[:200]}")

    # Invalid
    r = requests.post(
        f"{API}/translate",
        headers=auth_header(admin_tok),
        json={"text": sample, "target_language": "xx"},
        timeout=30,
    )
    record("translate xx → 400", r.status_code == 400, f"status={r.status_code} {r.text[:200]}")


# ============================================================
# 6. Language preference
# ============================================================
def test_language_pref(admin_tok):
    r = requests.put(
        f"{API}/auth/language",
        headers=auth_header(admin_tok),
        json={"language": "es"},
        timeout=30,
    )
    ok = r.status_code == 200 and r.json().get("language") == "es"
    record("PUT /auth/language es", ok, f"{r.status_code} {r.text[:200]}")

    me = requests.get(f"{API}/auth/me", headers=auth_header(admin_tok), timeout=30).json()
    record("GET /auth/me reflects language", me.get("language") == "es", f"language={me.get('language')}")

    # Invalid language
    r = requests.put(
        f"{API}/auth/language",
        headers=auth_header(admin_tok),
        json={"language": "xx"},
        timeout=30,
    )
    record("PUT /auth/language xx → 400", r.status_code == 400, f"{r.status_code}")

    # Reset to en
    requests.put(f"{API}/auth/language", headers=auth_header(admin_tok), json={"language": "en"}, timeout=30)


# ============================================================
# 7. Early Access
# ============================================================
def test_early_access():
    ts = int(time.time())
    email = f"early_test_{ts}@cop.com"
    payload = {"email": email, "name": "Early Tester", "role": "Police Officer"}
    r = requests.post(f"{API}/early-access", json=payload, timeout=30)
    if r.status_code != 200:
        record("POST /early-access", False, f"{r.status_code} {r.text}")
        return
    data = r.json()
    ok = (
        data.get("ok") is True
        and isinstance(data.get("position"), int)
        and "is_founder" in data
        and "spots_left_for_founders" in data
    )
    record("POST /early-access", ok, json.dumps(data)[:300])

    # Duplicate
    r = requests.post(f"{API}/early-access", json=payload, timeout=30)
    data = r.json() if r.ok else {}
    ok = r.status_code == 200 and data.get("already_registered") is True and "position" in data
    record("POST /early-access duplicate", ok, f"{r.status_code} {json.dumps(data)[:200]}")

    # Count
    r = requests.get(f"{API}/early-access/count", timeout=30)
    data = r.json() if r.ok else {}
    ok = r.status_code == 200 and isinstance(data.get("signups"), int) and "founders_left" in data
    record("GET /early-access/count", ok, json.dumps(data)[:200])


# ============================================================
# 8. Landing Page
# ============================================================
def test_landing():
    r = requests.get(f"{BASE}/landing", timeout=30)
    txt = r.text or ""
    ok = r.status_code == 200 and ("SHIELD" in txt.upper() or "Early Access" in txt or "early access" in txt.lower())
    record("GET /landing", ok, f"status={r.status_code} len={len(txt)}")


# ============================================================
# Run all
# ============================================================
def main():
    admin_tok = test_regression_auth_and_jobs()
    if not admin_tok:
        print("[FATAL] could not login admin, aborting")
        sys.exit(1)

    test_jobs_refresh(admin_tok)
    test_jobs_matches(admin_tok)
    test_find_me_jobs(admin_tok)
    test_paywall()
    test_translation(admin_tok)
    test_language_pref(admin_tok)
    test_early_access()
    test_landing()

    total = len(results)
    passed = sum(1 for r in results if r["ok"])
    print("\n================= SUMMARY =================")
    print(f"{passed}/{total} passed")
    for r in results:
        if not r["ok"]:
            print(f"  FAIL: {r['name']} :: {r['detail'][:300]}")
    print("===========================================")


if __name__ == "__main__":
    main()
