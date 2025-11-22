from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, HttpUrl
import uuid
import os
from dotenv import load_dotenv
from typing import Optional
import logging

from .n8n import send_to_n8n

# Load environment variables
load_dotenv()

# Configure logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("lovable-backend")

# In-memory result store (replace with DB/Redis later)
RESULTS = {}

app = FastAPI(
    title="Lovable AI Article API",
    version="1.0.0",
    description="Backend for Article Summarization using n8n workflow"
)

# ----------------------------
# CORS (IMPORTANT)
# ----------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],               # Wide open for development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ----------------------------
# Models
# ----------------------------

class ArticleRequest(BaseModel):
    email: EmailStr
    article_url: HttpUrl
    session_id: Optional[str] = None


class NotifyPayload(BaseModel):
    session_id: str
    email: EmailStr
    article_url: HttpUrl
    summary: str
    insights: str
    status: str


# ----------------------------
# Submit → Send to n8n
# ----------------------------

@app.post("/api/v1/submit", status_code=202)
async def submit_article(payload: ArticleRequest):

    logger.info(f"Received submission: {payload.email}, {payload.article_url}")

    # Generate unique session id
    if not payload.session_id:
        payload.session_id = str(uuid.uuid4())

    # Load webhook URL
    n8n_webhook = os.getenv("N8N_WEBHOOK_URL")
    if not n8n_webhook:
        logger.error("N8N_WEBHOOK_URL missing in environment")
        raise HTTPException(status_code=500, detail="n8n webhook not configured")

    # Forward to n8n
    result = await send_to_n8n(n8n_webhook, {
        "email": payload.email,
        "article_url": payload.article_url,
        "session_id": payload.session_id,
    })

    if not result["success"]:
        logger.error(f"Failed to forward to n8n: {result}")
        raise HTTPException(
            status_code=502,
            detail=f"Failed to forward to n8n: {result['response']}"
        )

    RESULTS[payload.session_id] = {
        "status": "processing",
        "summary": None,
        "insights": None,
        "email": payload.email,
        "article_url": payload.article_url,
    }

    logger.info(f"Accepted job with session_id={payload.session_id}")

    return {
        "status": "accepted",
        "session_id": payload.session_id
    }


# ----------------------------
# n8n Callback
# ----------------------------

@app.post("/api/v1/notify")
async def workflow_notify(payload: NotifyPayload):

    logger.info(f"[CALLBACK] n8n completed job: {payload.session_id}")

    RESULTS[payload.session_id] = {
        "status": payload.status,
        "summary": payload.summary,
        "insights": payload.insights,
        "email": payload.email,
        "article_url": payload.article_url,
    }

    return {"received": True}


# ----------------------------
# Frontend polls job status
# ----------------------------

@app.get("/api/v1/status/{session_id}")
async def check_status(session_id: str):
    if session_id not in RESULTS:
        logger.warning(f"Invalid session_id requested: {session_id}")
        raise HTTPException(status_code=404, detail="Invalid session_id")

    return RESULTS[session_id]


# ----------------------------
# Root
# ----------------------------

@app.get("/")
def root():
    return {"status": "running", "message": "API live!"}
