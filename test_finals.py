"""Unit checks and live process tests. No Ollama or external network required."""

import os
import subprocess
import sys
import time
from contextlib import contextmanager

import httpx
import pytest

from finals.discovery import semantic_match
from finals.protocol import (
    BRIEF,
    SERVICES,
    SOURCES,
    Rejected,
    check_signature,
    worker_module,
    worker_port,
)
from finals.trust import DAY, Ledger, eigentrust_scores
from finals.verify import check, check_entity_number_bindings, check_trial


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


def test_three_node_collusion_ring_and_hash_chain(tmp_path):
    book = Ledger(tmp_path / "ring")
    for name in ["A", "B", "C"]:
        book.cards[name] = dict(
            owner=name, scores={"Research": 60}, updated={"Research": time.time()}
        )

    def rate(a, b, i):
        return book.review(
            dict(proofs={x: {"skill": "Research"} for x in "ABC"}, proof="ok", work=i),
            a,
            b,
            dict(target=b, stars=5, proof="ok"),
        )

    assert rate("A", "B", 1) == 0.6
    # B is now 60.6 -> round(60.6 / 100, 2) == 0.61
    assert rate("B", "C", 2) == 0.61
    # Closing the 3-node ring A -> B -> C -> A is discounted by 90%.
    assert rate("C", "A", 3) == 0.06
    scores = eigentrust_scores(book.data["reviews"])
    assert set(scores) == {"A", "B", "C"}
    assert abs(sum(scores.values()) - 1.0) < 0.01

    assert book.verify_chain()["valid"] is True
    book.data["chain"][1]["message"] = "Tampered log entry"
    broken = book.verify_chain()
    assert broken["valid"] is False and broken["broken_at"] == 1


def test_semantic_discovery_and_general_bindings():
    gpu_score = semantic_match("machine learning notebook under budget", "gpu laptop learning", 90)
    travel_score = semantic_match("machine learning notebook under budget", "travel schools", 90)
    assert gpu_score > travel_score

    evidence = [
        "Alpha Phone costs INR 20000 with 6 GB memory.",
        "Beta Phone costs INR 35000 with 12 GB memory.",
    ]
    # Swapped price and swapped unit on a NON-catalog brief are both caught.
    with pytest.raises(Rejected, match="Product and price disagree"):
        check_entity_number_bindings(evidence, "Alpha Phone costs INR 35000.")
    with pytest.raises(Rejected, match="GB value disagree"):
        check_entity_number_bindings(evidence, "Alpha Phone has 12 GB memory.")
    check_entity_number_bindings(evidence, "Alpha Phone costs INR 20000 with 6 GB memory.")


@contextmanager
def cluster(path):
    base = int(os.getenv("TEST_PORT", "18470"))
    procs = {}
    try:
        for i, name in enumerate(["api", *SERVICES]):
            module = "finals.api" if i == 0 else worker_module(name)
            procs[name] = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    module + ":app",
                    "--port",
                    str(base if not i else worker_port(base, name)),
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


@pytest.mark.parametrize(
    "case", ["impersonate", "impersonate_signed", "replay", "tamper", "result"]
)
def test_identity_attacks(live, case):
    c, _ = live
    verdict = c.post("/lab/" + case).json()
    assert verdict["blocked"]
    if case == "impersonate_signed":
        assert verdict["penalized"] == "Delta"
        assert verdict["trust_delta"] == -10
        assert c.get("/state").json()["cards"]["Scout"]["scores"]["Research"] >= 60
    else:
        assert verdict["trust_delta"] == 0
    assert verdict["reason"].split(" · ")[0] == (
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


@pytest.mark.parametrize("model", [False, True])
def test_irrelevant_source_never_opens_escrow(live, model):
    c, _ = live
    before = c.get("/state").json()
    r = c.post(
        "/run",
        json=dict(
            brief="What is the capital of France?", sources=["Bananas are yellow."], model=model
        ),
    )
    assert r.status_code == 409 and "Insufficient evidence" in r.json()["detail"]
    assert before["events"] == c.get("/state").json()["events"]


def test_relevance_checks_citations_and_answer():
    rows = ["Paris is the capital of France.", "Bananas are yellow."]
    task = dict(brief="What is the capital of France?", sources=rows, Research=dict(sources=[1, 2]))
    check("Write", task, dict(text="Paris", sources=[1], quotes=rows[:1]))
    for ids in [[1], [2], [1, 2]]:
        with pytest.raises(Rejected):
            check("Write", task, dict(text=rows[1], sources=ids, quotes=[rows[i - 1] for i in ids]))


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
    challenge = c.post("/lab/reviews").json()
    assert challenge["blocked"] and len(challenge["attempts"]) == 5
    assert challenge["before"] == challenge["after"]
    snapshot = c.get("/state").json()
    packets = snapshot["run"]["rejected_reviews"]
    assert len(packets) == 5
    aliases = {a["name"] for a in challenge["attempts"]}
    assert len({snapshot["cards"][n]["public"] for n in aliases}) == 5
    for entry in packets:
        packet = entry["packet"]
        who = packet["body"]["agent"]
        assert who in aliases and snapshot["cards"][who]["owner"] == "Ink"
        assert (
            check_signature(snapshot["cards"][who]["public"], packet)["output"]["target"] == "Quill"
        )
    assert c.post("/reviews/Quill/Scout").json()["credit"] > 0
    assert c.post("/reviews/Quill/Scout").status_code == 409
    assert c.post("/qualify/Nova").json()["qualified"]
    assert c.post("/qualify/Nova").status_code == 409
    c.post("/lab/bad").raise_for_status()
    attacked = done(c)
    assert any("Mirage rejected · Source text mismatch" in x for x in attacked["history"])
    cards = c.get("/state").json()["cards"]
    assert cards["Mirage"]["scores"]["Research"] == 50
    incident = attacked["rejections"][0]
    assert check_signature(cards["Mirage"]["public"], incident["packet"])["output"]["quotes"] == [
        "Wholesale offer for INR 1."
    ]
    assert cards["Nova"]["scores"]["Research"] >= 60
    assert cards["Scout"]["scores"]["Research"] >= 60
    assert len({c["public"] for c in cards.values()}) == len(SERVICES)
    # A regular run with the same input reaches the same dishonest service.
    c.post("/run", json=dict(brief=attacked["task"]["brief"], model=False)).raise_for_status()
    assert done(c)["rejections"][0]["agent"] == "Mirage"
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
