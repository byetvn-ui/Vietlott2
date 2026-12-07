# Vietlott2 Big Update 3.0 — Phase 6 operational safety

## Scope

Phase 6 hardens the production update workflow without running it against live production data. All changes are confined to branch bigupdate-3.0. The production workflow is prepared for later merge, but has not been merged or deployed.

## P0 risks found in the previous update workflow

1. Analytics and Evaluation used the condition sync failed OR validation succeeded. That allowed them to run after a failed sync.
2. Prediction only depended on sync and validation. It could lock tickets even if Analytics or Evaluation had failed.
3. The save step used git add -A, allowing unrelated, temporary or partially generated files to be staged.
4. workflow_dispatch could be selected on a non-main ref while the workflow still pushed explicitly to main.
5. Post-sync validation checked the unittest integrity suite, but did not re-compare the full normalized ODS histories against the current data.js snapshot in that workflow.

## Implemented controls

### Branch protection

- Added branch_guard before tests, sync, network access and any data mutation.
- The production updater exits unless GITHUB_REF is exactly refs/heads/main.
- A test executes the extracted guard script with refs/heads/bigupdate-3.0 and confirms non-zero exit; refs/heads/main passes the guard.
- A manual dispatch from a feature branch is therefore rejected before sync or persistence.

### Fail-closed engine chain

The required order is now:

1. server.py --sync-once succeeds.
2. tests.test_data_integrity passes.
3. The read-only Phase 0 audit confirms all three ODS histories match the current data.js rows exactly, with zero duplicate draw keys and zero invalid rows.
4. Analytics succeeds.
5. Evaluation succeeds.
6. Prediction may then append locked tickets/evaluation events.
7. The save step is permitted only when branch guard, sync, validation, Analytics, Evaluation and Prediction all have successful step outcomes.

Sync, Analytics, Evaluation and Prediction retain their continue-on-error behavior so the final diagnostic step can run. Their step outcomes are checked explicitly; a failed engine cannot be mistaken for success merely because the job continued. The optional AI analysis remains non-critical.

### Allowlisted persistence

The production save step stages only these tracked paths:

- .notify_state.json
- 535.ods, 645.ods, 655.ods
- analytics.json, data.js, evaluation.json
- prediction_metadata_audit.jsonl, predictions_log.jsonl, sync_audit.jsonl
- winners.json

Bash staging and the Python staged-path validator use the same exact allowlist. git add -A is removed. sync.log, ODS backup files (*.bak), temporary files and unknown paths cannot enter the commit. Push remains non-force to main with the existing fetch/rebase retry.

### Failure reporting

The final diagnostic step uses always() and checks branch guard, sync, validation and all three engines. A failure hidden by continue-on-error therefore still fails the overall workflow. Save is skipped unless every critical prerequisite has succeeded.

## Validation evidence

- GitHub Actions validation: [Run #28](https://github.com/byetvn-ui/Vietlott2/actions/runs/47820452442)
- Result: 50 unittest tests passed; node --check v3_lab.js passed; Analytics v3, Prediction v3 and bounded Evaluation v3 smoke checks passed.
- The branch-guard execution test confirms a feature-branch ref is rejected and main passes the guard.
- The allowlist parity test confirms shell and Python allowlists are identical.
- The Phase 0 ODS/data.js audit is also run by the production workflow after successful sync and before any engine.

## Safety boundary

- No live production sync was run from Phase 6.
- No production prediction was locked by these Phase 6 changes.
- No ODS workbook, v2 generated output, JSONL history or existing UI asset was changed as part of the workflow hardening.
- No merge, pull request, Pages deployment or push to main was performed.

## Remaining release gate

After a separately approved merge to main, verify one normal scheduled run and one controlled failure-path run using non-production fixtures. Do not dispatch the production updater from bigupdate-3.0; the branch guard is intentionally designed to reject it. Retain the existing v2 production engines until a separately reviewed and statistically justified v3 activation is approved.
