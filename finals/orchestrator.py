"""Run one local task at a time with stage-level replacement and escrow."""

import asyncio
import time
import uuid

import httpx

from .discovery import rank
from .protocol import BRIEF, SOURCES, Rejected, check_signature, digest
from .registry import Registry
from .verify import check, check_trial, require_evidence, trial


class Orchestrator:
    def __init__(self, reg: Registry):
        self.reg = reg
        self.book = reg.ledger
        self.run = self.book.data.get("last", {})
        self.job = None
        self.active = {}
        self.in_flight: dict[str, int] = {}

    def start(self, brief: str, sources: list[str], model: bool) -> dict:
        if self.job and not self.job.done():
            raise Rejected("A task is already in progress")
        require_evidence(brief, sources)
        task = dict(
            brief=brief,
            sources=sources,
            model=model,
            catalog=brief == BRIEF and sources == SOURCES,
        )
        self.run = dict(
            id=uuid.uuid4().hex,
            work=digest([brief.strip().casefold(), sources]),
            state="running",
            task=task,
            steps=["Plan"],
            proofs={},
            handoffs=[],
            rejections=[],
            bids={},
            stage="Plan",
            agent="",
            audit="",
            history=[],
        )
        self.job = asyncio.create_task(self.execute(task))
        return self.run

    def event(self, message: str) -> None:
        self.run["history"].insert(0, message)
        self.book.log(message)

    async def dispatch(self, name: str, action: str, payload: dict) -> tuple:
        if not self.book.cards[name]["enabled"]:
            raise Rejected("Suspended")
        self.active[name] = asyncio.create_task(self.reg.call(name, action, payload))
        self.in_flight[name] = self.in_flight.get(name, 0) + 1
        try:
            return await self.active[name]
        except asyncio.CancelledError:
            if asyncio.current_task().cancelling():
                raise
            raise Rejected("Suspended by operator") from None
        finally:
            self.in_flight[name] = max(0, self.in_flight.get(name, 1) - 1)
            if not self.in_flight[name]:
                self.in_flight.pop(name, None)
            del self.active[name]

    def enable(self, name: str, enabled: bool) -> None:
        self.book.cards[name]["enabled"] = enabled
        if not enabled and name in self.active:
            self.active[name].cancel()
        self.book.log(name + (" resumed" if enabled else " suspended by operator"))

    async def audit(self, name: str, skill: str, task: dict, result: dict) -> dict:
        offers = await rank(
            self.reg,
            "Verify",
            task["brief"],
            set(),
            self.book.cards[name]["owner"],
            in_flight=self.in_flight,
        )
        self.run["bids"]["Verify"] = offers
        for offer in offers:
            verifier = offer["name"]
            ref = self.run["id"] + skill + "Verify"
            self.run["audit"] = verifier
            self.book.stake(verifier, "Verify", ref)
            outcome = "refund"
            try:
                verdict, packet = await self.dispatch(
                    verifier, "verify", dict(skill=skill, task=task, result=result)
                )
                if verdict != {"approved": True, "hash": digest(result)}:
                    self.event(f"{verifier} disputed {name}")
                    raise Rejected("Independent verification failed")
                outcome = "pass"
                return packet
            except (httpx.HTTPError, Rejected) as exc:
                if isinstance(exc, Rejected) and str(exc) == "Independent verification failed":
                    raise
                self.event(f"{verifier} unavailable · retrying verification")
            finally:
                self.book.settle(ref, outcome, self.run["work"])
        raise RuntimeError("No independent verifier available")

    async def attempt(self, name: str, skill: str, task: dict) -> bool:
        run = self.run
        card = self.book.cards[name]
        run.update(stage=skill, agent=name, audit="")
        assignment = run["id"] + skill
        before = self.book.score(name, skill)
        packet = None
        self.book.stake(name, skill, assignment)
        outcome = "refund"
        started = time.monotonic()
        try:
            case = trial()
            result, packet = await self.dispatch(
                name, "work", dict(skill=skill, task=task, case=case, run=run["id"])
            )
            if not check_trial(case, result.get("control")):
                raise Rejected("Hidden control failed")
            if result.get("run") != run["id"] or result.get("skill") != skill:
                raise Rejected("Assignment mismatch")
            card["speed"][skill] = round(time.monotonic() - started, 3)
            check(skill, task, result)
            approval = await self.audit(name, skill, task, result)
            if not card["enabled"]:
                raise Rejected("Suspended")
            run["proofs"][name] = dict(skill=skill, work=packet, audit=approval)
            run["handoffs"].append(run["proofs"][name])
            task[skill] = {k: v for k, v in result.items() if k not in {"control", "run", "skill"}}
            outcome = "pass"
            self.event(f"{skill} · {name} passed with {run['audit']} · {result['engine']}")
            return True
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            reason = str(exc) if isinstance(exc, Rejected) else type(exc).__name__
            if not reason.startswith("Suspended") and not isinstance(exc, httpx.HTTPStatusError):
                outcome = "fail"
            run["rejections"].append(
                dict(agent=name, skill=skill, reason=reason, packet=packet, before=before)
            )
            self.event(f"{name} rejected · {reason} · rediscovering {skill}")
            return False
        finally:
            self.book.settle(assignment, outcome, run["work"])
            if run["rejections"] and run["rejections"][-1].get("after") is None:
                run["rejections"][-1]["after"] = self.book.score(name, skill)
            run["agent"] = ""

    async def stage(self, skill: str, task: dict) -> None:
        excluded = set()
        self.run["stage"] = skill
        while True:
            bids = await rank(self.reg, skill, task["brief"], excluded, in_flight=self.in_flight)
            bids = [b for b in bids if self.book.cards[b["name"]]["enabled"]]
            if not bids:
                raise RuntimeError(f"No eligible {skill} worker left")
            self.run["bids"][skill] = bids
            # Prefer another contributor where possible, retain backups after failure.
            name = next(
                (b["name"] for b in bids if b["name"] not in self.run["proofs"]),
                bids[0]["name"],
            )
            excluded.add(name)
            if await self.attempt(name, skill, task):
                return

    def verify_participation(self, run: dict, name: str) -> None:
        proof = run["proofs"].get(name)
        if not proof:
            raise Rejected("No shared verified work")
        card = self.book.cards[name]
        signed = check_signature(card["public"], proof["work"])
        result = signed["output"]
        if (
            signed["agent"] != name
            or result.get("run") != run["id"]
            or result.get("skill") != proof["skill"]
        ):
            raise Rejected("Work proof belongs to another assignment")
        auditor = self.book.cards[proof["audit"]["body"]["agent"]]
        audit = check_signature(auditor["public"], proof["audit"])
        if (
            auditor["owner"] == card["owner"]
            or "Verify" not in auditor["skills"]
            or audit["output"] != {"approved": True, "hash": digest(result)}
        ):
            raise Rejected("No independent approval")

    async def endorse(self, author: str, target: str) -> float:
        run = self.run
        if run.get("state") != "completed":
            raise Rejected("Complete a task first")
        if not self.book.cards[author]["enabled"]:
            raise Rejected("Reviewer suspended")
        if digest([run["id"], run["proofs"]]) != run["proof"]:
            raise Rejected("Task proof changed")
        rating, packet = await self.reg.call(
            author, "review", dict(proof=run["proof"], target=target, stars=5)
        )
        if run is not self.run or not self.book.cards[author]["enabled"]:
            raise Rejected("Review window closed")
        try:
            for participant in (author, target):
                self.verify_participation(run, participant)
            value = self.book.review(run, author, target, rating)
        except Rejected as exc:
            run.setdefault("rejected_reviews", []).append(dict(packet=packet, reason=str(exc)))
            self.book.save()
            raise
        run.setdefault("ratings", []).append(packet)
        self.book.save()
        return value

    async def execute(self, task: dict) -> None:
        run = self.run
        try:
            await self.stage("Plan", task)
            run["steps"].extend(task["Plan"]["steps"])
            for skill in run["steps"][1:]:
                await self.stage(skill, task)
            run.update(state="completed", proof=digest([run["id"], run["proofs"]]))
            self.event("Delivered · signed work and verifier approvals saved")
        except asyncio.CancelledError:
            run["state"] = "stopped"
            self.event("Stopped by operator · open stakes refunded")
        except Exception as exc:
            run["state"] = "failed"
            self.event(str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__)
        finally:
            self.book.data["last"] = run
            self.book.save()
