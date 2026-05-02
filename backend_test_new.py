"""
Backend test suite for NEW Shield To Suit endpoints (added this iteration).

Covers:
  1. POST /api/insights/adjacent (curated + optional LLM)
  2. POST /api/agency/jobs          (admin + non-recruiter 403)
  3. GET  /api/agency/applicants    (admin + non-recruiter 403)
  4. POST /api/agency/promote       (admin + recruiter can post/view)
  5. GET  /api/agency/early-access  (admin + CSV variant)
  6. POST /api/notifications/register  + DELETE
  7. POST /api/notifications/test
  8. POST /api/notifications/daily-digest (admin only)

Hits the external preview URL like the real app does.
"""
import os
import time
import uuid
import requests

BASE = "https://public-safety-jobs.preview.emergentagent.com"
API = f"{BASE}/api"

ADMIN_EMAIL = "admin@publicsafety.app"
ADMIN_PW = "Admin@2026"

results = []


def record(name, ok, detail=""):
    results.append({"name": name, "ok": ok, "detail": detail})
    marker = "PASS" if ok else "FAIL"
    print(f"[{marker}] {name} :: {str(detail)[:500]}")


def h(tok):
    return {"Authorization": f"Bearer {tok}"}


def login(email, pw):
    return requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)


def signup(email, pw, name):
    return requests.post(
        f"{API}/auth/signup",
        json={"email": email, "password": pw, "full_name": name},
        timeout=30,
    )


# ---------- Session setup ----------
def setup_users():
    """Return (admin_tok, free_tok, free_email, free_pw)."""
    r = login(ADMIN_EMAIL, ADMIN_PW)
    assert r.status_code == 200, f"admin login failed: {r.status_code} {r.text}"
    admin_tok = r.json()["access_token"]
    admin_user = r.json()["user"]
    record(
        "admin login",
        admin_user.get("is_admin") is True and admin_user.get("is_premium") is True,
        f"is_admin={admin_user.get('is_admin')} is_premium={admin_user.get('is_premium')}",
    )

    uniq = uuid.uuid4().hex[:8]
    free_email = f"nonrecruiter+{uniq}@cop.com"
    free_pw = "Test@2026"
    r = signup(free_email, free_pw, "Non Recruiter Tester")
    if r.status_code != 200:
        record("free user signup", False, f"{r.status_code} {r.text}")
        free_tok = None
    else:
        free_tok = r.json()["access_token"]
        record("free user signup", True, free_email)
    return admin_tok, free_tok, free_email, free_pw


# ---------- 1. Adjacent Insights ----------
def test_adjacent(admin_tok):
    # first: enrich profile so track detection picks Law Enforcement
    requests.put(
        f"{API}/profile",
        headers=h(admin_tok),
        json={
            "headline": "Police Sergeant, 12 yrs LAPD",
            "skills": ["Patrol", "Investigations", "Leadership", "POST certified"],
            "experience": [
                {"title": "Sergeant", "agency": "Los Angeles Police Department", "bullets": "Led patrol squad"}
            ],
            "certifications": ["POST", "Firearms"],
        },
        timeout=30,
    )

    # without LLM
    r = requests.post(
        f"{API}/insights/adjacent",
        headers=h(admin_tok),
        json={"use_llm": False},
        timeout=30,
    )
    if r.status_code != 200:
        record("insights/adjacent use_llm=false", False, f"{r.status_code} {r.text[:300]}")
    else:
        j = r.json()
        ok = (
            isinstance(j.get("track"), str)
            and isinstance(j.get("suggestions"), list)
            and isinstance(j.get("ai_suggestions"), list)
            and len(j["suggestions"]) >= 3
            and all("title" in s and "why" in s for s in j["suggestions"])
        )
        record(
            "insights/adjacent use_llm=false",
            ok,
            f"track={j.get('track')} suggestions={len(j.get('suggestions', []))} ai={len(j.get('ai_suggestions', []))}",
        )

    # with LLM
    r = requests.post(
        f"{API}/insights/adjacent",
        headers=h(admin_tok),
        json={"use_llm": True},
        timeout=60,
    )
    if r.status_code != 200:
        record("insights/adjacent use_llm=true", False, f"{r.status_code} {r.text[:300]}")
    else:
        j = r.json()
        shape_ok = (
            isinstance(j.get("track"), str)
            and isinstance(j.get("suggestions"), list)
            and isinstance(j.get("ai_suggestions"), list)
            and len(j["suggestions"]) >= 3
        )
        ai = j.get("ai_suggestions") or []
        ai_ok = (
            len(ai) > 0
            and all(isinstance(x, dict) and "title" in x and "why" in x for x in ai)
        )
        # Even if LLM fails gracefully, curated suggestions must still return.
        if shape_ok and ai_ok:
            record("insights/adjacent use_llm=true", True, f"ai_suggestions={len(ai)} first={ai[0]}")
        elif shape_ok and not ai:
            record(
                "insights/adjacent use_llm=true",
                True,
                "LLM returned empty ai_suggestions but curated list intact (graceful-fallback is acceptable per spec).",
            )
        else:
            record("insights/adjacent use_llm=true", False, f"payload={j}")


# ---------- 2 & 3. Agency jobs + applicants ----------
def test_agency_jobs_and_applicants(admin_tok, free_tok):
    # Admin posts job
    payload = {
        "title": "K-9 Handler",
        "location": "Austin, TX",
        "salary_min": 105000,
        "salary_max": 135000,
        "description": "Lead K-9 unit",
        "requirements": ["POST cert"],
        "category": "Law Enforcement",
    }
    r = requests.post(f"{API}/agency/jobs", headers=h(admin_tok), json=payload, timeout=30)
    if r.status_code != 200:
        record("agency/jobs admin POST", False, f"{r.status_code} {r.text[:300]}")
        job_id = None
    else:
        j = r.json()
        ok = isinstance(j.get("id"), str) and j["id"].startswith("agency-") and j.get("title") == "K-9 Handler"
        record("agency/jobs admin POST", ok, f"id={j.get('id')} agency={j.get('agency')}")
        job_id = j.get("id")

    # Non-recruiter user → 403
    if free_tok:
        r = requests.post(f"{API}/agency/jobs", headers=h(free_tok), json=payload, timeout=30)
        record(
            "agency/jobs non-recruiter 403",
            r.status_code == 403,
            f"{r.status_code} {r.text[:200]}",
        )

    # Admin applicants
    r = requests.get(f"{API}/agency/applicants", headers=h(admin_tok), timeout=30)
    if r.status_code != 200:
        record("agency/applicants admin GET", False, f"{r.status_code} {r.text[:300]}")
    else:
        j = r.json()
        ok = (
            "applicants" in j
            and "jobs_posted" in j
            and isinstance(j["applicants"], list)
            and isinstance(j["jobs_posted"], int)
        )
        # verify shape of first applicant if any
        shape_detail = ""
        if j["applicants"]:
            a = j["applicants"][0]
            required = {"user_id", "email", "full_name", "headline", "skills", "certifications", "tailored_resumes"}
            missing = required - set(a.keys())
            shape_detail = f"first_missing={missing}"
            ok = ok and not missing
            # check each tailored_resume item shape
            tr = a.get("tailored_resumes", [])
            if tr:
                t0 = tr[0]
                ok = ok and all(k in t0 for k in ("title", "ats_score", "created_at"))
        record(
            "agency/applicants admin GET",
            ok,
            f"applicants={len(j.get('applicants', []))} jobs_posted={j.get('jobs_posted')} {shape_detail}",
        )

    # Non-recruiter 403
    if free_tok:
        r = requests.get(f"{API}/agency/applicants", headers=h(free_tok), timeout=30)
        record(
            "agency/applicants non-recruiter 403",
            r.status_code == 403,
            f"{r.status_code}",
        )


# ---------- 4. Promote recruiter ----------
def test_agency_promote(admin_tok, free_tok):
    """Sign up a fresh user, admin promotes them, verify they can now use agency endpoints."""
    uniq = uuid.uuid4().hex[:8]
    email = f"recruiter+{uniq}@lapd.com"
    pw = "Test@2026"
    r = signup(email, pw, "Recruiter Test")
    if r.status_code != 200:
        record("promote: signup target", False, f"{r.status_code} {r.text}")
        return
    target_tok_old = r.json()["access_token"]

    # BEFORE promotion: target should get 403 on agency endpoints
    r_pre = requests.post(
        f"{API}/agency/jobs",
        headers=h(target_tok_old),
        json={
            "title": "Patrol Officer",
            "location": "LA",
            "salary_min": 100000,
            "salary_max": 130000,
            "description": "x",
            "requirements": [],
            "category": "Law Enforcement",
        },
        timeout=30,
    )
    record("promote: pre-promotion recruiter is 403", r_pre.status_code == 403, f"{r_pre.status_code}")

    # Non-admin cannot promote
    if free_tok:
        r = requests.post(
            f"{API}/agency/promote",
            headers=h(free_tok),
            json={"email": email, "agency_name": "LAPD"},
            timeout=30,
        )
        record("promote: non-admin 403", r.status_code == 403, f"{r.status_code}")

    # Admin promotes
    r = requests.post(
        f"{API}/agency/promote",
        headers=h(admin_tok),
        json={"email": email, "agency_name": "LAPD"},
        timeout=30,
    )
    if r.status_code != 200:
        record("promote: admin OK", False, f"{r.status_code} {r.text}")
        return
    j = r.json()
    record(
        "promote: admin OK",
        j.get("promoted") is True and j.get("email") == email.lower(),
        str(j),
    )

    # Re-login to get fresh token (also tests login returns fresh user)
    r = login(email, pw)
    if r.status_code != 200:
        record("promote: re-login target", False, f"{r.status_code} {r.text}")
        return
    target_tok = r.json()["access_token"]
    record("promote: re-login target", True, "fresh token issued")

    # Now target should be able to post a job (agency-)
    r = requests.post(
        f"{API}/agency/jobs",
        headers=h(target_tok),
        json={
            "title": "Patrol Officer",
            "location": "LA",
            "salary_min": 100000,
            "salary_max": 130000,
            "description": "x",
            "requirements": [],
            "category": "Law Enforcement",
        },
        timeout=30,
    )
    ok = r.status_code == 200 and r.json().get("id", "").startswith("agency-") and r.json().get("agency") == "LAPD"
    record("promote: recruiter can post job", ok, f"{r.status_code} agency={r.json().get('agency') if r.status_code==200 else r.text[:200]}")

    # Applicants should not 403
    r = requests.get(f"{API}/agency/applicants", headers=h(target_tok), timeout=30)
    record(
        "promote: recruiter can GET applicants",
        r.status_code == 200,
        f"{r.status_code} jobs_posted={r.json().get('jobs_posted') if r.status_code == 200 else r.text[:200]}",
    )


# ---------- 5. Early access export ----------
def test_early_access_export(admin_tok, free_tok):
    # First create a couple of early-access rows so we have data
    for i in range(2):
        email = f"ea+{uuid.uuid4().hex[:6]}@test.app"
        requests.post(
            f"{API}/early-access",
            json={"email": email, "name": "EA Tester", "role": "Officer", "source": "landing"},
            timeout=30,
        )

    # Non-admin 403 on JSON
    if free_tok:
        r = requests.get(f"{API}/agency/early-access", headers=h(free_tok), timeout=30)
        record("early-access JSON non-admin 403", r.status_code == 403, f"{r.status_code}")
        r = requests.get(f"{API}/agency/early-access.csv", headers=h(free_tok), timeout=30)
        record("early-access CSV non-admin 403", r.status_code == 403, f"{r.status_code}")

    # Admin JSON
    r = requests.get(f"{API}/agency/early-access", headers=h(admin_tok), timeout=30)
    if r.status_code != 200:
        record("early-access JSON admin", False, f"{r.status_code} {r.text[:200]}")
    else:
        j = r.json()
        ok = (
            isinstance(j.get("count"), int)
            and isinstance(j.get("rows"), list)
            and j["count"] == len(j["rows"])
        )
        if j["rows"]:
            r0 = j["rows"][0]
            needed = {"position", "email", "name", "role", "is_founder", "source", "created_at"}
            missing = needed - set(r0.keys())
            ok = ok and not missing
            record(
                "early-access JSON admin",
                ok,
                f"count={j['count']} first_keys={list(r0.keys())[:8]} missing={missing}",
            )
        else:
            record("early-access JSON admin (empty)", ok, f"count=0")

    # Admin CSV
    r = requests.get(f"{API}/agency/early-access.csv", headers=h(admin_tok), timeout=30)
    if r.status_code != 200:
        record("early-access CSV admin", False, f"{r.status_code} {r.text[:200]}")
    else:
        ctype = r.headers.get("content-type", "")
        body = r.text
        first_line = body.split("\n", 1)[0].strip()
        ok = (
            "text/csv" in ctype
            and first_line == "position,email,name,role,is_founder,source,created_at"
        )
        line_count = len([ln for ln in body.split("\n") if ln.strip()])
        record(
            "early-access CSV admin",
            ok,
            f"ctype={ctype} header_ok={first_line == 'position,email,name,role,is_founder,source,created_at'} lines={line_count}",
        )


# ---------- 6 & 7. Push register / unregister / test ----------
def test_push_register(admin_tok):
    # First: test WITHOUT token registered → /notifications/test should 400
    # (admin may have a prior token; force a clean state first)
    requests.delete(f"{API}/notifications/register", headers=h(admin_tok), timeout=30)

    r = requests.post(f"{API}/notifications/test", headers=h(admin_tok), timeout=30)
    record(
        "notifications/test without token => 400",
        r.status_code == 400,
        f"{r.status_code} {r.text[:150]}",
    )

    # Register a fake token
    fake = "ExponentPushToken[fake-test-12345]"
    r = requests.post(
        f"{API}/notifications/register",
        headers=h(admin_tok),
        json={"expo_push_token": fake, "platform": "ios"},
        timeout=30,
    )
    record(
        "notifications/register",
        r.status_code == 200 and r.json().get("registered") is True,
        f"{r.status_code} {r.text[:200]}",
    )

    # Now /test should NOT 5xx — either {sent: true} or {sent: false}
    r = requests.post(f"{API}/notifications/test", headers=h(admin_tok), timeout=30)
    if r.status_code // 100 == 5:
        record("notifications/test with fake token", False, f"5xx crash: {r.status_code} {r.text[:300]}")
    elif r.status_code == 200 and "sent" in r.json():
        record(
            "notifications/test with fake token",
            True,
            f"{r.status_code} {r.json()} (either sent value is acceptable)",
        )
    else:
        record("notifications/test with fake token", False, f"unexpected {r.status_code} {r.text[:200]}")

    # Unregister
    r = requests.delete(f"{API}/notifications/register", headers=h(admin_tok), timeout=30)
    record(
        "notifications/register DELETE",
        r.status_code == 200 and r.json().get("unregistered") is True,
        f"{r.status_code} {r.text[:200]}",
    )


# ---------- 8. Daily digest ----------
def test_daily_digest(admin_tok, free_tok):
    if free_tok:
        r = requests.post(f"{API}/notifications/daily-digest", headers=h(free_tok), timeout=30)
        record("daily-digest non-admin 403", r.status_code == 403, f"{r.status_code}")

    # Admin: may or may not have any registered tokens — should not crash
    r = requests.post(f"{API}/notifications/daily-digest", headers=h(admin_tok), timeout=60)
    if r.status_code // 100 == 5:
        record("daily-digest admin no-crash", False, f"5xx: {r.status_code} {r.text[:300]}")
    else:
        ok = r.status_code == 200 and isinstance(r.json().get("sent"), int)
        record("daily-digest admin", ok, f"{r.status_code} {r.text[:200]}")


# ---------- main ----------
def main():
    admin_tok, free_tok, _, _ = setup_users()

    test_adjacent(admin_tok)
    test_agency_jobs_and_applicants(admin_tok, free_tok)
    test_agency_promote(admin_tok, free_tok)
    test_early_access_export(admin_tok, free_tok)
    test_push_register(admin_tok)
    test_daily_digest(admin_tok, free_tok)

    passed = sum(1 for r in results if r["ok"])
    failed = sum(1 for r in results if not r["ok"])
    print("\n===== SUMMARY =====")
    print(f"Total: {len(results)}   Pass: {passed}   Fail: {failed}")
    for r in results:
        if not r["ok"]:
            print(f"  FAIL - {r['name']}: {r['detail']}")
    return failed == 0


if __name__ == "__main__":
    ok = main()
    raise SystemExit(0 if ok else 1)
