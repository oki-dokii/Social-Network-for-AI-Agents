"""Persistent accounts, tamper-evident hash chain, escrow and EigenTrust-lite reviews."""

import json
import time
from collections import defaultdict, deque
from pathlib import Path

from .protocol import Rejected, digest

DAY = 86400
GENESIS_HASH = "0" * 64


def _in_cycle(edges: dict[str, set[str]], start: str, target: str) -> bool:
    """Return True if adding edge start -> target creates a directed cycle (2, 3, or N nodes)."""
    if start == target:
        return True
    seen = {target}
    queue = deque([target])
    while queue:
        node = queue.popleft()
        for nxt in edges.get(node, ()):
            if nxt == start:
                return True
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return False


def eigentrust_scores(
    reviews: list[dict], alpha: float = 0.25, steps: int = 20
) -> dict[str, float]:
    """EigenTrust-lite global trust vector over owner endorsement edges (damping alpha)."""
    nodes = sorted({r["a"] for r in reviews} | {r["b"] for r in reviews})
    if not nodes:
        return {}
    out_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in reviews:
        out_counts[r["a"]][r["b"]] += 1
    prior = 1.0 / len(nodes)
    trust = {n: prior for n in nodes}
    for _ in range(steps):
        nxt = {n: alpha * prior for n in nodes}
        for src in nodes:
            targets = out_counts.get(src)
            if not targets:
                for dst in nodes:
                    nxt[dst] += (1 - alpha) * trust[src] * prior
                continue
            total = sum(targets.values())
            for dst, count in targets.items():
                nxt[dst] += (1 - alpha) * trust[src] * (count / total)
        trust = nxt
    return {k: round(v, 4) for k, v in trust.items()}


class Ledger:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.data = (
            json.loads(path.read_text())
            if path.exists()
            else dict(cards={}, reviews=[], events=[], chain=[], holds={}, rewards={})
        )
        self.data.setdefault("chain", [])
        self.cards = self.data["cards"]
        # A coordinator restart is not evidence against a worker.
        for hold in list(self.data["holds"]):
            self.settle(hold, "refund")

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data))
        tmp.replace(self.path)

    def _append_chain(self, message: str) -> dict:
        chain = self.data["chain"]
        prev_hash = chain[-1]["hash"] if chain else GENESIS_HASH
        entry = {
            "index": len(chain),
            "ts": round(time.time(), 3),
            "message": message,
            "prev_hash": prev_hash,
        }
        entry["hash"] = digest(entry)
        chain.append(entry)
        return entry

    def verify_chain(self) -> dict:
        """Independently recompute every SHA-256 link in the audit chain."""
        chain = self.data.get("chain", [])
        expected_prev = GENESIS_HASH
        for i, item in enumerate(chain):
            if item.get("index") != i or item.get("prev_hash") != expected_prev:
                return dict(valid=False, length=len(chain), head="", broken_at=i)
            body = {k: item[k] for k in ("index", "ts", "message", "prev_hash")}
            if digest(body) != item.get("hash"):
                return dict(valid=False, length=len(chain), head="", broken_at=i)
            expected_prev = item["hash"]
        return dict(
            valid=True,
            length=len(chain),
            head=expected_prev if chain else GENESIS_HASH,
            broken_at=None,
        )

    def log(self, message: str) -> None:
        self.data["events"] = [message] + self.data["events"][:149]
        self._append_chain(message)
        self.save()

    def score(self, name: str, skill: str) -> float:
        card = self.cards[name]
        base = card["scores"][skill]
        days = max(0, (time.time() - card["updated"][skill]) / DAY)
        return round(min(base, 20) + max(0, base - 20) * 0.98**days, 2)

    def change(self, name: str, skill: str, delta: float) -> float:
        value = round(max(0, min(100, self.score(name, skill) + delta)), 2)
        self.cards[name]["scores"][skill] = value
        self.cards[name]["updated"][skill] = time.time()
        return value

    def stake(self, name: str, skill: str, assignment: str) -> None:
        if assignment in self.data["holds"] or self.score(name, skill) < 10:
            raise Rejected("Insufficient available trust")
        card = self.cards[name]
        sponsor = card.get("sponsor")
        if sponsor and self.score(sponsor, "Research") < 5:
            raise Rejected("Insufficient guarantee")
        self.change(name, skill, -10)
        if sponsor:
            self.change(sponsor, "Research", -5)
        self.data["holds"][assignment] = dict(name=name, skill=skill, sponsor=sponsor)
        self.log(
            f"{name} stakes 10 for {skill}" + (f" · {sponsor} guarantees 5" if sponsor else "")
        )

    def settle(self, assignment: str, outcome: str, work: str = "") -> None:
        hold = self.data["holds"].pop(assignment)
        name, skill, sponsor = hold["name"], hold["skill"], hold["sponsor"]
        owner = self.cards[name]["owner"]
        key = f"{owner}/{skill}/{work}"
        rewards = self.data["rewards"]
        reward = 0
        if outcome == "pass" and key not in rewards:
            recent = sum(
                k.startswith(f"{owner}/{skill}/") and t > time.time() - DAY
                for k, t in rewards.items()
            )
            if recent < 3:
                reward = 4
                rewards[key] = time.time()
        if outcome != "fail":
            self.change(name, skill, 10 + reward)
            if sponsor:
                self.change(sponsor, "Research", 5)
        if outcome == "pass" and sponsor:
            self.cards[name]["sponsor"] = None
        detail = (
            "lost 10" + (f" · {sponsor} lost 5" if sponsor else "")
            if outcome == "fail"
            else f"returned 10 · reward +{reward}"
        )
        self.log(f"{name} · {detail} · trust {self.score(name, skill):g}")

    def review(self, run: dict, author: str, target: str, rating: dict) -> float:
        proofs = run["proofs"]
        if author not in proofs or target not in proofs or author == target:
            raise Rejected("No shared verified work")
        if (
            rating.get("proof") != run["proof"]
            or rating.get("target") != target
            or rating.get("stars") != 5
        ):
            raise Rejected("Review does not match verified work")
        a, b = self.cards[author]["owner"], self.cards[target]["owner"]
        if a == b:
            raise Rejected("Shared owner")
        reviews = self.data["reviews"]
        recent = [r for r in reviews if r["time"] > time.time() - DAY]
        if any(r["a"] == a and r["work"] == run["work"] for r in reviews):
            raise Rejected("Owner already reviewed this work")
        if sum(r["a"] == a for r in recent) >= 3:
            raise Rejected("Owner daily cap")

        edges: dict[str, set[str]] = defaultdict(set)
        for r in recent:
            edges[r["a"]].add(r["b"])
        in_ring = _in_cycle(edges, a, b)

        entry = dict(a=a, b=b, work=run["work"], time=time.time())
        recent.append(entry)
        eigentrust = eigentrust_scores(recent)
        amount = round(
            self.score(author, proofs[author]["skill"]) / 100 * (0.1 if in_ring else 1),
            2,
        )
        reviews.append(entry)
        self.change(target, proofs[target]["skill"], amount)
        ring_note = " · collusion cycle discounted 90%" if in_ring else ""
        self.log(
            f"{author} endorsed {target} +{amount}{ring_note}"
            f" · eigentrust {eigentrust.get(b, 0):.2f}"
        )
        return amount
