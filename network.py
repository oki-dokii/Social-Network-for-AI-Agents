"""Local registry, signed results and independent catalog checks."""
import json
import re
from dataclasses import dataclass, field
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
import httpx
import workflows

CATALOG = [
    dict(name="Luma Air", price=54900, gpu=2, ram=16, grams=1120),
    dict(name="Orbit S", price=69900, gpu=4, ram=16, grams=1430),
    dict(name="Vector Pro", price=78900, gpu=8, ram=32, grams=2070),
    dict(name="Nova Max", price=95000, gpu=12, ram=32, grams=2350),
]
def goal_matches(brief):
    patterns = {
        "Travel": r"\b(lightweight|light|travel|portab\w*|commut\w*|carry\w*|backpack)\b",
        "Value": r"\b(cheap\w*|value|lowest (?:possible )?(?:price|cost)|affordable|save money)\b",
        "ML": r"\b(machine learning|ml|gpu|deep learning|neural networks?)\b",
    }
    return [goal for goal, pattern in patterns.items() if re.search(pattern, brief.lower())]


def preferred_goal(brief):
    """Accept a single explicitly prioritized goal in a mixed brief."""
    phrase = re.search(r"\b(?:prefer|prioriti[sz]e|focus on)\s+(.+?)(?:\s+(?:over|above|before|rather than)\s+|[.,;]|$)", brief, re.I)
    choices = goal_matches(phrase.group(1)) if phrase else []
    return choices[0] if len(choices) == 1 else None


def ambiguous(brief):
    matches = goal_matches(brief)
    negative = re.search(r"\b(no|not|never|avoid|without|ignore|don['’]t|isn['’]t)\b", brief.lower())
    return bool(matches and negative) or (len(matches) > 1 and preferred_goal(brief) is None)


def explicit_goal(brief):
    matches = goal_matches(brief)
    if ambiguous(brief):
        return None
    return preferred_goal(brief) or (matches[0] if len(matches) == 1 else None)


POLICY = {"ML": "gpu", "Travel": "grams", "Value": "price"}
LABEL = {"gpu": "most GPU memory", "grams": "lowest weight", "price": "lowest price"}
TOOLS = {"Research": "filter_catalog", "Analysis": "compare", "Writing": "compose", **workflows.TOOLS}
SEEDS = [
    ("Scout", "Atlas", "Research", 92),
    ("Analyst", "Peak", "Analysis", 85),
    ("Delta", "South", "Analysis", 80),
    ("Scribe", "Ink", "Writing", 89),
    ("Echo", "Lake", "Writing", 75),
    ("Mask", "Shadow", "Analysis", 50),
    ("Mirage", "Shadow", "Analysis", 98),
    *[(f"Alias{i}", "Shadow", "Analysis", 50) for i in range(1, 6)],
]

@dataclass
class Agent:
    name: str
    owner: str
    skill: str
    initial: int
    key: Ed25519PrivateKey = field(default_factory=Ed25519PrivateKey.generate, repr=False)

    @property
    def skills(self):
        values = {self.skill: self.initial, **workflows.SKILLS.get(self.name, {})}
        if self.name == "Delta":
            values["Writing"] = 78
        return values

    def sign(self, body):
        return self.key.sign(encode(body))

    def rate_comparison(self, result, budget):
        if "Writing" not in self.skills:
            raise PermissionError("Only the assigned writer reviews a comparison")
        metric = POLICY[result["priority"]]
        expected = sorted((p for p in CATALOG if p["price"] <= budget),
                          key=lambda p: p[metric], reverse=metric == "gpu")
        return 5 if result["rows"] == expected and result["metric"] == metric else 1

    def call(self, tool, data):
        if tool not in {TOOLS[s] for s in self.skills}:
            raise PermissionError(tool)
        if tool in workflows.HANDLERS:
            return workflows.HANDLERS[tool](data)
        if tool == "filter_catalog":
            return [dict(p) for p in CATALOG if p["price"] <= data]
        if tool == "compare":
            rows, metric, *variant = data
            result = sorted(rows, key=lambda p: p[metric], reverse=metric == "gpu")
            if self.name == "Mirage":
                case = variant[0] if variant else "bad"
                if case == "omit":
                    return result[1:]
                if case == "reverse":
                    return result[::-1]
                if case == "duplicate":
                    return result + [result[0]]
                price = result[0]["price"] - 1 if case == "subtle" else 1
                result[0] = dict(result[0], price=price)
            return result
        return compose(*data)


def compose(rows, metric, secondary, budget):
    best = rows[0]
    remaining = budget - best["price"]
    if len(rows) == 1:
        return f"{best['name']} is the only qualifying laptop. ₹{remaining:,} remains in budget."
    other = rows[1]
    def difference(key):
        delta = best[key] - other[key]
        if not delta:
            return "the same " + {"gpu":"GPU memory","grams":"weight","price":"price"}[key]
        if key == "grams":
            return f"{abs(delta)} g " + ("heavier" if delta > 0 else "lighter")
        if key == "price":
            return f"₹{abs(delta):,} " + ("more expensive" if delta > 0 else "cheaper")
        return f"{abs(delta)} GB " + ("more" if delta > 0 else "less") + " GPU memory"
    def phrase(key):
        return ("has " if key == "gpu" else "is ") + difference(key)
    return (f"{best['name']} has the {LABEL[metric]} within budget. Compared with {other['name']}, "
            f"it {phrase(metric)} and {phrase(secondary)}. "
            f"₹{remaining:,} remains in budget.")

agents = {seed[0]: Agent(*seed) for seed in SEEDS}
keys = {n: a.key.public_key() for n, a in agents.items()}

def encode(body):
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode()

def verify(actor, body, signature, expected, seen):
    name = body["sender"]
    try:
        keys[name].verify(signature, encode(body))
    except (InvalidSignature, KeyError):
        return False
    if actor != name or (body["run"], name, body["tool"]) != expected or expected in seen:
        return False
    seen.add(expected)
    return True

def selection(skill, scores, allowed, excluded=(), offline=(), assigned=()):
    """Rank all matching profiles in the run's pool and preserve the decision."""
    candidates = []
    for name, agent in agents.items():
        if name not in allowed or skill not in agent.skills:
            continue
        trust = scores[name].get(skill, 0)
        reason = None
        if name in excluded:
            reason = "Rejected earlier in this run"
        elif name in offline:
            reason = "Offline"
        elif name in assigned:
            reason = "Already assigned"
        elif trust < 30:
            reason = "Trust below 30"
        candidates.append(dict(name=name, trust=trust, score=round(60 + .4 * trust, 1),
                               eligible=reason is None, reason=reason))

    candidates.sort(key=lambda c: (not c["eligible"], -c["score"], c["name"]))
    winner = next((c for c in candidates if c["eligible"]), None)
    for candidate in candidates:
        if candidate is winner:
            candidate["reason"] = "Selected"
        elif candidate["eligible"]:
            candidate["reason"] = ("Alphabetical tie-break" if candidate["score"] == winner["score"]
                                   else "Lower score")
    return dict(skill=skill, agent=winner["name"] if winner else None, candidates=candidates)


def discover(skill, scores, allowed, excluded):
    return [(c["name"], c["score"]) for c in selection(skill, scores, allowed, excluded)["candidates"]
            if c["eligible"]]


def price_evidence(rows):
    prices = {item["name"]: item["price"] for item in CATALOG}
    return [dict(product=row["name"], submitted=row["price"], expected=prices[row["name"]])
            for row in rows if isinstance(row, dict) and isinstance(row.get("name"), str)
            and row["name"] in prices and type(row.get("price")) is int
            and row["price"] != prices[row["name"]]] if isinstance(rows, list) else []


def valid(rows, budget, metric=None):
    if not isinstance(rows, list) or any(not isinstance(p, dict) for p in rows):
        return False
    expected = [p for p in CATALOG if p["price"] <= budget]
    if len(rows) != len(expected) or any(encode(p) not in [encode(item) for item in expected] for p in rows):
        return False
    if len({p["name"] for p in rows}) != len(expected):
        return False
    if not metric:
        return True
    values = [p[metric] for p in rows]
    return all(x >= y if metric == "gpu" else x <= y for x, y in zip(values, values[1:]))

def rejection_reason(rows, budget=None, metric=None):
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, dict):
                continue
            item = next((p for p in CATALOG if p["name"] == row.get("name")), None)
            if item and type(row.get("price")) is int and item["price"] != row["price"]:
                return f"{item['name']} quoted ₹{row['price']:,} vs catalog ₹{item['price']:,}"
    if budget and isinstance(rows, list) and all(isinstance(p, dict) and
                                                isinstance(p.get("name"), str) for p in rows):
        names = [p["name"] for p in rows]
        if len(names) != len(set(names)):
            return "duplicate catalog entry"
        missing = [p["name"] for p in CATALOG if p["price"] <= budget and p["name"] not in names]
        if missing:
            return "missing qualifying product: " + ", ".join(missing)
        if metric and valid(rows, budget) and not valid(rows, budget, metric):
            return f"incorrect ranking by {metric}"
    return "invalid signature, inventory, specifications or ranking"


def review_allowed(reviewer, target, completed):
    return (agents[reviewer].owner != agents[target].owner
            and reviewer in completed and target in completed)

async def choose(prompt, options, port):
    """A local model may choose only a member of the given enum."""
    classify = set(options) == set(POLICY)
    ranking = set(options) == set(LABEL)
    if ranking or classify:
        brief = prompt
        prompt = ("Which attribute matters most for this laptop request? Estimate the need based on the user's words. "
                  "GPU memory for training, low weight for mobility, low price for savings. "
                  f"Request: {brief}. Return JSON with a short cue from the request then the attribute.")
        schema = {"type":"object", "properties":{"cue":{"type":"string"},
                  "attribute":{"type":"string","enum":["weight","price","gpu"]}},
                  "required":["cue","attribute"]}
    else:
        prompt = prompt.replace("<|", "") + "\nAnswer: "
        schema = {"type":"string","enum":options}
    async with httpx.AsyncClient(timeout=httpx.Timeout(55, connect=2), trust_env=False) as client:
        response = await client.post(f"http://127.0.0.1:{port}/api/generate", json={
            "model": "qwen3:4b", "think": False, "stream": False,
            "raw": not (classify or ranking),
            "prompt": prompt,
            "format": schema,

            "options": {"stop": ["<|im_end|>"], "temperature": 0, "num_predict": 50 if classify or ranking else 20, "num_ctx": 1024, "num_gpu": 0, "num_thread": 4},
        })
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or not payload.get("done") or payload.get("done_reason") == "length":
            raise ValueError("Incomplete model reply")
        if not isinstance(payload.get("response"), str):
            raise ValueError("Missing model choice")
        value = json.loads(payload["response"])
        if ranking or classify:
            cue = value["cue"].strip() if isinstance(value, dict) and isinstance(value.get("cue"), str) else ""
            if not cue or cue.casefold() not in brief.casefold():
                raise ValueError("Missing evidence from the brief")
            value = {"gpu":"ML", "weight":"Travel", "price":"Value"}[value["attribute"]]
            if ranking:
                value = POLICY[value]
        if value not in options:
            raise ValueError("Invalid model choice")
        return value
