# PATIENCE v0.8 — Enforcement Integration Plan

## Release objective

Integrate the v0.7 atomic approval/denial path with the existing execution gateway without weakening either control. This branch is based on `feat/v0.7-atomic-approvals`; it is an integration branch, not a production release.

## Non-negotiable invariants

1. Agent identity comes only from a validated per-agent API key. Request-body identity is never authoritative.
2. Approval is request-specific and bound to the canonical tool name and argument hash.
3. Approval and denial are mutually exclusive, serialized state transitions.
4. Authorization is re-read while holding the state lock immediately before an execution claim.
5. The executor is called only after the locked claim confirms the same request, identity, tool, argument hash, and an allowed/approved state.
6. A denial, stale request, altered arguments, cross-agent request, or previously consumed approval produces zero executor calls.
7. Idempotency keys are bound to identity and canonical request hash; a replay cannot cause a second side effect.
8. Missing executors fail closed. Live execution remains disabled by default.
9. Audit events record the decision and execution lifecycle without secrets or bearer tokens.
10. A hash-chained local audit log is tamper-evident, not independently immutable; production requires off-host replication and protected signing keys.

## Integration sequence

- [ ] Preserve the v0.7 atomic decision implementation in `decisions.py`.
- [ ] Preserve distinct approval keys for duplicate pending requests.
- [ ] Reconcile the gateway's preflight and locked execution-claim paths.
- [ ] Verify the locked claim checks request ownership, tool, arguments, authorization status, and prior execution state.
- [ ] Ensure executor I/O occurs outside the state lock after a durable execution claim.
- [ ] Verify crash recovery marks uncertain executions for human reconciliation and never retries automatically.
- [ ] Run the complete test suite on Python 3.10, 3.11, and 3.12.
- [ ] Review workflow results and inspect failures before requesting merge.
- [ ] Conduct an independent security review before any live executor is enabled.

## Required adversarial tests

- Missing, invalid, revoked, and cross-agent credentials.
- Agent attempts to approve its own request.
- Concurrent approve/deny race: exactly one decision wins.
- Denial between preflight and execution claim: executor call count remains zero.
- Changed tool or arguments after approval: reject with conflict.
- Reused approval with a fresh idempotency key: reject.
- Reused idempotency key with different arguments or identity: reject.
- Unknown structured tool: no implicit read-only classification.
- Unconfigured executor: fail closed.
- Executor timeout/crash after claim: transition to review; no automatic retry.
- Audit-chain mutation, truncation, and reorder detection.

## Deployment gates

No production deployment, live payment/refund, outbound email, destructive operation, or persistent credential provisioning is authorized by this branch. A release candidate requires passing CI, human code review, an independent security review, and a separately approved deployment plan.
