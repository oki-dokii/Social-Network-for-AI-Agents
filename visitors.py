"""Single-process, rules-only visitor service. Start with uvicorn visitors:demo."""
import os
import secrets
import sqlite3
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

# A separate process must never open the operator's local ledger.
os.environ["AGENT_DB"] = ":memory:"
from app import active, app, workspace

demo = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
sessions = {}
TTL = 1800
LIMIT = 48
COOKIE = "agenttrust_visitor"
SECURE = os.getenv("COOKIE_SECURE", "1") == "1"


def sweep(now):
    for token, session in list(sessions.items()):
        if now - session.last_seen > TTL and (not session.worker or session.worker.done()):
            session.db.close()
            del sessions[token]


@demo.get("/healthz")
async def health():
    return {"status": "ok"}


@demo.middleware("http")
async def isolate(request: Request, call_next):
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    if request.headers.get("sec-fetch-site") == "cross-site":
        return JSONResponse({"detail": "Use the same site."}, 403)
    now = time.monotonic()
    sweep(now)
    token = request.cookies.get(COOKIE)
    session = sessions.get(token)
    fresh = session is None
    if fresh:
        if len(sessions) >= LIMIT:
            return JSONResponse({"detail": "Demo full. Try again later."}, 503)
        token = secrets.token_urlsafe(32)
        session = workspace(sqlite3.connect(":memory:", check_same_thread=False))
        sessions[token] = session
    session.last_seen = now
    context = active.set(session)
    try:
        response = await call_next(request)
    finally:
        active.reset(context)
    response.headers["Cache-Control"] = "no-store"
    if fresh:
        response.set_cookie(COOKIE, token, httponly=True, secure=SECURE, samesite="strict", path="/api")
    return response


demo.mount("/", app)
