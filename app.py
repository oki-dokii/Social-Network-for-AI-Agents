import asyncio
import copy
import json
import os
import sqlite3
import uuid
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import network as net

app = FastAPI()
db = sqlite3.connect(os.getenv("AGENT_DB", "agent.db"), check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, snapshot TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS trust (id INTEGER PRIMARY KEY, scores TEXT)")
base = {n: {a.skill: a.initial} for n, a in net.agents.items()}
normal = {n for n,a in net.agents.items() if a.owner != "Shadow"}
saved = db.execute("SELECT scores FROM trust WHERE id=1").fetchone()
scores = json.loads(saved[0]) if saved else copy.deepcopy(base)
latest = db.execute("SELECT snapshot FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
current = json.loads(latest[0]) if latest else None
worker = None
delay = float(os.getenv("STEP_DELAY", "1.1"))

class Brief(BaseModel):
    brief: str = Field(min_length=1, max_length=300)
    budget: int = Field(gt=0, le=10000000)
    scenario: Literal["normal","impersonation","reviews","bad"] = "normal"
    model: bool = False

def record(r, message):
    r["events"].append(message)
    with db:
        db.execute("INSERT INTO runs VALUES (?,?) ON CONFLICT(id) DO UPDATE SET snapshot=excluded.snapshot",
                   (r["id"], json.dumps(r)))
        if r["scenario"] == "normal":
            db.execute("INSERT OR REPLACE INTO trust VALUES (1,?)", (json.dumps(scores),))

if current and current["state"] == "running":
    current["state"] = "failed"
    record(current, "Interrupted by server restart.")

def credit(r, name, delta, reason):
    skill = net.agents[name].skill
    trust = r["scores"][name]
    old = trust[skill]
    trust[skill] = max(0, min(100, old + delta))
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
        if model_enabled:
            try:
                result = await net.choose(prompt, options, int(os.getenv("MODEL_PORT", "11434")))
                record(r, f"Qwen · {result}")
                return result
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                model_enabled = False
                record(r, f"Model unavailable or invalid · using rules ({default})")
        return default

    try:
        await asyncio.sleep(delay)
        if scenario == "impersonation":
            if accept("Mask", "compare", [], "Analyst"):
                raise ValueError("Impersonation succeeded")
            credit(r, "Mask", -40, "Mask claimed Analyst · invalid signature rejected · Analyst 85 → 85")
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
                choices = net.discover(skill, r["scores"], allowed, excluded)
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
                    default = ("Travel" if any(w in brief for w in ["light","travel","portable"])
                               else "Value" if any(w in brief for w in ["cheap","value","lowest"]) else "ML")
                    priority = await decide("Classify laptop use: " + brief, list(net.POLICY), default)
                    rows = actor.call(tool, r["budget"])
                    if not rows:
                        raise ValueError("No laptops within budget. Try ₹54,900 or more.")
                    ok = accept(name, tool, [priority, rows]) and net.valid(rows, r["budget"])
                    detail = f"{priority} · {len(rows)} affordable models"
                elif skill == "Analysis":
                    metric = net.POLICY[priority]
                    proposed = await decide(f"Choose ranking field for {priority}. ML uses gpu, Travel grams, Value price.",
                                            list(net.LABEL), metric)
                    if proposed != metric:
                        record(r, f"Overrode {proposed} · {priority} requires {metric}")
                    comparison = actor.call(tool, (rows, metric))
                    ok = accept(name, tool, comparison) and net.valid(comparison, r["budget"], metric)
                    detail = net.LABEL[metric]
                    if not ok:
                        excluded.add(name)
                        credit(r, name, -25, f"Rejected comparison · {comparison[0]['name']} quoted ₹{comparison[0]['price']} fails catalog check · rediscovering")
                        await asyncio.sleep(delay)
                        continue
                else:
                    style = await decide("Pick a report style for " + r["brief"], ["Direct","Advisory"], "Direct")
                    report = actor.call(tool, (comparison, metric, style))
                    ok = accept(name, tool, report) and comparison[0]["name"] in report
                    detail = "report ready"
                if not ok:
                    raise ValueError("Verification failed")
                credit(r, name, 5, f"Verified · {detail}")
                break
        r.update(state="completed", result=dict(report=report, rows=comparison))
        record(r, "Recommendation delivered")
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        r["state"] = "failed"
        record(r, str(exc) if isinstance(exc, ValueError) else type(exc).__name__)

@app.get("/api/state")
async def state():
    return {"run":current, "agents":[dict(name=n, owner=a.owner, skill=a.skill,
            tool=net.TOOLS[a.skill], key=net.keys[n].public_bytes_raw().hex(),
            score=scores[n][a.skill], simulation=n not in normal) for n,a in net.agents.items()]}

@app.post("/api/tasks")
async def start(data: Brief):
    global current, worker
    if current and current["state"] == "running":
        raise HTTPException(409, "Task already running")
    current = dict(**data.model_dump(), id=uuid.uuid4().hex, state="running", events=[], team={},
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
