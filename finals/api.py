"""Single-operator finals API. Bind only to loopback."""

import asyncio
import os
from contextlib import asynccontextmanager
from typing import Literal

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .attestation import probe, review_probe
from .orchestrator import Orchestrator
from .protocol import BRIEF, ROOT, SOURCES, STARTERS, Rejected
from .registry import Registry
from .trust import Ledger


async def enroll(reg: Registry, name: str) -> None:
    for _ in range(25):
        try:
            card = await reg.register(name)
            if card["probation"]:
                await reg.qualify(name)
            return
        except (httpx.HTTPError, Rejected):
            await asyncio.sleep(1)
    reg.ledger.log(name + " unavailable · check service and pinned key")


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(trust_env=False) as client:
        reg = Registry(Ledger(ROOT / "ledger.json"), client)
        app.state.net = Orchestrator(reg)
        jobs = [asyncio.create_task(enroll(reg, n)) for n in STARTERS]
        yield
        if app.state.net.job:
            jobs.append(app.state.net.job)
        for job in jobs:
            job.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="finals/static"), name="static")


class Task(BaseModel):
    brief: str = Field(default=BRIEF, min_length=1, max_length=600)
    sources: list[str] = Field(default=SOURCES, min_length=1, max_length=10)
    model: bool = True


@app.middleware("http")
async def local(request: Request, call_next):
    if request.method == "POST" and request.headers.get("origin") not in (
        None,
        f"http://{request.headers.get('host')}",
    ):
        return JSONResponse({"detail": "Local requests only"}, 403)
    return await call_next(request)


@app.exception_handler(Rejected)
async def invalid(request: Request, exc: Rejected):
    return JSONResponse({"detail": str(exc)}, 409)


@app.exception_handler(httpx.HTTPError)
async def unreachable(request: Request, exc: httpx.HTTPError):
    return JSONResponse({"detail": "Service unavailable"}, 503)


@app.get("/")
def home():
    return FileResponse("finals/static/index.html")


@app.get("/state")
async def state() -> dict:
    net = app.state.net
    cards = net.book.cards
    chain = net.book.verify_chain()
    return dict(
        cards={
            n: dict(c, scores={s: net.book.score(n, s) for s in c["skills"]})
            for n, c in cards.items()
        },
        events=net.book.data["events"],
        chain=chain,
        holds=net.book.data["holds"],
        run=net.run,
        brief=BRIEF,
        sources=SOURCES,
        model=os.getenv("MODEL", "qwen3:4b"),
    )


@app.get("/ledger/verify")
async def verify_ledger() -> dict:
    """Recompute every SHA-256 link in the audit chain and report integrity."""
    return app.state.net.book.verify_chain()


@app.post("/register/{name}")
async def join(name: str, sponsor: str | None = None) -> dict:
    return await app.state.net.reg.register(name, sponsor)


@app.post("/qualify/{name}")
async def qualify(name: str) -> dict:
    if name not in app.state.net.book.cards:
        raise Rejected("Unknown service")
    await app.state.net.reg.qualify(name)
    return {"qualified": True}


@app.post("/run")
async def start(task: Task) -> dict:
    if not task.brief.strip() or any(not s.strip() or len(s) > 500 for s in task.sources):
        raise Rejected("Provide a brief and source records of 1–500 characters")
    return app.state.net.start(task.brief, task.sources, task.model)


@app.post("/stop")
async def stop() -> dict:
    net = app.state.net
    if net.job and not net.job.done():
        net.job.cancel()
        await asyncio.gather(net.job, return_exceptions=True)
    return net.run


@app.post("/agents/{name}/{action}")
async def control(name: str, action: Literal["pause", "resume"]) -> dict:
    if name not in app.state.net.book.cards:
        raise Rejected("Unknown service")
    app.state.net.enable(name, action == "resume")
    return {"action": action}


@app.post("/reviews/{author}/{target}")
async def review(author: str, target: str) -> dict:
    net = app.state.net
    if author not in net.book.cards or target not in net.book.cards:
        raise Rejected("Unknown service")
    return {"credit": await net.endorse(author, target)}


@app.post("/lab/{case}")
async def lab(
    case: Literal[
        "impersonate", "impersonate_signed", "replay", "tamper", "result", "reviews", "bad"
    ],
) -> dict:
    net = app.state.net
    if case == "bad":
        if net.job and not net.job.done():
            raise Rejected("A task is already in progress")
        card = await net.reg.register("Mirage")
        if card["probation"]:
            await net.reg.qualify("Mirage")
        if not card["enabled"] or net.book.score("Mirage", "Research") < 10:
            raise Rejected("Mirage is suspended or lacks a stake")
        run = net.start("Compare GPU memory and supplier prices in the catalog.", SOURCES, False)
        return {"id": run["id"]}
    if case == "reviews":
        result = await review_probe(net)
    else:
        if net.job and not net.job.done():
            raise Rejected("Wait for the active task before measuring trust")
        signer = "Delta" if case in ("impersonate", "impersonate_signed") else "Scout"
        before = net.book.cards[signer]["scores"]["Research"]
        result = await probe(net.reg, case)
        after = net.book.cards[signer]["scores"]["Research"]
        result.update(signer=signer, before=before, after=after, trust_delta=after - before)
        result["reason"] += f" · {signer} research {before:g} → {after:g}"
    net.book.log(
        f"{case.title()} · "
        + ("blocked" if result["blocked"] else "MISSED")
        + " · "
        + result["reason"]
    )
    return result
