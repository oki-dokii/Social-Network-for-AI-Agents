"""Loopback negative controls use real signed packets from enrolled services."""

from .protocol import Rejected
from .registry import Registry
from .verify import trial


async def probe(reg: Registry, case: str) -> dict:
    if case == "result":
        task = dict(brief="Summarize", sources=["Verified sample"], model=False, catalog=False)
        request = reg.challenge(
            "Scout", "work", dict(skill="Research", task=task, run="lab", case=trial())
        )
    else:
        request = reg.challenge("Scout", "bid", dict(skill="Research", brief="Audit sample"))
    try:
        signer = "Delta" if case == "impersonate" else "Scout"
        packet = await reg.send(signer, request)
        if case == "result":
            packet["body"]["output"]["text"] = "Altered after signing"
        if case == "tamper":
            packet["body"]["output"]["match"] = 0
        if case == "replay":
            reg.consume(request, packet)
        try:
            reg.consume(request, packet)
        except Rejected as exc:
            return dict(blocked=True, reason=str(exc))
        return dict(blocked=False, reason="Unexpected acceptance")
    finally:
        reg.pending.pop(request["nonce"], None)
