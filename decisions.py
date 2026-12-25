"""Atomic human approve/deny decisions.

A decision is serialized with request-state validation so two approvers cannot
race an approval against a denial or authorize a request after execution began.
"""
from __future__ import annotations
from typing import Optional
import audit
from models import now_iso


class DecisionError(Exception):
    pass


def _pending(req: dict, key: str) -> bool:
    if not req or req.get("approval_key") != key or not req.get("requires_authorization"):
        return False
    if req.get("decided"):
        return False
    execution = req.get("execution") or {}
    if execution.get("status") in {"executing", "executed", "failed", "needs_review"}:
        return False
    return True


def decide(p, key: str, approve: bool, approver: dict, reason: str = "", via: str = "api",
           request_id: Optional[str] = None) -> dict:
    if not approver or not approver.get("user") or approver.get("role") not in ("approver", "admin"):
        raise PermissionError("A logged-in approver is required.")
    reason = (reason or "").strip()[:1000]
    if not approve and not reason:
        reason = "(no reason given)"

    # Validate and mutate under the same cross-process state lock. This closes
    # the TOCTOU window in which two approvers could both observe "pending".
    with p.memory_store.locked():
        p.refresh()
        matches = [
            r for r in p.state.requests.values()
            if r.get("approval_key") == key
            and (request_id is None or r.get("request_id") == request_id)
        ]
        if request_id is not None and (not matches or not _pending(matches[0], key)):
            raise DecisionError("Request is no longer pending; no decision was recorded.")
        if request_id is None and not matches:
            raise DecisionError("No matching request exists for this approval key.")
        if key in p.state.authorized_actions or key in p.state.denied_actions:
            raise DecisionError("Approval key has already been decided.")

        if approve:
            from governance import GovernanceGate
            if key in GovernanceGate.NEVER_STANDING:
                raise DecisionError("This entry can't be granted as a standing approval.")
            if key not in p.state.authorized_actions:
                p.state.authorized_actions.append(key)
                pend = p.state.pending_usage.pop(key, None)
                if pend:
                    p._record_usage(pend["identity"], pend["tool"], pend["usage"])
            p.state.blocked_actions = [x for x in p.state.blocked_actions if x != key]
        else:
            p.state.blocked_actions = [x for x in p.state.blocked_actions if x != key]
            p.state.authorized_actions = [x for x in p.state.authorized_actions if x != key]
            if key not in p.state.denied_actions:
                p.state.denied_actions.append(key)
            p.state.pending_usage.pop(key, None)

        rec = {"approval_key": key, "request_id": request_id,
               "decision": "approved" if approve else "denied",
               "approver": approver["user"], "role": approver["role"],
               "at": now_iso(), "reason": reason, "via": via}
        p.state.approval_log.append(rec)
        for r in matches:
            if _pending(r, key):
                r["decided"] = {k: rec[k] for k in ("decision", "approver", "at", "reason", "via")}
        p.memory_store.save(p.state)

    audit.append("approval." + rec["decision"], approver["user"],
                 **{k: rec[k] for k in ("approval_key", "request_id", "role", "reason", "via")})
    return rec
