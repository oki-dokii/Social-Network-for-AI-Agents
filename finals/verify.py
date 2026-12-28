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
