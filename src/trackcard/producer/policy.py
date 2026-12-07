"""Whether a prepared plan may be dispatched, and whether it still stands on the same sources.

In this slice nothing executes, so a dispatch verdict is advice for a host. It is still strict, because a later
executor will call it:

- A plan with any blocker (unknown cost, an unresolved argument, a denied op, a deferred provider trial, an
  unsupported preservation promise, approval words written by a model) is never dispatchable.
- An op with a side effect needs an ApprovalGrant from a trusted issuer that binds this exact plan hash, its ops and
  its asset hashes. No trusted issuer is configured in this slice, so every grant is refused. A dict, a JSON file or
  `approved: true` in an intent is not a grant.
- Free reads (`read_free`) need no grant, but they are still only prepared here.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .contracts import canonical_hash

# Who may issue an ApprovalGrant. Empty until a host has a real human-approval channel wired in (phase 2).
TRUSTED_ISSUERS: frozenset[str] = frozenset()


@dataclass(frozen=True)
class ApprovalGrant:
    """A human's approval of one exact plan. Only a trusted host channel creates one; a model never does."""
    issuer: str
    actor: str
    plan_sha256: str
    op_ids: tuple[str, ...]
    asset_sha256s: tuple[str, ...] = ()
    max_credits: dict = field(default_factory=dict)
    expires_at: str = ""
    uses: int = 1


def grant_problems(plan: dict, grant: object) -> list[str]:
    if grant is None:
        return ["approval_missing"]
    if not isinstance(grant, ApprovalGrant) or grant.issuer not in TRUSTED_ISSUERS:
        return ["grant_untrusted"]
    problems = []
    if grant.plan_sha256 != plan.get("plan_sha256") or grant.actor != plan.get("actor"):
        problems.append("grant_mismatch")
    needs = {o["op_id"] for o in plan["operations"] if o["side_effect"] != "read_free"}
    if not needs <= set(grant.op_ids):
        problems.append("grant_mismatch")
    src = (plan.get("context") or {}).get("source_audio_sha256")
    if src and src not in grant.asset_sha256s:
        problems.append("grant_mismatch")
    if grant.uses < 1:
        problems.append("grant_consumed")
    return sorted(set(problems))


def verdict(plan: dict, grant: object = None) -> dict:
    """{dispatchable, reasons, per_op}. Reasons are fixed codes."""
    reasons = set(plan.get("blockers") or [])
    if plan.get("state") == "invalidated":
        reasons.add("plan_invalidated")
    if canonical_hash(plan) != plan.get("plan_sha256"):
        reasons.add("plan_tampered")
    per_op = {}
    needs_grant = False
    for o in plan["operations"]:
        r = set(o["blockers"])
        if o["side_effect"] != "read_free":
            needs_grant = True
        per_op[o["op_id"]] = sorted(r)
        reasons |= r
    if needs_grant:
        reasons |= set(grant_problems(plan, grant))
    return {"dispatchable": not reasons, "reasons": sorted(reasons), "per_op": per_op, "needs_grant": needs_grant}


def revalidate(plan: dict, snap: dict) -> dict:
    """The plan checked against a fresh snapshot. Any source drift invalidates it; it then needs preparing again."""
    ctx = plan["context"]
    taste = snap["taste"]
    checks = {
        "source_commit_changed": ctx["source_commit"] != snap["source"]["commit"],
        "brief_changed": ctx["brief_sha256"] != (snap.get("brief") or {}).get("sha256"),
        "card_changed": ctx["card_sha256"] != (snap.get("card") or {}).get("sha256"),
        "accepted_rules_changed": ctx["accepted_sha256"] != taste["accepted_sha256"],
        "approved_doc_changed": ctx["approved_md_sha256"] != taste["approved_md_sha256"],
        "claims_file_changed": ctx["claims_jsonl_sha256"] != taste["claims_jsonl_sha256"],
        "actor_changed": plan["actor"] != snap["actor"],
    }
    drift = sorted(k for k, v in checks.items() if v)
    return {"valid": not drift, "drift": drift, "state": "invalidated" if drift else plan["state"]}
