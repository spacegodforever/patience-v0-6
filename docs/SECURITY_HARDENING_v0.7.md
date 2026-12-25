# v0.7 approval and execution hardening

This branch hardens the existing v0.6 approval flow without replacing the established
engine, dashboard, identity store, risk policy, executor registry, or audit format.

## Changes

1. **Atomic approval/denial.** Request state is refreshed and validated while holding
   the state file lock. Only one competing approve/deny decision can win for a request.
   The decision record and request's `decided` metadata are persisted in the same
   critical section; the audit event is appended after the state mutation.
2. **No approval inheritance for duplicate requests.** A duplicate pending check may
   still be labelled `defer`, but it retains its own approval key. Approving the first
   request therefore cannot authorize the second request by shared-key side effect.
3. **Execution claim revalidation.** Immediately before claiming execution, the API
   rechecks request ownership, tool name, canonical argument hash, and current
   authorization while holding the state lock. The executor receives the stored
   approved arguments, not caller-supplied replacements.

## Tests added

- A duplicate request remains pending after the first request is approved.
- Concurrent approval and denial attempts produce exactly one recorded decision.
- Existing API tests continue to exercise the ordinary approval and execution paths.

Run locally:

```powershell
python -m pip install -r requirements.txt
python -m pytest -q tests
```

## Safety boundaries and remaining work

- This is a hardening change, not a security certification.
- Existing per-approver password authentication and optional signed one-tap links
  remain the identity mechanisms; enterprise SSO/MFA and managed key storage are
  not added here.
- The current state store and executor architecture still require deployment review,
  especially around multi-process operation, external side effects, and recovery.
- Live execution must remain disabled in development. Test with the mock executor
  and dry-run mode before any separately authorized production pilot.
- A passing test suite is necessary but not sufficient; conduct an independent
  security review before enabling consequential external actions.
