import asyncio
import os
import pytest

os.environ.update(STEP_DELAY="0", AGENT_DB=":memory:")
import app
import network as net

def run(scenario="normal", **kw):
    async def task():
        r = await app.start(app.Brief(brief=kw.get("brief","ML"),budget=kw.get("budget",80000),scenario=scenario))
        await app.worker
        return r
    return asyncio.run(task())

@pytest.mark.parametrize("scenario,evidence", [
    ("impersonation","Mask / Analysis trust 50 → 10"),
    ("reviews","5/5 reviews for Mask rejected"),
    ("bad","Mirage / Analysis trust 98 → 73"),
])
def test_challenges(scenario,evidence):
    before = str(app.scores)
    r = run(scenario)
    assert r["state"] == "completed"
    assert any(evidence in e for e in r["events"])
    assert list(r["team"].values()) == ["Scout","Analyst","Scribe"]
    assert r["result"]["rows"][0]["price"] == 78900
    assert str(app.scores) == before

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
            await app.worker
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
        await app.worker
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
            await app.worker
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
