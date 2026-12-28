import asyncio
import os
import pytest

os.environ.update(STEP_DELAY="0", AGENT_DB=":memory:")
import app
import network as net

def run(scenario="normal", **kw):
    async def task():
        r = await app.start(app.Brief(brief=kw.get("brief","ML"),budget=kw.get("budget",80000),scenario=scenario))
        await app.local.worker
        return r
    return asyncio.run(task())

@pytest.mark.parametrize("scenario,evidence", [
    ("impersonation","Mask / Analysis trust 50 → 10"),
    ("reviews","5/5 reviews for Mask rejected"),
    ("bad","Mirage / Analysis trust 98 → 73"),
])
def test_challenges(scenario,evidence):
    before = str(app.local.scores)
    r = run(scenario)
    assert r["state"] == "completed"
    assert any(evidence in e for e in r["events"])
    assert list(r["team"].values()) == ["Scout","Analyst","Scribe"]
    assert r["result"]["rows"][0]["price"] == 78900
    assert str(app.local.scores) == before

def test_priorities():
    assert run(brief="travel")["result"]["rows"][0]["name"] == "Luma Air"
    assert run(budget=54900)["state"] == "completed"
    assert run(budget=54899)["state"] == "failed"

def test_cancel():
    async def task():
        r = await app.start(app.Brief(brief="ML",budget=80000))
        await asyncio.sleep(0)
        await app.cancel(r["id"])
        with pytest.raises(asyncio.CancelledError):
            await app.local.worker
        assert r["state"] == "cancelled" and "result" not in r
    asyncio.run(task())

def test_policy():
    with pytest.raises(PermissionError):
        net.agents["Scout"].call("compose",None)
    assert not net.valid([net.CATALOG[0]]*3,80000)
    assert not net.valid(net.CATALOG[:3],80000,"gpu")
    assert net.discover("Analysis", {"Analyst":{"Analysis":40},"Delta":{"Analysis":80}},
                        {"Delta","Analyst"},set())[0][0] == "Delta"

def test_signature():
    body = dict(sender="Scout", run="x", tool="filter_catalog", output=[])
    sig = net.agents["Scout"].sign(body)
    expected = ("x","Scout","filter_catalog")
    seen = set()
    assert not net.verify("Scout",dict(body,output=[1]),sig,expected,seen)
    assert net.verify("Scout",body,sig,expected,seen)
    assert not net.verify("Scout",body,sig,expected,seen)

@pytest.mark.parametrize("available", [True,False])
def test_model_policy(monkeypatch, available):
    calls=[]
    async def choose(prompt, options, port):
        calls.append(prompt)
        if not available:
            raise ValueError("offline")
        return ["Travel","gpu","price"][len(calls)-1]
    monkeypatch.setattr(net,"choose",choose)
    async def task():
        r = await app.start(app.Brief(brief="between lectures",budget=80000,model=True))
        await app.local.worker
        return r
    r=asyncio.run(task())
    assert r["result"]["rows"][0]["name"] == ("Luma Air" if available else "Vector Pro")
    assert len(calls) == (3 if available else 1)

def test_comparison_evidence():
    result = run()["result"]
    assert "4 GB more GPU memory" in result["report"]
    assert "₹9,000 more expensive" in result["report"]
    assert "₹1,100 remains" in result["report"]
    assert "only qualifying" in run(budget=54900)["result"]["report"]
    assert "₹78,900" in next(e for e in run("bad")["events"] if "Rejected" in e)


def test_model_cancellation(monkeypatch):
    async def task():
        entered = asyncio.Event()
        async def stall(*args):
            entered.set()
            await asyncio.sleep(30)
        monkeypatch.setattr(net, "choose", stall)
        r = await app.start(app.Brief(brief="ML", budget=80000, model=True))
        await asyncio.wait_for(entered.wait(), 1)
        await app.cancel(r["id"])
        with pytest.raises(asyncio.CancelledError):
            await app.local.worker
        assert r["state"] == "cancelled"
        assert not r["decisions"]
        assert "result" not in r
    asyncio.run(task())

@pytest.mark.parametrize("brief,goal", [
    ("carry my laptop", "Travel"),
    ("lowest possible price", "Value"),
    ("machine learning", "ML"),
    ("cheap portable laptop", None),
    ("flight simulator", None),
])
def test_goal_signals(brief, goal):
    assert net.explicit_goal(brief) == goal


def test_snapshot_history():
    previous = run()
    attack = run("bad")
    history = asyncio.run(app.history())
    assert [entry["id"] for entry in history[:2]] == [attack["id"], previous["id"]]
    assert len(attack["times"]) == len(attack["events"])
    assert attack["times"] == sorted(attack["times"])
    assert {"agent": "Mirage", "skill": "Analysis", "before": 98, "after": 73} in history[0]["credits"]
    assert not any(item["agent"] == "Mirage" for item in history[1]["credits"])


def test_restart_preserves_keys_and_reward_limits(tmp_path):
    import json
    import subprocess
    import sys

    database = tmp_path / "test.db"
    env = dict(os.environ, AGENT_DB=str(database), STEP_DELAY="0")
    script = """
import asyncio, json, app
async def exercise():
    r = await app.start(app.Brief(brief='ML',budget=80000))
    await app.local.worker
    print(json.dumps(await app.state()))
asyncio.run(exercise())
"""
    def boot():
        return subprocess.run([sys.executable, "-c", script], env=env,
                              capture_output=True, text=True)

    first = json.loads(boot().stdout)
    second = json.loads(boot().stdout)
    assert first["agents"] == second["agents"]
    assert sum("Credit withheld" in e for e in second["run"]["events"]) == 3
    directory = tmp_path / "test.db.agentkeys"
    assert directory.stat().st_mode & 0o077 == 0
    scout = directory / "Scout"
    assert scout.stat().st_mode & 0o077 == 0
    scout.write_bytes((directory / "Delta").read_bytes())
    assert "Identity mismatch" in boot().stderr
    scout.unlink()
    assert boot().returncode != 0


def test_owner_limits(monkeypatch):
    owner = "Test owner"
    now = [100000]
    monkeypatch.setattr(app.time, "time", lambda: now[0])
    with app.db:
        assert not app.reward_limit(owner, "Analysis", "one")
        assert "already" in app.reward_limit(owner, "Analysis", "one")
        assert not app.reward_limit(owner, "Analysis", "two")
        assert "24 hours" in app.reward_limit(owner, "Analysis", "three")
        assert not app.reward_limit(owner, "Writing", "one")
        now[0] += 86401
        assert not app.reward_limit(owner, "Analysis", "three")
        assert "already" in app.reward_limit(owner, "Analysis", "one")


@pytest.mark.parametrize("brief", ["not ML", "cheap portable laptop", "I don't want GPU performance"])
def test_priority_resolution(brief):
    async def scenario():
        with pytest.raises(app.HTTPException) as err:
            await app.start(app.Brief(brief=brief,budget=80000))
        assert err.value.status_code == 422
        r = await app.start(app.Brief(brief=brief,budget=80000,priority="Travel"))
        await app.local.worker
        assert r["result"]["metric"] == "grams"
    asyncio.run(scenario())


def test_independent_skill_scores(monkeypatch):
    monkeypatch.setitem(app.local.scores["Delta"], "Writing", 96)
    monkeypatch.setitem(app.local.scores["Scribe"], "Writing", 65)
    before = app.local.scores["Delta"]["Analysis"]
    r = run(budget=95000, brief="Value")
    assert r["team"]["Writing"] == "Delta"
    assert r["scores"]["Delta"]["Writing"] == 100
    assert r["scores"]["Delta"]["Analysis"] == before


@pytest.mark.parametrize("wrong", [[], None, [{"name": "unknown"}], ["garbage"]])
def test_malformed_analysis_recovery(monkeypatch, wrong):
    monkeypatch.setattr(net.agents["Mirage"], "call", lambda *_: wrong)
    r = run("bad")
    assert r["state"] == "completed"
    assert r["scores"]["Mirage"]["Analysis"] == 73
    assert r["team"]["Analysis"] == "Analyst"


def test_availability_and_saved_decisions(monkeypatch):
    monkeypatch.setattr(app.local, "offline", set())
    def switch(name, value):
        asyncio.run(app.availability(name, app.Availability(available=value)))
    switch("Analyst", False)
    alternate = run()
    assert alternate["team"]["Analysis"] == "Delta"
    assert alternate["team"]["Writing"] != "Delta"
    switch("Delta", False)
    backup = run()
    assert net.agents[backup["team"]["Analysis"]].owner == "Shadow"
    for name in app.normal:
        if "Analysis" in net.agents[name].skills:
            switch(name, False)
    blocked = run()
    assert blocked["state"] == "failed" and "result" not in blocked
    assert blocked["attempts"][-1]["status"] == "Blocked"
    assert all(c["reason"] == "Offline" for c in blocked["attempts"][-1]["candidates"])
    isolated = run("bad")
    assert isolated["offline"] == [] and isolated["team"]["Analysis"] == "Analyst"
    switch("Analyst", True)
    switch("Delta", True)
    saved = asyncio.run(app.read(alternate["id"]))
    assert saved["offline"] == ["Analyst"]
    assert saved["attempts"][1]["candidates"][-1]["reason"] == "Offline"


def test_investigation_evidence():
    r = run("bad")
    saved = asyncio.run(app.read(r["id"]))
    first, replacement = saved["attempts"][1:3]
    assert first["agent"] == "Mirage" and first["signature"] and first["permission"]
    assert not first["valid"] and first["status"] == "Rejected"
    assert (first["before"], first["after"]) == (98, 73)
    assert first["discrepancies"] == [dict(product="Vector Pro",submitted=1,expected=78900)]
    assert replacement["agent"] == "Analyst" and replacement["status"] == "Verified"
    assert replacement["candidates"][-1]["reason"] == "Rejected earlier in this run"
    assert run("impersonation")["attempts"][0]["signature"] is False
    reviews = run("reviews")["attempts"][-1]["reviews"]
    assert len(reviews) == 5 and all(not rev["accepted"] for rev in reviews)


def test_active_roster_lock():
    async def test():
        r = await app.start(app.Brief(brief="ML",budget=80000))
        with pytest.raises(app.HTTPException) as error:
            await app.availability("Scout",app.Availability(available=False))
        assert error.value.status_code == 409
        await app.cancel(r["id"])
        with pytest.raises(asyncio.CancelledError):
            await app.local.worker
    asyncio.run(test())
    with pytest.raises(app.HTTPException) as error:
        asyncio.run(app.availability("Mirage",app.Availability(available=False)))
    assert error.value.status_code == 404


@pytest.mark.parametrize("scenario,reason", [
    ("omit","missing qualifying product"), ("reverse","incorrect ranking"),
    ("duplicate","duplicate catalog entry"), ("subtle","₹78,899"),
])
def test_lab_variants(scenario, reason):
    r = run(scenario)
    assert r["defence"] == "blocked" and r["state"] == "completed"
    failed = r["attempts"][1]
    assert failed["signature"] and not failed["valid"] and reason in failed["detail"]
    assert r["result"]["rows"][0]["price"] == 78900
    assert r["team"]["Analysis"] == "Analyst"


def test_unexercised_scenario():
    r = run("reverse",budget=54900)
    assert r["state"] == "failed" and "defence" not in r
    with pytest.raises(app.HTTPException) as err:
        asyncio.run(app.download_receipt(r["id"]))
    assert err.value.status_code == 404


def test_receipt_export(tmp_path):
    import json
    import subprocess
    import sys
    import receipt
    from cryptography.exceptions import InvalidSignature

    r = run("bad")
    raw = asyncio.run(app.download_receipt(r["id"])).body
    key = asyncio.run(app.public_key()).body.decode()
    envelope = json.loads(raw)
    assert receipt.verify(envelope, key) == r
    keyfile, proof = tmp_path / "issuer.pub", tmp_path / "receipt.json"
    keyfile.write_text(key)
    proof.write_bytes(raw)
    command = [sys.executable, "receipt.py", str(proof), "--key", str(keyfile)]
    assert subprocess.run(command, capture_output=True).returncode == 0
    with pytest.raises(InvalidSignature):
        receipt.verify(envelope, net.keys["Scout"].public_bytes_raw().hex())
    envelope["payload"] = envelope["payload"].replace("Vector Pro", "Other")
    proof.write_text(json.dumps(envelope))
    assert subprocess.run(command, capture_output=True).returncode == 1


def test_lab_miss_is_counted(monkeypatch):
    monkeypatch.setattr(net.agents["Mirage"], "call", lambda tool, data: net.agents["Analyst"].call(tool, data))
    assert run("bad")["defence"] == "missed"


def stock_run(counts):
    async def exercise():
        r = await app.start(app.Brief(brief="Warehouse", workflow="inventory", counts=counts))
        await app.local.worker
        return r
    return asyncio.run(exercise())


def test_inventory_planning_and_receipt():
    import json
    import receipt
    r = stock_run([38,18,13])
    assert r["plan"] == ["Intake","Reconcile","Audit","Summary"]
    assert len(set(r["team"].values())) == 4
    assert [p["variance"] for p in r["result"]["rows"]] == [-2,0,1]
    assert r["result"]["flagged"] == ["Keyboards","Docks"]
    envelope = json.loads(asyncio.run(app.download_receipt(r["id"])).body)
    assert receipt.verify(envelope, asyncio.run(app.public_key()).body.decode()) == r
    matched = stock_run([40,18,12])
    assert matched["plan"] == ["Intake","Reconcile","Summary"]
    assert matched["result"]["flagged"] == []


def test_independent_auditor(monkeypatch):
    monkeypatch.setattr(app.local, "offline", {"Analyst"})
    r = stock_run([40,17,12])
    assert r["team"]["Reconcile"] == "Delta"
    assert r["team"]["Audit"] == "Echo"
    app.local.offline.add("Echo")
    blocked = stock_run([40,17,12])
    assert blocked["state"] == "failed" and "result" not in blocked
    assert blocked["attempts"][-1]["skill"] == "Audit"


def test_stock_rejects_bad_count(monkeypatch):
    monkeypatch.setattr(net.agents["Analyst"], "call", lambda *_: [])
    monkeypatch.setitem(app.local.scores["Analyst"], "Reconcile", 95)
    r = stock_run([40,18,11])
    assert r["team"]["Reconcile"] == "Delta"
    assert r["attempts"][1]["status"] == "Rejected"
    assert r["result"]["flagged"] == ["Docks"]


@pytest.mark.parametrize("counts", [[-1,1,2],[1,2],[True,1,2],[0,1,10001]])
def test_count_bounds(counts):
    with pytest.raises(ValueError):
        app.Brief(brief="stock",workflow="inventory",counts=counts)


def test_preference_order():
    assert net.explicit_goal("I prefer portability over GPU power") == "Travel"
    assert net.explicit_goal("Prioritize machine learning over travel") == "ML"
    assert net.ambiguous("Do not prioritize portability over price")


def test_audit_cannot_modify_report_rows():
    import workflows
    stock = workflows.StockRun([40,18,13])
    stock.rows = workflows.reconcile(workflows.intake(stock.counts))
    other = stock.inputs("Audit")
    other[2]["variance"] = True
    assert not stock.check("Reconcile", other)
    assert stock.check("Reconcile", stock.rows)


def test_attacker_ledger_survives_restart(tmp_path):
    import subprocess
    import sys
    env = dict(os.environ, AGENT_DB=str(tmp_path / "ledger.db"), STEP_DELAY="0")
    script = """
import asyncio, app
async def perform():
    for scenario in ("impersonation", "bad", "bad"):
        r = await app.start(app.Brief(scenario=scenario,brief="ML",budget=80000))
        await app.local.worker
        assert r["state"] == "completed"
        if scenario == "bad":
            assert r["scores"]["Mirage"]["Analysis"] == 73
asyncio.run(perform())
"""
    subprocess.run([sys.executable, "-c", script], env=env, check=True)
    verify = """
import asyncio, app
state = asyncio.run(app.state())
ledger = {x["agent"]: x for x in state["attackers"]}
assert ledger["Mask"]["remaining"] == 10
assert ledger["Mirage"]["remaining"] == 48
assert ledger["Mirage"]["incidents"] == 2
assert app.local.scores["Mirage"]["Analysis"] == 98
"""
    subprocess.run([sys.executable, "-c", verify], env=env, check=True)


def test_review_control_and_accountability():
    r = run("reviews")
    good = r["peer_review"]
    assert good["shared_work"] and good["accepted"] and good["signature"]
    assert (good["before"], good["after"]) == (90, 91)
    assert all(not x["shared_work"] and x["same_owner"] for x in r["attempts"][-1]["reviews"])
    assert r["scores"]["Alias1"]["Analysis"] == 45
    assert r["scores"]["Mask"]["Analysis"] == 50


def test_review_conditions_are_independent():
    assert not net.review_allowed("Alias1", "Mask", {"Alias1", "Mask"})
    assert not net.review_allowed("Scribe", "Analyst", {"Scribe"})
    assert net.review_allowed("Scribe", "Analyst", {"Scribe", "Analyst"})
    assert not net.review_allowed("Scribe", "Scribe", {"Scribe"})


def test_review_cannot_farm_repeats(monkeypatch):
    import sqlite3
    fresh = app.workspace(sqlite3.connect(":memory:"))
    token = app.active.set(fresh)
    async def exercise():
        for _ in range(2):
            r = await app.start(app.Brief(brief="ML",budget=80000))
            await fresh.worker
            assert r["peer_review"]["accepted"]
            assert r["scores"]["Analyst"]["Analysis"] == 91
        assert r["peer_review"]["before"] == r["peer_review"]["after"]
        assert net.agents["Scribe"].rate_comparison(dict(r["result"],rows=[]),80000) == 1
        assert not app.evaluate_review(r,"Scribe","Analyst",5,lambda *args: False)["accepted"]
    try:
        asyncio.run(exercise())
    finally:
        fresh.db.close()
        app.active.reset(token)


def test_second_endorsement_cannot_stack():
    task = run("reviews")
    review = app.evaluate_review(task, "Scribe", "Analyst", 5, lambda *args: True)
    assert review["accepted"]
    assert review["before"] == review["after"] == 91
    assert not app.evaluate_review(task, "Scribe", "Analyst", 6, lambda *args: True)["accepted"]
    assert all(item["before"] == item["after"] == 50 for item in task["attempts"][-1]["reviews"])
