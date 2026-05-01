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
FREE_GENERATION_LIMIT = 3

client = AsyncIOMotorClient(mongo_url, serverSelectionTimeoutMS=10000, connectTimeoutMS=10000)
db = client[DB_NAME]

app = FastAPI(title="Public Safety Job Finder API")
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
    generation_count: int = 0
    free_generations_left: int = 3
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
    gen_count = user.get("generation_count", 0)
    return UserOut(
        id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        is_admin=user.get("is_admin", False),
        is_premium=is_premium,
        generation_count=gen_count,
        free_generations_left=max(0, FREE_GENERATION_LIMIT - gen_count) if not is_premium else 9999,
        created_at=user["created_at"],
    )


# ---------------------- AUTH ROUTES ----------------------
@api_router.post("/auth/signup", response_model=TokenOut)
async def signup(payload: UserSignup):
    existing = await db.users.find_one({"email": payload.email.lower()})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user_id = str(uuid.uuid4())
    user_doc = {
        "id": user_id,
        "email": payload.email.lower(),
        "full_name": payload.full_name,
        "password_hash": hash_password(payload.password),
        "is_admin": False,
        "is_premium": False,
        "generation_count": 0,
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
    if not user.get("is_premium") and user.get("generation_count", 0) >= FREE_GENERATION_LIMIT:
        raise HTTPException(status_code=402, detail="Free limit reached. Upgrade to Premium for unlimited generations.")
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
    await db.users.update_one({"id": user["id"]}, {"$inc": {"generation_count": 1}})
    return GeneratedDocOut(**out)


@api_router.post("/ai/generate-cover-letter", response_model=GeneratedDocOut)
async def generate_cover_letter(payload: TailorRequest, user: dict = Depends(get_current_user)):
    if not user.get("is_premium") and user.get("generation_count", 0) >= FREE_GENERATION_LIMIT:
        raise HTTPException(status_code=402, detail="Free limit reached. Upgrade to Premium for unlimited generations.")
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
    await db.users.update_one({"id": user["id"]}, {"$inc": {"generation_count": 1}})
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


# ---------------------- SEED DATA ----------------------
SEED_JOBS = [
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
                "is_premium": False,
                "generation_count": 0,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            await db.users.insert_one(admin_doc)
            await db.profiles.insert_one(Profile(user_id=user_id, full_name="Admin Owner").model_dump())
            logger.info(f"Seeded admin user: {ADMIN_EMAIL}")
        else:
            # Make sure admin flag stays true
            await db.users.update_one(
                {"email": ADMIN_EMAIL.lower()},
                {"$set": {"is_admin": True}},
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
