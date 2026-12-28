"""Standalone verifier. No server, database or private key required."""
import argparse
import json
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def issue(run, key):
    # Sign the exact UTF-8 payload to avoid platform-dependent reserialization.
    payload = json.dumps({"format": "agenttrust.completion.v1", "run": run},
                         sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {"payload": payload, "signature": key.sign(payload.encode()).hex()}


def verify(envelope, trusted_key):
    if not isinstance(envelope, dict) or set(envelope) != {"payload", "signature"}:
        raise ValueError("Unexpected envelope")
    payload = envelope["payload"]
    if not isinstance(payload, str):
        raise ValueError("Missing signed payload")
    key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(trusted_key))
    key.verify(bytes.fromhex(envelope["signature"]), payload.encode())
    data = json.loads(payload)
    if data["format"] != "agenttrust.completion.v1" or data["run"]["state"] != "completed":
        raise ValueError("Unsupported receipt")
    return data["run"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify an AgentTrust completion receipt offline.")
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--key", required=True, type=Path, help="Trusted issuer public key in hex")
    args = parser.parse_args()
    try:
        run = verify(json.loads(args.receipt.read_text(encoding="utf-8")),
                     args.key.read_text(encoding="ascii").strip())
        print("Verified completion", run["id"], run["scenario"])
        print(run["result"]["report"])
    except (InvalidSignature, ValueError, TypeError, KeyError, OSError, RecursionError):
        parser.exit(1, "Verification failed. Check the receipt and trusted public key.\n")
