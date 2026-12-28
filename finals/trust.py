"""Persistent accounts, escrow settlement and review limits."""

import json
import time
from pathlib import Path

from .protocol import Rejected

DAY = 86400


class Ledger:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.data = (
            json.loads(path.read_text())
            if path.exists()
            else dict(cards={}, reviews=[], events=[], holds={}, rewards={})
        )
        self.cards = self.data["cards"]
        # A coordinator restart is not evidence against a worker.
        for hold in list(self.data["holds"]):
            self.settle(hold, "refund")

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data))
        tmp.replace(self.path)

    def log(self, message: str) -> None:
        self.data["events"] = [message] + self.data["events"][:149]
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

        def mostly(x: str, y: str) -> bool:
            sent = [r for r in recent if r["a"] == x]
            return bool(sent) and sum(r["b"] == y for r in sent) / len(sent) >= 0.7

        entry = dict(a=a, b=b, work=run["work"], time=time.time())
        recent.append(entry)
        discount = mostly(a, b) and mostly(b, a)
        amount = round(
            self.score(author, proofs[author]["skill"]) / 100 * (0.1 if discount else 1),
            2,
        )
        reviews.append(entry)
        self.change(target, proofs[target]["skill"], amount)
        self.log(
            f"{author} endorsed {target} +{amount}"
            + (" · reciprocal pair discounted 90%" if discount else "")
        )
        return amount
