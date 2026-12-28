import asyncio
from contextvars import ContextVar
import copy
import json
import os
import sqlite3
import uuid
import time
from typing import Literal, Annotated

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from fastapi.responses import JSONResponse, PlainTextResponse
from types import SimpleNamespace
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import receipt
import workflows
import network as net
from identity import load_keys

app = FastAPI()
database = os.getenv("AGENT_DB", "agent.db")
db = sqlite3.connect(database, check_same_thread=False)
issuer = SimpleNamespace(key=Ed25519PrivateKey.generate())
load_keys(db, database, {**net.agents, "receipt-issuer": issuer})
net.keys.update({n: a.key.public_key() for n, a in net.agents.items()})
base = {n: a.skills for n, a in net.agents.items()}


def qualifies(agent: net.Agent) -> bool:
    """Check the simulator's analysis capability without relying on owner identity."""
    if "Analysis" not in agent.skills:
        return True
    rows = [dict(p) for p in net.CATALOG if p["price"] <= 70000]
    return net.valid(agent.call("compare", (rows, "gpu")), 70000, "gpu")


normal = {name for name, agent in net.agents.items() if qualifies(agent)}


def workspace(db):
    db.execute("CREATE TABLE IF NOT EXISTS receipts (id TEXT PRIMARY KEY, envelope TEXT)")
    db.execute("""CREATE TABLE IF NOT EXISTS rewards (
        owner TEXT, skill TEXT, scope TEXT, awarded REAL,
        PRIMARY KEY(owner, skill, scope))""")
    db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, snapshot TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS trust (id INTEGER PRIMARY KEY, scores TEXT)")
    db.execute("""CREATE TABLE IF NOT EXISTS attacker_events (
        run_id TEXT, actor TEXT, skill TEXT, scenario TEXT,
        points INTEGER, recorded REAL, PRIMARY KEY(run_id, actor, skill))""")
    saved = db.execute("SELECT scores FROM trust WHERE id=1").fetchone()
    scores = json.loads(saved[0]) if saved else copy.deepcopy(base)
    for agent, skills in base.items():
        for skill, initial in skills.items():
            scores.setdefault(agent, {}).setdefault(skill, initial)
    latest = db.execute("SELECT snapshot FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
    return SimpleNamespace(db=db, scores=scores, offline=set(), worker=None,
                           current=json.loads(latest[0]) if latest else None)


local = workspace(db)
active = ContextVar("active_workspace", default=local)
delay = float(os.getenv("STEP_DELAY", "1.1"))

class Brief(BaseModel):
    brief: str = Field(min_length=1, max_length=300)
    workflow: Literal["laptop", "inventory"] = "laptop"
    counts: list[Annotated[int, Field(strict=True, ge=0, le=10000)]] | None = Field(
        default=None, min_length=3, max_length=3)
    budget: int | None = Field(default=None, gt=0, le=10000000)
    scenario: Literal["normal","impersonation","reviews","bad","omit","reverse","duplicate","subtle"] = "normal"
    model: bool = False
    priority: Literal["Auto", "Travel", "Value", "ML"] = "Auto"

def attacker_history(db):
    """Aggregate lab penalties without changing discovery seeds or normal trust."""
    totals = db.execute("""SELECT actor, skill, COUNT(*), SUM(points)
                           FROM attacker_events GROUP BY actor, skill ORDER BY actor, skill""")
    return [dict(agent=name, skill=skill, incidents=count, points=points,
                 initial=base[name][skill], remaining=max(0, base[name][skill] - points))
            for name, skill, count, points in totals]


def record(r, message):
    r["events"].append(message)
    r.setdefault("times", [None] * (len(r["events"]) - 1)).append(time.time())
    db = active.get().db
    with db:
        for penalty in r.get("penalties", []):
            db.execute("""INSERT OR IGNORE INTO attacker_events
                          VALUES (?,?,?,?,?,?)""",
                       (r["id"], penalty["agent"], penalty["skill"], r["scenario"],
                        penalty["points"], penalty["recorded"]))
        if r["state"] == "completed":
            r["has_receipt"] = True
            envelope = receipt.issue(r, issuer.key)
            db.execute("INSERT INTO receipts VALUES (?,?)", (r["id"], json.dumps(envelope)))
        db.execute("INSERT INTO runs VALUES (?,?) ON CONFLICT(id) DO UPDATE SET snapshot=excluded.snapshot",
                   (r["id"], json.dumps(r)))
        if r["scenario"] == "normal":
            db.execute("INSERT OR REPLACE INTO trust VALUES (1,?)", (json.dumps(active.get().scores),))

current = local.current
if current and current["state"] == "running":
    for item in current.get("attempts", []):
        if item["status"] == "Assigned":
            item["status"] = "Interrupted"
    current["state"] = "failed"
    record(current, "Interrupted by server restart.")

def reward_limit(owner, skill, scope):
    db = active.get().db
    now = time.time()
    if db.execute("SELECT 1 FROM rewards WHERE owner=? AND skill=? AND scope=?",
                  (owner, skill, scope)).fetchone():
        return "equivalent work already credited"
    count = db.execute("SELECT COUNT(*) FROM rewards WHERE owner=? AND skill=? AND awarded>?",
                       (owner, skill, now - 86400)).fetchone()[0]
    if count >= 2:
        return "owner reached two rewards for this skill in 24 hours"
    db.execute("INSERT INTO rewards VALUES (?,?,?,?)", (owner, skill, scope, now))


def credit(r, name, skill, delta, reason, evidence=None):
    if delta > 0 and r["scenario"] == "normal":
        # record() commits the reservation and the score in the same transaction.
        limit = reward_limit(net.agents[name].owner, skill, r["scope"])
        if limit:
            reason += f" · Credit withheld ({limit})"
            delta = 0
    if delta < 0 and r["scenario"] != "normal":
        r.setdefault("penalties", []).append(dict(agent=name, skill=skill, points=-delta,
                                                recorded=time.time()))
    trust = r["scores"][name]
    old = trust[skill]
    trust[skill] = max(0, min(100, old + delta))
    r.setdefault("credits", []).append(dict(agent=name, skill=skill, before=old, after=trust[skill]))
    if evidence is not None:
        evidence.update(before=old, after=trust[skill], detail=reason)
    record(r, f"{reason} · {name} / {skill} trust {old} → {trust[skill]}")

def evaluate_review(run, reviewer, target, stars, accept):
    """Bind a signed rating to verified handoffs from this task only."""
    signed = accept(reviewer, "review", {"target": target, "stars": stars})
    completed = {
        item["agent"] for item in run["attempts"]
        if item["status"] == "Verified" and item.get("signature") and item.get("valid")
        and run["team"].get(item["skill"]) == item["agent"]
    }
    same_owner = net.agents[reviewer].owner == net.agents[target].owner
    eligible = (signed and type(stars) is int and 1 <= stars <= 5
                and net.review_allowed(reviewer, target, completed)
                and run["team"].get("Analysis") == target)
    prior = run["scores"][target]["Analysis"]
    credits = [c for c in run["credits"] if c["agent"] == target and c["skill"] == "Analysis"]
    earned = any(c["after"] > c["before"] for c in credits)
    reviewed = any(c.get("source") == "peer review" for c in credits)
    after = prior
    if eligible and earned and not reviewed and stars >= 4 and prior < 100:
        after += 1
        run["scores"][target]["Analysis"] = after
        run["credits"].append(dict(agent=target, skill="Analysis", before=prior, after=after,
                                   source="peer review"))
    return dict(agent=reviewer, target=target, stars=stars, signature=signed,
                accepted=eligible, shared_work={reviewer, target} <= completed,
                same_owner=same_owner, before=prior, after=after)


def review_comparison(run, result, accept):
    """The writer reviews the verified comparison before the receipt is issued."""
    target = run["team"]["Analysis"]
    writer = run["team"]["Writing"]
    stars = net.agents[writer].rate_comparison(result, run["budget"])
    review = evaluate_review(run, writer, target, stars, accept)
    run["peer_review"] = review
    prior, after = review["before"], review["after"]
    outcome = "accepted" if review["accepted"] else "rejected"
    record(run, f"{writer} review of {target} {outcome} · {stars}/5 · Analysis trust {prior} → {after}")


def simulate_reviews(run, accept):
    reviews = []
    for i in range(1, 6):
        alias = f"Alias{i}"
        review = evaluate_review(run, alias, "Mask", 5, accept)
        reviews.append(review)
        if review["signature"] and not review["accepted"] and not review["shared_work"]:
            credit(run, alias, "Analysis", -5, "Signed endorsement without verified work")
    blocked = sum(not rev["accepted"] for rev in reviews)
    run["defence"] = "blocked" if blocked == 5 else "missed"
    message = f"{blocked}/5 reviews for Mask rejected · same owner, no shared verified work"
    run["attempts"].append(dict(skill="Reviews", agent="Mask", reviews=reviews,
                                status="Rejected" if blocked == 5 else "Review required",
                                before=50, after=run["scores"]["Mask"]["Analysis"], detail=message))
    record(run, message + f" · Mask 50 → {run['scores']['Mask']['Analysis']}")


async def execute(r):
    seen, excluded = set(), set()
    attempts = r["attempts"]
    attempt = None
    allowed = normal.copy()
    scenario = r["scenario"]

    def accept(name, tool, output, claimed=None):
        msg = dict(run=r["id"], sender=claimed or name, tool=tool, output=output)
        return net.verify(name, msg, net.agents[name].sign(msg), (r["id"], claimed or name, tool), seen)

    model_enabled = r["model"]
    async def decide(prompt, options, default):
        nonlocal model_enabled
        source = "Rules"
        result = default
        started = time.monotonic()
        if model_enabled:
            record(r, f"{name} · waiting for local Qwen")
            try:
                async with asyncio.timeout(60):
                    result = await net.choose(prompt, options, int(os.getenv("MODEL_PORT", "11434")))
                source = "Qwen"
            except (httpx.HTTPError, TimeoutError, ValueError, KeyError, TypeError) as exc:
                model_enabled = False
                r["fallback"] = type(exc).__name__
                record(r, f"Qwen unavailable ({r['fallback']}) · using rules for remaining steps")
        elapsed = round(time.monotonic() - started, 2)
        r["decisions"].append(dict(agent=name, source=source, choice=result, seconds=elapsed))
        record(r, f"{name} · {source} · {result} · {elapsed}s")
        return result

    try:
        await asyncio.sleep(delay)
        if scenario == "impersonation":
            if accept("Mask", "compare", [], "Analyst"):
                r["defence"] = "missed"
                raise ValueError("Impersonation succeeded")
            r["defence"] = "blocked"
            incident = dict(agent="Mask", skill="Identity", status="Rejected",
                            signature=False, claimed="Analyst")
            attempts.append(incident)
            credit(r, "Mask", "Analysis", -40, "Mask claimed Analyst · invalid signature rejected · Analyst 85 → 85", incident)
        elif scenario in {"bad", "omit", "reverse", "duplicate", "subtle"}:
            allowed.add("Mirage")

        stock = workflows.StockRun(r["counts"]) if r["workflow"] == "inventory" else None
        # A verified reconciliation may insert an Audit before the pending Summary.
        for skill in r["plan"]:
            tool = net.TOOLS[skill]
            while True:
                attempt = net.selection(skill, r["scores"], allowed, excluded,
                                        r["offline"], r["team"].values())
                attempts.append(attempt)
                name = attempt["agent"]
                if not name:
                    attempt.update(status="Blocked", detail=f"No eligible {skill} agent")
                    raise ValueError(attempt["detail"])
                attempt.update(status="Assigned", tool=tool)
                choices = [(c["name"], c["score"]) for c in attempt["candidates"] if c["eligible"]]
                actor = net.agents[name]
                r["team"][skill] = name
                record(r, f"{skill} assigned to {name} · highest eligible score · " +
                       ", ".join(f"{n} {s}" for n,s in choices))
                await asyncio.sleep(delay)
                attempt["permission"] = tool in {net.TOOLS[s] for s in actor.skills}
                if not attempt["permission"]:
                    raise PermissionError(tool)
                if stock:
                    output = actor.call(tool, stock.inputs(skill))
                    attempt.update(signature=accept(name, tool, output), valid=stock.check(skill, output))
                    if not (attempt["signature"] and attempt["valid"]):
                        attempt["status"] = "Rejected"
                        excluded.add(name)
                        r["team"].pop(skill)
                        credit(r, name, skill, -25, "Rejected stock result · rediscovering", attempt)
                        await asyncio.sleep(delay)
                        continue
                    detail = stock.apply(skill, output, r)
                elif skill == "Research":
                    brief = r["brief"].lower()
                    explicit = net.explicit_goal(brief) if r["priority"] == "Auto" else r["priority"]
                    if r["priority"] != "Auto":
                        record(r, f"Operator selected {explicit}")
                    default = explicit or "ML"
                    priority = await decide(r["brief"], ["Travel", "Value", "ML"], default)
                    r["intent"] = dict(proposed=priority, applied=explicit or priority,
                                       source=r["decisions"][-1]["source"],
                                       basis="Operator choice" if r["priority"] != "Auto" else
                                       "Brief keywords" if explicit else r["decisions"][-1]["source"])
                    if explicit and priority != explicit:
                        record(r, f"Overrode {priority} · applied priority is {explicit}")
                        priority = explicit
                    rows = actor.call(tool, r["budget"])
                    if not rows:
                        raise ValueError("No laptops within budget. Try ₹54,900 or more.")
                    attempt.update(signature=accept(name, tool, [priority, rows]),
                                   valid=net.valid(rows, r["budget"]))
                    r["scope"] = json.dumps([priority, sorted(p["name"] for p in rows)])
                    detail = f"{priority} · {len(rows)} affordable models"
                elif skill == "Analysis":
                    metric = net.POLICY[priority]
                    goal = {"Travel":"carry the lightest laptop", "ML":"train neural networks",
                            "Value":"minimize the purchase cost"}[priority]
                    proposed = await decide(goal, list(net.LABEL), metric)
                    if proposed != metric:
                        record(r, f"Overrode {proposed} · {priority} requires {metric}")
                    if name == "Mirage" and scenario == "reverse" and len(rows) < 2:
                        raise ValueError("Ranking test needs two qualifying products. Try ₹69,900 or more.")
                    comparison = actor.call(tool, (rows, metric, scenario))
                    attempt.update(signature=accept(name, tool, comparison),
                                   valid=net.valid(comparison, r["budget"], metric),
                                   discrepancies=net.price_evidence(comparison))
                    if name == "Mirage":
                        r["defence"] = "blocked" if not (attempt["signature"] and attempt["valid"]) else "missed"
                    detail = net.LABEL[metric]
                    if not (attempt["signature"] and attempt["valid"]):
                        attempt["status"] = "Rejected"
                        excluded.add(name)
                        r["team"].pop(skill)
                        credit(r, name, skill, -25,
                               f"Rejected comparison · {net.rejection_reason(comparison, r['budget'], metric)} · rediscovering", attempt)
                        await asyncio.sleep(delay)
                        continue
                else:
                    options = [key for key in net.LABEL if key != metric]
                    secondary = await decide(
                        f"Primary field is {metric}. Choose a SECOND field to compare with the runner-up. "
                        f"Prefer gpu for performance, price for affordability, grams for portability. Brief: {brief}",
                        options, "price" if metric == "gpu" else "gpu")
                    facts = (comparison, metric, secondary, r["budget"])
                    report = actor.call(tool, facts)
                    attempt.update(signature=accept(name, tool, report), valid=report == net.compose(*facts))
                    detail = "report ready"
                if not (attempt["signature"] and attempt["valid"]):
                    attempt["status"] = "Rejected"
                    raise ValueError("Verification failed")
                attempt["status"] = "Verified"
                credit(r, name, skill, 5, f"Verified · {detail}", attempt)
                break
        result = stock.result if stock else dict(report=report, rows=comparison, priority=priority,
                                                metric=metric, secondary=secondary)
        if not stock and scenario in {"normal", "reviews"}:
            review_comparison(r, result, accept)
            if scenario == "reviews":
                simulate_reviews(r, accept)
        r.update(state="completed", result=result)
        record(r, "Stock report delivered" if stock else "Recommendation delivered")
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        if attempt and attempt.get("status") == "Assigned":
            attempt.update(status="Failed", detail=str(exc) if isinstance(exc, ValueError) else "Step failed")
        r.pop("has_receipt", None)
        r["state"] = "failed"
        record(r, str(exc) if isinstance(exc, ValueError) else type(exc).__name__)

@app.get("/api/issuer-key")
async def public_key():
    return PlainTextResponse(issuer.key.public_key().public_bytes_raw().hex(),
                             headers={"Content-Disposition": "attachment; filename=agenttrust.pub"})


@app.get("/api/tasks/{task_id}/receipt")
async def download_receipt(task_id: str):
    row = active.get().db.execute("SELECT envelope FROM receipts WHERE id=?", (task_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "No signed completion receipt for this run.")
    return JSONResponse(json.loads(row[0]), headers={
        "Content-Disposition": f"attachment; filename=agenttrust-{task_id}.json"})


@app.get("/api/history")
async def history():
    """Latest 50 snapshots, newest first. Earlier snapshots lack credit details."""
    rows = active.get().db.execute("SELECT snapshot FROM runs ORDER BY rowid DESC LIMIT 50")
    return [{key: run.get(key) for key in ("id", "workflow", "scenario", "state", "scores", "credits", "team", "defence")}
            for run in (json.loads(row[0]) for row in rows)]


class Availability(BaseModel):
    available: bool


@app.post("/api/agents/{name}/availability")
async def availability(name: str, change: Availability):
    current, offline = active.get().current, active.get().offline
    if name not in normal:
        raise HTTPException(404, "Choose a normal agent.")
    if current and current["state"] == "running":
        raise HTTPException(409, "Wait for the current run to finish.")
    if change.available:
        offline.discard(name)
    else:
        offline.add(name)
    return {"name": name, "available": name not in offline}


@app.get("/api/state")
async def state():
    session = active.get()
    current, offline, scores = session.current, session.offline, session.scores
    return {"attackers": attacker_history(session.db),
            "visitor": session is not local, "run":current, "offline":sorted(offline), "agents":[dict(name=n, owner=a.owner, skill=a.skill,
            skills=scores[n], tools={s: net.TOOLS[s] for s in a.skills},
            tool=net.TOOLS[a.skill], key=net.keys[n].public_bytes_raw().hex(),
            score=scores[n][a.skill], initial=a.initial, simulation=n not in normal) for n,a in net.agents.items()]}

@app.post("/api/tasks")
async def start(data: Brief):
    session = active.get()
    current, offline, scores = session.current, session.offline, session.scores
    if session is not local:
        if data.model:
            raise HTTPException(422, "Visitor mode uses rules only.")
        if session.db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] >= 60:
            raise HTTPException(429, "Visitor run limit reached. Start a new session.")
    if current and current["state"] == "running":
        raise HTTPException(409, "Task already running")
    if data.workflow == "inventory":
        if data.counts is None or data.scenario != "normal" or data.model or data.priority != "Auto" or data.budget is not None:
            raise HTTPException(422, "Inventory requires three counts in normal rules mode without laptop settings.")
    elif data.budget is None or data.counts is not None:
        raise HTTPException(422, "Laptop tasks require a budget and no stock counts.")
    if not data.brief.strip():
        raise HTTPException(422, "Enter a task brief.")
    if data.workflow == "laptop" and data.priority == "Auto" and net.ambiguous(data.brief):
        raise HTTPException(422, "Choose one ranking priority for this mixed or negative brief.")
    session.current = current = dict(**data.model_dump(), id=uuid.uuid4().hex, state="running", events=[], team={}, decisions=[],
                   attempts=[], offline=sorted(offline) if data.scenario == "normal" else [],
                   scores=scores if data.scenario=="normal" else copy.deepcopy(base))
    current["plan"] = workflows.plan(data.workflow)
    if data.workflow == "inventory":
        current["scope"] = json.dumps(["stock-v1", data.counts])
    record(current, "Task opened · " + data.scenario + " · " + " → ".join(current["plan"]))
    session.worker = asyncio.create_task(execute(current))
    return current

@app.post("/api/tasks/{task_id}/cancel")
async def cancel(task_id: str):
    current = active.get().current
    if not current or current["id"] != task_id or current["state"] != "running":
        raise HTTPException(409, "No matching active task")
    active.get().worker.cancel()
    for item in current["attempts"]:
        if item["status"] == "Assigned":
            item["status"] = "Cancelled"
    current["state"] = "cancelled"
    record(current, "Stopped by operator")
    return current

@app.get("/api/tasks/{task_id}")
async def read(task_id: str):
    row = active.get().db.execute("SELECT snapshot FROM runs WHERE id=?", (task_id,)).fetchone()
    if not row:
        raise HTTPException(404)
    return json.loads(row[0])

app.mount("/", StaticFiles(directory="static", html=True))
