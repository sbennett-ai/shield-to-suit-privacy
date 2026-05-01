"""Comprehensive backend test suite for Public Safety Job Finder API."""
import os
import base64
import time
import uuid
import requests
import pytest

BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL', 'https://public-safety-jobs.preview.emergentagent.com').rstrip('/')


# ---------------------- AUTH ----------------------
class TestAuth:
    def test_health_root(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/")
        assert r.status_code == 200
        assert "message" in r.json()

    def test_admin_login(self, api_client):
        r = api_client.post(f"{BASE_URL}/api/auth/login",
                            json={"email": "admin@publicsafety.app", "password": "Admin@2026"})
        assert r.status_code == 200
        data = r.json()
        assert "access_token" in data
        assert data["user"]["is_admin"] is True
        assert data["user"]["email"] == "admin@publicsafety.app"

    def test_signup_and_me(self, api_client):
        rand = uuid.uuid4().hex[:8]
        creds = {"email": f"TEST_signup_{rand}@example.com",
                 "password": "Pass1234!", "full_name": f"TEST Signup {rand}"}
        r = api_client.post(f"{BASE_URL}/api/auth/signup", json=creds)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "access_token" in data
        assert data["user"]["is_admin"] is False
        token = data["access_token"]

        # /auth/me
        me = api_client.get(f"{BASE_URL}/api/auth/me",
                            headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["email"] == creds["email"].lower()

    def test_signup_duplicate_rejected(self, api_client, user_creds, user_token):
        # user_token fixture ensures user_creds was already registered
        r = api_client.post(f"{BASE_URL}/api/auth/signup", json=user_creds)
        assert r.status_code == 400

    def test_login_invalid_password(self, api_client):
        r = api_client.post(f"{BASE_URL}/api/auth/login",
                            json={"email": "admin@publicsafety.app", "password": "WrongPass!"})
        assert r.status_code == 401

    def test_protected_route_no_token(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/auth/me")
        assert r.status_code in (401, 403)

    def test_protected_route_invalid_token(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/auth/me",
                           headers={"Authorization": "Bearer not_a_real_token"})
        assert r.status_code == 401


# ---------------------- JOBS ----------------------
class TestJobs:
    def test_list_jobs_seeded(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/jobs")
        assert r.status_code == 200
        jobs = r.json()
        assert isinstance(jobs, list)
        assert len(jobs) >= 12, f"Expected >=12 seeded jobs, got {len(jobs)}"
        for j in jobs:
            assert j["salary_min"] >= 100000, f"job {j['title']} has salary_min {j['salary_min']}"
            assert "id" in j and "title" in j and "agency" in j

    def test_get_job_by_id(self, api_client):
        jobs = api_client.get(f"{BASE_URL}/api/jobs").json()
        job_id = jobs[0]["id"]
        r = api_client.get(f"{BASE_URL}/api/jobs/{job_id}")
        assert r.status_code == 200
        assert r.json()["id"] == job_id

    def test_get_job_not_found(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/jobs/nonexistent-id")
        assert r.status_code == 404

    def test_create_job_admin(self, api_client, admin_headers):
        payload = {
            "title": "TEST Job Admin Create",
            "agency": "TEST Agency",
            "location": "Remote",
            "salary_min": 120000, "salary_max": 150000,
            "description": "TEST description",
            "requirements": ["TEST req1"],
            "apply_url": "https://example.com",
        }
        r = api_client.post(f"{BASE_URL}/api/jobs", json=payload, headers=admin_headers)
        assert r.status_code == 200, r.text
        job_id = r.json()["id"]
        # cleanup
        api_client.delete(f"{BASE_URL}/api/jobs/{job_id}", headers=admin_headers)

    def test_create_job_non_admin_forbidden(self, api_client, user_headers):
        payload = {
            "title": "Should Fail", "agency": "X", "location": "Y",
            "salary_min": 100000, "salary_max": 120000,
            "description": "no", "requirements": [], "apply_url": "http://x.com",
        }
        r = api_client.post(f"{BASE_URL}/api/jobs", json=payload, headers=user_headers)
        assert r.status_code == 403

    def test_update_job_admin(self, api_client, admin_headers):
        # Create a throwaway job so the seed jobs are not mutated
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).isoformat()
        create_payload = {
            "title": "TEST Update Source", "agency": "TEST", "location": "X",
            "salary_min": 100000, "salary_max": 110000,
            "description": "TEST", "requirements": ["a"],
            "apply_url": "https://x.com", "posted_at": now,
        }
        c = api_client.post(f"{BASE_URL}/api/jobs", json=create_payload, headers=admin_headers)
        assert c.status_code == 200
        jid = c.json()["id"]
        try:
            update = {**create_payload, "description": "TEST [TEST_UPDATED]", "posted_at": now}
            r = api_client.put(f"{BASE_URL}/api/jobs/{jid}", json=update, headers=admin_headers)
            assert r.status_code == 200, r.text
            assert "[TEST_UPDATED]" in r.json()["description"]
            g = api_client.get(f"{BASE_URL}/api/jobs/{jid}")
            assert "[TEST_UPDATED]" in g.json()["description"]
        finally:
            api_client.delete(f"{BASE_URL}/api/jobs/{jid}", headers=admin_headers)

    def test_update_job_without_posted_at_bug(self, api_client, admin_headers):
        """Regression: PUT /api/jobs/{id} with payload missing posted_at sets it to null
        and breaks JobOut validation -> 500. Uses isolated throwaway job."""
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).isoformat()
        create_payload = {
            "title": "TEST Bug Repro", "agency": "TEST", "location": "X",
            "salary_min": 100000, "salary_max": 110000,
            "description": "TEST", "requirements": ["a"],
            "apply_url": "https://x.com", "posted_at": now,
        }
        c = api_client.post(f"{BASE_URL}/api/jobs", json=create_payload, headers=admin_headers)
        jid = c.json()["id"]
        try:
            no_posted = {k: v for k, v in create_payload.items() if k != "posted_at"}
            r = api_client.put(f"{BASE_URL}/api/jobs/{jid}", json=no_posted, headers=admin_headers)
            # Expected behavior: 200 and posted_at preserved
            assert r.status_code == 200, (
                f"BUG: PUT without posted_at returns {r.status_code} - "
                f"server overwrites posted_at with null and JobOut validation fails")
        finally:
            # Repair posted_at if set to null so DELETE works
            api_client.delete(f"{BASE_URL}/api/jobs/{jid}", headers=admin_headers)

    def test_update_job_non_admin_forbidden(self, api_client, user_headers):
        jobs = api_client.get(f"{BASE_URL}/api/jobs").json()
        j = jobs[0]
        update = {
            "title": j["title"], "agency": j["agency"], "location": j["location"],
            "salary_min": j["salary_min"], "salary_max": j["salary_max"],
            "description": j["description"], "requirements": j["requirements"],
            "apply_url": j["apply_url"], "category": j["category"],
        }
        r = api_client.put(f"{BASE_URL}/api/jobs/{j['id']}", json=update, headers=user_headers)
        assert r.status_code == 403

    def test_delete_job_non_admin_forbidden(self, api_client, user_headers):
        jobs = api_client.get(f"{BASE_URL}/api/jobs").json()
        r = api_client.delete(f"{BASE_URL}/api/jobs/{jobs[0]['id']}", headers=user_headers)
        assert r.status_code == 403


# ---------------------- PROFILE ----------------------
class TestProfile:
    def test_get_profile_auto_created(self, api_client, user_headers):
        r = api_client.get(f"{BASE_URL}/api/profile", headers=user_headers)
        assert r.status_code == 200
        p = r.json()
        assert "user_id" in p
        assert isinstance(p.get("skills"), list)

    def test_update_profile(self, api_client, user_headers):
        payload = {
            "phone": "555-0100",
            "headline": "TEST Public Safety Professional",
            "skills": ["Patrol", "Firearms", "EMT"],
            "certifications": ["POST", "EMT-B"],
        }
        r = api_client.put(f"{BASE_URL}/api/profile", json=payload, headers=user_headers)
        assert r.status_code == 200
        p = r.json()
        assert p["phone"] == "555-0100"
        assert set(p["skills"]) >= {"Patrol", "Firearms", "EMT"}
        # GET verify persistence
        g = api_client.get(f"{BASE_URL}/api/profile", headers=user_headers).json()
        assert g["headline"] == "TEST Public Safety Professional"

    def test_protected_profile_no_auth(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/profile")
        assert r.status_code in (401, 403)


# ---------------------- DOCUMENTS ----------------------
class TestDocuments:
    SAMPLE_TEXT = ("BS Criminal Justice 2018 University of X. "
                   "Certifications: POST, EMT-B. Skills: Patrol, Firearms.")

    def test_upload_document(self, api_client, user_headers):
        b64 = base64.b64encode(self.SAMPLE_TEXT.encode()).decode()
        payload = {"name": "TEST_transcript.txt", "mime_type": "text/plain",
                   "category": "transcript", "base64_content": b64}
        r = api_client.post(f"{BASE_URL}/api/documents/upload", json=payload, headers=user_headers)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["id"] and d["size_bytes"] == len(self.SAMPLE_TEXT)
        pytest.shared_doc_id = d["id"]

    def test_list_documents(self, api_client, user_headers):
        r = api_client.get(f"{BASE_URL}/api/documents", headers=user_headers)
        assert r.status_code == 200
        docs = r.json()
        assert any(d["id"] == pytest.shared_doc_id for d in docs)

    def test_upload_invalid_base64(self, api_client, user_headers):
        payload = {"name": "bad.txt", "mime_type": "text/plain",
                   "category": "other", "base64_content": "!!!not_base64!!!"}
        r = api_client.post(f"{BASE_URL}/api/documents/upload", json=payload, headers=user_headers)
        assert r.status_code == 400

    def test_scan_document_ai(self, api_client, user_headers):
        """AI scan with Gemini - takes ~10-30s"""
        doc_id = pytest.shared_doc_id
        r = api_client.post(f"{BASE_URL}/api/documents/{doc_id}/scan",
                            headers=user_headers, timeout=90)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["document_id"] == doc_id
        assert "extracted" in data
        # Profile should now contain merged skills/certs
        prof = api_client.get(f"{BASE_URL}/api/profile", headers=user_headers).json()
        # At least one of patrol/firearms or post/emt must be present
        all_skills = [s.lower() for s in prof.get("skills", [])]
        all_certs = [c.lower() for c in prof.get("certifications", [])]
        combined = " ".join(all_skills + all_certs)
        assert any(k in combined for k in ["patrol", "firearms", "post", "emt"]), \
            f"Profile not merged with extracted data: skills={all_skills} certs={all_certs}"

    def test_delete_document(self, api_client, user_headers):
        # Upload a fresh doc to delete
        b64 = base64.b64encode(b"to be deleted").decode()
        r = api_client.post(f"{BASE_URL}/api/documents/upload",
                            json={"name": "TEST_del.txt", "mime_type": "text/plain",
                                  "category": "other", "base64_content": b64},
                            headers=user_headers)
        doc_id = r.json()["id"]
        d = api_client.delete(f"{BASE_URL}/api/documents/{doc_id}", headers=user_headers)
        assert d.status_code == 200
        # Verify gone
        g = api_client.get(f"{BASE_URL}/api/documents/{doc_id}", headers=user_headers)
        assert g.status_code == 404


# ---------------------- AI GENERATION ----------------------
class TestAIGeneration:
    def test_generate_resume(self, api_client, user_headers):
        jobs = api_client.get(f"{BASE_URL}/api/jobs").json()
        job_id = jobs[0]["id"]
        r = api_client.post(f"{BASE_URL}/api/ai/generate-resume",
                            json={"job_id": job_id}, headers=user_headers, timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["type"] == "resume"
        assert d["content_markdown"]
        assert d["content_html"]
        assert 60 <= d["ats_score"] <= 99, f"ats_score out of range: {d['ats_score']}"
        pytest.shared_resume_id = d["id"]

    def test_generate_cover_letter(self, api_client, user_headers):
        jobs = api_client.get(f"{BASE_URL}/api/jobs").json()
        job_id = jobs[0]["id"]
        r = api_client.post(f"{BASE_URL}/api/ai/generate-cover-letter",
                            json={"job_id": job_id}, headers=user_headers, timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["type"] == "cover_letter"
        assert d["content_markdown"]
        assert d["content_html"]

    def test_list_generated_user_only(self, api_client, user_headers, admin_headers):
        # User sees their own
        ru = api_client.get(f"{BASE_URL}/api/ai/generated", headers=user_headers).json()
        assert any(d["id"] == pytest.shared_resume_id for d in ru)
        # Admin should NOT see this user's docs (they have separate scope)
        ra = api_client.get(f"{BASE_URL}/api/ai/generated", headers=admin_headers).json()
        assert not any(d["id"] == pytest.shared_resume_id for d in ra)

    def test_update_generated(self, api_client, user_headers):
        new_md = "# TEST_UPDATED Resume\n\n## Summary\nUpdated content."
        r = api_client.put(f"{BASE_URL}/api/ai/generated/{pytest.shared_resume_id}",
                           json={"content_markdown": new_md}, headers=user_headers)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "TEST_UPDATED" in d["content_markdown"]
        assert "TEST_UPDATED" in d["content_html"]

    def test_delete_generated(self, api_client, user_headers):
        r = api_client.delete(f"{BASE_URL}/api/ai/generated/{pytest.shared_resume_id}",
                              headers=user_headers)
        assert r.status_code == 200

    def test_generate_resume_invalid_job(self, api_client, user_headers):
        r = api_client.post(f"{BASE_URL}/api/ai/generate-resume",
                            json={"job_id": "no-such-job"}, headers=user_headers)
        assert r.status_code == 404

    def test_ai_endpoints_require_auth(self, api_client):
        r1 = api_client.post(f"{BASE_URL}/api/ai/generate-resume", json={"job_id": "x"})
        r2 = api_client.get(f"{BASE_URL}/api/ai/generated")
        assert r1.status_code in (401, 403)
        assert r2.status_code in (401, 403)
