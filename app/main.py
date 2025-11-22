from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, EmailStr, HttpUrl
import uuid
import os
from dotenv import load_dotenv
from typing import Optional
from .n8n import send_to_n8n

# Load environment variables
load_dotenv()

# In-memory storage for results (replace with DB later if needed)
RESULTS = {}

app = FastAPI(
    title="Lovable AI Article API",
    version="1.0.0",
    description="Backend for Article Summarization using n8n workflow"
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

    # Generate unique session id
    if not payload.session_id:
        payload.session_id = str(uuid.uuid4())

    # Load webhook URL
    n8n_webhook = os.getenv("N8N_WEBHOOK_URL")

    if not n8n_webhook:
        raise HTTPException(status_code=500, detail="n8n webhook not configured")

    # Send payload to n8n workflow
    result = await send_to_n8n(n8n_webhook, {
        "email": payload.email,
        "article_url": payload.article_url,
        "session_id": payload.session_id,
    })

    if not result["success"]:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to forward to n8n: {result['response']}"
        )

    # Prepare empty status
    RESULTS[payload.session_id] = {
        "status": "processing",
        "summary": None,
        "insights": None,
        "email": payload.email,
        "article_url": payload.article_url,
    }

    # Return session_id immediately to frontend
    return {
        "status": "accepted",
        "session_id": payload.session_id
    }


# ----------------------------
# Endpoint called by n8n when workflow finishes
# ----------------------------

@app.post("/api/v1/notify")
async def workflow_notify(payload: NotifyPayload):

    RESULTS[payload.session_id] = {
        "status": payload.status,
        "summary": payload.summary,
        "insights": payload.insights,
        "email": payload.email,
        "article_url": payload.article_url,
    }

    return { "received": True }


# ----------------------------
# Frontend checks status
# ----------------------------

@app.get("/api/v1/status/{session_id}")
async def check_status(session_id: str):

    if session_id not in RESULTS:
        raise HTTPException(status_code=404, detail="Invalid session_id")

    return RESULTS[session_id]


# ----------------------------
# Root
# ----------------------------

@app.get("/")
def root():
    return {"status": "running", "message": "API live!"}
