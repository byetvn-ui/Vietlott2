# Vietlott2 Big Update 3.0 — Phases 1–3 implementation

## Scope and preservation boundary

Implementation is isolated to branch bigupdate-3.0. The v3 engines are additive:
- analytics_engine_v3.py writes analytics_v3.json (or an explicit output path).
- prediction_engine_v3.py generates five-ticket previews. It does not append to predictions_log.jsonl or any production history.
- evaluation_engine_v3.py writes evaluation_v3.json and evaluates only with strict walk-forward training rows.
- Existing v2 modules, output JSON, ODS workbooks, JSONL history/audits, UI, service worker and production update workflow are not modified by this phase set.

No merge to main, pull request, Pages deployment or production activation is included.

## Phase 1 — Analytics Engine v3

For each game, v3 adds:
- Per-number counts and rates across 20/60/120/all-history windows.
- Current absence gaps and observed inter-arrival cycle summaries (mean, median, p90, standard deviation, coefficient of variation).
- Pair and triple co-occurrence counts versus the uniform-without-replacement reference, with approximate two-sided normal p-values and Benjamini–Hochberg q-values across all possible pairs and triples separately.
- Sum, odd/even, low/high and decade-bucket distributions.
- Separate bonus/special-number profiles; Lotto 5/35 also separates 13h and 21h draws.
- Strict read-only validation of draw keys, row order, main-number count/range, bonus range and the Power 6/55 no-overlap rule.

The co-occurrence tail probabilities are approximations, not exact randomization tests. The output labels them descriptive and does not imply a predictive signal.

## Phase 2 — Prediction Engine v3

- Produces five reproducible, strategy-labelled tickets using a per-strategy candidate pool (default 320).
- Candidate methods include uniform random control, recent-frequency weighting, frequency rank, a composite historical score and a coverage-oriented weighting.
- Selection optimizes portfolio coverage and overlap under the current maximum-overlap convention (3 shared numbers for 6-number games; 2 for 5/35).
- Bonus number is selected separately; Power 6/55 excludes the six main numbers, while 5/35 permits overlap.
- Output is a preview only. No future-draw lock is written to the existing or a new persistent prediction log in this phase. This avoids changing live prediction behavior before evaluation and workflow gates are accepted.

## Phase 3 — Evaluation Engine v3

- Strict walk-forward: target at index t sees only rows[t+1:].
- Uses five-ticket v3 production portfolios and uniform random portfolios with the same ticket count and pairwise overlap cap.
- Adds an exact-coverage-conditioned random comparison: randomized portfolios use the same overlap cap and exactly the same unique-main-number coverage as the v3 portfolio for every target draw. The construction is randomized under explicit constraints; it is not described as uniform over all feasible portfolio arrangements.
- Reports paired per-target differences, normal-approximation confidence intervals/p-values and 100-draw stability segments.
- These are exploratory historical diagnostics, not proof of predictive advantage.

## Validation

The dedicated workflow bigupdate-v3-validation.yml:
1. Runs the complete legacy and v3 unittest suite.
2. Builds analytics v3 into the runner temporary directory and checks all three game schemas.
3. Builds five-ticket prediction previews without touching prediction history.
4. Runs a bounded 12-target walk-forward smoke evaluation for all three games.

Full historical evaluation and candidate-pool sensitivity (64/320/640/1000) remain release gates before connecting v3 to the UI or live prediction workflow.

## Phase 3 completed backtest

The full-history walk-forward and pool sensitivity runs have completed successfully. See [Phase 3 backtest results](docs/BIGUPDATE_3.0_PHASE3_BACKTEST_RESULTS.md) and [GitHub Actions run #5](https://github.com/byetvn-ui/Vietlott2/actions/runs/47815754959). The full-history portfolio metric did not establish a main-number advantage over the exact-coverage random control in any of the three games. The nominal Power 6/55 bonus result does not pass the joint Benjamini–Hochberg correction. Pool 640 showed a one-window Power 6/55 lift that did not reproduce at pool 1000 and did not survive correction across the sensitivity family; therefore the compatibility default remains 320.

The v3 evaluator now applies Benjamini–Hochberg to the primary cross-game main-number and bonus/special hypotheses. Full evaluation and candidate-pool sensitivity are manual-dispatch steps; ordinary pushes run the unit, data-contract, preview and bounded smoke checks without rerunning the expensive full-history jobs.

## Phase 4 — side-by-side v3 Lab UI

- The existing six primary tabs and v2 Lab renderers remain in place.
- A separate collapsible v3 panel was added for Analytics v3, Evaluation v3 and five Prediction v3 previews.
- The five tickets are explicitly labelled as previews; they are not locked tickets and are not written to either prediction history.
- The v3 browser code is isolated in v3_lab.js. The PWA cache was advanced to v9 and includes this new script.
- The panel reads only analytics_v3.json, evaluation_v3.json and predictions_v3_preview.json. Missing snapshots produce an explanatory status rather than changing or replacing v2 content.

## Phase 5 — guarded snapshot publishing

- The branch-only workflow publish-v3-snapshots.yml runs when v3 engine or Lab UI files change on bigupdate-3.0.
- It runs the complete test suite, checks JavaScript syntax and gates output generation on the read-only Phase 0 ODS/data.js exact-history audit.
- It generates three independent v3 snapshots and validates schemas, target games, five-ticket previews, multiple-testing family size and exact coverage-matched baseline.
- Git staging is limited to analytics_v3.json, evaluation_v3.json and predictions_v3_preview.json. The push destination is explicitly bigupdate-3.0; no main, PR or Pages deployment is performed.
- Successful publication: commit fb863ab399a482ce2898facbf1abc639a6640039. The committed snapshots contain 1,433 Power 6/55, 1,598 Mega 6/45 and 1,052 Lotto 5/35 source draws.

## Phase 6 — production workflow safety

- The production updater now rejects refs other than refs/heads/main before tests, sync or mutation.
- Analytics and Evaluation only run after successful sync and validation.
- Prediction additionally requires both Analytics and Evaluation to have succeeded.
- Post-sync validation runs the data-integrity unittest suite and a read-only row-for-row ODS/data.js audit for all three games.
- Persistence runs only if branch guard, sync, validation and all three engines succeeded.
- git add -A has been replaced with an explicit 11-path allowlist, checked by a second staged-path validator. sync.log, ODS backups and unknown files are excluded.
- The final failure reporter runs with always() so continue-on-error cannot hide a failed critical engine.
- A runtime regression test verifies the branch guard rejects bigupdate-3.0 and accepts main; another test verifies that shell and Python allowlists are identical.
- Phase 6 validation: [GitHub Actions run #28](https://github.com/byetvn-ui/Vietlott2/actions/runs/47820452442), 50 tests passed.
- Full report: [BIGUPDATE_3.0_PHASE6_SAFETY.md](docs/BIGUPDATE_3.0_PHASE6_SAFETY.md).

The hardened production workflow has not been run against live production data, merged or deployed. Its branch guard is deliberately configured to reject manual dispatch from bigupdate-3.0.

## Phase 7 — release readiness and failure injection

- Added failure-injection tests that read the actual production workflow gates and simulate failures at sync, validation, Analytics, Evaluation and Prediction.
- Added an explicit `save` step ID and included save/push failures in the always-run critical failure reporter.
- Verified the v3 snapshot publisher can recover from a real non-fast-forward rejection using fetch/rebase, then push successfully without force.
- Verified a repeat snapshot run has no generated changes.
- Narrowed snapshot rebuild triggers to v3 engine files, the Phase 0 audit script and actual source inputs (`535.ods`, `645.ods`, `655.ods`, `data.js`); UI/test edits no longer trigger expensive full-history recomputation.
- Phase 7 validation: [V3 validation #35](https://github.com/byetvn-ui/Vietlott2/actions/runs/47822973615), 56 tests passed. Publisher: [#15](https://github.com/byetvn-ui/Vietlott2/actions/runs/47821909899) and [#16](https://github.com/byetvn-ui/Vietlott2/actions/runs/47821919102), both succeeded.
- Full report: [BIGUPDATE_3.0_PHASE7_RELEASE_READINESS.md](docs/BIGUPDATE_3.0_PHASE7_RELEASE_READINESS.md).

Browser end-to-end validation remains a release gate. No merge or deployment to main has been performed.

## Phase 8 — browser E2E and regression

- Added Playwright browser tests and a dedicated GitHub Actions workflow using a local static HTTP server.
- Ran six end-to-end/regression cases on Chromium and the same six on WebKit: **12/12 passed**.
- Coverage: six legacy tabs, all three game selectors, V3 Lab for 655/645/535, five preview tickets per game, v3 snapshot HTTP/schema and ticket constraints, Service Worker cache `vietlott-v9` plus `v3_lab.js`, and mobile/desktop layouts.
- The successful run checked out the exact triggering commit and uploaded the HTML report/diagnostics: [Phase 8 run #5](https://github.com/byetvn-ui/Vietlott2/actions/runs/47884974505).
- Browser engine coverage does not equal physical iPhone Safari testing; backend APIs are outside this local static-site run.
- A comparison found three bot result-update commits on `main` after the original Phase 0 baseline. Feature branch is 86 ahead / 3 behind, with 0 deleted paths. These new data updates require reconciliation before promotion; do not overwrite them.
- Full report: [BIGUPDATE_3.0_PHASE8_BROWSER_E2E.md](docs/BIGUPDATE_3.0_PHASE8_BROWSER_E2E.md).

**Phase 8 browser gate: PASS. Overall release remains HOLD** until latest production draw data is reconciled, backend integration is tested, and the owner authorizes promotion. No merge, rebase onto main, or Pages deployment was performed.

## Phase 9 — data reconciliation and release-candidate integrity

- Reviewed and reconciled the three bot-generated 2026-12-07 result commits from main without merging main or changing branch ancestry.
- Copied the exact seven production data/history blobs to bigupdate-3.0: 535.ods, analytics.json, data.js, evaluation.json, predictions_log.jsonl, sync_audit.jsonl and winners.json. A final check confirmed all seven blob SHAs exactly match main.
- Added Lotto 5/35 draw 2026-12-07 21h: 13, 19, 21, 26, 34 + special 11 (draw ID 01054). 535 now has 1,053 rows; 645 and 655 histories remain unchanged at 1,598 and 1,433 rows.
- Phase 0 audit #20 passed: ODS/data.js exact history matches for all three games, with zero duplicates or invalid rows. [Audit #20](https://github.com/byetvn-ui/Vietlott2/actions/runs/47886753733).
- Rebuilt and validated the v3 snapshots from the reconciled data. [Snapshot publisher #17](https://github.com/byetvn-ui/Vietlott2/actions/runs/47886753852). Evaluation v3 covers 993 targets for 535, 1,538 for 645 and 1,373 for 655; the matched-random comparison does not demonstrate predictive advantage.
- Added docs/PHASE9_RECONCILIATION_BASELINE.json and tests/test_phase9_reconciliation.py to protect the byte-identical 77-line prediction-log prefix and 51-line sync-audit prefix, and to verify the new draw, v2 outputs and v3 snapshot freshness.
- Phase 9 validation #38 passed 61/61 tests: [Validation #38](https://github.com/byetvn-ui/Vietlott2/actions/runs/47888224507).
- Extended Playwright E2E to compare v3 snapshot latest draws/counts and walk-forward target counts against data.js. The freshness-aware browser run #7 is still the open browser gate at the time of this summary: [E2E #7](https://github.com/byetvn-ui/Vietlott2/actions/runs/47887996605).
- Full report: [BIGUPDATE_3.0_PHASE9_RECONCILIATION.md](docs/BIGUPDATE_3.0_PHASE9_RECONCILIATION.md).

**Phase 9 data reconciliation: PASS. Overall release remains HOLD** until freshness-aware E2E is green and Git ancestry is reconciled with explicit owner approval. At the last comparison the feature branch was 94 commits ahead / 3 behind main, with 38 changed paths and no deleted paths. No merge, rebase, updater execution or Pages deployment was performed.
### Phase 9 browser follow-up

- Freshness-aware Playwright suite split into isolated Chromium and WebKit jobs. Chromium job in run #9 passed 6/6 including snapshot-vs-data.js freshness checks; WebKit browser installation remains in progress at this update.
- Run #9: https://github.com/byetvn-ui/Vietlott2/actions/runs/47889947536.
- Do not close the release browser gate until the WebKit job also completes successfully. The data reconciliation/61-test Phase 9 regression suite is already green.
## Phase 10 — Release Candidate checkpoint

- Original Lồng cầu and Lồng cầu Hard algorithms are ported into a separate preview/backtest module; original UI tools and saved browser history remain intact.
- Hard-versus-Lồng-cầu is the only direct legacy inference (two-sided p, BH across 3 games). V3 raw rates against legacy are descriptive because V3 has a different number-coverage policy; V3 inference remains coverage-matched random.
- Validation #55 passed 71/71 tests: https://github.com/byetvn-ui/Vietlott2/actions/runs/47899398022.
- E2E #12 passed 7/7 Chromium and 7/7 WebKit tests: https://github.com/byetvn-ui/Vietlott2/actions/runs/47899397862.
- Snapshot Publisher #26 succeeded: https://github.com/byetvn-ui/Vietlott2/actions/runs/47899130217. Final corrected two-sided legacy snapshot remains queued under Publisher #28; old Publisher #18 still occupies the older queue.
- Full status: [Phase 10 Release Candidate](docs/BIGUPDATE_3.0_PHASE10_RELEASE_CANDIDATE.md).
- Production remains HOLD. No merge, updater run or deployment to main was performed.
### Phase 10 final queue and main-tree restoration

- Confirmed the accidentally-added E2E test file on main was reverted; main tree compares to its pre-incident parent with **0 changed paths**. The incident commit and its revert are both retained in history; no force-push used.
- Current compare after restoration: feature 125 ahead / 7 behind; 41 changed paths; 0 deleted paths. Nine reconciled data/history files had exact blob matches to main before the revert.
- Publisher #28 is queued in isolated release-candidate group; #27 remains pending behind old #18. Snapshot is still prior family-size-9 output until the new publisher runs.
- Two-sided p/q display change is committed on the feature branch, but runner startup failures prevented a final E2E confirmation on that commit. Latest completed E2E #12 still passed 7/7 Chromium + 7/7 WebKit on the preceding UI version.
- Release remains HOLD until corrected snapshot and post-snapshot E2E are green. No merge or intentional deploy was performed.