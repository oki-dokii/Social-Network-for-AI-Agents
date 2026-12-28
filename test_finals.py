"""Unit checks and live process tests. No Ollama or external network required."""

import os
import subprocess
import sys
import time
from contextlib import contextmanager

import httpx
import pytest

from finals.protocol import BRIEF, SERVICES, SOURCES, Rejected
from finals.trust import DAY, Ledger
from finals.verify import check, check_trial


def test_grounding():
    task = dict(brief=BRIEF, sources=SOURCES, catalog=True, Research=dict(sources=[1, 2, 3, 4]))
    for text in [
        "Vector Pro costs INR 54900",
        "Vector Pro at INR 1",
        "Vector Pro under INR 800:00",
    ]:
        with pytest.raises(Rejected):
            check("Write", task, dict(sources=[1, 2, 3, 4], quotes=SOURCES, text=text))
    assert not check_trial(dict(rows=[1, 2], limit=1), [2])


def test_decay_escrow_and_collusion(tmp_path):
    book = Ledger(tmp_path / "state")
    for name in ["A", "B"]:
        book.cards[name] = dict(
            owner=name, scores={"Research": 60}, updated={"Research": time.time() - DAY}
        )
    assert book.score("A", "Research") == 59.2
    book.cards["A"]["sponsor"] = "B"
    book.stake("A", "Research", "first")
    recovered = Ledger(tmp_path / "state")
    assert recovered.score("A", "Research") == 59.2
    book.settle("first", "fail")
    assert book.score("A", "Research") == 49.2 and book.score("B", "Research") == 54.2

    def rate(a, b, i):
        return book.review(
            dict(proofs={x: {"skill": "Research"} for x in "AB"}, proof="ok", work=i),
            a,
            b,
            dict(target=b, stars=5, proof="ok"),
        )

    assert rate("A", "B", 1) == 0.49
    assert rate("B", "A", 2) == 0.05
    with pytest.raises(Rejected):
        rate("A", "B", 1)
    rate("A", "B", 3)
    rate("A", "B", 4)
    with pytest.raises(Rejected):
        rate("A", "B", 5)


@contextmanager
def cluster(path):
    base = int(os.getenv("TEST_PORT", "18470"))
    procs = {}
    try:
        for i, name in enumerate(["api", *SERVICES]):
            module = "finals.api" if i == 0 else "finals.worker"
            procs[name] = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    module + ":app",
                    "--port",
                    str(base + i),
                    "--log-level",
                    "error",
                ],
                env=dict(
                    os.environ,
                    AGENT=name,
                    BASE_PORT=str(base),
                    STATE_DIR=str(path),
                    STEP_DELAY=".35",
                ),
            )
        with httpx.Client(base_url=f"http://127.0.0.1:{base}", trust_env=False) as c:
            for _ in range(300):
                try:
                    cards = c.get("/state").json()["cards"]
                    if len(cards) == 6 and not any(x["probation"] for x in cards.values()):
                        break
                except httpx.ConnectError:
                    pass
                time.sleep(0.1)
            else:
                raise AssertionError("Cluster startup timeout")
            yield c, procs
    finally:
        for p in procs.values():
            if p.poll() is None:
                p.terminate()
        for p in procs.values():
            p.wait(timeout=10)


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    with cluster(tmp_path_factory.mktemp("cluster")) as services:
        yield services


@pytest.mark.parametrize("case", ["impersonate", "replay", "tamper", "result"])
def test_identity_attacks(live, case):
    c, _ = live
    verdict = c.post("/lab/" + case).json()
    assert verdict["blocked"]
    assert verdict["reason"] == (
        "Expired or replayed challenge" if case == "replay" else "Signature mismatch"
    )


def until(c, predicate):
    for _ in range(300):
        state = c.get("/state").json()
        if predicate(state["run"]):
            return state
        time.sleep(0.04)
    raise AssertionError(state["run"]["history"])


def done(c):
    state = until(c, lambda r: r["state"] != "running")
    assert state["run"]["state"] == "completed", state["run"]["history"]
    assert not state["holds"]
    return state["run"]


def test_live_network(live):
    c, procs = live

    def start():
        c.post("/run", json=dict(model=False)).raise_for_status()

    assert c.post("/register/unknown").status_code == 409
    newcomer = c.post("/register/Nova?sponsor=Scout").json()
    assert newcomer["probation"] and newcomer["scores"]["Research"] == 20
    pledge = newcomer["guarantee"]["body"]
    assert pledge["agent"] == "Scout" and pledge["output"]["public"] == newcomer["public"]
    start()
    first = done(c)
    assert "Nova" not in first["proofs"]
    assert c.post("/lab/reviews").json()["blocked"]
    assert c.post("/reviews/Quill/Scout").json()["credit"] > 0
    assert c.post("/reviews/Quill/Scout").status_code == 409
    assert c.post("/qualify/Nova").json()["qualified"]
    assert c.post("/qualify/Nova").status_code == 409
    c.post("/lab/bad").raise_for_status()
    attacked = done(c)
    assert any("Nova rejected · Source text mismatch" in x for x in attacked["history"])
    cards = c.get("/state").json()["cards"]
    assert cards["Nova"]["scores"]["Research"] == 50
    assert cards["Scout"]["scores"]["Research"] < 61
    assert len({c["public"] for c in cards.values()}) == 7
    assert "Shadow" in {cards[x]["owner"] for x in ("Ray", "Lens")}
    start()
    current = until(c, lambda r: r["stage"] == "Research" and r["agent"])["run"]
    killed = current["agent"]
    procs[killed].kill()
    procs[killed].wait()
    recovered = done(c)
    assert recovered["id"] == current["id"] and killed not in recovered["proofs"]
    assert any(killed + " rejected" in x for x in recovered["history"])
    start()
    agent = until(c, lambda r: r["agent"])["run"]["agent"]
    c.post(f"/agents/{agent}/pause").raise_for_status()
    assert agent not in done(c)["proofs"]
    start()
    until(c, lambda r: r["agent"])
    assert c.post("/stop").json()["state"] == "stopped"
    assert not c.get("/state").json()["holds"]
