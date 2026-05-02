from fastapi import FastAPI, APIRouter, HTTPException, Depends, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import HTMLResponse, FileResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import base64
import tempfile
import jwt
import bcrypt
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Literal
import uuid
from datetime import datetime, timezone, timedelta

from emergentintegrations.llm.chat import LlmChat, UserMessage, FileContentWithMimeType
from emergentintegrations.payments.stripe.checkout import StripeCheckout, CheckoutSessionRequest

import httpx
import asyncio
import re

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# Config
mongo_url = os.environ['MONGO_URL']
DB_NAME = os.environ['DB_NAME']
JWT_SECRET = os.environ['JWT_SECRET']
JWT_ALGORITHM = os.environ.get('JWT_ALGORITHM', 'HS256')
EMERGENT_LLM_KEY = os.environ['EMERGENT_LLM_KEY']
ADMIN_EMAIL = os.environ['ADMIN_EMAIL']
ADMIN_PASSWORD = os.environ['ADMIN_PASSWORD']
STRIPE_API_KEY = os.environ['STRIPE_API_KEY']
JWT_EXP_HOURS = 24 * 30

# Subscription plans (server-defined, never trust frontend amounts)
SUBSCRIPTION_PLANS = {
    "premium_monthly": {"amount": 4.99, "currency": "usd", "name": "Premium Monthly"},
}
# Free users can tailor up to FREE_JOB_LIMIT *unique jobs* for free.
# Each unique job = unlimited resume + cover letter regenerations.
# This is friendlier than 3 lifetime generations and encourages real exploration.
FREE_JOB_LIMIT = 3

# First FOUNDER_LIMIT signups (via early-access landing page OR direct app signup) get
# lifetime free Premium. Adjust freely.
FOUNDER_LIMIT = 50

# Optional free API keys for live job crawling (all free / public)
USAJOBS_API_KEY = os.environ.get("USAJOBS_API_KEY", "").strip()
USAJOBS_USER_AGENT = os.environ.get("USAJOBS_USER_AGENT", "shieldtosuit@public-safety.app").strip()
ADZUNA_APP_ID = os.environ.get("ADZUNA_APP_ID", "").strip()
ADZUNA_APP_KEY = os.environ.get("ADZUNA_APP_KEY", "").strip()

client = AsyncIOMotorClient(mongo_url, serverSelectionTimeoutMS=10000, connectTimeoutMS=10000)
db = client[DB_NAME]

app = FastAPI(title="Public Safety Job Finder API")
from fastapi.staticfiles import StaticFiles
_static_dir = Path(__file__).parent / "static"
if _static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")
api_router = APIRouter(prefix="/api")
security = HTTPBearer()

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


# ---------------------- MODELS ----------------------
class UserSignup(BaseModel):
    email: EmailStr
    password: str
    full_name: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    is_admin: bool
    is_premium: bool = False
    is_founder: bool = False
    founder_position: Optional[int] = None
    is_recruiter: bool = False
    jobs_tailored: int = 0
    free_jobs_left: int = 3
    language: str = "en"
    email_digest_opt_in: bool = True
    created_at: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    headline: Optional[str] = None
    summary: Optional[str] = None
    skills: Optional[List[str]] = None
    education: Optional[List[dict]] = None
    experience: Optional[List[dict]] = None
    certifications: Optional[List[str]] = None
    linkedin: Optional[str] = None


class Profile(BaseModel):
    user_id: str
    full_name: str = ""
    phone: str = ""
    address: str = ""
    headline: str = ""
    summary: str = ""
    skills: List[str] = []
    education: List[dict] = []
    experience: List[dict] = []
    certifications: List[str] = []
    linkedin: str = ""
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class DocumentUpload(BaseModel):
    name: str
    mime_type: str  # application/pdf, image/png, image/jpeg, text/plain
    category: Literal["transcript", "certification", "training", "other"] = "other"
    base64_content: str


class DocumentOut(BaseModel):
    id: str
    user_id: str
    name: str
    mime_type: str
    category: str
    size_bytes: int
    ai_extracted: Optional[dict] = None
    created_at: str


class DocumentScanRequest(BaseModel):
    document_id: str


class JobCreate(BaseModel):
    title: str
    agency: str
    location: str
    salary_min: int
    salary_max: int
    description: str
    requirements: List[str]
    apply_url: str
    category: str = "Law Enforcement"
    posted_at: Optional[str] = None


class JobOut(BaseModel):
    id: str
    title: str
    agency: str
    location: str
    salary_min: int
    salary_max: int
    description: str
    requirements: List[str]
    apply_url: str
    category: str
    posted_at: str
    created_at: str


class TailorRequest(BaseModel):
    job_id: str


class GeneratedDocOut(BaseModel):
    id: str
    user_id: str
    job_id: Optional[str]
    type: Literal["resume", "cover_letter"]
    title: str
    content_markdown: str
    content_html: str
    ats_score: int
    created_at: str


# ---------------------- AUTH HELPERS ----------------------
def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except Exception:
        return False


def create_access_token(user_id: str, is_admin: bool) -> str:
    payload = {
        "sub": user_id,
        "is_admin": is_admin,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXP_HOURS),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


async def get_current_user(creds: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    try:
        payload = jwt.decode(creds.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


def to_user_out(user: dict) -> UserOut:
    is_premium = user.get("is_premium", False)
    jobs_tailored = len(user.get("tailored_job_ids", []))
    return UserOut(
        id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        is_admin=user.get("is_admin", False),
        is_premium=is_premium,
        is_founder=user.get("is_founder", False),
        founder_position=user.get("founder_position"),
        is_recruiter=user.get("is_recruiter", False),
        jobs_tailored=jobs_tailored,
        free_jobs_left=max(0, FREE_JOB_LIMIT - jobs_tailored) if not is_premium else 9999,
        language=user.get("language", "en"),
        email_digest_opt_in=user.get("email_digest_opt_in", True),
        created_at=user["created_at"],
    )


# ---------------------- AUTH ROUTES ----------------------
@api_router.post("/auth/signup", response_model=TokenOut)
async def signup(payload: UserSignup):
    existing = await db.users.find_one({"email": payload.email.lower()})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user_id = str(uuid.uuid4())

    # Founder logic: First FOUNDER_LIMIT app signups get lifetime free Premium.
    # ALSO any email pre-registered as a founder via the landing page gets it automatically.
    user_count = await db.users.count_documents({"is_admin": {"$ne": True}})
    pre_registered = await db.early_access.find_one({"email": payload.email.lower()})
    is_pre_registered_founder = bool(pre_registered and pre_registered.get("is_founder"))
    is_one_of_first_n = user_count < FOUNDER_LIMIT
    is_founder = is_pre_registered_founder or is_one_of_first_n
    founder_position = (pre_registered or {}).get("position", user_count + 1)

    user_doc = {
        "id": user_id,
        "email": payload.email.lower(),
        "full_name": payload.full_name,
        "password_hash": hash_password(payload.password),
        "is_admin": False,
        "is_premium": is_founder,  # Founders get premium FOREVER
        "is_founder": is_founder,
        "founder_position": founder_position if is_founder else None,
        "tailored_job_ids": [],
        "language": "en",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.insert_one(user_doc)
    # init profile
    profile = Profile(user_id=user_id, full_name=payload.full_name).model_dump()
    await db.profiles.insert_one(profile)
    token = create_access_token(user_id, False)
    return TokenOut(access_token=token, user=to_user_out(user_doc))


@api_router.post("/auth/login", response_model=TokenOut)
async def login(payload: UserLogin):
    user = await db.users.find_one({"email": payload.email.lower()}, {"_id": 0})
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(user["id"], user.get("is_admin", False))
    return TokenOut(access_token=token, user=to_user_out(user))


@api_router.get("/auth/me", response_model=UserOut)
async def me(user: dict = Depends(get_current_user)):
    return to_user_out(user)


# ---------------------- PROFILE ROUTES ----------------------
@api_router.get("/profile")
async def get_profile(user: dict = Depends(get_current_user)):
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0})
    if not profile:
        profile = Profile(user_id=user["id"], full_name=user["full_name"]).model_dump()
        await db.profiles.insert_one(profile)
        profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0})
    return profile


@api_router.put("/profile")
async def update_profile(payload: ProfileUpdate, user: dict = Depends(get_current_user)):
    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.profiles.update_one(
        {"user_id": user["id"]},
        {"$set": update_data},
        upsert=True,
    )
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0})
    return profile


# ---------------------- DOCUMENT ROUTES ----------------------
@api_router.post("/documents/upload", response_model=DocumentOut)
async def upload_document(payload: DocumentUpload, user: dict = Depends(get_current_user)):
    try:
        raw = base64.b64decode(payload.base64_content)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 content")
    doc_id = str(uuid.uuid4())
    doc = {
        "id": doc_id,
        "user_id": user["id"],
        "name": payload.name,
        "mime_type": payload.mime_type,
        "category": payload.category,
        "size_bytes": len(raw),
        "base64_content": payload.base64_content,
        "ai_extracted": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.documents.insert_one(doc)
    return DocumentOut(**{k: v for k, v in doc.items() if k != "base64_content"})


@api_router.get("/documents", response_model=List[DocumentOut])
async def list_documents(user: dict = Depends(get_current_user)):
    cursor = db.documents.find(
        {"user_id": user["id"]},
        {"_id": 0, "base64_content": 0},
    ).sort("created_at", -1)
    docs = await cursor.to_list(500)
    return [DocumentOut(**d) for d in docs]


@api_router.get("/documents/{doc_id}")
async def get_document(doc_id: str, user: dict = Depends(get_current_user)):
    doc = await db.documents.find_one({"id": doc_id, "user_id": user["id"]}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@api_router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str, user: dict = Depends(get_current_user)):
    res = await db.documents.delete_one({"id": doc_id, "user_id": user["id"]})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"deleted": True}


@api_router.post("/documents/{doc_id}/scan")
async def scan_document(doc_id: str, user: dict = Depends(get_current_user)):
    """Use Gemini to extract skills, education, certifications from a document."""
    doc = await db.documents.find_one({"id": doc_id, "user_id": user["id"]}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Write file to temp
    suffix_map = {
        "application/pdf": ".pdf",
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "text/plain": ".txt",
    }
    suffix = suffix_map.get(doc["mime_type"], ".bin")
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp.write(base64.b64decode(doc["base64_content"]))
    tmp.flush()
    tmp.close()

    try:
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=f"scan-{doc_id}",
            system_message=(
                "You are an expert resume parser specializing in law enforcement and public safety credentials. "
                "Extract structured information from the provided document. "
                "Return ONLY valid JSON with keys: skills (list of strings), education (list of {school, degree, field, year}), "
                "certifications (list of strings), training (list of strings), summary (string)."
            ),
        ).with_model("gemini", "gemini-2.5-flash")

        file_attach = FileContentWithMimeType(
            file_path=tmp.name,
            mime_type=doc["mime_type"] if doc["mime_type"] in suffix_map else "application/pdf",
        )
        msg = UserMessage(
            text="Extract structured credentials from this document. Respond with JSON only, no markdown fences.",
            file_contents=[file_attach],
        )
        response_text = await chat.send_message(msg)

        # Try to parse JSON, strip code fences
        import json, re
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", response_text.strip(), flags=re.MULTILINE)
        try:
            extracted = json.loads(cleaned)
        except Exception:
            extracted = {"summary": response_text, "skills": [], "education": [], "certifications": [], "training": []}
    except Exception as e:
        logger.exception("scan failed")
        raise HTTPException(status_code=500, detail=f"AI scan failed: {str(e)}")
    finally:
        try:
            os.unlink(tmp.name)
        except Exception:
            pass

    await db.documents.update_one({"id": doc_id}, {"$set": {"ai_extracted": extracted}})

    # Merge extracted into profile
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    merged_skills = list({*profile.get("skills", []), *(extracted.get("skills") or [])})
    merged_certs = list({*profile.get("certifications", []), *(extracted.get("certifications") or [])})
    merged_edu = profile.get("education", []) + (extracted.get("education") or [])
    # Deduplicate education by stringified
    seen = set()
    deduped_edu = []
    for e in merged_edu:
        key = str(e)
        if key not in seen:
            seen.add(key)
            deduped_edu.append(e)
    await db.profiles.update_one(
        {"user_id": user["id"]},
        {"$set": {
            "skills": merged_skills,
            "certifications": merged_certs,
            "education": deduped_edu,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }},
        upsert=True,
    )
    return {"document_id": doc_id, "extracted": extracted}


# ---------------------- JOB ROUTES ----------------------
@api_router.get("/jobs", response_model=List[JobOut])
async def list_jobs(min_salary: int = 100000):
    cursor = db.jobs.find(
        {"salary_min": {"$gte": min_salary}}, {"_id": 0}
    ).sort("salary_max", -1)
    jobs = await cursor.to_list(500)
    return [JobOut(**j) for j in jobs]


@api_router.get("/jobs/{job_id}", response_model=JobOut)
async def get_job(job_id: str):
    job = await db.jobs.find_one({"id": job_id}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobOut(**job)


@api_router.post("/jobs", response_model=JobOut)
async def create_job(payload: JobCreate, user: dict = Depends(get_current_user)):
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admins only")
    job_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    job = {
        "id": job_id,
        **payload.model_dump(),
        "posted_at": payload.posted_at or now,
        "created_at": now,
    }
    await db.jobs.insert_one(job)
    return JobOut(**job)


@api_router.put("/jobs/{job_id}", response_model=JobOut)
async def update_job(job_id: str, payload: JobCreate, user: dict = Depends(get_current_user)):
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admins only")
    update = {k: v for k, v in payload.model_dump().items() if v is not None}
    res = await db.jobs.update_one({"id": job_id}, {"$set": update})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Job not found")
    job = await db.jobs.find_one({"id": job_id}, {"_id": 0})
    return JobOut(**job)


@api_router.delete("/jobs/{job_id}")
async def delete_job(job_id: str, user: dict = Depends(get_current_user)):
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admins only")
    res = await db.jobs.delete_one({"id": job_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"deleted": True}


# ---------------------- AI RESUME / COVER LETTER ----------------------
def render_resume_html(resume_md: str, full_name: str) -> str:
    """Lightweight markdown to HTML for printing."""
    import re
    html_body = resume_md
    # headers
    html_body = re.sub(r"^### (.*)$", r"<h3>\1</h3>", html_body, flags=re.M)
    html_body = re.sub(r"^## (.*)$", r"<h2>\1</h2>", html_body, flags=re.M)
    html_body = re.sub(r"^# (.*)$", r"<h1>\1</h1>", html_body, flags=re.M)
    html_body = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html_body)
    html_body = re.sub(r"^\- (.*)$", r"<li>\1</li>", html_body, flags=re.M)
    html_body = re.sub(r"(<li>.*?</li>(?:\n<li>.*?</li>)*)", r"<ul>\1</ul>", html_body, flags=re.S)
    html_body = html_body.replace("\n\n", "</p><p>")
    return f"""
<!doctype html><html><head><meta charset='utf-8'><title>{full_name} Resume</title>
<style>
body{{font-family:Helvetica,Arial,sans-serif;color:#111;line-height:1.5;padding:32px;max-width:800px;margin:auto;}}
h1{{font-size:28px;margin:0 0 8px 0;border-bottom:2px solid #111;padding-bottom:6px;}}
h2{{font-size:18px;margin:18px 0 6px 0;text-transform:uppercase;letter-spacing:1px;border-bottom:1px solid #999;padding-bottom:4px;}}
h3{{font-size:15px;margin:12px 0 4px 0;}}
p{{margin:6px 0;}} ul{{margin:6px 0 12px 20px;}} li{{margin:3px 0;}}
strong{{color:#000;}}
</style></head><body><p>{html_body}</p></body></html>
"""


async def generate_with_gemini(system_prompt: str, user_prompt: str, session: str) -> str:
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=session,
        system_message=system_prompt,
    ).with_model("gemini", "gemini-2.5-flash")
    return await chat.send_message(UserMessage(text=user_prompt))


@api_router.post("/ai/generate-resume", response_model=GeneratedDocOut)
async def generate_resume(payload: TailorRequest, user: dict = Depends(get_current_user)):
    tailored = user.get("tailored_job_ids", [])
    is_premium = user.get("is_premium", False)
    is_new_job = payload.job_id not in tailored
    if not is_premium and is_new_job and len(tailored) >= FREE_JOB_LIMIT:
        raise HTTPException(status_code=402, detail=f"Free limit reached ({FREE_JOB_LIMIT} jobs). Upgrade to Premium for unlimited job tailoring.")
    job = await db.jobs.find_one({"id": payload.job_id}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}

    system = (
        "You are an elite ATS-focused resume writer for law enforcement and public safety roles. "
        "Use measurable achievements, action verbs, and keywords lifted from the job description. "
        "Output clean markdown with sections: # Name, contact line, ## Summary, ## Core Competencies, "
        "## Experience, ## Education, ## Certifications & Training. Keep it 1-2 pages."
    )
    user_prompt = f"""
CANDIDATE PROFILE:
Name: {profile.get('full_name', user['full_name'])}
Email: {user['email']}
Phone: {profile.get('phone', '')}
Address: {profile.get('address', '')}
Headline: {profile.get('headline', '')}
LinkedIn: {profile.get('linkedin', '')}
Summary: {profile.get('summary', '')}
Skills: {', '.join(profile.get('skills', []))}
Certifications: {', '.join(profile.get('certifications', []))}
Education: {profile.get('education', [])}
Experience: {profile.get('experience', [])}

TARGET JOB:
Title: {job['title']}
Agency: {job['agency']}
Location: {job['location']}
Salary: ${job['salary_min']}-${job['salary_max']}
Description: {job['description']}
Requirements: {', '.join(job.get('requirements', []))}

Generate a tailored resume optimized for the ATS used by this employer. Mirror the exact phrasing of key requirements. Output only the markdown resume.
"""
    try:
        md = await generate_with_gemini(system, user_prompt, f"resume-{user['id']}-{job['id']}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI failed: {e}")

    # ATS score heuristic
    requirements_text = " ".join(job.get("requirements", [])).lower()
    md_lower = md.lower()
    matched = sum(1 for w in set(requirements_text.split()) if len(w) > 4 and w in md_lower)
    total = max(1, len(set(w for w in requirements_text.split() if len(w) > 4)))
    ats_score = min(99, int(60 + (matched / total) * 40))

    html = render_resume_html(md, profile.get("full_name", user["full_name"]))
    doc_id = str(uuid.uuid4())
    out = {
        "id": doc_id,
        "user_id": user["id"],
        "job_id": payload.job_id,
        "type": "resume",
        "title": f"Resume - {job['title']} ({job['agency']})",
        "content_markdown": md,
        "content_html": html,
        "ats_score": ats_score,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.generated_docs.insert_one(out)
    await db.users.update_one({"id": user["id"]}, {"$addToSet": {"tailored_job_ids": payload.job_id}})
    return GeneratedDocOut(**out)


@api_router.post("/ai/generate-cover-letter", response_model=GeneratedDocOut)
async def generate_cover_letter(payload: TailorRequest, user: dict = Depends(get_current_user)):
    tailored = user.get("tailored_job_ids", [])
    is_premium = user.get("is_premium", False)
    is_new_job = payload.job_id not in tailored
    if not is_premium and is_new_job and len(tailored) >= FREE_JOB_LIMIT:
        raise HTTPException(status_code=402, detail=f"Free limit reached ({FREE_JOB_LIMIT} jobs). Upgrade to Premium for unlimited job tailoring.")
    job = await db.jobs.find_one({"id": payload.job_id}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}

    system = (
        "You write professional cover letters for law enforcement and public safety roles. "
        "Tone: confident, mission-driven, ATS-friendly. Use specific keywords from the job description. "
        "Output markdown: greeting, 3 strong paragraphs, closing with signature line."
    )
    user_prompt = f"""
CANDIDATE: {profile.get('full_name', user['full_name'])} ({user['email']}, {profile.get('phone','')})
HEADLINE: {profile.get('headline','')}
KEY SKILLS: {', '.join(profile.get('skills', []))}
CERTS: {', '.join(profile.get('certifications', []))}
EXPERIENCE: {profile.get('experience', [])}

JOB: {job['title']} at {job['agency']} ({job['location']})
DESCRIPTION: {job['description']}
REQUIREMENTS: {', '.join(job.get('requirements', []))}

Write a tailored cover letter (markdown). Address it to the {job['agency']} hiring manager.
"""
    try:
        md = await generate_with_gemini(system, user_prompt, f"cover-{user['id']}-{job['id']}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI failed: {e}")

    html = render_resume_html(md, profile.get("full_name", user["full_name"]))
    doc_id = str(uuid.uuid4())
    out = {
        "id": doc_id,
        "user_id": user["id"],
        "job_id": payload.job_id,
        "type": "cover_letter",
        "title": f"Cover Letter - {job['title']} ({job['agency']})",
        "content_markdown": md,
        "content_html": html,
        "ats_score": 90,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.generated_docs.insert_one(out)
    await db.users.update_one({"id": user["id"]}, {"$addToSet": {"tailored_job_ids": payload.job_id}})
    return GeneratedDocOut(**out)


@api_router.get("/ai/generated", response_model=List[GeneratedDocOut])
async def list_generated(user: dict = Depends(get_current_user)):
    cursor = db.generated_docs.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1)
    docs = await cursor.to_list(500)
    return [GeneratedDocOut(**d) for d in docs]


@api_router.get("/ai/generated/{doc_id}", response_model=GeneratedDocOut)
async def get_generated(doc_id: str, user: dict = Depends(get_current_user)):
    doc = await db.generated_docs.find_one({"id": doc_id, "user_id": user["id"]}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return GeneratedDocOut(**doc)


@api_router.put("/ai/generated/{doc_id}", response_model=GeneratedDocOut)
async def update_generated(doc_id: str, payload: dict, user: dict = Depends(get_current_user)):
    doc = await db.generated_docs.find_one({"id": doc_id, "user_id": user["id"]}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    new_md = payload.get("content_markdown", doc["content_markdown"])
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    new_html = render_resume_html(new_md, profile.get("full_name", user["full_name"]))
    await db.generated_docs.update_one(
        {"id": doc_id},
        {"$set": {"content_markdown": new_md, "content_html": new_html}},
    )
    doc = await db.generated_docs.find_one({"id": doc_id}, {"_id": 0})
    return GeneratedDocOut(**doc)


# ---------------------- FREE RESUME / COVER LETTER TEMPLATES ----------------------
TEMPLATES = {
    "resume": [
        {
            "id": "leo-classic",
            "title": "Law Enforcement — Classic",
            "subtitle": "Clean reverse-chronological. Works for patrol, detective, supervisor roles.",
            "icon": "shield-checkmark",
            "body": """# {{full_name}}
{{headline}} · {{city}}, {{state}} · {{phone}} · {{email}}

## Summary
{{summary}}

## Certifications
- {{cert_1}}
- {{cert_2}}
- {{cert_3}}

## Experience

**{{job_1_title}}** — {{job_1_agency}} ({{job_1_dates}})
- {{job_1_bullet_1}}
- {{job_1_bullet_2}}
- {{job_1_bullet_3}}

**{{job_2_title}}** — {{job_2_agency}} ({{job_2_dates}})
- {{job_2_bullet_1}}
- {{job_2_bullet_2}}

## Education
{{education}}

## Awards & Recognition
{{awards}}
""",
        },
        {
            "id": "fed-promotion",
            "title": "Federal Agent — Promotion-Ready",
            "subtitle": "Emphasizes clearances, special details, and leadership impact.",
            "icon": "ribbon",
            "body": """# {{full_name}}
{{headline}} · TS/SCI Cleared · {{city}}, {{state}}
{{phone}} · {{email}}

## Career Profile
{{summary}}

## Security Clearance
**Active:** {{clearance_level}} ({{clearance_date}})
**Polygraph:** {{polygraph_status}}

## Federal Experience

**{{job_1_title}}** — {{job_1_agency}} | GS-{{gs_grade}}, Step {{gs_step}}
*{{job_1_dates}}*
- {{job_1_bullet_1}}
- {{job_1_bullet_2}}
- {{job_1_bullet_3}}

## Specialized Training
- {{training_1}}
- {{training_2}}
- {{training_3}}

## Education & Credentials
{{education}}

## Languages / Special Skills
{{languages}}
""",
        },
        {
            "id": "fire-officer",
            "title": "Fire / EMS Officer",
            "subtitle": "Captains, Battalion Chiefs, EMS Supervisors. Highlights certs and command.",
            "icon": "flame",
            "body": """# {{full_name}}
{{headline}} · {{city}}, {{state}}
{{phone}} · {{email}}

## Professional Summary
{{summary}}

## Certifications & Endorsements
- NFPA Fire Officer {{nfpa_level}}
- {{cert_2}}
- {{cert_3}}
- EMT-{{emt_level}} / Paramedic
- ICS-100/200/300/400 · NIMS-700

## Operational Experience

**{{job_1_title}}** — {{job_1_agency}} ({{job_1_dates}})
- Commanded {{job_1_bullet_1}}
- Led {{job_1_bullet_2}}
- {{job_1_bullet_3}}

**{{job_2_title}}** — {{job_2_agency}} ({{job_2_dates}})
- {{job_2_bullet_1}}
- {{job_2_bullet_2}}

## Education
{{education}}

## Awards
{{awards}}
""",
        },
    ],
    "cover_letter": [
        {
            "id": "le-direct",
            "title": "Law Enforcement — Direct & Confident",
            "subtitle": "Straight-shooter tone. Best for patrol-to-detective or lateral moves.",
            "icon": "document-text",
            "body": """{{full_name}}
{{phone}} · {{email}}

{{date}}

{{hiring_manager}}
{{department_name}}
{{department_address}}

Dear {{hiring_manager}},

I'm applying for the {{position}} position with {{department_name}}. After {{years}} years on the job at {{current_agency}}, I'm ready to bring my experience to a department that takes its mission as seriously as I do.

What I bring:
- {{strength_1}}
- {{strength_2}}
- {{strength_3}}

In my current role I've {{accomplishment_1}}. I've also {{accomplishment_2}} — work that taught me {{lesson}}.

I'd welcome the chance to talk about how I can contribute to {{department_name}}. I can be reached at {{phone}} or {{email}}.

Respectfully,

{{full_name}}
""",
        },
        {
            "id": "fed-application",
            "title": "Federal Application — Detailed",
            "subtitle": "For USAJobs / federal applications where they want narrative answers.",
            "icon": "shield",
            "body": """{{full_name}}
{{phone}} · {{email}}

{{date}}

Hiring Manager
{{agency_name}}
RE: Announcement {{announcement_number}} — {{position}}

Dear Hiring Manager,

I am applying for the {{position}} position announced under {{announcement_number}}. With {{years}} years of {{specialty}} experience and an active {{clearance_level}} clearance, I am well prepared to contribute to {{agency_name}}'s mission.

**Qualifications relevant to this announcement:**

{{qualification_1_label}}: {{qualification_1_detail}}

{{qualification_2_label}}: {{qualification_2_detail}}

{{qualification_3_label}}: {{qualification_3_detail}}

**Why this role:**
{{why_this_role}}

I have attached my OF-306, SF-50 (current grade {{current_grade}}), and supporting documentation through USAJobs. I am available for interview at any time and would be honored to support {{agency_name}}'s mission.

Respectfully,

{{full_name}}
""",
        },
        {
            "id": "fire-engagement",
            "title": "Fire / EMS — Mission-Driven",
            "subtitle": "Heart-forward tone for firefighter and paramedic positions.",
            "icon": "flame",
            "body": """{{full_name}}
{{phone}} · {{email}}

{{date}}

Chief {{chief_name}}
{{department_name}}
{{department_address}}

Dear Chief {{chief_name}},

When I started in this profession {{years}} years ago, my goal was simple: be the person other people call when their worst day starts. I'm writing to apply for the {{position}} role with {{department_name}} because of {{specific_reason}}.

What I bring to your crew:
- {{strength_1}}
- {{strength_2}}
- {{strength_3}}

In my current assignment with {{current_agency}}, I've {{accomplishment_1}} and {{accomplishment_2}}. The work I'm proudest of, though, is {{proudest_moment}}.

I'd be honored to ride with your department and would welcome the chance to meet your crew. You can reach me anytime at {{phone}} or {{email}}.

Respectfully,

{{full_name}}
""",
        },
    ],
}


@api_router.get("/templates")
async def list_templates(type: str = "resume"):
    if type not in TEMPLATES:
        raise HTTPException(status_code=400, detail="Invalid type")
    return [{"id": t["id"], "title": t["title"], "subtitle": t["subtitle"], "icon": t["icon"], "type": type} for t in TEMPLATES[type]]


@api_router.get("/templates/{template_id}")
async def get_template(template_id: str):
    for type_key, items in TEMPLATES.items():
        for t in items:
            if t["id"] == template_id:
                placeholders = sorted(set(re.findall(r"\{\{([a-z0-9_]+)\}\}", t["body"])))
                return {**t, "type": type_key, "placeholders": placeholders}
    raise HTTPException(status_code=404, detail="Template not found")


class RenderTemplateRequest(BaseModel):
    template_id: str
    fields: dict
    save: bool = True


@api_router.post("/templates/render", response_model=GeneratedDocOut)
async def render_template(payload: RenderTemplateRequest, user: dict = Depends(get_current_user)):
    template = None
    type_key = "resume"
    for tk, items in TEMPLATES.items():
        for t in items:
            if t["id"] == payload.template_id:
                template = t
                type_key = tk
                break
        if template:
            break
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    body = template["body"]
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    auto = {
        "full_name": user.get("full_name", ""),
        "email": user.get("email", ""),
        "phone": profile.get("phone", ""),
        "headline": profile.get("headline", ""),
        "summary": profile.get("summary", ""),
        "city": "",
        "state": "",
        "date": datetime.now(timezone.utc).strftime("%B %d, %Y"),
    }
    for k, v in auto.items():
        if k not in payload.fields or not payload.fields[k]:
            payload.fields[k] = v
    for key, value in payload.fields.items():
        body = body.replace("{{" + key + "}}", str(value or ""))
    body = re.sub(r"\{\{[a-z0-9_]+\}\}", "_(fill in)_", body)

    out_id = str(uuid.uuid4())
    out = {
        "id": out_id,
        "user_id": user["id"],
        "type": type_key,
        "title": f"{template['title']} — {datetime.now(timezone.utc).strftime('%b %d')}",
        "content_markdown": body,
        "content_html": render_resume_html(body, user.get("full_name", "")),
        "ats_score": 75,
        "tags": ["template", template["id"]],
        "job_id": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if payload.save:
        await db.generated_docs.insert_one(out)
    return GeneratedDocOut(**out)


# ---------------------- AI SCAN & IMPROVE (1 free, then $0.99 / Premium unlimited) ----------------------
class ScanDocumentRequest(BaseModel):
    content: str
    document_type: str = "resume"
    job_id: Optional[str] = None


@api_router.post("/ai/scan-document")
async def scan_document(payload: ScanDocumentRequest, user: dict = Depends(get_current_user)):
    is_premium = user.get("is_premium", False) or user.get("is_founder", False)
    scans_used = user.get("ai_scans_used", 0)
    paid_credits = user.get("scan_credits", 0)
    free_quota = 1
    can_use_free = scans_used < free_quota
    if not is_premium and not can_use_free and paid_credits <= 0:
        raise HTTPException(
            status_code=402,
            detail="Free scan used. Upgrade to Premium ($4.99/mo unlimited) or buy a $0.99 single scan via /api/checkout/scan-credit.",
        )
    if len(payload.content.strip()) < 80:
        raise HTTPException(status_code=400, detail="Paste at least 80 characters of content to scan.")

    job_context = ""
    if payload.job_id:
        job = await db.jobs.find_one({"id": payload.job_id}, {"_id": 0})
        if job:
            job_context = f"""
Target role: {job.get('title','')} at {job.get('agency','')}
Salary: ${job.get('salary_min',0)//1000}K – ${job.get('salary_max',0)//1000}K
Requirements: {", ".join(job.get('requirements', []))}
Description excerpt: {(job.get('description','') or '')[:600]}
"""
    system = (
        f"You are an elite ATS resume coach for U.S. public-safety professionals (police, fire, EMS, federal agents). "
        f"Critique the provided {payload.document_type.replace('_',' ')}. Be brutally honest, specific, actionable. NO vague advice. "
        "Output JSON ONLY with this exact shape:\n"
        '{"overall_score": 0-100, "strengths": [str], "weaknesses": [str], "rewrites": [{"before": str, "after": str, "why": str}], "ats_keywords_missing": [str], "next_action": str}'
    )
    prompt = f"""{job_context}

Candidate's {payload.document_type.replace('_',' ')}:
---
{payload.content[:8000]}
---

Score it (0-100), list 3-5 strengths, 3-5 weaknesses, give 3 specific BEFORE→AFTER rewrites with reasons, list ATS keywords missing for the target role, and one clear next action."""
    try:
        raw = await generate_with_gemini(system, prompt, f"scan-{user['id']}-{uuid.uuid4().hex[:6]}")
        import json as _json
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
        parsed = _json.loads(cleaned)
    except Exception as e:
        logger.warning(f"scan parse failed: {e}")
        raise HTTPException(status_code=500, detail="AI scan failed — try again in a sec.")

    # Decrement credits or increment used count
    if not is_premium and not can_use_free:
        await db.users.update_one({"id": user["id"]}, {"$inc": {"scan_credits": -1}})
    else:
        await db.users.update_one({"id": user["id"]}, {"$inc": {"ai_scans_used": 1}})

    scan_doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "document_type": payload.document_type,
        "job_id": payload.job_id,
        "result": parsed,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.scans.insert_one(scan_doc)
    return {"scan_id": scan_doc["id"], "result": parsed}


@api_router.get("/ai/scan-status")
async def scan_status(user: dict = Depends(get_current_user)):
    is_premium = user.get("is_premium", False) or user.get("is_founder", False)
    scans_used = user.get("ai_scans_used", 0)
    paid_credits = user.get("scan_credits", 0)
    free_remaining = max(0, 1 - scans_used)
    return {
        "is_premium": is_premium,
        "scans_used": scans_used,
        "free_remaining": free_remaining,
        "paid_credits": paid_credits,
        "single_scan_price_usd": 0.99,
    }


@api_router.get("/ai/scans")
async def list_scans(user: dict = Depends(get_current_user)):
    cursor = db.scans.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).limit(20)
    return await cursor.to_list(20)


@api_router.post("/checkout/scan-credit")
async def buy_scan_credit(user: dict = Depends(get_current_user)):
    """Stripe one-time $0.99 charge for a single AI scan credit. Reuses Stripe key from env."""
    api_key = os.environ.get("STRIPE_API_KEY", "").strip()
    if not api_key or "emergent" in api_key.lower():
        # Test/sandbox mode — grant credit immediately for dev/testing.
        await db.users.update_one({"id": user["id"]}, {"$inc": {"scan_credits": 1}})
        return {"granted": True, "mode": "sandbox", "scan_credits": user.get("scan_credits", 0) + 1}
    try:
        sc = StripeCheckout(api_key=api_key)
        session = sc.create_checkout_session(CheckoutSessionRequest(
            amount=0.99,
            currency="usd",
            success_url=os.environ.get("PUBLIC_APP_URL", "https://shieldtosuit.app") + "/?scan_credit=ok",
            cancel_url=os.environ.get("PUBLIC_APP_URL", "https://shieldtosuit.app") + "/?scan_credit=cancel",
            client_reference_id=user["id"],
            metadata={"product": "scan_credit_single", "user_id": user["id"]},
        ))
        return {"url": session.url, "session_id": session.id}
    except Exception as e:
        logger.warning(f"Stripe scan-credit checkout failed: {e}")
        raise HTTPException(status_code=500, detail="Checkout failed")




@api_router.delete("/ai/generated/{doc_id}")
async def delete_generated(doc_id: str, user: dict = Depends(get_current_user)):
    res = await db.generated_docs.delete_one({"id": doc_id, "user_id": user["id"]})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"deleted": True}


# ---------------------- STRIPE PAYMENTS ----------------------
class CheckoutCreateRequest(BaseModel):
    package_id: str
    origin_url: str


@api_router.post("/payments/checkout")
async def create_checkout(payload: CheckoutCreateRequest, http_request: Request, user: dict = Depends(get_current_user)):
    if payload.package_id not in SUBSCRIPTION_PLANS:
        raise HTTPException(status_code=400, detail="Invalid package")
    plan = SUBSCRIPTION_PLANS[payload.package_id]
    host_url = str(http_request.base_url).rstrip("/")
    webhook_url = f"{host_url}/api/webhook/stripe"
    stripe = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)
    origin = payload.origin_url.rstrip("/")
    success_url = f"{origin}/payment-success?session_id={{CHECKOUT_SESSION_ID}}"
    cancel_url = f"{origin}/payment-cancel"
    req = CheckoutSessionRequest(
        amount=float(plan["amount"]),
        currency=plan["currency"],
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={
            "user_id": user["id"],
            "user_email": user["email"],
            "package_id": payload.package_id,
        },
    )
    session = await stripe.create_checkout_session(req)
    await db.payment_transactions.insert_one({
        "id": str(uuid.uuid4()),
        "session_id": session.session_id,
        "user_id": user["id"],
        "user_email": user["email"],
        "package_id": payload.package_id,
        "amount": plan["amount"],
        "currency": plan["currency"],
        "payment_status": "initiated",
        "status": "open",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    return {"url": session.url, "session_id": session.session_id}


@api_router.get("/payments/status/{session_id}")
async def payment_status(session_id: str, http_request: Request, user: dict = Depends(get_current_user)):
    txn = await db.payment_transactions.find_one({"session_id": session_id, "user_id": user["id"]}, {"_id": 0})
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")

    # If already completed, return cached status
    if txn["payment_status"] == "paid":
        return {"payment_status": "paid", "status": "complete", "is_premium": True}

    host_url = str(http_request.base_url).rstrip("/")
    webhook_url = f"{host_url}/api/webhook/stripe"
    stripe = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)
    status = await stripe.get_checkout_status(session_id)

    # Update txn record
    await db.payment_transactions.update_one(
        {"session_id": session_id},
        {"$set": {"payment_status": status.payment_status, "status": status.status}},
    )
    # If newly paid and not yet processed, upgrade user
    if status.payment_status == "paid" and txn["payment_status"] != "paid":
        await db.users.update_one({"id": user["id"]}, {"$set": {"is_premium": True}})
        logger.info(f"User {user['email']} upgraded to Premium")

    fresh_user = await db.users.find_one({"id": user["id"]}, {"_id": 0})
    return {
        "payment_status": status.payment_status,
        "status": status.status,
        "is_premium": fresh_user.get("is_premium", False),
    }


@api_router.post("/webhook/stripe")
async def stripe_webhook(request: Request):
    body = await request.body()
    sig = request.headers.get("Stripe-Signature", "")
    host_url = str(request.base_url).rstrip("/")
    webhook_url = f"{host_url}/api/webhook/stripe"
    stripe = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)
    try:
        evt = await stripe.handle_webhook(body, sig)
    except Exception as e:
        logger.exception(f"webhook err: {e}")
        return {"received": False}
    txn = await db.payment_transactions.find_one({"session_id": evt.session_id}, {"_id": 0})
    if not txn:
        return {"received": True}
    if evt.payment_status == "paid" and txn["payment_status"] != "paid":
        await db.payment_transactions.update_one(
            {"session_id": evt.session_id},
            {"$set": {"payment_status": "paid", "status": "complete"}},
        )
        await db.users.update_one({"id": txn["user_id"]}, {"$set": {"is_premium": True}})
        logger.info(f"User {txn['user_email']} upgraded via webhook")
    return {"received": True}


# ---------------------- ROOT ----------------------
@api_router.get("/")
async def root():
    return {"message": "Public Safety Job Finder API"}


@api_router.get("/health")
async def api_health():
    return {"status": "ok"}


@app.get("/health")
async def health_root():
    return {"status": "ok"}


@app.get("/healthz")
async def healthz_root():
    return {"status": "ok"}


@api_router.get("/privacy", response_class=HTMLResponse)
async def privacy_page():
    path = ROOT_DIR / "privacy-policy.html"
    if path.exists():
        return FileResponse(path, media_type="text/html")
    return HTMLResponse("<h1>Privacy Policy</h1><p>Coming soon.</p>")


@app.get("/privacy", response_class=HTMLResponse)
async def privacy_page_root():
    path = ROOT_DIR / "privacy-policy.html"
    if path.exists():
        return FileResponse(path, media_type="text/html")
    return HTMLResponse("<h1>Privacy Policy</h1><p>Coming soon.</p>")


@app.get("/landing", response_class=HTMLResponse)
async def landing_page_root():
    """Serve the public landing page so users can sign up for early access without the app."""
    for p in [ROOT_DIR / "landing-page.html", ROOT_DIR.parent / "landing-page.html"]:
        if p.exists():
            return FileResponse(p, media_type="text/html")
    return HTMLResponse("<h1>Landing page coming soon</h1>")


@api_router.get("/landing", response_class=HTMLResponse)
async def landing_page_api():
    for p in [ROOT_DIR / "landing-page.html", ROOT_DIR.parent / "landing-page.html"]:
        if p.exists():
            return FileResponse(p, media_type="text/html")
    return HTMLResponse("<h1>Landing page coming soon</h1>")


# ---------------------- LIVE JOB CRAWLER (FREE APIs) ----------------------
# Sources used:
# - USAJobs.gov  (official federal jobs API; FREE key required, register at:
#                 https://developer.usajobs.gov/apirequest/)
# - The Muse     (https://www.themuse.com/api/public/jobs ; NO KEY required)
# - Adzuna       (https://developer.adzuna.com ; FREE tier 1,000 calls/mo, optional)
# All sources are stitched into a normalized JobOut format and filtered to $100K+ minimum.

PUBLIC_SAFETY_KEYWORDS = [
    "police", "law enforcement", "officer", "sheriff", "detective",
    "investigator", "deputy", "marshal", "agent", "intelligence",
    "firefighter", "fire ", "ems", "paramedic", "emt",
    "corrections", "border patrol", "homeland security", "tsa",
    "public safety", "ranger", "warden",
]
STRONG_TITLE_KEYWORDS = [
    "police", "officer", "sheriff", "detective", "investigator", "deputy",
    "marshal", "agent", "firefighter", "fire chief", "fire captain", "fire lieutenant",
    "ems", "paramedic", "emt", "corrections", "border patrol", "ranger",
    "warden", "homeland security", "intelligence analyst", "law enforcement",
    "security officer", "protective service", "public safety",
    # Federal protective + capitol agencies
    "capitol police", "uniformed division", "sergeant at arms", "secret service",
    "white house", "diplomatic security", "us marshals", "fbi special agent",
    "dea special agent", "atf special agent", "tsa", "park police", "pentagon force",
    "supreme court police", "u.s. mint police", "usps inspector",
    "fws law enforcement", "fbi police", "u.s. capitol",
]

def _is_public_safety(title: str, desc: str = "") -> bool:
    """Strict filter: require strong keyword in TITLE (not just description)."""
    t = title.lower()
    return any(kw in t for kw in STRONG_TITLE_KEYWORDS)


def _classify_category(title: str) -> str:
    t = title.lower()
    if any(w in t for w in ["fire", "ems", "paramedic", "emt"]):
        return "Fire / EMS"
    if any(w in t for w in ["correction", "warden", "prison"]):
        return "Corrections"
    if any(w in t for w in ["fbi", "dea", "atf", "secret service", "tsa", "cbp", "ice", "marshal", "federal", "homeland", "national park"]):
        return "Federal Law Enforcement"
    return "Law Enforcement"


def _strip_html(s: str) -> str:
    if not s:
        return ""
    return re.sub(r"<[^>]+>", " ", s).replace("&nbsp;", " ").strip()


async def fetch_themuse_jobs(min_salary: int = 100000) -> List[dict]:
    """The Muse public jobs API — no auth required. Filters by keyword/category."""
    out = []
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            # Try several category/level combos that might surface public-safety/federal contractor roles
            for cat in ["Government", "Project Management", "Operations Management"]:
                for page in range(0, 4):
                    r = await client.get(
                        "https://www.themuse.com/api/public/jobs",
                        params={"category": cat, "level": "Senior Level", "page": page},
                    )
                    if r.status_code != 200:
                        break
                    results = r.json().get("results", [])
                    if not results:
                        break
                    for j in results:
                        title = j.get("name") or ""
                        company = (j.get("company") or {}).get("name", "Unknown")
                        desc = _strip_html(j.get("contents", ""))
                        locs = j.get("locations") or []
                        location = ", ".join(loc.get("name", "") for loc in locs)[:120] or "Multiple"
                        apply_url = j.get("refs", {}).get("landing_page", "")
                        if not apply_url or not title:
                            continue
                        if not _is_public_safety(title, desc):
                            continue
                        out.append({
                            "id": f"muse-{j.get('id')}",
                            "title": title.strip(),
                            "agency": company,
                            "location": location,
                            "salary_min": min_salary,
                            "salary_max": min_salary + 50000,
                            "description": desc[:1500],
                            "requirements": [],
                            "apply_url": apply_url,
                            "category": _classify_category(title),
                            "source": "themuse",
                            "posted_at": j.get("publication_date", datetime.now(timezone.utc).isoformat()),
                        })
    except Exception as e:
        logger.warning(f"themuse fetch failed: {e}")
    return out


async def fetch_remotive_jobs(min_salary: int = 100000) -> List[dict]:
    """Remotive API — no auth, picks up cybersec / threat intel / federal contractor roles."""
    out = []
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            for keyword in ["security", "intelligence analyst", "investigator"]:
                r = await client.get("https://remotive.com/api/remote-jobs", params={"search": keyword, "limit": 30})
                if r.status_code != 200:
                    continue
                for j in r.json().get("jobs", []):
                    title = j.get("title", "")
                    desc = _strip_html(j.get("description", ""))
                    if not _is_public_safety(title, desc):
                        continue
                    sal_str = (j.get("salary") or "").replace("$", "").replace(",", "").lower()
                    sal_match = re.findall(r"(\d{2,3})(?:k|000)", sal_str)
                    if sal_match:
                        nums = [int(s) * 1000 if int(s) < 1000 else int(s) for s in sal_match]
                        sal_min = min(nums)
                        sal_max = max(nums)
                    else:
                        sal_min, sal_max = min_salary, min_salary + 30000
                    if sal_min < min_salary:
                        continue
                    out.append({
                        "id": f"remotive-{j.get('id')}",
                        "title": title,
                        "agency": j.get("company_name", "Employer"),
                        "location": j.get("candidate_required_location", "Remote"),
                        "salary_min": sal_min,
                        "salary_max": sal_max,
                        "description": desc[:1500],
                        "requirements": [],
                        "apply_url": j.get("url", ""),
                        "category": _classify_category(title),
                        "source": "remotive",
                        "posted_at": j.get("publication_date", datetime.now(timezone.utc).isoformat()),
                    })
    except Exception as e:
        logger.warning(f"remotive fetch failed: {e}")
    return out


async def fetch_usajobs(min_salary: int = 100000) -> List[dict]:
    """USAJobs.gov federal jobs — requires free Authorization-Key. Skip if not configured."""
    if not USAJOBS_API_KEY:
        return []
    out = []
    keywords = "police OR firefighter OR investigator OR agent OR officer OR ranger OR marshal"
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(
                "https://data.usajobs.gov/api/search",
                params={
                    "Keyword": keywords,
                    "ResultsPerPage": 50,
                    "RemunerationMinimumAmount": min_salary,
                },
                headers={
                    "Host": "data.usajobs.gov",
                    "User-Agent": USAJOBS_USER_AGENT,
                    "Authorization-Key": USAJOBS_API_KEY,
                },
            )
            if r.status_code != 200:
                logger.warning(f"USAJobs returned {r.status_code}")
                return []
            items = r.json().get("SearchResult", {}).get("SearchResultItems", [])
            for it in items:
                d = it.get("MatchedObjectDescriptor", {})
                title = d.get("PositionTitle", "")
                if not _is_public_safety(title, d.get("UserArea", {}).get("Details", {}).get("MajorDuties", "")):
                    continue
                pay_range = (d.get("PositionRemuneration") or [{}])[0]
                try:
                    sal_min = int(float(pay_range.get("MinimumRange", min_salary)))
                    sal_max = int(float(pay_range.get("MaximumRange", min_salary + 30000)))
                except Exception:
                    sal_min, sal_max = min_salary, min_salary + 30000
                if sal_min < min_salary:
                    continue
                locs = d.get("PositionLocationDisplay") or "Multiple"
                desc = _strip_html(d.get("QualificationSummary", "") or d.get("UserArea", {}).get("Details", {}).get("JobSummary", ""))
                reqs_raw = d.get("UserArea", {}).get("Details", {}).get("Education", "")
                requirements = [s.strip() for s in re.split(r"[\n;\.]", _strip_html(reqs_raw)) if s.strip()][:6]
                out.append({
                    "id": f"usajobs-{d.get('PositionID', uuid.uuid4().hex[:8])}",
                    "title": title,
                    "agency": d.get("OrganizationName", "Federal Agency"),
                    "location": locs,
                    "salary_min": sal_min,
                    "salary_max": sal_max,
                    "description": desc[:1500],
                    "requirements": requirements,
                    "apply_url": d.get("PositionURI", "https://www.usajobs.gov"),
                    "category": _classify_category(title),
                    "source": "usajobs",
                    "posted_at": d.get("PublicationStartDate", datetime.now(timezone.utc).isoformat()),
                })
    except Exception as e:
        logger.warning(f"usajobs fetch failed: {e}")
    return out


async def fetch_adzuna(min_salary: int = 100000) -> List[dict]:
    """Adzuna jobs API — optional free key (1,000 calls/mo)."""
    if not (ADZUNA_APP_ID and ADZUNA_APP_KEY):
        return []
    out = []
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            for what in ["police", "firefighter", "law enforcement", "federal agent"]:
                r = await client.get(
                    "https://api.adzuna.com/v1/api/jobs/us/search/1",
                    params={
                        "app_id": ADZUNA_APP_ID,
                        "app_key": ADZUNA_APP_KEY,
                        "results_per_page": 25,
                        "what": what,
                        "salary_min": min_salary,
                        "content-type": "application/json",
                    },
                )
                if r.status_code != 200:
                    continue
                for j in r.json().get("results", []):
                    title = j.get("title", "")
                    desc = _strip_html(j.get("description", ""))
                    if not _is_public_safety(title, desc):
                        continue
                    sal_min = int(j.get("salary_min") or min_salary)
                    sal_max = int(j.get("salary_max") or sal_min + 25000)
                    out.append({
                        "id": f"adzuna-{j.get('id')}",
                        "title": title,
                        "agency": (j.get("company") or {}).get("display_name", "Employer"),
                        "location": (j.get("location") or {}).get("display_name", "USA"),
                        "salary_min": sal_min,
                        "salary_max": sal_max,
                        "description": desc[:1500],
                        "requirements": [],
                        "apply_url": j.get("redirect_url", ""),
                        "category": _classify_category(title),
                        "source": "adzuna",
                        "posted_at": j.get("created", datetime.now(timezone.utc).isoformat()),
                    })
    except Exception as e:
        logger.warning(f"adzuna fetch failed: {e}")
    return out


async def fetch_live_jobs(min_salary: int = 100000) -> List[dict]:
    """Aggregate live jobs from all configured free sources, dedupe, persist to DB."""
    results = await asyncio.gather(
        fetch_themuse_jobs(min_salary),
        fetch_remotive_jobs(min_salary),
        fetch_usajobs(min_salary),
        fetch_adzuna(min_salary),
        return_exceptions=True,
    )
    all_jobs: List[dict] = []
    for r in results:
        if isinstance(r, list):
            all_jobs.extend(r)
    # dedupe by apply_url + title
    seen = set()
    deduped = []
    for j in all_jobs:
        key = (j["title"].lower(), j.get("apply_url", ""))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(j)
    return deduped


@api_router.post("/jobs/refresh")
async def refresh_jobs(min_salary: int = 100000, user: dict = Depends(get_current_user)):
    """Crawl free job APIs and merge into MongoDB. Anyone authenticated can trigger."""
    fresh = await fetch_live_jobs(min_salary)
    inserted = 0
    now = datetime.now(timezone.utc).isoformat()
    for j in fresh:
        existing = await db.jobs.find_one({"id": j["id"]})
        if existing:
            continue
        doc = {**j, "created_at": now}
        await db.jobs.insert_one(doc)
        inserted += 1
    return {"fetched": len(fresh), "inserted": inserted, "sources": {
        "themuse": True,
        "remotive": True,
        "usajobs": bool(USAJOBS_API_KEY),
        "adzuna": bool(ADZUNA_APP_ID and ADZUNA_APP_KEY),
    }}


# ---------------------- AI JOB MATCHING ("FIND ME JOBS") ----------------------
class JobMatchOut(BaseModel):
    job: JobOut
    match_score: int  # 0-100
    reason: str


def _heuristic_match(profile: dict, job: dict) -> tuple[int, str]:
    """Cheap keyword-overlap score so we don't burn LLM tokens on every card."""
    skills = " ".join(profile.get("skills", [])).lower()
    certs = " ".join(profile.get("certifications", [])).lower()
    summary = (profile.get("summary") or "").lower()
    headline = (profile.get("headline") or "").lower()
    exp_text = " ".join(
        f"{e.get('title','')} {e.get('agency','')} {e.get('bullets','')}"
        for e in profile.get("experience", [])
    ).lower()
    candidate = " ".join([skills, certs, summary, headline, exp_text])
    job_text = (job.get("title", "") + " " + " ".join(job.get("requirements", [])) + " " + (job.get("description", "") or "")).lower()
    candidate_words = set(re.findall(r"[a-z0-9\-]{3,}", candidate))
    job_words = set(re.findall(r"[a-z0-9\-]{3,}", job_text))
    if not job_words:
        return 60, "Insufficient job data"
    overlap = candidate_words & job_words
    score = int(min(98, 50 + (len(overlap) / max(15, len(job_words) // 4)) * 50))
    matched = sorted(list(overlap))[:5]
    reason = "Matched: " + ", ".join(matched) if matched else "Adjacent field — transferable skills"
    return score, reason


@api_router.get("/matches", response_model=List[JobMatchOut])
async def matches(min_salary: int = 100000, user: dict = Depends(get_current_user)):
    """Return jobs ranked by match score for the current user (heuristic, free, fast)."""
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    cursor = db.jobs.find({"salary_min": {"$gte": min_salary}}, {"_id": 0}).sort("salary_max", -1)
    jobs = await cursor.to_list(500)
    out = []
    for j in jobs:
        score, reason = _heuristic_match(profile, j)
        out.append({"job": JobOut(**{k: v for k, v in j.items() if k in JobOut.model_fields}), "match_score": score, "reason": reason})
    out.sort(key=lambda x: x["match_score"], reverse=True)
    return out


@api_router.post("/jobs/find-me-jobs")
async def find_me_jobs(user: dict = Depends(get_current_user)):
    """One-tap: refresh live jobs THEN return ranked matches."""
    refresh = await fetch_live_jobs(100000)
    now = datetime.now(timezone.utc).isoformat()
    inserted = 0
    for j in refresh:
        if not await db.jobs.find_one({"id": j["id"]}):
            await db.jobs.insert_one({**j, "created_at": now})
            inserted += 1
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    cursor = db.jobs.find({"salary_min": {"$gte": 100000}}, {"_id": 0}).sort("salary_max", -1)
    jobs = await cursor.to_list(500)
    matches_list = []
    for j in jobs:
        score, reason = _heuristic_match(profile, j)
        matches_list.append({
            "job": {k: v for k, v in j.items() if k in JobOut.model_fields},
            "match_score": score,
            "reason": reason,
        })
    matches_list.sort(key=lambda x: x["match_score"], reverse=True)
    return {"refreshed": inserted, "matches": matches_list[:200]}


# ---------------------- EARLY ACCESS (LANDING PAGE) ----------------------
class EarlyAccessIn(BaseModel):
    email: EmailStr
    name: Optional[str] = ""
    role: Optional[str] = ""
    source: Optional[str] = "landing"


@api_router.post("/early-access")
async def early_access(payload: EarlyAccessIn):
    existing = await db.early_access.find_one({"email": payload.email.lower()})
    if existing:
        return {"already_registered": True, "position": existing.get("position", 0), "is_founder": existing.get("is_founder", False)}
    count = await db.early_access.count_documents({})
    is_founder = (count + 1) <= FOUNDER_LIMIT
    doc = {
        "id": str(uuid.uuid4()),
        "email": payload.email.lower(),
        "name": payload.name or "",
        "role": payload.role or "",
        "source": payload.source or "landing",
        "position": count + 1,
        "is_founder": is_founder,  # First FOUNDER_LIMIT signups = lifetime free Premium
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.early_access.insert_one(doc)
    # If this email already has an account, immediately grant lifetime premium + founder badge
    if is_founder:
        await db.users.update_one(
            {"email": payload.email.lower()},
            {"$set": {"is_premium": True, "is_founder": True, "founder_position": doc["position"]}},
        )
    return {
        "ok": True,
        "position": doc["position"],
        "is_founder": is_founder,
        "spots_left_for_founders": max(0, FOUNDER_LIMIT - doc["position"]),
    }


@api_router.get("/early-access/count")
async def early_access_count():
    count = await db.early_access.count_documents({})
    return {"signups": count, "founders_left": max(0, FOUNDER_LIMIT - count), "founder_total": FOUNDER_LIMIT}


# ---------------------- TRANSLATION (Spanish + future) ----------------------
SUPPORTED_LANGUAGES = {"en": "English", "es": "Spanish", "fr": "French", "tl": "Tagalog"}


class TranslateRequest(BaseModel):
    text: str
    target_language: str = "es"


@api_router.post("/translate")
async def translate_text(payload: TranslateRequest, user: dict = Depends(get_current_user)):
    if payload.target_language not in SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=400, detail="Unsupported language")
    if payload.target_language == "en" or not payload.text.strip():
        return {"translated": payload.text, "language": payload.target_language}
    target_name = SUPPORTED_LANGUAGES[payload.target_language]
    system = (
        f"You are a professional translator. Translate the provided text into {target_name}. "
        "Preserve any markdown formatting (headers, bold, lists). Output ONLY the translated text."
    )
    try:
        translated = await generate_with_gemini(system, payload.text, f"translate-{user['id']}-{payload.target_language}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Translation failed: {e}")
    return {"translated": translated.strip(), "language": payload.target_language}


class LanguagePref(BaseModel):
    language: str


@api_router.put("/auth/language")
async def set_language(payload: LanguagePref, user: dict = Depends(get_current_user)):
    if payload.language not in SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=400, detail="Unsupported language")
    await db.users.update_one({"id": user["id"]}, {"$set": {"language": payload.language}})
    return {"language": payload.language}


# ---------------------- CROSS-FIELD AI INSIGHTS (Adjacent Careers) ----------------------
ADJACENT_FIELDS = {
    "Law Enforcement": [
        ("Corporate Security Director", "Fortune-500 corp security teams pay $140-220K. Police experience is gold."),
        ("DoD Contractor / Federal Investigator", "Lockheed, Booz Allen, SAIC pay $130-210K for cleared LE veterans."),
        ("Insurance Fraud SIU Investigator", "$95-150K. Detective work without the shifts."),
        ("Loss Prevention Manager (Retail / Casino)", "$110-170K — applies surveillance and interview skills."),
        ("Court Bailiff / Federal Marshals Service", "$100-145K + federal bennies."),
        ("Cybersecurity Analyst (Public Sector)", "$110-180K with FedRAMP / CompTIA Security+."),
    ],
    "Federal Law Enforcement": [
        ("Intelligence Community Contractor (CIA / NGA / NSA support roles)", "$140-220K with TS/SCI clearance."),
        ("Counter-Terrorism Analyst (Booz Allen / Leidos)", "$130-200K — your federal experience pays off."),
        ("Aviation Security (FAMS / Federal Flight Deck Officer)", "$110-160K, federal LE retirement."),
    ],
    "Fire / EMS": [
        ("Fire Inspector / Code Compliance", "$105-150K with NFPA certs. No more 24-hour shifts."),
        ("Fire Protection Engineer", "$120-180K — BS in engineering accelerates this."),
        ("Industrial Safety Officer (Oil & Gas)", "$130-220K; field safety lead roles."),
        ("Hospital EMS Coordinator", "$115-160K; EMS ops with stable hours."),
    ],
    "Corrections": [
        ("Federal BOP Special Investigations", "$110-160K, federal LE retirement after 20."),
        ("DSS / Probation Supervisor", "$95-140K + state pension."),
        ("Security Operations Center (SOC) Manager", "$120-180K — corrections supervisors fit well."),
    ],
}


class AdjacentRequest(BaseModel):
    use_llm: bool = False  # if True, generate fresh AI insights via Gemini


@api_router.post("/insights/adjacent")
async def adjacent_careers(payload: AdjacentRequest, user: dict = Depends(get_current_user)):
    """Return curated adjacent-career suggestions for the user. Optionally generate fresh AI insights."""
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}

    # Determine primary track from headline / experience
    headline = (profile.get("headline") or "").lower()
    exp_text = " ".join(f"{e.get('title','')} {e.get('agency','')}" for e in profile.get("experience", [])).lower()
    text = headline + " " + exp_text
    if any(k in text for k in ["fbi", "dea", "atf", "secret service", "tsa", "marshal", "federal"]):
        track = "Federal Law Enforcement"
    elif any(k in text for k in ["fire", "ems", "paramedic", "emt"]):
        track = "Fire / EMS"
    elif any(k in text for k in ["correction", "warden", "prison"]):
        track = "Corrections"
    else:
        track = "Law Enforcement"

    suggestions = [{"title": t, "why": w} for t, w in ADJACENT_FIELDS.get(track, ADJACENT_FIELDS["Law Enforcement"])]

    if payload.use_llm and (profile.get("skills") or profile.get("experience")):
        try:
            system = (
                "You are a career coach for public safety professionals transitioning to private sector. "
                "Suggest 5 concrete adjacent careers with realistic salary ranges and why they fit. "
                "Output JSON array: [{\"title\": str, \"salary_range\": str, \"why\": str}, ...]"
            )
            prompt = (
                f"Candidate headline: {profile.get('headline','')}\n"
                f"Skills: {', '.join(profile.get('skills', []))}\n"
                f"Certs: {', '.join(profile.get('certifications', []))}\n"
                f"Experience: {profile.get('experience', [])}\n"
                f"Primary track detected: {track}.\n"
                f"Suggest adjacent civilian careers paying $100K+. Return JSON only."
            )
            raw = await generate_with_gemini(system, prompt, f"adjacent-{user['id']}")
            import json as _json
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
            llm_list = _json.loads(cleaned)
            if isinstance(llm_list, list):
                return {"track": track, "suggestions": suggestions, "ai_suggestions": llm_list}
        except Exception as e:
            logger.warning(f"adjacent LLM failed: {e}")
    return {"track": track, "suggestions": suggestions, "ai_suggestions": []}


# ---------------------- B2B AGENCY DASHBOARD ----------------------
class AgencyJobCreate(BaseModel):
    title: str
    location: str
    salary_min: int
    salary_max: int
    description: str
    requirements: List[str] = []
    apply_url: str = ""
    category: str = "Law Enforcement"


@api_router.post("/agency/jobs")
async def agency_post_job(payload: AgencyJobCreate, user: dict = Depends(get_current_user)):
    """Recruiters / Agency admins can post jobs. Admin gets full access."""
    if not (user.get("is_admin") or user.get("is_recruiter")):
        raise HTTPException(status_code=403, detail="Recruiter / agency access required")
    job_id = f"agency-{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc).isoformat()
    job = {
        "id": job_id,
        "title": payload.title,
        "agency": user.get("agency_name") or user.get("full_name", "Recruiter"),
        "location": payload.location,
        "salary_min": payload.salary_min,
        "salary_max": payload.salary_max,
        "description": payload.description,
        "requirements": payload.requirements,
        "apply_url": payload.apply_url or f"mailto:{user['email']}",
        "category": payload.category,
        "posted_at": now,
        "created_at": now,
        "source": "agency",
        "posted_by_user_id": user["id"],
    }
    await db.jobs.insert_one(job)
    return JobOut(**{k: v for k, v in job.items() if k in JobOut.model_fields})


@api_router.get("/agency/applicants")
async def agency_applicants(user: dict = Depends(get_current_user)):
    """List candidates who tailored a resume against any of MY (agency) posted jobs."""
    if not (user.get("is_admin") or user.get("is_recruiter")):
        raise HTTPException(status_code=403, detail="Recruiter / agency access required")
    my_job_ids = []
    if user.get("is_admin"):
        cursor = db.jobs.find({}, {"_id": 0, "id": 1})
    else:
        cursor = db.jobs.find({"posted_by_user_id": user["id"]}, {"_id": 0, "id": 1})
    async for j in cursor:
        my_job_ids.append(j["id"])
    if not my_job_ids:
        return {"applicants": [], "jobs_posted": 0}
    gens_cursor = db.generated_docs.find(
        {"job_id": {"$in": my_job_ids}, "type": "resume"},
        {"_id": 0, "user_id": 1, "job_id": 1, "title": 1, "ats_score": 1, "created_at": 1},
    )
    by_user: dict = {}
    async for g in gens_cursor:
        uid = g["user_id"]
        by_user.setdefault(uid, []).append(g)
    applicants = []
    for uid, gens in by_user.items():
        u = await db.users.find_one({"id": uid}, {"_id": 0, "email": 1, "full_name": 1})
        p = await db.profiles.find_one({"user_id": uid}, {"_id": 0}) or {}
        applicants.append({
            "user_id": uid,
            "email": u.get("email") if u else "",
            "full_name": u.get("full_name") if u else "",
            "headline": p.get("headline", ""),
            "skills": p.get("skills", [])[:8],
            "certifications": p.get("certifications", [])[:5],
            "tailored_resumes": gens,
        })
    return {"applicants": applicants, "jobs_posted": len(my_job_ids)}


@api_router.get("/agency/early-access")
async def agency_early_access(user: dict = Depends(get_current_user)):
    """Admin only: full early-access waitlist export-ready."""
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    cursor = db.early_access.find({}, {"_id": 0}).sort("position", 1)
    rows = await cursor.to_list(10000)
    return {"count": len(rows), "rows": rows}


@api_router.get("/agency/early-access.csv")
async def agency_early_access_csv(user: dict = Depends(get_current_user)):
    """Admin only: CSV download of waitlist."""
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    cursor = db.early_access.find({}, {"_id": 0}).sort("position", 1)
    rows = await cursor.to_list(10000)
    out = ["position,email,name,role,is_founder,source,created_at"]
    for r in rows:
        out.append(",".join([
            str(r.get("position", "")),
            r.get("email", "").replace(",", ";"),
            (r.get("name") or "").replace(",", ";"),
            (r.get("role") or "").replace(",", ";"),
            "yes" if r.get("is_founder") else "no",
            r.get("source", ""),
            r.get("created_at", ""),
        ]))
    csv_text = "\n".join(out)
    return HTMLResponse(content=csv_text, media_type="text/csv")


class RecruiterPromote(BaseModel):
    email: EmailStr
    agency_name: Optional[str] = ""


@api_router.post("/agency/promote")
async def promote_recruiter(payload: RecruiterPromote, user: dict = Depends(get_current_user)):
    """Admin promotes a user to recruiter (agency dashboard access)."""
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    res = await db.users.update_one(
        {"email": payload.email.lower()},
        {"$set": {"is_recruiter": True, "agency_name": payload.agency_name or "Agency"}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"promoted": True, "email": payload.email.lower()}


class FounderGrant(BaseModel):
    email: EmailStr
    position: Optional[int] = None  # if None, assigned automatically


@api_router.post("/agency/grant-founder")
async def grant_founder(payload: FounderGrant, user: dict = Depends(get_current_user)):
    """Admin manually grants lifetime Premium + Founder badge to any user."""
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    target = await db.users.find_one({"email": payload.email.lower()})
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    pos = payload.position
    if pos is None:
        # find next available founder position
        existing = await db.users.count_documents({"is_founder": True, "is_admin": {"$ne": True}})
        pos = existing + 1
    await db.users.update_one(
        {"email": payload.email.lower()},
        {"$set": {"is_premium": True, "is_founder": True, "founder_position": pos}},
    )
    return {"granted": True, "email": payload.email.lower(), "founder_position": pos}


@api_router.post("/agency/revoke-founder")
async def revoke_founder(payload: FounderGrant, user: dict = Depends(get_current_user)):
    """Admin removes founder badge + premium (premium downgrade only — does not refund)."""
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    res = await db.users.update_one(
        {"email": payload.email.lower()},
        {"$set": {"is_premium": False, "is_founder": False, "founder_position": None}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"revoked": True, "email": payload.email.lower()}


@api_router.get("/agency/founders")
async def list_founders(user: dict = Depends(get_current_user)):
    """Admin: list everyone with founder badge."""
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    cursor = db.users.find(
        {"is_founder": True},
        {"_id": 0, "email": 1, "full_name": 1, "founder_position": 1, "created_at": 1, "is_premium": 1},
    ).sort("founder_position", 1)
    rows = await cursor.to_list(500)
    return {"count": len(rows), "founders": rows}


# ---------------------- PUSH NOTIFICATIONS ----------------------
class PushTokenIn(BaseModel):
    expo_push_token: str
    platform: Optional[str] = "unknown"


@api_router.post("/notifications/register")
async def register_push_token(payload: PushTokenIn, user: dict = Depends(get_current_user)):
    """Save the user's Expo push token for daily digest notifications."""
    await db.users.update_one(
        {"id": user["id"]},
        {"$set": {
            "expo_push_token": payload.expo_push_token,
            "push_platform": payload.platform,
            "push_registered_at": datetime.now(timezone.utc).isoformat(),
        }},
    )
    return {"registered": True}


@api_router.delete("/notifications/register")
async def unregister_push_token(user: dict = Depends(get_current_user)):
    await db.users.update_one(
        {"id": user["id"]},
        {"$unset": {"expo_push_token": "", "push_platform": "", "push_registered_at": ""}},
    )
    return {"unregistered": True}


async def _send_expo_push(token: str, title: str, body: str, data: dict | None = None) -> bool:
    """Send a single push via Expo's free push service. No setup, no SDK."""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(
                "https://exp.host/--/api/v2/push/send",
                json={"to": token, "title": title, "body": body, "data": data or {}, "sound": "default"},
                headers={"Accept": "application/json", "Content-Type": "application/json"},
            )
            return r.status_code == 200
    except Exception as e:
        logger.warning(f"expo push failed: {e}")
        return False


@api_router.post("/notifications/test")
async def send_test_notification(user: dict = Depends(get_current_user)):
    token = user.get("expo_push_token")
    if not token:
        raise HTTPException(status_code=400, detail="No push token registered")
    ok = await _send_expo_push(
        token,
        "Shield To Suit ⚡",
        "Test notification from your job-finder. You're set up!",
        {"screen": "/(tabs)/jobs"},
    )
    return {"sent": ok}


@api_router.post("/notifications/daily-digest")
async def daily_digest(user: dict = Depends(get_current_user)):
    """Admin/cron: notify each opted-in user about their top 3 new matches."""
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    sent = 0
    cursor = db.users.find({"expo_push_token": {"$exists": True, "$ne": ""}}, {"_id": 0})
    async for u in cursor:
        profile = await db.profiles.find_one({"user_id": u["id"]}, {"_id": 0}) or {}
        jobs_cursor = db.jobs.find({"salary_min": {"$gte": 100000}}, {"_id": 0}).sort("created_at", -1).limit(50)
        jobs = await jobs_cursor.to_list(50)
        scored = []
        for j in jobs:
            s, _ = _heuristic_match(profile, j)
            scored.append((s, j))
        scored.sort(reverse=True, key=lambda x: x[0])
        top = scored[:3]
        if not top:
            continue
        title = "🛡️ 3 new $100K+ jobs for you"
        body = " • ".join(f"{j['title']} ({s}%)" for s, j in top)[:140]
        ok = await _send_expo_push(u["expo_push_token"], title, body, {"screen": "/(tabs)/jobs"})
        if ok:
            sent += 1
    return {"sent": sent}





# ---------------------- JOB ALERTS / SAVED SEARCHES ----------------------
class JobAlertIn(BaseModel):
    name: str
    keywords: Optional[str] = ""
    location: Optional[str] = ""
    min_salary: Optional[int] = 100000
    category: Optional[str] = ""  # e.g., "Federal Law Enforcement", "Fire / EMS", or empty
    notify_enabled: bool = True


@api_router.post("/alerts")
async def create_alert(payload: JobAlertIn, user: dict = Depends(get_current_user)):
    alert_id = str(uuid.uuid4())
    doc = {
        "id": alert_id,
        "user_id": user["id"],
        "name": payload.name.strip()[:80] or "Untitled alert",
        "keywords": (payload.keywords or "").strip().lower()[:200],
        "location": (payload.location or "").strip().lower()[:80],
        "min_salary": max(0, int(payload.min_salary or 0)),
        "category": (payload.category or "").strip(),
        "notify_enabled": bool(payload.notify_enabled),
        "last_seen_job_ids": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.job_alerts.insert_one(doc)
    return {k: v for k, v in doc.items() if k != "_id"}


@api_router.get("/alerts")
async def list_alerts(user: dict = Depends(get_current_user)):
    cursor = db.job_alerts.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1)
    alerts = await cursor.to_list(50)
    # Add a count of new matches since last seen
    enriched = []
    for a in alerts:
        matches = await _alert_matching_jobs(a)
        new_ids = [j["id"] for j in matches if j["id"] not in a.get("last_seen_job_ids", [])]
        enriched.append({**a, "match_count": len(matches), "new_count": len(new_ids)})
    return enriched


@api_router.delete("/alerts/{alert_id}")
async def delete_alert(alert_id: str, user: dict = Depends(get_current_user)):
    res = await db.job_alerts.delete_one({"id": alert_id, "user_id": user["id"]})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"deleted": True}


@api_router.put("/alerts/{alert_id}")
async def update_alert(alert_id: str, payload: JobAlertIn, user: dict = Depends(get_current_user)):
    res = await db.job_alerts.update_one(
        {"id": alert_id, "user_id": user["id"]},
        {"$set": {
            "name": payload.name.strip()[:80] or "Untitled alert",
            "keywords": (payload.keywords or "").strip().lower()[:200],
            "location": (payload.location or "").strip().lower()[:80],
            "min_salary": max(0, int(payload.min_salary or 0)),
            "category": (payload.category or "").strip(),
            "notify_enabled": bool(payload.notify_enabled),
        }},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"updated": True}


async def _alert_matching_jobs(alert: dict) -> list[dict]:
    """Return jobs that match the alert's filters."""
    query: dict = {"salary_min": {"$gte": int(alert.get("min_salary", 100000))}}
    if alert.get("category"):
        query["category"] = alert["category"]
    cursor = db.jobs.find(query, {"_id": 0}).sort("created_at", -1).limit(200)
    jobs = await cursor.to_list(200)
    out = []
    kws = [k.strip() for k in (alert.get("keywords") or "").split(",") if k.strip()]
    loc = (alert.get("location") or "").strip().lower()
    for j in jobs:
        text = (j.get("title", "") + " " + " ".join(j.get("requirements", [])) + " " + (j.get("description", "") or "") + " " + j.get("agency", "")).lower()
        if kws and not any(k in text for k in kws):
            continue
        if loc and loc not in (j.get("location", "") or "").lower():
            continue
        out.append(j)
    return out


@api_router.get("/alerts/{alert_id}/matches")
async def alert_matches(alert_id: str, user: dict = Depends(get_current_user)):
    alert = await db.job_alerts.find_one({"id": alert_id, "user_id": user["id"]}, {"_id": 0})
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    jobs = await _alert_matching_jobs(alert)
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    matches = []
    for j in jobs:
        s, reason = _heuristic_match(profile, j)
        matches.append({"job": {k: v for k, v in j.items() if k in JobOut.model_fields}, "match_score": s, "reason": reason})
    matches.sort(key=lambda x: x["match_score"], reverse=True)
    # Mark new ones
    last_seen = set(alert.get("last_seen_job_ids", []))
    for m in matches:
        m["is_new"] = m["job"]["id"] not in last_seen
    return {"alert": alert, "matches": matches}


@api_router.post("/alerts/{alert_id}/mark-seen")
async def mark_alert_seen(alert_id: str, user: dict = Depends(get_current_user)):
    alert = await db.job_alerts.find_one({"id": alert_id, "user_id": user["id"]}, {"_id": 0})
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    jobs = await _alert_matching_jobs(alert)
    await db.job_alerts.update_one(
        {"id": alert_id, "user_id": user["id"]},
        {"$set": {"last_seen_job_ids": [j["id"] for j in jobs[:200]]}},
    )
    return {"ok": True}


# ---------------------- COMPARE JOBS SIDE-BY-SIDE ----------------------
class JobCompareIn(BaseModel):
    job_ids: List[str]


@api_router.post("/jobs/compare")
async def compare_jobs(payload: JobCompareIn, user: dict = Depends(get_current_user)):
    if len(payload.job_ids) < 2 or len(payload.job_ids) > 4:
        raise HTTPException(status_code=400, detail="Pick 2 to 4 jobs to compare")
    jobs = []
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    for jid in payload.job_ids:
        j = await db.jobs.find_one({"id": jid}, {"_id": 0})
        if not j:
            continue
        score, reason = _heuristic_match(profile, j)
        jobs.append({
            "id": j["id"],
            "title": j.get("title", ""),
            "agency": j.get("agency", ""),
            "location": j.get("location", ""),
            "category": j.get("category", ""),
            "salary_min": j.get("salary_min", 0),
            "salary_max": j.get("salary_max", 0),
            "salary_mid": (j.get("salary_min", 0) + j.get("salary_max", 0)) // 2,
            "requirements": j.get("requirements", [])[:8],
            "apply_url": j.get("apply_url", ""),
            "description_preview": (j.get("description", "") or "")[:300],
            "match_score": score,
            "match_reason": reason,
        })
    if len(jobs) < 2:
        raise HTTPException(status_code=404, detail="Could not find 2 valid jobs to compare")
    # Build a winner-per-row table
    rows = [
        {"label": "Match Score", "key": "match_score", "winner_idx": max(range(len(jobs)), key=lambda i: jobs[i]["match_score"])},
        {"label": "Salary Mid-point", "key": "salary_mid", "winner_idx": max(range(len(jobs)), key=lambda i: jobs[i]["salary_mid"])},
        {"label": "Salary Max", "key": "salary_max", "winner_idx": max(range(len(jobs)), key=lambda i: jobs[i]["salary_max"])},
    ]
    return {"jobs": jobs, "rows": rows}


# ---------------------- MOCK INTERVIEW PRACTICE (Gemini-powered) ----------------------
class InterviewStartRequest(BaseModel):
    role: str = "Police Officer"  # e.g., "Sergeant", "Detective", "Federal Agent", "Firefighter"
    job_id: Optional[str] = None
    difficulty: str = "medium"  # easy / medium / hard


class InterviewAnswerRequest(BaseModel):
    session_id: str
    question: str
    answer: str


@api_router.post("/interview/start")
async def interview_start(payload: InterviewStartRequest, user: dict = Depends(get_current_user)):
    """Generate 5 role-specific interview questions tailored to the user's profile and target role."""
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    job_context = ""
    if payload.job_id:
        job = await db.jobs.find_one({"id": payload.job_id}, {"_id": 0})
        if job:
            job_context = f"Target role: {job.get('title','')} at {job.get('agency','')}\nRequirements: {', '.join(job.get('requirements', []))}\n"

    system = (
        "You are a senior public-safety hiring panel interviewer (police, fire, EMS, federal). "
        "Generate exactly 5 oral-board interview questions that match the role and difficulty. "
        "Mix scenario, behavioral, and technical questions. Cops respond well to direct, no-fluff questions. "
        f"Difficulty: {payload.difficulty}. "
        "Output JSON ONLY: {\"questions\": [{\"q\": str, \"category\": str, \"tip\": str}], \"intro\": str}"
    )
    prompt = f"""{job_context}
Candidate background: {profile.get('headline','—')} · {len(profile.get('experience', []))} prior roles.
Skills: {', '.join(profile.get('skills', [])[:10]) or 'unspecified'}
Target role: {payload.role}

Generate 5 questions for the oral board panel. Return JSON only."""
    try:
        raw = await generate_with_gemini(system, prompt, f"interview-start-{user['id']}-{uuid.uuid4().hex[:6]}")
        import json as _json
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
        parsed = _json.loads(cleaned)
    except Exception as e:
        logger.warning(f"interview start failed: {e}")
        raise HTTPException(status_code=500, detail="Couldn't generate questions — try again")

    session_id = str(uuid.uuid4())
    await db.interviews.insert_one({
        "id": session_id,
        "user_id": user["id"],
        "role": payload.role,
        "difficulty": payload.difficulty,
        "questions": parsed.get("questions", []),
        "answers": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    return {"session_id": session_id, "intro": parsed.get("intro", ""), "questions": parsed.get("questions", [])}


@api_router.post("/interview/grade")
async def interview_grade(payload: InterviewAnswerRequest, user: dict = Depends(get_current_user)):
    """Grade a single answer with specific actionable feedback."""
    if len(payload.answer.strip()) < 20:
        raise HTTPException(status_code=400, detail="Give a fuller answer (at least 20 chars).")
    system = (
        "You are an oral-board interviewer for U.S. public safety. Grade the candidate's answer to the given question. "
        "Be specific, actionable. NO vague advice. "
        "Output JSON ONLY: {\"score\": 0-100, \"strengths\": [str], \"improvements\": [str], \"model_answer\": str}"
    )
    prompt = f"Question: {payload.question}\n\nCandidate's answer:\n{payload.answer}\n\nGrade it. Return JSON only."
    try:
        raw = await generate_with_gemini(system, prompt, f"interview-grade-{user['id']}-{uuid.uuid4().hex[:6]}")
        import json as _json
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
        parsed = _json.loads(cleaned)
    except Exception as e:
        logger.warning(f"interview grade failed: {e}")
        raise HTTPException(status_code=500, detail="Grading failed — try again")
    await db.interviews.update_one(
        {"id": payload.session_id, "user_id": user["id"]},
        {"$push": {"answers": {"question": payload.question, "answer": payload.answer, "grade": parsed, "at": datetime.now(timezone.utc).isoformat()}}},
    )
    return parsed


@api_router.get("/interview/sessions")
async def list_interview_sessions(user: dict = Depends(get_current_user)):
    cursor = db.interviews.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).limit(20)
    return await cursor.to_list(20)


# ---------------------- REFERRAL SYSTEM ----------------------
@api_router.get("/referral/code")
async def get_referral_code(user: dict = Depends(get_current_user)):
    """Get (or create) the user's unique referral code. Share link: PUBLIC_APP_URL/?ref=CODE"""
    code = user.get("referral_code")
    if not code:
        code = (user["email"].split("@")[0][:6] + uuid.uuid4().hex[:4]).lower().replace(".", "")
        await db.users.update_one({"id": user["id"]}, {"$set": {"referral_code": code}})
    base = PUBLIC_APP_URL or "https://shieldtosuit.app"
    referrals = await db.users.count_documents({"referred_by": code})
    rewards_unlocked = []
    if referrals >= 3 and not user.get("is_founder"):
        # Auto-grant founder for 3+ referrals (one-time reward)
        await db.users.update_one(
            {"id": user["id"], "is_founder": {"$ne": True}},
            {"$set": {"is_premium": True, "is_founder": True, "founder_position": (await db.users.count_documents({"is_founder": True})) + 1}},
        )
        rewards_unlocked.append("founder_badge_3_refs")
    if referrals >= 5:
        rewards_unlocked.append("free_premium_year")
    if referrals >= 10:
        rewards_unlocked.append("custom_recruiter_badge")
    return {
        "code": code,
        "share_url": f"{base}/?ref={code}",
        "share_text": f"Hey, I started using Shield To Suit — it's an AI job-finder built for cops, firefighters, EMS. $100K+ jobs only. Sign up with my link to get founder Premium FREE for life: {base}/?ref={code}",
        "referrals": referrals,
        "next_reward_at": 3 if referrals < 3 else (5 if referrals < 5 else (10 if referrals < 10 else None)),
        "rewards_unlocked": rewards_unlocked,
    }


@api_router.get("/referral/leaderboard")
async def referral_leaderboard():
    """Public mini-leaderboard — first names only."""
    pipeline = [
        {"$match": {"referral_code": {"$exists": True, "$ne": ""}}},
        {"$lookup": {"from": "users", "localField": "referral_code", "foreignField": "referred_by", "as": "refs"}},
        {"$project": {"_id": 0, "first_name": {"$arrayElemAt": [{"$split": ["$full_name", " "]}, 0]}, "ref_count": {"$size": "$refs"}}},
        {"$sort": {"ref_count": -1}},
        {"$limit": 10},
    ]
    rows = await db.users.aggregate(pipeline).to_list(10)
    return [r for r in rows if r.get("ref_count", 0) > 0]


# Capture referral code on signup — patch the existing signup flow
class ReferralIn(BaseModel):
    code: str


@api_router.post("/auth/apply-referral")
async def apply_referral(payload: ReferralIn, user: dict = Depends(get_current_user)):
    if user.get("referred_by"):
        return {"already_set": True, "code": user["referred_by"]}
    referrer = await db.users.find_one({"referral_code": payload.code.lower().strip()})
    if not referrer:
        raise HTTPException(status_code=404, detail="Invalid referral code")
    if referrer["id"] == user["id"]:
        raise HTTPException(status_code=400, detail="You can't refer yourself")
    await db.users.update_one({"id": user["id"]}, {"$set": {"referred_by": payload.code.lower().strip()}})
    return {"applied": True, "referrer": referrer.get("full_name", "")}






# ---------------------- EMAIL DIGEST (FREE — works with any SMTP host) ----------------------
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

SMTP_HOST = os.environ.get("SMTP_HOST", "").strip()
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587") or 587)
SMTP_USER = os.environ.get("SMTP_USER", "").strip()
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "").strip()
FROM_EMAIL = os.environ.get("FROM_EMAIL", "").strip() or SMTP_USER
FROM_NAME = os.environ.get("FROM_NAME", "Shield To Suit").strip()
PUBLIC_APP_URL = os.environ.get("PUBLIC_APP_URL", "").strip()

EMAIL_ENABLED = bool(SMTP_HOST and SMTP_USER and SMTP_PASSWORD and FROM_EMAIL)


def _send_smtp_email(to_email: str, subject: str, html_body: str, text_body: str) -> bool:
    if not EMAIL_ENABLED:
        return False
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"{FROM_NAME} <{FROM_EMAIL}>"
    msg["To"] = to_email
    msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))
    try:
        if SMTP_PORT == 465:
            with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15) as s:
                s.login(SMTP_USER, SMTP_PASSWORD)
                s.send_message(msg)
        else:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as s:
                s.starttls()
                s.login(SMTP_USER, SMTP_PASSWORD)
                s.send_message(msg)
        return True
    except Exception as e:
        logger.warning(f"SMTP send to {to_email} failed: {e}")
        return False


def _digest_html(user: dict, matches: list[dict]) -> str:
    base = PUBLIC_APP_URL or "https://shieldtosuit.app"
    rows = ""
    for m in matches:
        j = m["job"]
        sal = f"${j.get('salary_min',0)//1000}K – ${j.get('salary_max',0)//1000}K"
        score = m.get("match_score", 0)
        score_color = "#10B981" if score >= 80 else ("#F59E0B" if score >= 65 else "#9CA3AF")
        rows += f"""
        <tr><td style="padding:14px 0;border-bottom:1px solid #1f2433;">
          <table width="100%" cellpadding="0" cellspacing="0"><tr>
            <td>
              <div style="font-size:16px;font-weight:800;color:#fff;">{j.get('title','')}</div>
              <div style="font-size:13px;color:#9CA3AF;margin-top:2px;">{j.get('agency','')} · {j.get('location','')}</div>
              <div style="font-size:14px;font-weight:700;color:#60a5fa;margin-top:6px;">{sal}</div>
            </td>
            <td align="right" valign="top" width="60">
              <span style="display:inline-block;background:{score_color};color:#fff;padding:6px 10px;border-radius:100px;font-size:12px;font-weight:900;">{score}%</span>
            </td>
          </tr></table>
        </td></tr>
        """
    name = (user.get("full_name") or "Officer").split(" ")[0]
    return f"""<!DOCTYPE html>
<html><body style="margin:0;padding:0;background:#050810;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:#F3F4F6;">
  <div style="max-width:560px;margin:0 auto;padding:24px;">
    <div style="text-align:center;padding:24px 0;">
      <img src="{base}/static/logo.png" width="64" height="64" alt="Shield To Suit"
           style="border-radius:14px;box-shadow:0 0 0 1px rgba(96,165,250,0.25);" />
      <div style="font-size:14px;font-weight:900;letter-spacing:2px;margin-top:12px;color:#fff;">
        SHIELD TO <span style="color:#60a5fa;">SUIT</span>
      </div>
    </div>
    <div style="background:#11151f;border:1px solid #20263a;border-radius:16px;padding:24px;">
      <div style="font-size:11px;letter-spacing:1.5px;font-weight:900;color:#60a5fa;">YOUR WEEKLY DIGEST</div>
      <h1 style="font-size:22px;margin:8px 0 4px;color:#fff;">{name}, here are your top {len(matches)} matches this week.</h1>
      <p style="font-size:14px;color:#9CA3AF;margin:0 0 18px;">All $100K+ public-safety jobs, ranked against your profile.</p>
      <table width="100%" cellpadding="0" cellspacing="0">{rows}</table>
      <a href="{base}" style="display:block;text-align:center;background:#2563EB;color:#fff;text-decoration:none;
         font-weight:900;letter-spacing:1.5px;padding:14px;border-radius:12px;margin-top:20px;font-size:13px;">
        OPEN THE APP →
      </a>
    </div>
    <div style="text-align:center;color:#6B7280;font-size:11px;padding:24px 0;">
      You're getting this because you opted into Shield To Suit's weekly job digest.<br/>
      <a href="{base}/(tabs)/profile" style="color:#60a5fa;">Update preferences</a> ·
      <a href="{base}/api/email/unsubscribe?u={user.get('id','')}" style="color:#60a5fa;">Unsubscribe</a>
    </div>
  </div>
</body></html>"""


def _digest_text(user: dict, matches: list[dict]) -> str:
    name = (user.get("full_name") or "Officer").split(" ")[0]
    lines = [f"Hey {name},", "", f"Your top {len(matches)} $100K+ matches this week:", ""]
    for m in matches:
        j = m["job"]
        lines.append(f"  • [{m['match_score']}%] {j.get('title','')} — {j.get('agency','')} ({j.get('location','')})")
        lines.append(f"    ${j.get('salary_min',0)//1000}K – ${j.get('salary_max',0)//1000}K")
        lines.append("")
    base = PUBLIC_APP_URL or "https://shieldtosuit.app"
    lines.append(f"Open the app: {base}")
    lines.append("")
    lines.append(f"Manage email preferences: {base}/api/email/unsubscribe?u={user.get('id','')}")
    return "\n".join(lines)


class EmailPrefsIn(BaseModel):
    email_digest_opt_in: bool


@api_router.put("/auth/email-prefs")
async def set_email_prefs(payload: EmailPrefsIn, user: dict = Depends(get_current_user)):
    await db.users.update_one(
        {"id": user["id"]},
        {"$set": {"email_digest_opt_in": payload.email_digest_opt_in}},
    )
    return {"email_digest_opt_in": payload.email_digest_opt_in}


@api_router.get("/email/status")
async def email_status(user: dict = Depends(get_current_user)):
    return {
        "smtp_configured": EMAIL_ENABLED,
        "from_email": FROM_EMAIL if EMAIL_ENABLED else None,
        "from_name": FROM_NAME if EMAIL_ENABLED else None,
    }


@api_router.post("/email/test")
async def email_test(user: dict = Depends(get_current_user)):
    """Admin: send a sample weekly digest to your own inbox."""
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    if not EMAIL_ENABLED:
        raise HTTPException(status_code=503, detail="SMTP not configured. Set SMTP_HOST/USER/PASSWORD/FROM_EMAIL in backend/.env")
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    jobs_cursor = db.jobs.find({"salary_min": {"$gte": 100000}}, {"_id": 0}).limit(20)
    jobs = await jobs_cursor.to_list(20)
    matches = []
    for j in jobs:
        s, _ = _heuristic_match(profile, j)
        matches.append({"job": j, "match_score": s})
    matches.sort(key=lambda x: x["match_score"], reverse=True)
    matches = matches[:3]
    if not matches:
        raise HTTPException(status_code=400, detail="No jobs in DB")
    ok = _send_smtp_email(
        user["email"],
        f"Test digest · {len(matches)} new $100K+ matches for you",
        _digest_html(user, matches),
        _digest_text(user, matches),
    )
    if not ok:
        raise HTTPException(status_code=500, detail="SMTP send failed — check backend logs")
    return {"sent": True, "to": user["email"]}


@api_router.get("/email/preview", response_class=HTMLResponse)
async def email_preview(user: dict = Depends(get_current_user)):
    """Admin: preview the digest in the browser."""
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    profile = await db.profiles.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    jobs_cursor = db.jobs.find({"salary_min": {"$gte": 100000}}, {"_id": 0}).limit(20)
    jobs = await jobs_cursor.to_list(20)
    matches = []
    for j in jobs:
        s, _ = _heuristic_match(profile, j)
        matches.append({"job": j, "match_score": s})
    matches.sort(key=lambda x: x["match_score"], reverse=True)
    matches = matches[:3]
    return HTMLResponse(_digest_html(user, matches or [{"job": {"title": "Sample Job", "agency": "Sample Agency", "location": "—", "salary_min": 100000, "salary_max": 150000}, "match_score": 88}]))


@api_router.post("/email/digest")
async def send_weekly_digest(user: dict = Depends(get_current_user)):
    """Admin: blast weekly digest to all opted-in users."""
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin only")
    if not EMAIL_ENABLED:
        raise HTTPException(status_code=503, detail="SMTP not configured")
    sent = 0
    skipped = 0
    failed = 0
    cursor = db.users.find(
        {"email_digest_opt_in": {"$ne": False}, "email": {"$exists": True}},
        {"_id": 0},
    )
    async for u in cursor:
        profile = await db.profiles.find_one({"user_id": u["id"]}, {"_id": 0}) or {}
        recent_cursor = db.jobs.find(
            {"salary_min": {"$gte": 100000}}, {"_id": 0},
        ).sort("created_at", -1).limit(50)
        jobs = await recent_cursor.to_list(50)
        scored = []
        for j in jobs:
            s, _ = _heuristic_match(profile, j)
            scored.append({"job": j, "match_score": s})
        scored.sort(key=lambda x: x["match_score"], reverse=True)
        top = scored[:3]
        if not top:
            skipped += 1
            continue
        subject = f"🛡️ {top[0]['match_score']}% match — {top[0]['job']['title']} + {len(top)-1} more"
        if _send_smtp_email(u["email"], subject, _digest_html(u, top), _digest_text(u, top)):
            sent += 1
        else:
            failed += 1
    return {"sent": sent, "skipped": skipped, "failed": failed}


@app.get("/api/email/unsubscribe", response_class=HTMLResponse)
async def email_unsubscribe(u: str = ""):
    """Public unsubscribe link — no auth needed."""
    if u:
        await db.users.update_one({"id": u}, {"$set": {"email_digest_opt_in": False}})
    return HTMLResponse("""
    <html><body style="font-family:sans-serif;background:#050810;color:#fff;padding:60px;text-align:center;">
      <h1>You're unsubscribed.</h1>
      <p style="color:#9CA3AF;">No more weekly digests. Re-enable anytime in your Shield To Suit profile.</p>
    </body></html>
    """)



SEED_JOBS = [
    {
        "title": "U.S. Secret Service Special Agent",
        "agency": "United States Secret Service",
        "location": "Washington, DC + nationwide field offices",
        "salary_min": 102000, "salary_max": 148000,
        "description": "Investigate financial crimes (counterfeit, fraud, cyber) and provide protective operations for the President, Vice President, foreign heads of state, and designated officials. Federal LE 1811 series.",
        "requirements": ["US Citizenship", "Bachelor's degree", "TS/SCI clearance eligible", "Pass SF-86 background", "Firearms qualification", "Treasury Enforcement Agent (TEA) exam"],
        "apply_url": "https://www.secretservice.gov/careers/special-agent",
        "category": "Federal Law Enforcement",
    },
    {
        "title": "U.S. Secret Service Officer (Uniformed Division)",
        "agency": "USSS Uniformed Division",
        "location": "Washington, DC",
        "salary_min": 100000, "salary_max": 145000,
        "description": "Protect the White House Complex, Vice President's residence, foreign diplomatic missions in DC, and the Treasury Building. Uniformed federal police role with 1811-series promotion path. Total compensation includes 25% LEAP + DC locality.",
        "requirements": ["US Citizenship", "High school diploma + 2 years experience or 60 college credits", "Top Secret clearance eligible", "Firearms qualification", "Physical fitness test"],
        "apply_url": "https://www.secretservice.gov/careers/uniformed-division",
        "category": "Federal Law Enforcement",
    },
    {
        "title": "U.S. Capitol Police Officer",
        "agency": "United States Capitol Police",
        "location": "Washington, DC",
        "salary_min": 100000, "salary_max": 145000,
        "description": "Protect the U.S. Capitol Complex, Members of Congress, and visitors. Patrol Capitol grounds, House and Senate office buildings, and the Library of Congress. Federal law enforcement with full police powers. Total comp includes DC locality + LEO premium.",
        "requirements": ["US Citizenship", "High school diploma", "Pass FLETC training (12 weeks)", "Top Secret clearance eligible", "Firearms qualification", "Physical fitness test"],
        "apply_url": "https://www.uscp.gov/careers",
        "category": "Federal Law Enforcement",
    },
    {
        "title": "U.S. Senate Sergeant at Arms — Protective Services",
        "agency": "United States Senate",
        "location": "Washington, DC",
        "salary_min": 105000, "salary_max": 165000,
        "description": "Lead protective operations and security details for the United States Senate. Coordinate with Capitol Police, USSS, and Senate leadership. Senior law-enforcement-adjacent position.",
        "requirements": ["10+ years federal LE or military command", "Active Top Secret clearance", "Executive protection experience", "Bachelor's degree"],
        "apply_url": "https://www.senate.gov/employment.htm",
        "category": "Federal Law Enforcement",
    },
    {
        "title": "White House Communications Agency — Operations Specialist",
        "agency": "White House Communications Agency (WHCA)",
        "location": "Washington, DC",
        "salary_min": 110000, "salary_max": 165000,
        "description": "Provide secure, reliable communications for the President, Vice President, and National Security Council. Joint-service unit (DISA) supporting Air Force One, Marine One, and worldwide presidential travel. Top Secret/SCI required.",
        "requirements": ["US Citizenship", "Active TS/SCI clearance", "Active military service or DoD civilian", "Communications/IT or signals background", "Worldwide deployable"],
        "apply_url": "https://www.disa.mil/About/Our-Organization-Structure/WHCA",
        "category": "Federal Law Enforcement",
    },
    {
        "title": "House Sergeant at Arms — Floor Operations Specialist",
        "agency": "United States House of Representatives",
        "location": "Washington, DC",
        "salary_min": 100000, "salary_max": 140000,
        "description": "Manage House Floor security, maintain order during sessions, coordinate with Capitol Police on Member protection details. Hybrid LE / parliamentary role.",
        "requirements": ["Federal LE or military background preferred", "Top Secret clearance eligible", "Crowd management experience"],
        "apply_url": "https://www.house.gov/the-house-explained/officers-and-organizations/sergeant-at-arms",
        "category": "Federal Law Enforcement",
    },
    {
        "title": "Diplomatic Security Service Special Agent",
        "agency": "U.S. Department of State (DSS)",
        "location": "Worldwide (rotating posts)",
        "salary_min": 105000, "salary_max": 160000,
        "description": "Protect the Secretary of State and visiting foreign dignitaries, investigate passport/visa fraud, and lead security at U.S. embassies abroad. 1811-series with global rotation.",
        "requirements": ["US Citizenship", "Bachelor's degree", "TS/SCI eligible", "Foreign language a plus", "Worldwide-mobile commitment"],
        "apply_url": "https://www.state.gov/diplomatic-security/",
        "category": "Federal Law Enforcement",
    },
    {
        "title": "Pentagon Force Protection Agency — Police Officer",
        "agency": "Pentagon Force Protection Agency (PFPA)",
        "location": "Arlington, VA (Pentagon)",
        "salary_min": 100000, "salary_max": 138000,
        "description": "Provide federal law enforcement and security at the Pentagon, the Mark Center, and other DoD facilities in the National Capital Region. Federal police officer (FPO).",
        "requirements": ["US Citizenship", "Top Secret clearance eligible", "FLETC training", "Physical fitness", "Firearms qualification"],
        "apply_url": "https://www.pfpa.mil/Careers/",
        "category": "Federal Law Enforcement",
    },

    {
        "title": "Police Sergeant",
        "agency": "Los Angeles Police Department",
        "location": "Los Angeles, CA",
        "salary_min": 110000, "salary_max": 145000,
        "description": "Supervise patrol officers across designated precinct. Lead investigations, manage team performance, ensure community policing standards. POST certification required.",
        "requirements": ["POST Certification", "5+ years patrol experience", "Supervisory training", "Bachelor's degree preferred", "Firearms qualification"],
        "apply_url": "https://www.joinlapd.com/",
        "category": "Law Enforcement",
    },
    {
        "title": "Federal Air Marshal",
        "agency": "Transportation Security Administration (TSA)",
        "location": "Multiple US Cities",
        "salary_min": 100000, "salary_max": 155000,
        "description": "Conduct in-flight security operations, identify threats, neutralize hostile actors. Extensive travel. Federal law enforcement role.",
        "requirements": ["US Citizenship", "Bachelor's degree or equivalent experience", "Top secret clearance eligible", "Firearms qualification", "Physical fitness"],
        "apply_url": "https://www.tsa.gov/careers",
        "category": "Federal Law Enforcement",
    },
    {
        "title": "FBI Special Agent",
        "agency": "Federal Bureau of Investigation",
        "location": "Nationwide",
        "salary_min": 102000, "salary_max": 160000,
        "description": "Investigate federal crimes, terrorism, cyber threats. Conduct surveillance, interviews, arrests. Critical mission-focused role.",
        "requirements": ["Bachelor's degree", "3+ years professional experience", "US Citizenship", "Top Secret clearance", "Pass FBI PFT", "Age 23-36"],
        "apply_url": "https://fbijobs.gov",
        "category": "Federal Law Enforcement",
    },
    {
        "title": "Fire Captain",
        "agency": "New York City Fire Department",
        "location": "New York, NY",
        "salary_min": 125000, "salary_max": 180000,
        "description": "Lead fire suppression and rescue operations. Command engine/ladder companies. Train probationary firefighters. EMT/Paramedic certification preferred.",
        "requirements": ["Lieutenant rank minimum", "10+ years fire service", "EMT certification", "Incident Command training", "NFPA 1021 standards"],
        "apply_url": "https://www1.nyc.gov/site/fdny/jobs/career-paths.page",
        "category": "Fire / EMS",
    },
    {
        "title": "Detective - Homicide Unit",
        "agency": "Chicago Police Department",
        "location": "Chicago, IL",
        "salary_min": 105000, "salary_max": 135000,
        "description": "Lead investigations of violent crimes including homicide. Coordinate forensics, interview witnesses, prepare cases for prosecution.",
        "requirements": ["5+ years sworn officer", "Detective exam passed", "Investigation training", "Court testimony experience"],
        "apply_url": "https://home.chicagopolice.org/careers/",
        "category": "Law Enforcement",
    },
    {
        "title": "Border Patrol Supervisor (GS-13)",
        "agency": "U.S. Customs and Border Protection",
        "location": "Tucson, AZ",
        "salary_min": 103000, "salary_max": 134000,
        "description": "Supervise field operations along the southern border. Lead interdiction efforts. Federal supervisor role with significant operational responsibility.",
        "requirements": ["GS-12 experience", "BORTAC training preferred", "Spanish proficiency", "Firearms qualification", "Top Secret eligibility"],
        "apply_url": "https://www.cbp.gov/careers",
        "category": "Federal Law Enforcement",
    },
    {
        "title": "Cybercrime Investigator",
        "agency": "U.S. Secret Service",
        "location": "Washington, DC",
        "salary_min": 115000, "salary_max": 170000,
        "description": "Investigate financial cybercrime, identity theft, and computer-based intrusions. Forensic analysis, undercover operations.",
        "requirements": ["Bachelor's in CS/IT/CJ", "EnCase or FTK certification", "Programming knowledge", "Top Secret clearance", "Federal LE experience"],
        "apply_url": "https://www.secretservice.gov/careers",
        "category": "Federal Law Enforcement",
    },
    {
        "title": "EMS Battalion Chief",
        "agency": "Houston Fire Department",
        "location": "Houston, TX",
        "salary_min": 120000, "salary_max": 165000,
        "description": "Oversee EMS operations across multiple stations. Manage paramedic crews, response protocols, training programs.",
        "requirements": ["Paramedic license (NREMT)", "10+ years EMS", "Bachelor's preferred", "ICS-300/400", "Fire officer experience"],
        "apply_url": "https://www.houstontx.gov/fire/",
        "category": "Fire / EMS",
    },
    {
        "title": "DEA Special Agent",
        "agency": "Drug Enforcement Administration",
        "location": "Multiple US Cities",
        "salary_min": 102000, "salary_max": 158000,
        "description": "Investigate narcotics trafficking organizations. Lead undercover operations, surveillance, arrests. Federal law enforcement.",
        "requirements": ["Bachelor's degree", "1+ year specialized experience", "US Citizenship", "DEA PFT", "Age 21-36"],
        "apply_url": "https://www.dea.gov/careers/special-agent",
        "category": "Federal Law Enforcement",
    },
    {
        "title": "Police Lieutenant",
        "agency": "San Diego Police Department",
        "location": "San Diego, CA",
        "salary_min": 130000, "salary_max": 175000,
        "description": "Mid-level command. Manage watches, supervise sergeants, coordinate community engagement programs.",
        "requirements": ["Sergeant rank", "10+ years sworn", "Lieutenant exam", "Bachelor's preferred", "Leadership training"],
        "apply_url": "https://www.sandiego.gov/police/recruiting",
        "category": "Law Enforcement",
    },
    {
        "title": "Correctional Lieutenant",
        "agency": "Federal Bureau of Prisons",
        "location": "Multiple Federal Facilities",
        "salary_min": 100000, "salary_max": 130000,
        "description": "Supervise correctional officers, oversee inmate programs and security operations within federal correctional institutions.",
        "requirements": ["Bachelor's or 3yrs CO experience", "BOP training academy", "US Citizenship", "Age 21-36 at appointment"],
        "apply_url": "https://www.bop.gov/jobs/",
        "category": "Corrections",
    },
    {
        "title": "Park Ranger - Law Enforcement (GS-12)",
        "agency": "National Park Service",
        "location": "Yellowstone, WY",
        "salary_min": 100000, "salary_max": 130000,
        "description": "Senior law enforcement ranger. Investigate crimes in national parks, lead SAR operations, manage ranger team.",
        "requirements": ["FLETC LE training", "5+ years LE", "EMT certification", "Wilderness skills", "Bachelor's preferred"],
        "apply_url": "https://www.nps.gov/aboutus/work-with-us.htm",
        "category": "Federal Law Enforcement",
    },
]


@app.on_event("startup")
async def on_startup():
    try:
        # Seed admin
        admin = await db.users.find_one({"email": ADMIN_EMAIL.lower()})
        if not admin:
            user_id = str(uuid.uuid4())
            admin_doc = {
                "id": user_id,
                "email": ADMIN_EMAIL.lower(),
                "full_name": "Admin Owner",
                "password_hash": hash_password(ADMIN_PASSWORD),
                "is_admin": True,
                "is_premium": True,
                "tailored_job_ids": [],
                "language": "en",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            await db.users.insert_one(admin_doc)
            await db.profiles.insert_one(Profile(user_id=user_id, full_name="Admin Owner").model_dump())
            logger.info(f"Seeded admin user: {ADMIN_EMAIL}")
        else:
            # Make sure admin flag stays true and admin is always premium
            await db.users.update_one(
                {"email": ADMIN_EMAIL.lower()},
                {"$set": {"is_admin": True, "is_premium": True}},
            )

        # Seed jobs if empty
        count = await db.jobs.count_documents({})
        if count == 0:
            now = datetime.now(timezone.utc).isoformat()
            for j in SEED_JOBS:
                doc = {
                    "id": str(uuid.uuid4()),
                    **j,
                    "posted_at": now,
                    "created_at": now,
                }
                await db.jobs.insert_one(doc)
            logger.info(f"Seeded {len(SEED_JOBS)} sample jobs")
    except Exception as e:
        # Never block startup if Atlas is briefly unavailable —
        # endpoints will still serve requests; seed runs on first DB hit.
        logger.warning(f"Startup seed deferred: {e}")


# Mount router and CORS
app.include_router(api_router)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
