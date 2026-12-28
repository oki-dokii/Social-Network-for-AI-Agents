"""Loopback negative controls use real signed packets from enrolled services."""

from .protocol import Rejected, check_signature
from .registry import Registry
from .verify import trial


async def probe(reg: Registry, case: str) -> dict:
    if case == "impersonate_signed":
        # Known-attacker mode: Delta signs a response addressed to Scout with Delta's own key.
        # Because Delta's valid signature proves attribution, Delta is penalized while Scout stays safe.
        request = reg.challenge("Scout", "bid", dict(skill="Research", brief="Audit sample"))
        try:
            packet = await reg.send("Delta", request)
            claimed_target = "Scout"
            delta_pub = reg.ledger.cards["Delta"]["public"]
            try:
                reg.consume(request, packet)
            except Rejected as exc:
                # Re-verify signature against Delta's pinned key to prove who actually signed.
                body = check_signature(delta_pub, packet)
                if body["agent"] == "Delta":
                    reg.ledger.change("Delta", "Research", -10)
                    reg.ledger.log(
                        f"Delta penalized -10 for signed impersonation attempt against {claimed_target}"
                    )
                    return dict(
                        blocked=True,
                        reason=str(exc) + " · verified signer Delta penalized -10",
                        penalized="Delta",
                    )
                return dict(blocked=True, reason=str(exc))
            return dict(blocked=False, reason="Unexpected acceptance")
        finally:
            reg.pending.pop(request["nonce"], None)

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


async def review_probe(net) -> dict:
    """Five actual identities owned by Ink request credit for Ink's contributor."""
    from .protocol import ALIASES

    run = net.run
    target = "Quill"
    if run.get("state") != "completed" or target not in run["proofs"]:
        raise Rejected("Complete a task with Quill first")
    skill = run["proofs"][target]["skill"]
    before = net.book.score(target, skill)
    attempts = []
    for name in ALIASES:
        await net.reg.register(name)
        if run is not net.run:
            raise Rejected("Run changed during the review test")
        try:
            await net.endorse(name, target)
        except Rejected as exc:
            if str(exc) not in ("No shared verified work", "Shared owner"):
                raise
            attempts.append(dict(name=name, accepted=False, reason=str(exc)))
        else:
            attempts.append(dict(name=name, accepted=True))
    after = net.book.score(target, skill)
    count = sum(not a["accepted"] for a in attempts)
    return dict(
        blocked=count == len(ALIASES) and after <= before,
        attempts=attempts,
        before=before,
        after=after,
        reason=f"{count}/{len(ALIASES)} Ink aliases rejected · Quill {skill} {before:g} → {after:g}",
    )
