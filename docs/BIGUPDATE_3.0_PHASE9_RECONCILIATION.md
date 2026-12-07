# Big Update 3.0 — Phase 9: Data Reconciliation & Release Candidate

Date: 2026-12-08  
Branch: `bigupdate-3.0` only  
Decision: **Data reconciliation PASS · release HOLD**

## 1. Source commits reviewed

The production `main` branch had three bot-generated result-update commits after the Phase 0 baseline:

- `e8537d21a9283a547ff1fef24be26d42f70f218b`
- `02e07c9951e8f897f726d4a1c20938e6eff141f1`
- `726010ba193048f6323560009b194b7b81e35114`

The changes were confined to result data and derived v2/history outputs. No engine source or UI changes came from those three commits.

## 2. Reconciled source data

A single data-only commit, `d633fba04d214565ab6e25e934a01d132ab55a46`, was applied to `bigupdate-3.0` as a child of the feature branch. It copied the exact Git blobs from `main` for seven files:

| File | Main blob SHA |
|---|---|
| `535.ods` | `71d0ab6e9942acd4cb1c359ce6492e778cee779f` |
| `analytics.json` | `075d016fd067a7313e16067a3cbb272db7b0b1d0` |
| `data.js` | `211d77b95abb64cca056d299abe0f5c999feae87` |
| `evaluation.json` | `3a37b61bed875dfabc3fe38e1faab3e3f38f1e83` |
| `predictions_log.jsonl` | `e6d22941480b2266b65890b4fd8625f7751cf4ef` |
| `sync_audit.jsonl` | `be8d59090c1132f01bea0f693f9a3451080a5480` |
| `winners.json` | `b53fb14dc6fbd2d0874e6af49861757ce8659000` |

A subsequent fetch confirmed all seven blobs on `bigupdate-3.0` match the corresponding `main` blobs byte-for-byte.

### New result reconciled

**Lotto 5/35 — 07/12/2026 21h**

- Main numbers: **13, 19, 21, 26, 34**
- Special number: **11**
- Draw ID in winners data: `01054`

This is one additional 535 row. Mega 6/45 and Power 6/55 had no new draws in the three production commits.

| Game | ODS rows | data.js rows | Latest draw |
|---|---:|---:|---|
| Lotto 5/35 | 1,053 | 1,053 | 2026-12-07T21 |
| Mega 6/45 | 1,598 | 1,598 | 2026-12-06 |
| Power 6/55 | 1,433 | 1,433 | 2026-12-05 |

## 3. Data integrity audit

Phase 0 read-only audit **#20 succeeded**:
https://github.com/byetvn-ui/Vietlott2/actions/runs/47886753733

The workflow reported:
- all three ODS histories exactly match canonical `data.js` rows;
- no duplicate draw keys;
- no invalid rows;
- no history mismatch;
- `535.ods` SHA-256: `759361f7b799223d3ceb5dd9a074965b0b2ad8180af787a97bf5e54bd2c23079`;
- `655.ods` and `645.ods` SHA-256 remained unchanged from the Phase 0 baseline.

## 4. Append-only history preservation

Before reconciliation:
- `predictions_log.jsonl`: 77 lines, Git blob `36f3b965b795bf21c15dcc38cde7d0e9df8609d8`;
- `sync_audit.jsonl`: 51 lines, Git blob `917f78fe4cfa7dd4cb4d14667ff1c3a4f4526233`.

After reconciliation, the old prefixes were preserved byte-for-byte. Only new events were appended:
- a prediction for 535 target draw `2026-12-08T13`, prediction ID `41765cb1ff888ef8cdd1`;
- its prior-draw evaluation, ID `843183d260383aae6d63`, for the 2026-12-07 21h result `[13,19,21,26,34] + 11`;
- one 535 sync-audit entry with both `ketquadientoan` and `minhchinh` reporting matching fingerprints for `2026-12-07T21`.

The preservation checks are now encoded in `PHASE9_RECONCILIATION_BASELINE.json` and `tests/test_phase9_reconciliation.py`. These tests recompute Git blob hashes for the old prefixes and verify the newer rows/events remain append-only.

## 5. Rebuilt v3 snapshots

Snapshot publisher **#17 succeeded**:
https://github.com/byetvn-ui/Vietlott2/actions/runs/47886753852

Artifact: [vietlott2-v3-snapshot-publish](https://github.com/github/actions/runs/47886753852/artifacts/16090900735)

New Analytics v3 snapshot generated at `2026-12-08T01:06:56+07:00`; Evaluation v3 at `2026-12-08T01:10:18+07:00`.

| Game | Analytics latest/count | Walk-forward targets | Production ≥2 hit rate | Matched random rate | Difference |
|---|---|---:|---:|---:|---:|
| 535 | 2026-12-07T21 · 1,053 | 993 | 58.81% | 60.90% | −2.09 pp |
| 645 | 2026-12-06 · 1,598 | 1,538 | 70.94% | 70.83% | +0.11 pp |
| 655 | 2026-12-05 · 1,433 | 1,373 | 52.73% | 53.57% | −0.84 pp |

All three BH q-values for the primary portfolio comparison are approximately **0.909**. None demonstrates a statistically supported predictive advantage over its coverage-matched random control. This remains a research/preview engine, not a claim of improved odds.

The refreshed v3 preview contains five tickets per game. For 535, the target is `2026-12-08T13` with source history through `2026-12-07T21`.

## 6. Regression protections and validation

- **V3 validation #38:** 61/61 tests passed, including the new Phase 9 reconciliation tests.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47888224507
- The E2E suite has been extended to compare v3 snapshot counts/latest source draws against `window.LOTTO_DATA`, and to check Evaluation's walk-forward target count against the current source history.
- **Phase 8 E2E #7** is the run for this freshness-aware browser suite and the refreshed snapshot commit. Its final result must be checked before closing the browser gate:  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47887996605

## 7. Repository and release status

The reconciliation was applied as an additive child commit of `bigupdate-3.0`; it was not a merge or rebase of `main`.

The seven data/history files now have the same content blobs as `main`, but branch ancestry remains diverged because the three production commits were not merged into the feature branch. That ancestry gap is deliberate pending explicit release approval.

No production updater was run. No merge, Pages deployment, or production release was performed.

**Phase 9 data reconciliation: PASS.**  
**Release: HOLD** until the freshness-aware Phase 8 E2E run is green and the owner explicitly authorizes promotion/reconciliation of Git ancestry.

## 8. Final reconciliation recheck

After publisher #17 and validation #38, all seven reconciled data/history files were fetched again from both branches. Every Git blob SHA still matches main exactly:

- `535.ods`: `71d0ab6e9942acd4cb1c359ce6492e778cee779f`
- `analytics.json`: `075d016fd067a7313e16067a3cbb272db7b0b1d0`
- `data.js`: `211d77b95abb64cca056d299abe0f5c999feae87`
- `evaluation.json`: `3a37b61bed875dfabc3fe38e1faab3e3f38f1e83`
- `predictions_log.jsonl`: `e6d22941480b2266b65890b4fd8625f7751cf4ef`
- `sync_audit.jsonl`: `be8d59090c1132f01bea0f693f9a3451080a5480`
- `winners.json`: `b53fb14dc6fbd2d0874e6af49861757ce8659000`

This verifies content equality only. It does not integrate the three production commits into feature-branch ancestry.

## 9. Current browser gate

The freshness-aware Phase 8 E2E run #7 is:
https://github.com/byetvn-ui/Vietlott2/actions/runs/47887996605

At the time of this report update, the workflow had not completed its Chromium/WebKit installation step, so the 12 browser tests had not yet produced a final result. The older Phase 8 run #5 remains a green 12/12 baseline, but it predates the new snapshot-freshness assertions and is not a substitute for run #7.

## 10. Current branch state

At this recheck:
- `main`: `726010ba193048f6323560009b194b7b81e35114`
- `bigupdate-3.0`: `912652e5501d364067514d35cbf57a05b3e7ac0b`
- Compare: 94 commits ahead, 3 commits behind, 38 changed paths, 0 deleted paths.
- All seven data/history blobs listed above match `main`.
- No merge, rebase, production updater run, or Pages deployment was performed.

**Final disposition:** Phase 9 data reconciliation and integrity regression work are complete and passing. The freshness-aware browser run remains an open gate; overall release remains **HOLD**.
## 11. Freshness-aware E2E follow-up

The first freshness-aware Chromium attempt exposed a test-only schema path error: the walk-forward training threshold is stored at `evaluation_v3.json.games[game].minimum_training_draws`, not under the shared `parameters` object. The assertion was corrected.

The browser workflow has been split into isolated Chromium and WebKit jobs so one browser's download does not block the other.

- Run #9: https://github.com/byetvn-ui/Vietlott2/actions/runs/47889947536
- Chromium job: **6/6 passed**, including all three game selectors, six legacy tabs, V3 Lab, snapshot freshness/schema checks, Service Worker cache and responsive layouts.
- WebKit job: browser installation is still in progress; no WebKit test result is available yet.
- The earlier single-run E2E #7 and matrix run #8 are intermediate attempts and are not used as the final browser gate.

At the latest code comparison before this documentation-only amendment, `bigupdate-3.0` was 98 commits ahead and 3 behind `main`, with 38 changed paths and 0 deleted paths. The seven reconciled data/history blobs remain byte-identical to `main`. The branch still has not integrated the three production commits into its ancestry.

**Current disposition:** data reconciliation PASS; Phase 9 regression suite PASS (61/61); Chromium freshness E2E PASS (6/6); WebKit freshness E2E PENDING. Overall release remains **HOLD**.