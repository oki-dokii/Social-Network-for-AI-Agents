"""Autonomous bid ranking with TF-IDF cosine similarity and coordinator-verified load."""

import asyncio
import math
import re
import time
from collections import Counter

import httpx

from .registry import Registry

# Lightweight domain synonyms so semantic queries match specialist profiles without external deps.
CONCEPTS = {
    "notebook": ("laptop", "gpu"),
    "ml": ("machine", "learning", "gpu"),
    "machine": ("learning", "gpu"),
    "ai": ("learning", "gpu"),
    "graphics": ("gpu",),
    "vram": ("gpu",),
    "budget": ("price", "costs", "value"),
    "cheap": ("value", "price"),
    "cost": ("price", "costs", "value"),
    "pricing": ("price", "costs", "supplier"),
    "vendor": ("supplier", "catalog"),
    "schools": ("education",),
    "teaching": ("education",),
    "summary": ("brief", "report"),
    "memo": ("brief", "report"),
    "audit": ("verify", "research"),
}


def _tokens(text: str, expand: bool = False) -> list[str]:
    words = [w for w in re.findall(r"[a-z0-9]+", text.casefold()) if len(w) > 1]
    if not expand:
        return words
    out = list(words)
    for w in words:
        out.extend(CONCEPTS.get(w, ()))
    return out


def semantic_match(brief: str, tags_text: str, base_proficiency: float) -> float:
    """Blend 70% configured proficiency with up to 30 points of TF-IDF cosine similarity."""
    query = _tokens(brief, expand=True)
    doc = _tokens(tags_text, expand=True)
    if not query or not doc:
        return round(0.7 * base_proficiency, 1)
    q_tf = Counter(query)
    d_tf = Counter(doc)
    vocab = set(q_tf) | set(d_tf)
    # 2-document IDF smooths shared generic terms and rewards distinctive domain tokens.
    idf = {t: math.log(3 / (1 + (t in q_tf) + (t in d_tf))) + 1.0 for t in vocab}
    q_vec = {t: q_tf[t] * idf[t] for t in vocab}
    d_vec = {t: d_tf[t] * idf[t] for t in vocab}
    dot = sum(q_vec[t] * d_vec[t] for t in vocab)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values()))
    d_norm = math.sqrt(sum(v * v for v in d_vec.values()))
    cosine = (dot / (q_norm * d_norm)) if q_norm and d_norm else 0.0
    # Reward exact tag hits alongside cosine similarity for smooth differentiation.
    exact_hits = len(set(_tokens(brief, expand=True)) & set(_tokens(tags_text)))
    bonus = min(30.0, max(cosine * 45.0, exact_hits * 10.0))
    return round(0.7 * base_proficiency + bonus, 1)


async def rank(
    reg: Registry,
    skill: str,
    brief: str,
    exclude: set[str],
    owner: str = "",
    in_flight: dict[str, int] | None = None,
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
            match = semantic_match(brief, offer["tags"], offer["match"])
            reported_load = max(0, int(offer["load"]))
            coord_load = (in_flight or {}).get(name, 0)
            # Never trust a worker reporting lower load than the coordinator's active dispatches.
            load = max(reported_load, coord_load)
            score = 0.45 * match + 0.35 * trust + 12 / (1 + speed / 10 + latency) + 8 / (1 + load)
            return dict(
                name=name,
                score=round(score, 2),
                match=match,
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
