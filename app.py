import asyncio
import copy
import json
import os
import sqlite3
import uuid
import time
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import network as net
from identity import load_keys

app = FastAPI()
database = os.getenv("AGENT_DB", "agent.db")
db = sqlite3.connect(database, check_same_thread=False)
load_keys(db, database, net.agents)
net.keys.update({n: a.key.public_key() for n, a in net.agents.items()})
db.execute("""CREATE TABLE IF NOT EXISTS rewards (
    owner TEXT, skill TEXT, scope TEXT, awarded REAL,
    PRIMARY KEY(owner, skill, scope))""")
db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, snapshot TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS trust (id INTEGER PRIMARY KEY, scores TEXT)")
base = {n: a.skills for n, a in net.agents.items()}
normal = {n for n,a in net.agents.items() if a.owner != "Shadow"}
saved = db.execute("SELECT scores FROM trust WHERE id=1").fetchone()
scores = json.loads(saved[0]) if saved else copy.deepcopy(base)
for agent, skills in base.items():
    for skill, initial in skills.items():
        scores.setdefault(agent, {}).setdefault(skill, initial)
latest = db.execute("SELECT snapshot FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
current = json.loads(latest[0]) if latest else None
worker = None
delay = float(os.getenv("STEP_DELAY", "1.1"))

class Brief(BaseModel):
    brief: str = Field(min_length=1, max_length=300)
    budget: int = Field(gt=0, le=10000000)
    scenario: Literal["normal","impersonation","reviews","bad"] = "normal"
    model: bool = False
    priority: Literal["Auto", "Travel", "Value", "ML"] = "Auto"

def record(r, message):
    r["events"].append(message)
    r.setdefault("times", [None] * (len(r["events"]) - 1)).append(time.time())
    with db:
        db.execute("INSERT INTO runs VALUES (?,?) ON CONFLICT(id) DO UPDATE SET snapshot=excluded.snapshot",
                   (r["id"], json.dumps(r)))
        if r["scenario"] == "normal":
            db.execute("INSERT OR REPLACE INTO trust VALUES (1,?)", (json.dumps(scores),))

if current and current["state"] == "running":
    current["state"] = "failed"
    record(current, "Interrupted by server restart.")

def reward_limit(owner, skill, scope):
    now = time.time()
    if db.execute("SELECT 1 FROM rewards WHERE owner=? AND skill=? AND scope=?",
                  (owner, skill, scope)).fetchone():
        return "equivalent work already credited"
    count = db.execute("SELECT COUNT(*) FROM rewards WHERE owner=? AND skill=? AND awarded>?",
                       (owner, skill, now - 86400)).fetchone()[0]
    if count >= 2:
        return "owner reached two rewards for this skill in 24 hours"
    db.execute("INSERT INTO rewards VALUES (?,?,?,?)", (owner, skill, scope, now))


def credit(r, name, skill, delta, reason):
    if delta > 0 and r["scenario"] == "normal":
        # record() commits the reservation and the score in the same transaction.
        limit = reward_limit(net.agents[name].owner, skill, r["scope"])
        if limit:
            reason += f" · Credit withheld ({limit})"
            delta = 0
    trust = r["scores"][name]
    old = trust[skill]
    trust[skill] = max(0, min(100, old + delta))
    r.setdefault("credits", []).append(dict(agent=name, skill=skill, before=old, after=trust[skill]))
    record(r, f"{reason} · {name} / {skill} trust {old} → {trust[skill]}")

async def execute(r):
    seen, excluded = set(), set()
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
                raise ValueError("Impersonation succeeded")
            credit(r, "Mask", "Analysis", -40, "Mask claimed Analyst · invalid signature rejected · Analyst 85 → 85")
        elif scenario == "reviews":
            blocked = 0
            for i in range(1, 6):
                alias = f"Alias{i}"
                if accept(alias, "review", {"target":"Mask","stars":5}) and not net.review_allowed(alias, "Mask", set()):
                    blocked += 1
            record(r, f"{blocked}/5 reviews for Mask rejected · same owner, no completed task · Mask 50 → 50")
        elif scenario == "bad":
            allowed.add("Mirage")

        for skill, tool in net.TOOLS.items():
            while True:
                choices = net.discover(skill, r["scores"], allowed, excluded | set(r["team"].values()))
                if not choices:
                    raise ValueError(f"No eligible {skill} agent")
                name = choices[0][0]
                actor = net.agents[name]
                r["team"][skill] = name
                record(r, f"{skill} assigned to {name} · highest eligible score · " +
                       ", ".join(f"{n} {s}" for n,s in choices))
                await asyncio.sleep(delay)
                if skill == "Research":
                    brief = r["brief"].lower()
                    explicit = net.explicit_goal(brief) if r["priority"] == "Auto" else r["priority"]
                    if r["priority"] != "Auto":
                        record(r, f"Operator selected {explicit}")
                    default = explicit or "ML"
                    priority = await decide(
                        'Classify laptop use as Travel, ML or Value.\n'
                        'Request: I need something inexpensive.\nAnswer: "Value"\n'
                        'Request: running neural networks.\nAnswer: "ML"\n'
                        'Request: bringing it to work by bus.\nAnswer: "Travel"\n'
                        f'Request: {brief}',
                        ["Travel", "Value", "ML"], default)
                    if explicit and priority != explicit:
                        record(r, f"Overrode {priority} · applied priority is {explicit}")
                        priority = explicit
                    rows = actor.call(tool, r["budget"])
                    if not rows:
                        raise ValueError("No laptops within budget. Try ₹54,900 or more.")
                    ok = accept(name, tool, [priority, rows]) and net.valid(rows, r["budget"])
                    r["scope"] = json.dumps([priority, sorted(p["name"] for p in rows)])
                    detail = f"{priority} · {len(rows)} affordable models"
                elif skill == "Analysis":
                    metric = net.POLICY[priority]
                    proposed = await decide('Match laptop needs to specifications.\n'
                                            'Value\nAnswer: "price"\nTravel\nAnswer: "grams"\nML\nAnswer: "gpu"\n'
                                            + priority,
                                            list(net.LABEL), metric)
                    if proposed != metric:
                        record(r, f"Overrode {proposed} · {priority} requires {metric}")
                    comparison = actor.call(tool, (rows, metric))
                    ok = accept(name, tool, comparison) and net.valid(comparison, r["budget"], metric)
                    detail = net.LABEL[metric]
                    if not ok:
                        excluded.add(name)
                        credit(r, name, skill, -25,
                               f"Rejected comparison · {net.rejection_reason(comparison)} · rediscovering")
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
                    ok = accept(name, tool, report) and report == net.compose(*facts)
                    detail = "report ready"
                if not ok:
                    raise ValueError("Verification failed")
                credit(r, name, skill, 5, f"Verified · {detail}")
                break
        r.update(state="completed", result=dict(report=report, rows=comparison, priority=priority, metric=metric, secondary=secondary))
        record(r, "Recommendation delivered")
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        r["state"] = "failed"
        record(r, str(exc) if isinstance(exc, ValueError) else type(exc).__name__)

@app.get("/api/history")
async def history():
    """Latest 50 snapshots, newest first. Earlier snapshots lack credit details."""
    rows = db.execute("SELECT snapshot FROM runs ORDER BY rowid DESC LIMIT 50")
    return [{key: run.get(key) for key in ("id", "scenario", "state", "scores", "credits", "team")}
            for run in (json.loads(row[0]) for row in rows)]


@app.get("/api/state")
async def state():
    return {"run":current, "agents":[dict(name=n, owner=a.owner, skill=a.skill,
            skills=scores[n], tools={s: net.TOOLS[s] for s in a.skills},
            tool=net.TOOLS[a.skill], key=net.keys[n].public_bytes_raw().hex(),
            score=scores[n][a.skill], initial=a.initial, simulation=n not in normal) for n,a in net.agents.items()]}

@app.post("/api/tasks")
async def start(data: Brief):
    global current, worker
    if current and current["state"] == "running":
        raise HTTPException(409, "Task already running")
    if not data.brief.strip():
        raise HTTPException(422, "Enter a laptop use.")
    if data.priority == "Auto" and net.ambiguous(data.brief):
        raise HTTPException(422, "Choose one ranking priority for this mixed or negative brief.")
    current = dict(**data.model_dump(), id=uuid.uuid4().hex, state="running", events=[], team={}, decisions=[],
                   scores=scores if data.scenario=="normal" else copy.deepcopy(base))
    record(current, "Task opened · " + data.scenario)
    worker = asyncio.create_task(execute(current))
    return current

@app.post("/api/tasks/{task_id}/cancel")
async def cancel(task_id: str):
    if not current or current["id"] != task_id or current["state"] != "running":
        raise HTTPException(409, "No matching active task")
    worker.cancel()
    current["state"] = "cancelled"
    record(current, "Stopped by operator")
    return current

@app.get("/api/tasks/{task_id}")
async def read(task_id: str):
    row = db.execute("SELECT snapshot FROM runs WHERE id=?", (task_id,)).fetchone()
    if not row:
        raise HTTPException(404)
    return json.loads(row[0])

app.mount("/", StaticFiles(directory="static", html=True))
