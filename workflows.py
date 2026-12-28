"""Bounded workflow plans and the fictional stock ledger."""
from dataclasses import dataclass
from copy import deepcopy
import json

LAPTOP = ("Research", "Analysis", "Writing")
INVENTORY = ("Intake", "Reconcile", "Summary")
TOOLS = {"Intake": "read_stock", "Reconcile": "balance_stock",
         "Audit": "check_variances", "Summary": "stock_report"}
SKILLS = {
    "Scout": {"Intake": 88},
    "Analyst": {"Reconcile": 90},
    "Delta": {"Reconcile": 80, "Audit": 89},
    "Echo": {"Audit": 84, "Summary": 76},
    "Scribe": {"Summary": 89},
}
# Opening, received, issued. No external data or write access.
LEDGER = (("Keyboards", 36, 12, 8), ("Monitors", 20, 5, 7), ("Docks", 14, 4, 6))


def plan(workflow):
    return list(INVENTORY if workflow == "inventory" else LAPTOP)


def intake(counts):
    return [dict(name=name, opening=start, received=incoming, issued=outgoing, counted=count)
            for (name, start, incoming, outgoing), count in zip(LEDGER, counts, strict=True)]


def reconcile(rows):
    result = []
    for row in rows:
        expected = row["opening"] + row["received"] - row["issued"]
        result.append(dict(name=row["name"], expected=expected, counted=row["counted"],
                           variance=row["counted"] - expected))
    return result


def audit(rows):
    return [r["name"] for r in rows if r["variance"] != 0]


def summarize(data):
    rows, flagged = data
    if not flagged:
        return f"All {len(rows)} products match the ledger. No recount needed."
    return f"Recount {', '.join(flagged)}. Keep the ledger unchanged until a human confirms the counts."


HANDLERS = dict(zip(TOOLS.values(), (intake, reconcile, audit, summarize), strict=True))


@dataclass
class StockRun:
    counts: list

    def inputs(self, skill):
        if skill == "Intake":
            return self.counts.copy()
        if skill == "Reconcile":
            return deepcopy(self.source)
        if skill == "Audit":
            return deepcopy(self.rows)
        return deepcopy(self.rows), self.flagged.copy()

    def check(self, skill, output):
        # Rebuild from the original ledger and counts, independent of the handoff.
        truth = [dict(name=n, expected=o + i - u, counted=c, variance=c + u - o - i)
                 for (n, o, i, u), c in zip(LEDGER, self.counts, strict=True)]
        flags = [r["name"] for r in truth if r["counted"] != r["expected"]]
        expected = {"Intake": intake(self.counts), "Reconcile": truth, "Audit": flags,
                    "Summary": summarize((truth, flags))}[skill]
        # Python considers True equal to 1. Check the actual JSON field types too.
        return json.dumps(output, sort_keys=True) == json.dumps(expected, sort_keys=True)

    def apply(self, skill, output, run):
        if skill == "Intake":
            self.source = output
            return "Three physical counts matched to the ledger"
        if skill == "Reconcile":
            self.rows = output
            self.flagged = []
            differences = sum(row["variance"] != 0 for row in output)
            if differences:
                run["plan"].insert(run["plan"].index("Summary"), "Audit")
                return f"{differences} discrepancies · independent audit added before summary"
            return "All counts match · no audit required"
        if skill == "Audit":
            self.flagged = output
            return "Recount recommended for " + ", ".join(output)
        self.result = dict(rows=self.rows, report=output, flagged=self.flagged)
        return "Stock report ready"
