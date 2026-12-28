import asyncio
import re
import time

import httpx

from .registry import Registry


async def rank(
    reg: Registry, skill: str, brief: str, exclude: set[str], owner: str = ""
) -> list[dict]:
    async def bid(name: str, card: dict) -> dict | None:
        trust = reg.ledger.score(name, skill)
        sponsor = card.get("sponsor")
        if sponsor and (
            not reg.ledger.cards[sponsor]["enabled"] or reg.ledger.score(sponsor, "Research") < 5
        ):
            return None
        if trust < 10:
            return None
        start = time.monotonic()
        try:
            offer, _ = await reg.call(name, "bid", dict(skill=skill, brief=brief))
            if offer["match"] != card["skills"][skill] or offer["tags"] != card["tags"]:
                return None
            latency = time.monotonic() - start
            speed = card["speed"].get(skill, 2)
            tags = set(offer["tags"].split())
            hits = len(tags.intersection(re.findall(r"\w+", brief.lower())))
            match = 0.7 * offer["match"] + min(30, 10 * hits)
            load = max(0, int(offer["load"]))
            score = 0.45 * match + 0.35 * trust + 12 / (1 + speed / 10 + latency) + 8 / (1 + load)
            return dict(
                name=name,
                score=round(score, 2),
                match=round(match, 1),
                trust=trust,
                seconds=round(speed, 2),
                load=load,
            )
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return None

    offers = await asyncio.gather(
        *(
            bid(n, c)
            for n, c in list(reg.ledger.cards.items())
            if n not in exclude
            and c["enabled"]
            and not c["probation"]
            and skill in c["skills"]
            and c["owner"] != owner
        )
    )
    return sorted((r for r in offers if r), key=lambda r: (-r["score"], r["name"]))
