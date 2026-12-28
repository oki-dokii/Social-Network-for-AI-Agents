"""Wire format and operator-approved service addresses. No private keys here."""

import json
import os
from hashlib import sha256
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ROOT = Path(os.getenv("STATE_DIR", ".finals"))
PORT = int(os.getenv("BASE_PORT", "8300"))
# name -> owner, skill proficiency, areas of expertise
ALIASES = tuple(f"Alias{i}" for i in range(1, 6))
SERVICES = {
    "Iris": ("North", {"Plan": 95, "Write": 83}, "education policy"),
    "Quill": ("Ink", {"Plan": 83, "Write": 97}, "brief report"),
    "Scout": ("Atlas", {"Research": 89, "Analyze": 78}, "travel schools"),
    "Delta": ("Peak", {"Research": 76, "Analyze": 96}, "value price"),
    "Ray": ("Shadow", {"Verify": 95}, "price costs"),
    "Lens": ("Glass", {"Verify": 91}, "research report"),
    "Nova": ("Orion", {"Research": 100}, "gpu laptop learning"),
    "Mirage": ("Dusk", {"Research": 99}, "catalog supplier prices"),
    **{alias: ("Ink", {"Write": 55}, "draft") for alias in ALIASES},
}
STARTERS = ("Iris", "Quill", "Scout", "Delta", "Ray", "Lens")


def worker_module(name: str) -> str:
    return "finals.mirage" if name == "Mirage" else "finals.worker"


SOURCES = [
    "Luma Air costs INR 54900 with 2 GB GPU memory and weighs 1120 g.",
    "Orbit S costs INR 69900 with 4 GB GPU memory and weighs 1430 g.",
    "Vector Pro costs INR 78900 with 8 GB GPU memory and weighs 2070 g.",
    "Nova Max costs INR 95000 with 12 GB GPU memory and weighs 2350 g.",
]
BRIEF = "Recommend a laptop for machine learning under INR 80000. Prioritize GPU memory."


def worker_port(base: int, name: str) -> int:
    # Reserve base + 10 for the parallel Compose dashboard.
    if name in ALIASES:
        return base + 21 + ALIASES.index(name)
    return base + 1 + list(SERVICES).index(name)


def endpoint(name: str) -> str:
    if os.getenv("COMPOSE_NET"):
        return f"http://{name.lower()}:8000"
    return f"http://127.0.0.1:{worker_port(PORT, name)}"


def encode(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value: object) -> str:
    return sha256(encode(value)).hexdigest()


class Rejected(ValueError):
    pass


def check_signature(public: str, packet: dict) -> dict:
    try:
        body = packet["body"]
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public)).verify(
            bytes.fromhex(packet["signature"]), encode(body)
        )
        return body
    except (InvalidSignature, KeyError, TypeError, ValueError) as exc:
        raise Rejected("Signature mismatch") from exc
