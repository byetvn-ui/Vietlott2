# Big Update 3.0 — Phase 7: Release Readiness & Failure Injection

Date: 2026-12-07  
Branch: `bigupdate-3.0` only  
Production status: **not merged, not deployed, and no production updater run was started**

## Objective

Close operational failure paths before adding more product functionality. Phase 7 focuses on the production updater's dependency gates, persistence failure reporting, and stability of the isolated v3 snapshot publisher.

## Changes

1. Added `tests/test_workflow_failure_injection.py`. The test reads the actual `.github/workflows/update.yml` step conditions, evaluates the supported success-gate expressions, and injects a failure at sync, validation, Analytics, Evaluation, and Prediction. It checks that dependent stages are skipped and that save is never allowed after a critical failure.
2. Added `id: save` to the production persistence step and included `steps.save.outcome == 'failure'` in the always-run failure reporter. A failed commit/push is now an explicitly reported critical failure rather than an unmonitored save-step failure.
3. Added the failure-injection test to the v3 validation workflow.
4. Expanded snapshot-publisher triggers to include workflow guard tests and its own workflow definition. This ensures subsequent changes to the publisher are exercised by CI.
5. Kept publisher concurrency serialized with `cancel-in-progress: false`; on a non-fast-forward push it fetches and rebases, retries up to three times, and stops on conflicts. No force-push path is present.

## Verification

- V3 validation #30: passed, 56 tests.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47821873327
- V3 validation #31: passed, 56 tests.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47821909848
- V3 validation #32: passed on the workflow configuration commit.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47821919179
- Validation #32 also completed JavaScript syntax checking, Analytics v3 smoke output validation, prediction preview validation, and bounded walk-forward Evaluation smoke test successfully. Full-history and sensitivity jobs are dispatch-only and were skipped in this push run.

The snapshot publisher runs triggered by these changes are tracked separately. Their outcome must be checked before declaring snapshot publication stable; a queued or running job is not counted as a pass.

## Failure-injection expectations

| Injected failure | Expected behavior |
|---|---|
| Sync | Validation, engines, Prediction, and save are skipped |
| Data validation | Analytics, Evaluation, Prediction, and save are skipped |
| Analytics | Evaluation may still run for diagnostics; Prediction and save are blocked |
| Evaluation | Prediction and save are blocked |
| Prediction | Save is blocked |
| Save / push | Workflow reports a critical failure through the final reporter |

This is a deterministic test of the workflow's declared gate expressions; it does not execute the production updater, contact data providers, mutate production history, or attempt a production push.

## Remaining release gates

- Confirm a post-fix snapshot publisher run completes successfully, including its publish step.
- Run a real browser end-to-end check for the v3 Lab tab, game switching, existing tabs, and service-worker cache behavior. Static structure and JavaScript syntax tests are not substitutes for browser execution.
- Do not promote or merge to `main` until both release gates are reviewed and the owner explicitly approves promotion.

## Safety statement

All Phase 7 changes are confined to `bigupdate-3.0`. Legacy production data files, locked prediction history, and `main` were not intentionally modified by this phase.


## Final post-fix results (2026-12-07)

- V3 validation #35: **success, 56 tests passed**, plus JS syntax, Analytics output, prediction preview, and bounded Evaluation smoke validation.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47822973615
- Snapshot publisher #15: **success**. Its first push was rejected as non-fast-forward; the workflow fetched the remote feature branch, rebased successfully, and the second push updated the branch. No force-push was used.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47821909899
- Snapshot publisher #16: **success, no snapshot changes**. This confirms a clean repeat run is idempotent for the current source state.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47821919102
- Validation #34 had one test-only failure because the new trigger-filter assertion initially searched for escaped newline text instead of actual line boundaries. The assertion was corrected; #35 passed.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47822922024

The publisher trigger has now been narrowed to actual v3 engines, the read-only history audit script, the three ODS files, and `data.js`. Changes to UI, tests, or workflow presentation no longer cause a full-history snapshot rebuild. Validation remains responsible for test/UI/workflow changes.

## Repository isolation check

At final verification:
- `main` remained at baseline commit `5b621610ca42776659262a943885486246bf9cfd`.
- `bigupdate-3.0` was 77 commits ahead, 0 behind.
- Compare reported 24 changed paths and 0 removed paths.
- No merge or deployment was performed.

Browser end-to-end verification remains outstanding; the current green CI evidence is static/UI-structure plus JS syntax and engine smoke tests, not a real browser session.
