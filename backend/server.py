"""ASTRO backend server.

Serves the frontend and exposes the agent loop over HTTP.
Run from the project root with:

    .venv\\Scripts\\activate
    uvicorn backend.server:app --reload --port 8000
"""

import os
import time
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from pydantic import BaseModel

from .agent import run_agent
from .repo import resolve_target

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"

# Environment: "development" (default) keeps debug endpoints + verbose errors;
# "production" hides /test-mimo and sanitizes error responses.
ENV = os.getenv("ENV", "development").lower()
IS_PROD = ENV == "production"

# Rate limit. 0 disables the limit (good for local dev).
RATE_LIMIT_PER_DAY = int(os.getenv("RATE_LIMIT_PER_DAY", "5"))
RATE_WINDOW_SECONDS = 24 * 60 * 60

# Trust X-Forwarded-For only when explicitly enabled (e.g. behind Render's proxy).
# Otherwise an attacker could forge IPs to bypass the per-IP rate limit.
TRUST_FORWARDED_FOR = os.getenv("TRUST_FORWARDED_FOR", "false").lower() == "true"

# CORS. Comma-separated list of allowed origins. "*" allows any (fine locally).
# In production set to your Netlify URL, e.g. "https://astro-tushar.netlify.app".
ALLOWED_ORIGINS = [
    o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()
]

app = FastAPI(title="ASTRO", docs_url=None if IS_PROD else "/docs", redoc_url=None)


class AskRequest(BaseModel):
    question: str
    target: str


# Per-IP timestamps of recent /api/ask hits. In-memory, resets on restart.
_rate_log: dict[str, list[float]] = defaultdict(list)


def _client_ip(request: Request) -> str:
    # Only trust X-Forwarded-For when behind a known proxy (TRUST_FORWARDED_FOR=true).
    # Otherwise an attacker can forge it to dodge per-IP rate limiting.
    if TRUST_FORWARDED_FOR:
        fwd = request.headers.get("x-forwarded-for", "")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _enforce_rate_limit(request: Request) -> None:
    if RATE_LIMIT_PER_DAY <= 0:
        return
    ip = _client_ip(request)
    now = time.time()
    cutoff = now - RATE_WINDOW_SECONDS
    recent = [t for t in _rate_log[ip] if t > cutoff]
    _rate_log[ip] = recent
    if len(recent) >= RATE_LIMIT_PER_DAY:
        retry_in = int(recent[0] + RATE_WINDOW_SECONDS - now)
        hours = retry_in // 3600
        minutes = (retry_in % 3600) // 60
        raise HTTPException(
            status_code=429,
            detail=(
                f"Daily limit of {RATE_LIMIT_PER_DAY} questions reached. "
                f"Try again in {hours}h {minutes}m."
            ),
        )
    _rate_log[ip].append(now)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/test-mimo")
def test_mimo():
    # Debug-only: hidden in production so visitors can't burn your tokens.
    if IS_PROD:
        raise HTTPException(status_code=404, detail="Not found")

    api_key = os.getenv("MIMO_API_KEY")
    base_url = os.getenv("MIMO_BASE_URL")
    model = os.getenv("MIMO_MODEL")

    missing = [name for name, val in
               (("MIMO_API_KEY", api_key), ("MIMO_BASE_URL", base_url), ("MIMO_MODEL", model))
               if not val]
    if missing:
        raise HTTPException(status_code=500, detail=f"Missing in .env: {', '.join(missing)}")

    client = OpenAI(api_key=api_key, base_url=base_url)
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Reply with one sentence introducing yourself."}],
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"MiMo call failed: {type(e).__name__}: {e}")

    return {"reply": resp.choices[0].message.content, "model": model}


@app.post("/api/ask")
def ask(req: AskRequest, request: Request):
    _enforce_rate_limit(request)

    try:
        target_path, kind = resolve_target(req.target)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    try:
        result = run_agent(req.question, target_path)
        result["target_kind"] = kind
        return result
    except KeyError as e:
        # Misconfigured server (missing env var). Don't leak the var name in prod.
        if IS_PROD:
            raise HTTPException(status_code=500, detail="Server misconfigured")
        raise HTTPException(status_code=500, detail=f"Missing env var: {e}")
    except Exception as e:
        # Don't leak file paths or stack details in prod.
        if IS_PROD:
            raise HTTPException(status_code=502, detail="Agent failed. Try again.")
        raise HTTPException(status_code=502, detail=f"Agent failed: {type(e).__name__}: {e}")


@app.get("/api/quota")
def quota(request: Request):
    """How many questions this IP has left in the rolling 24h window."""
    if RATE_LIMIT_PER_DAY <= 0:
        return {"limit": None, "remaining": None, "window_hours": 24}
    ip = _client_ip(request)
    now = time.time()
    cutoff = now - RATE_WINDOW_SECONDS
    recent = [t for t in _rate_log[ip] if t > cutoff]
    return {
        "limit": RATE_LIMIT_PER_DAY,
        "remaining": max(0, RATE_LIMIT_PER_DAY - len(recent)),
        "window_hours": 24,
    }


app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
