"""Mechanical evidence checks. Generated interpretations still need a reader."""

import re
import secrets

from .protocol import Rejected


def trial() -> dict:
    # Random records and a fresh threshold. The answer never goes to the worker.
    return {
        "rows": [secrets.randbelow(1000) for _ in range(9)],
        "limit": 150 + secrets.randbelow(700),
    }


def check_trial(case: dict, answer: list) -> bool:
    return sorted(x for x in case["rows"] if x <= case["limit"]) == answer


def check(skill: str, task: dict, result: dict) -> None:
    if not isinstance(result, dict):
        raise Rejected("Malformed result")
    if skill == "Plan":
        steps = result.get("steps")
        if steps not in (["Research", "Write"], ["Research", "Analyze", "Write"]):
            raise Rejected("Missing required skills or invalid dependencies")
        if not isinstance(result.get("goal"), str) or not result["goal"].strip():
            raise Rejected("Missing goal")
        if result["goal"] == "specific instruction" or (task["catalog"] and "Analyze" not in steps):
            raise Rejected("Incomplete planning")
        return
    ids = result.get("sources")
    if (
        not isinstance(ids, list)
        or not ids
        or any(type(i) is not int or i < 1 or i > len(task["sources"]) for i in ids)
    ):
        raise Rejected("Unknown source")
    if len(ids) != len(set(ids)) or (
        skill != "Research" and not set(ids) <= set(task["Research"]["sources"])
    ):
        raise Rejected("Duplicate or unresearched source")
    evidence = [task["sources"][i - 1] for i in ids]
    if result.get("quotes") != evidence:
        raise Rejected("Source text mismatch")
    text = result.get("text")
    if not isinstance(text, str) or not text.strip():
        raise Rejected("No explanation")

    require_evidence(task["brief"], evidence, text)

    def numbers(value: str) -> set[str]:
        return set(re.findall(r"\d+(?:\.\d+)?", value.replace(",", "")))

    if numbers(text) - numbers(" ".join(evidence + [task["brief"]])):
        raise Rejected("Unsupported number")
    if task.get("catalog"):
        # Only enforce this policy for the exact built-in brief and catalog.
        if skill == "Research" and set(ids) != {1, 2, 3, 4}:
            raise Rejected("Incomplete catalog")
        if skill != "Research" and (3 not in ids or "vector pro" not in text.lower()):
            raise Rejected("Expected the highest GPU memory under budget")
        for row in task["sources"]:
            product, tail = row.split(" costs ")
            price = tail.split()[1]
            pattern = (
                re.escape(product) + r"\s*(?:costs|at|for|priced at|is|\()?\s*(?:INR|₹)\s*([\d,]+)"
            )
            for stated in re.findall(pattern, text, re.IGNORECASE):
                if stated.replace(",", "") != price:
                    raise Rejected("Product and price disagree")


# A conservative English evidence gate, not a semantic entailment model.
GENERIC = set(
    """a an the and for in is of on at to about with from by or do does did
what where which why who when how much many would should could can tell give show me us
please are was were that this these those i my our your it its as be has have had
using use provided following given based source sources data records summarize summarise
summary compare explain recommend list find answer write brief short report best under
provide name identify describe prioritize determine""".split()
)


def terms(text: str) -> set[str]:
    words = re.findall(r"[^\W\d_]+", text.casefold())
    return {
        word.rstrip("s") if len(word) > 4 else word
        for word in words
        if len(word) > 1 and word not in GENERIC
    }


def relevant_records(brief: str, records: list[str]) -> list[int]:
    focus = terms(brief)
    if not focus:
        return list(range(1, len(records) + 1))
    # Short, specific questions need all key terms in one record.
    required = min(2, len(focus))
    return [i for i, row in enumerate(records, 1) if len(terms(row) & focus) >= required]


def require_evidence(brief: str, records: list[str], answer: str | None = None) -> None:
    ids = relevant_records(brief, records)
    if not ids:
        raise Rejected("Insufficient evidence · supply a source that addresses the brief")
    if answer is None:
        return
    support = " ".join(records[i - 1] for i in ids)
    details = terms(support) - terms(brief)
    facts = set(re.findall(r"\d+", support))
    if details or facts:
        if not (details & terms(answer) or facts & set(re.findall(r"\d+", answer))):
            raise Rejected("Answer lacks a detail from relevant evidence")
    elif not terms(answer) & terms(support):
        raise Rejected("Answer unrelated to evidence")
