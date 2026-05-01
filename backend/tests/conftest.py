import os
import pytest
import requests
import uuid

BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL', 'https://public-safety-jobs.preview.emergentagent.com').rstrip('/')

ADMIN_EMAIL = "admin@publicsafety.app"
ADMIN_PASSWORD = "Admin@2026"


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.fixture(scope="session")
def api_client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="session")
def admin_token(api_client):
    r = api_client.post(f"{BASE_URL}/api/auth/login",
                        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, f"Admin login failed: {r.status_code} {r.text}"
    return r.json()["access_token"]


@pytest.fixture(scope="session")
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}", "Content-Type": "application/json"}


@pytest.fixture(scope="session")
def user_creds():
    rand = uuid.uuid4().hex[:8]
    return {
        "email": f"TEST_user_{rand}@example.com",
        "password": "TestPass123!",
        "full_name": f"TEST User {rand}",
    }


@pytest.fixture(scope="session")
def user_token(api_client, user_creds):
    r = api_client.post(f"{BASE_URL}/api/auth/signup", json=user_creds)
    assert r.status_code == 200, f"Signup failed: {r.status_code} {r.text}"
    return r.json()["access_token"]


@pytest.fixture(scope="session")
def user_headers(user_token):
    return {"Authorization": f"Bearer {user_token}", "Content-Type": "application/json"}
