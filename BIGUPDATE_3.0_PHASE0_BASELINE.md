# Vietlott2 Big Update 3.0 — Phase 0 Baseline

Captured: 2026-12-07 (Asia/Ho_Chi_Minh)  
Repository: https://github.com/byetvn-ui/Vietlott2  
Baseline: `main` @ `5b621610ca42776659262a943885486246bf9cfd`  
Working branch: `bigupdate-3.0` (created from the exact baseline commit)  
Manifest: `BIGUPDATE_3.0_PHASE0_MANIFEST.json`

## 1. Safety boundary

- Phase 0 created a separate branch from the current `main`.
- Four new Phase 0 artifacts are added on that branch: this report, machine-readable manifest, read-only audit script, and isolated read-only audit workflow.
- No existing source code, ODS, generated JSON, JSONL audit/history, UI asset, or workflow file was edited, deleted, renamed, or overwritten.
- No merge, pull request, Pages deployment, or push to `main` was performed.
- The manifest records all 100 pre-existing tracked files, their byte sizes, and Git blob SHAs at the baseline commit. Git blob SHA is an object identifier, not a raw-file SHA-256 checksum.

## 2. Repository snapshot

- Default branch: `main`
- Baseline commit: `5b621610ca42776659262a943885486246bf9cfd`
- Baseline tree SHA: `f27054b0fed1579f758b60f4bb605261a3fbc3fd`
- Tracked blobs in recursive tree: 100; tree response was not truncated.
- Repository language metadata: HTML.
- Existing branches at inspection: `main` only; `bigupdate-3.0` was then created from the baseline SHA.
- Recent latest workflow run: #3121, completed successfully on commit `5b621610ca42776659262a943885486246bf9cfd`.

## 3. Data and history baseline

### Canonical ODS files

| File | Bytes | Git blob SHA |
|---|---:|---|
| `535.ods` | 23,617 | `a663e6c5d7cef0b5bc46e4eae13c72724d063231` |
| `645.ods` | 38,423 | `85986e5a09932856a27ad1fc5b4ec29836ea33ce` |
| `655.ods` | 41,133 | `94a544481abe69dbd1fa12c4a5d72ae53697f64c` |

The ODS workbooks were parsed read-only in GitHub Actions using the repository's own ODS reader. All rows were normalized and compared exactly against the published `data.js` history. All three games matched row-for-row, with no duplicate draw keys or invalid rows. Raw SHA-256 checksums were captured: 535 = `aad8687f983067a89ab39264ded0796856924e83799347c09811553ee0a0ff0a`; 655 = `4dc4ac73c530697defc82d97ad51c6b861019b47bf176e489fd8081080e73fe3`; 645 = `f45d4e90ca8806143368460a747a30c04001c8c7b204ebbdd1b5248e88497ba3`.

### Published `data.js` history

The embedded `window.LOTTO_DATA` JSON was parsed and structurally checked for draw-key uniqueness and main-number validity.

| Game | Rows | Latest key | Oldest key | Duplicate draw keys | Invalid main rows |
|---|---:|---|---|---:|---:|
| 655 | 1,433 | 2026-12-05 | 2017-08-01 | 0 | 0 |
| 645 | 1,598 | 2026-12-06 | 2016-07-20 | 0 | 0 |
| 535 | 1,052 | 2026-12-07T13 | 2025-06-29T13 | 0 | 0 |

These counts match the draw counts and latest keys in `analytics.json` at the baseline. This is a consistency check between published JS data and analytics output, not a proof that the upstream source results are correct.

### Engine outputs

- `analytics.json`: schema 2, engine 2, generated `2026-12-07T13:05:49+07:00`.
  - 655: 1,433 draws; latest 2026-12-05.
  - 645: 1,598 draws; latest 2026-12-06.
  - 535: 1,052 draws; latest 2026-12-07T13.
- `evaluation.json`: schema 2, engine 2, generated `2026-12-07T13:06:58+07:00`.
  - 655: 1,373 evaluated draws.
  - 645: 1,538 evaluated draws.
  - 535: 992 evaluated draws.
  - Seven methods per game; 5-ticket portfolio backtest present.
  - Random portfolio simulations: 164,760 (655), 184,560 (645), 119,040 (535).

### Append-only history and audit

- `predictions_log.jsonl`: 77 lines parsed successfully; 40 prediction events and 37 evaluation events; no invalid JSON lines.
  - Event counts by game: 655 = 11, 645 = 13, 535 = 53.
  - Latest event: evaluation for Lotto 5/35 draw 2026-12-07T13.
- `prediction_metadata_audit.jsonl`: one metadata correction record. The audit states that the legacy 655 special-range metadata was corrected while the five locked tickets and their bonus values remained unchanged.
- `sync_audit.jsonl`: 51 audit entries; latest record reports a successful 535 sync, one draw added, no errors, and matching fingerprints from two sources for the latest 535 13h draw. Several adjacent historical checks in that record show only one source present; source consensus is therefore not uniformly two-source.

## 4. Existing tests and compatibility surface

The repository contains tests for assistant behavior, data integrity, engine logic, generated output schemas, UI structure, winners, and workflow guards. The UI tests explicitly assert the six primary tabs, AI Prediction Lab placement, mobile table behavior, and service-worker cache version `vietlott-v7`.

Compatibility-sensitive files and assets include:
- `index.html`, `analytics.js`, `data.js`, `winners.json`
- `server.py`, `analytics.py`, `prediction.py`, `evaluation.py`, `assistant_api.py`, `analyze.py`
- `analytics.json`, `evaluation.json`, `predictions_log.jsonl`, `prediction_metadata_audit.jsonl`, `sync_audit.jsonl`
- `sw.js`, `manifest.json`, icons, mascot and ball artwork
- `.github/workflows/update.yml`, `render.yaml`, all existing tests and documentation

## 5. Regression and data-loss risks

### P0 — workflow can publish partial/stale outputs

The current workflow marks sync, optional AI, Analytics, Evaluation and Prediction steps with `continue-on-error: true`. Analytics and Evaluation are conditionally allowed to run when sync did not succeed. The save step follows and stages everything with `git add -A`. A failed sync can therefore still allow derived outputs to be regenerated from the prior dataset and committed; a failed engine may also be masked by `continue-on-error` for purposes of the default step-success gate. The final error-reporting step occurs after the save step. This ordering is a high-priority release risk.

**Required remediation in Phase 1/4:** fail closed for critical sync/validation/engine steps; do not generate new prediction locks from stale or partially synced data; gate persistence on explicit successful outcomes; stage a strict allowlist; inspect the staged diff and reject changes to protected history/data paths unless a separately approved data-sync transaction is in progress. Update workflow guard tests to assert behavior, not just string patterns.

### P1 — ODS workbook integrity is not yet independently verified

GitHub confirms all three ODS blobs and stable object IDs, but this inspection did not parse the workbook ZIP/XML, sheet names, row counts, date ordering, or compare ODS rows against `data.js`. Before engine changes, parse each ODS read-only, capture workbook/sheet/row summaries and raw SHA-256, then compare normalized histories against `data.js` and engine inputs. Never reconstruct or overwrite ODS from generated JSON.

### P1 — data-source consensus is uneven

The latest audited 535 draw has two-source fingerprint agreement, while several preceding checks have only one source. Distinguish “one-source valid” from “multi-source corroborated”; do not describe both as equally verified. Add explicit confidence/source-count metadata and quarantine conflicts.

### P1 — schema and semantics are coupled across engines and UI

The tests pin schema version 2, engine version 2, specific output keys, seven methods, 5-ticket comparisons, and 535 13h/21h segmentation. UI consumes existing JSON and expects fixed tabs/DOM IDs. Introduce v3 outputs alongside v2, test both readers, and retain the current output contract until the new UI is validated.

### P1 — service-worker cache compatibility

`sw.js` currently uses cache `vietlott-v7` and caches the existing UI/data assets. A UI or JSON contract change without a deliberate cache-version migration can leave stale assets on mobile. Test install, activate, offline fallback, and upgrade from v7 before changing cache names or cached paths.

### P1 — immutable prediction history

Prediction records are append-only and contain locked tickets. Do not rewrite old prediction events to fit a new schema. Use versioned new event types/fields or a sidecar migration index; retain the metadata audit and preserve historical ticket numbers and bonus values exactly.

### P2 — test coverage and reproducibility

Existing tests are useful but do not establish a full browser/Safari end-to-end baseline, workbook-level correctness, or byte-for-byte output reproducibility across Python/runtime versions. Capture current test results in CI and add frozen fixtures, schema contract tests, per-game property tests, and a browser smoke suite before replacing any engine output.

### P2 — lottery backtest interpretation

The current portfolio random control matches ticket count and maximum pairwise overlap cap, but does not necessarily match the exact unique-number coverage/overlap distribution of the production portfolio. Keep this as an operational comparator and add a diversity-matched random baseline before attributing any difference to scoring or selection quality. No backtest metric should be represented as a proven future-draw advantage.

## 6. Phase 0 exit conditions

- [x] Re-read latest `main` and record exact baseline commit/tree.
- [x] Enumerate all tracked files and record path, size and Git blob SHA in the manifest.
- [x] Inspect published data history structure for all three games.
- [x] Parse prediction event history and inspect sync/metadata audit records.
- [x] Identify regression risks and protected compatibility surfaces.
- [x] Create `bigupdate-3.0` from the exact `main` baseline commit.
- [x] Add Phase 0 report and machine-readable manifest only.
- [x] Parse ODS workbook internals read-only, compare all rows against data.js, and record raw SHA-256.
- [x] Run the complete existing unittest suite on the exact baseline commit in isolated GitHub Actions: 37 tests passed.
- [x] Confirm the branch diff contains only four new Phase 0 artifacts; no existing files are modified or deleted.

## 7. Baseline validation execution\n\nThe isolated workflow `.github/workflows/phase0-audit.yml` completed successfully on the Phase 0 branch. Run: [47813770686](https://github.com/byetvn-ui/Vietlott2/actions/runs/47813770686). The full suite reported `Ran 37 tests` and `OK`. The ODS audit reported exact row-for-row matches for 1,052 Lotto 5/35 draws, 1,433 Power 6/55 draws, and 1,598 Mega 6/45 draws; zero duplicate keys, zero invalid rows, and no mismatches. SHA-256 values are stored in the manifest and in the run artifact `vietlott2-phase0-baseline`.\n\n## 8. Next safe step

Phase 0 validation is complete. Before Phase 1, retain the run artifact and treat the recorded hashes as immutable baseline fingerprints. Phase 1 must add new v3 outputs and avoid modifying the protected v2 data/history until compatibility and regression gates pass.
