import asyncio
import secrets
import time

import httpx

from .protocol import SERVICES, Rejected, check_signature, digest, endpoint
from .trust import Ledger
from .verify import check_trial, trial


class Registry:
    def __init__(self, ledger: Ledger, client: httpx.AsyncClient):
        self.ledger = ledger
        self.client = client
        self.pending = {}
        self.lock = asyncio.Lock()

    def challenge(self, name: str, action: str, data: dict) -> dict:
        request = dict(action=action, data=data, nonce=secrets.token_hex(24))
        self.pending[request["nonce"]] = (name, digest(request), time.monotonic() + 150)
        return request

    def consume(self, request: dict, packet: dict, public: str | None = None) -> object:
        expected = self.pending.pop(request["nonce"], None)
        if not expected or time.monotonic() > expected[2]:
            raise Rejected("Expired or replayed challenge")
        name, ref, _ = expected
        body = check_signature(public or self.ledger.cards[name]["public"], packet)
        if body["agent"] != name or body["request"] != ref or body["nonce"] != request["nonce"]:
            raise Rejected("Wrong identity or assignment")
        return body["output"]

    async def send(self, name: str, request: dict) -> dict:
        res = await self.client.post(
            endpoint(name) + "/rpc",
            json=request,
            timeout=140 if request["action"] == "work" else 4,
        )
        res.raise_for_status()
        return res.json()

    async def call(self, name: str, action: str, data: dict, public: str | None = None) -> tuple:
        req = self.challenge(name, action, data)
        try:
            packet = await self.send(name, req)
            return self.consume(req, packet, public), packet
        finally:
            self.pending.pop(req["nonce"], None)

    async def register(self, name: str, sponsor: str | None = None) -> dict:
        async with self.lock:
            if name not in SERVICES:
                raise Rejected("Unapproved endpoint")
            profile = (await self.client.get(endpoint(name) + "/profile", timeout=4)).json()
            owner, skills, tags = SERVICES[name]
            if (
                profile["owner"],
                profile["skills"],
                profile["tags"],
                profile["name"],
                profile["endpoint"],
            ) != (owner, skills, tags, name, endpoint(name)):
                raise Rejected("Profile mismatch")
            key = profile["public"]
            signed, _ = await self.call(name, "enroll", {}, key)
            if signed != profile:
                raise Rejected("Profile changed")
            cards = self.ledger.cards
            if name in cards:
                if cards[name]["public"] != key:
                    raise Rejected("Pinned identity changed")
                return cards[name]
            if any(c["public"] == key for c in cards.values()):
                raise Rejected("Key already enrolled")
            if sponsor and (
                sponsor not in cards
                or cards[sponsor]["owner"] == owner
                or cards[sponsor]["probation"]
                or "Research" not in cards[sponsor]["skills"]
            ):
                raise Rejected("Invalid guarantor")
            guarantee = None
            if sponsor:
                if not cards[sponsor]["enabled"] or self.ledger.score(sponsor, "Research") < 5:
                    raise Rejected("Guarantor unavailable")
                pledge = dict(agent=name, public=key, points=5)
                accepted, guarantee = await self.call(sponsor, "vouch", pledge)
                if accepted != pledge:
                    raise Rejected("Guarantor declined")
            cards[name] = dict(
                profile,
                probation=True,
                enabled=True,
                sponsor=sponsor,
                guarantee=guarantee,
                scores={s: 20 for s in skills},
                updated={s: time.time() for s in skills},
                speed={},
            )
            self.ledger.log(f"{name} joined · probation at 20 · trials only")
            return cards[name]

    async def qualify(self, name: str) -> None:
        async with self.lock:
            card = self.ledger.cards[name]
            if not card["probation"]:
                raise Rejected("Already qualified")
            for _ in range(3):
                case = trial()
                answer, _ = await self.call(name, "trial", case)
                if not check_trial(case, answer):
                    raise Rejected("Hidden trial failed")
            for skill in card["skills"]:
                self.ledger.change(name, skill, 40)
            card["probation"] = False
            self.ledger.log(f"{name} passed 3 blind trials · trust 60 · eligible to bid")
