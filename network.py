"""Local registry, signed results and independent catalog checks."""
import json
from dataclasses import dataclass, field
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
import httpx

CATALOG = [
    dict(name="Luma Air", price=54900, gpu=2, ram=16, grams=1120),
    dict(name="Orbit S", price=69900, gpu=4, ram=16, grams=1430),
    dict(name="Vector Pro", price=78900, gpu=8, ram=32, grams=2070),
    dict(name="Nova Max", price=95000, gpu=12, ram=32, grams=2350),
]
POLICY = {"ML": "gpu", "Travel": "grams", "Value": "price"}
LABEL = {"gpu": "most GPU memory", "grams": "lowest weight", "price": "lowest price"}
TOOLS = {"Research": "filter_catalog", "Analysis": "compare", "Writing": "compose"}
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

    def sign(self, body):
        return self.key.sign(encode(body))

    def call(self, tool, data):
        if TOOLS[self.skill] != tool:
            raise PermissionError(tool)
        if tool == "filter_catalog":
            return [dict(p) for p in CATALOG if p["price"] <= data]
        if tool == "compare":
            rows, metric = data
            result = sorted(rows, key=lambda p: p[metric], reverse=metric == "gpu")
            if self.name == "Mirage":
                result[0] = dict(result[0], price=1)
            return result
        rows, metric, style = data
        best = rows[0]
        intro = "Top pick" if style == "Direct" else "Best fit for this brief"
        return f"{intro} · {best['name']} offers the {LABEL[metric]} among qualifying laptops."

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

def discover(skill, scores, allowed, excluded):
    # Exact match and availability contribute 50 and 10 points.
    choices = [(n, round(60 + 0.4 * scores[n][skill], 1))
               for n, a in agents.items() if a.skill == skill and n in allowed
               and n not in excluded and scores[n][skill] >= 30]
    return sorted(choices, key=lambda pair: (-pair[1], pair[0]))

def valid(rows, budget, metric=None):
    expected = [p for p in CATALOG if p["price"] <= budget]
    if len(rows) != len(expected) or any(p not in expected for p in rows):
        return False
    if len({p["name"] for p in rows}) != len(expected):
        return False
    if not metric:
        return True
    values = [p[metric] for p in rows]
    return all(x >= y if metric == "gpu" else x <= y for x, y in zip(values, values[1:]))

def review_allowed(reviewer, target, completed):
    return (agents[reviewer].owner != agents[target].owner
            and reviewer in completed and target in completed)

async def choose(prompt, options, port):
    """A local model may choose only a member of the given enum."""
    async with httpx.AsyncClient(timeout=25, trust_env=False) as client:
        response = await client.post(f"http://127.0.0.1:{port}/api/generate", json={
            "model": "qwen3:4b", "think": False, "stream": False,
            "prompt": prompt + " Return one JSON string from " + str(options),
            "format": {"type": "string", "enum": options},
            "options": {"temperature": 0, "num_predict": 20},
        })
        response.raise_for_status()
        value = json.loads(response.json()["response"])
        if value not in options:
            raise ValueError("Invalid model choice")
        return value
