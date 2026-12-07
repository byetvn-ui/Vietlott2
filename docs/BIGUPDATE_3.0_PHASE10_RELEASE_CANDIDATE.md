# Vietlott2 Big Update 3.0 — Phase 10 Release Candidate

Date: 2026-12-08  
Branch: `bigupdate-3.0`  
Disposition: **RC code ready · final generated snapshot gate pending · production release HOLD**

## 1. Product scope now present on the feature branch

Big Update 3.0 retains the legacy Vietlott2 interface and adds the v3 research layer:

- Analytics Engine v3: frequency windows, gap/cycle profiles, pairs/triples, distribution checks and game-specific 535 hour split.
- Prediction Engine v3: five reproducible preview strategies and diversity/overlap metadata; preview does not append to the locked prediction log.
- Evaluation Engine v3: strict walk-forward, five-ticket coverage-matched random control, separate bonus evaluation, and multiple-testing adjustment.
- V3 Lab: reads separate versioned snapshots and presents analytics, evaluation and previews beside the old UI.
- Legacy random methods: the original browser Lồng cầu and Lồng cầu Hard generators were inspected in `index.html` and ported into `legacy_random_methods.py`; both are available as separate five-ticket preview sets and are evaluated walk-forward.
- Operational safety: updater is branch-guarded, downstream stages fail closed, save/push is covered by failure reporting, and publisher uses a restricted three-file snapshot allowlist.
- Browser testing: Playwright Chromium and WebKit matrix, mobile/desktop layout, service worker and snapshot freshness checks.

## 2. Legacy Lồng cầu parity

The port follows the original browser implementation:

- **Lồng cầu:** five lines; uniform selection without replacement within each line; default `distinct=false`, so lines may overlap each other.
- **Lồng cầu Hard:** five weighted lines, in order: recent hot, longest gap, all-time frequency, the 40/30/30 composite z-score, and normalized hot-plus-gap.
- **Hard window:** 20 draws, matching the original UI default.
- **Bonus rules:** Power 6/55 auxiliary number excludes that line's six main numbers; Lotto 5/35 special number may overlap the five main numbers; Mega 6/45 has no bonus.
- Python uses a seeded PRNG for repeatable Monte Carlo sampling. It reproduces the sampling distributions, not the exact entropy sequence produced by browser `crypto.getRandomValues`.
- Existing localStorage spin history on a user's browser is not accessible from this repository and has not been overwritten or migrated.

## 3. Fair statistical interpretation

The direct legacy inferential comparison is **Hard versus uniform Lồng cầu only**. Both use five lines and the legacy `distinct=false` rule.

V3 has a different portfolio policy: a pairwise-overlap cap and higher unique-number coverage. Therefore raw V3-versus-legacy hit rates are descriptive only; V3's inferential comparison remains its separate random control matched to V3's exact coverage and overlap rules.

Legacy Hard-versus-Lồng-cầu inference now uses two-sided normal-approximation p-values and Benjamini-Hochberg correction across three game-level hypotheses. The updated UI reads `two_sided_p_approx`; the refreshed `evaluation_v3.json` must carry the corresponding three-hypothesis family and q-values before the final browser gate can close.

Previously published full-history exploratory rates (60 Monte Carlo replicates per target, Hard window 20) were:

| Game | Lồng cầu: ≥1 line with ≥2 main hits | Hard: same metric | Hard − Lồng cầu |
|---|---:|---:|---:|
| 535 | 52.813% | 52.615% | −0.198 pp |
| 645 | 62.070% | 61.291% | −0.779 pp |
| 655 | 47.864% | 47.987% | +0.124 pp |

The prior CI for 645 was entirely below zero; the 535 and 655 intervals included zero. The next publisher run will regenerate the canonical two-sided p/q fields. Do not interpret the above as evidence that Hard improves winning odds; this metric is portfolio-level historical hit frequency, not a jackpot guarantee.

V3 versus its own coverage-matched random control in the reconciled full-history snapshot:
- 535: −2.09 percentage points
- 645: +0.11 percentage points
- 655: −0.84 percentage points

No stable V3 advantage over its matched random control has been established.

## 4. Latest successful verification

- **V3 Validation #55:** 71 unit/regression tests passed; Analytics, preview generation and bounded walk-forward smoke checks passed.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47899398022
- **Phase 8 E2E #12:** 7/7 Chromium and 7/7 WebKit tests passed, including the legacy method preview and backtest display on the preceding snapshot schema.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47899397862
- **Snapshot Publisher #26:** succeeded, including complete tests, source audit, snapshot generation, validation and allowlisted push.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47899130217

## 5. Final snapshot and runner status

The latest engine/UI code now expects:
- three Hard-versus-Lồng-cầu hypotheses in the BH family;
- a two-sided p-value for each game;
- a matching q-value;
- V3-versus-legacy rates shown descriptively only.

The currently committed `evaluation_v3.json` is still from the prior nine-hypothesis snapshot. It does not yet contain the final two-sided p/q family. The release-candidate publisher is waiting for an Actions runner:

- **Publisher #28:** queued in the isolated release-candidate concurrency group.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47900088015
- **Publisher #27:** pending behind a stale publisher run.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47899397753
- **Publisher #18:** old run still reports in progress at its full test step, without new log progress.  
  https://github.com/byetvn-ui/Vietlott2/actions/runs/47894231742

GitHub also returned startup failures before jobs were created for one validation and one E2E attempt:
- https://github.com/byetvn-ui/Vietlott2/actions/runs/47899960026
- https://github.com/byetvn-ui/Vietlott2/actions/runs/47900136810

These are runner startup/queue conditions, not failed assertions. No workflow was force-pushed or bypassed.

## 6. Data and repository safety

The seven reconciled production data/history files have been checked byte-for-byte against `main`:
- `535.ods`, `645.ods`, `655.ods`
- `data.js`, `analytics.json`, `evaluation.json`
- `predictions_log.jsonl`, `sync_audit.jsonl`, `winners.json`

The earlier append-only guard proves the historical prefix of the locked prediction log and sync audit remains byte-identical. The latest source audit #20 passed with all three ODS histories matching `data.js`, no duplicate keys and no invalid rows:
https://github.com/byetvn-ui/Vietlott2/actions/runs/47886753733

At the last comparison:
- `main`: `18e660dcfd09b66f5fa77d36d0a5eda7f465cc19`
- feature branch before this report commit: `ecb74fc1c960905be00fac604c099d00615c7dd0`
- feature was 123 commits ahead / 5 behind, 40 changed paths, 0 deleted paths.
- all nine data/history blobs listed in the final reconciliation check were identical between branches.

No merge, rebase onto `main`, production updater run or Pages deployment was performed. The main-branch ancestry gap remains an explicit release step requiring owner approval.

## 7. Release decision

**Feature implementation: ready for release-candidate review.**  
**Data reconciliation: pass.**  
**Unit/regression: pass.**  
**Chromium/WebKit baseline: pass.**  
**Final two-sided legacy snapshot + post-snapshot E2E: pending.**  
**Production release: HOLD.**

Do not merge or deploy until Publisher #28/#27 has produced the final snapshot with family size 3 and two-sided p/q values, a subsequent E2E run confirms that exact snapshot on Chromium and WebKit, and the owner explicitly authorizes release.

## 8. Post-check: main branch restoration and current runner queue

A test-file write was accidentally sent to the default branch because the optional branch argument was omitted on one GitHub Contents API call. The commit `6bcbd248935bac89ccaa491c02408b4b3f383790` added only `tests/e2e/vietlott2.spec.js`; it did not change application code or draw data. This was immediately reverted by deleting that newly added file on main in commit `f11e1997680fa628ab3e55ce263d53eace2bee86`.

Final verification compared `main` at `f11e199...` with its pre-incident parent `18e660dc...`: **zero changed paths**. Therefore the main tree is restored byte-for-byte to its pre-incident content. The two automatic Pages workflows for the add/revert commits are queued; the revert build is expected to restore the same site content. They are monitored separately and were not manually dispatched.

At this checkpoint:
- `main`: `f11e1997680fa628ab3e55ce263d53eace2bee86`; tree identical to `18e660dc...`.
- `bigupdate-3.0`: `c9f76039b76cce9ce6e09b4a7fb035ff589d6591`.
- Compare: 125 ahead / 7 behind, 41 changed paths, 0 deleted paths. The extra behind commits include result updates and add/revert-only commits; the nine data/history file blobs were confirmed identical to main before the revert.
- Publisher #28 is queued in the isolated release-candidate concurrency group: https://github.com/byetvn-ui/Vietlott2/actions/runs/47900088015.
- Publisher #27 remains pending behind old publisher #18; #18 still reports in progress at the full test-suite step with no new log progress.
- Runner startup failures were returned for Validation #54's later follow-up attempt and E2E attempt on the two-sided UI change. The successful Validation #55 and E2E #12 remain the latest completed green runs on their checked-out commit.

The current committed `evaluation_v3.json` is still the earlier family-size-9 snapshot. The code/UI now expect family size 3 and two-sided p-values. Do not close the release gate until publisher #28 (or #27 after queue release) publishes the corrected snapshot and a follow-up Chromium/WebKit E2E run verifies the family-size-3/two-sided-p/q schema.

**Disposition remains HOLD.** No merge, rebase onto main, production updater execution or intentional Pages deployment was performed.
## 9. Last defensive UI guard and exact current state

- V3 Lab now checks `legacy_multiple_testing.family_size === 3` and requires a two-sided p plus BH q for all three games before rendering the legacy inferential panel. Until the corrected snapshot exists, it explicitly states that the old q-values are hidden; legacy number previews remain visible.
- The same contract is required by the Playwright E2E legacy snapshot readiness guard. It will only execute the comparison assertions when the publisher has emitted the correct family-size-3 schema.
- Current feature head: `f4d582b861cacfa4621ad435899316cf444ec712`.
- Current compare to main: 131 ahead / 7 behind; 41 changed paths; 0 deleted paths.
- Main head after restoration: `f11e1997680fa628ab3e55ce263d53eace2bee86`. Its tree has 0 changed paths versus the pre-incident parent `18e660dcfd09b66f5fa77d36d0a5eda7f465cc19`.
- Pages run for the temporary add commit `47900244064` remains queued; Pages run for the revert commit `47900414190` ended with `startup_failure` before building. The current main tree is restored; no successful Pages deployment for the temporary file is recorded.
- Publisher #18 remains in progress without log progress; Publisher #27 pending and #28 queued. The corrected family-size-3 snapshot has not yet been published. Final release remains HOLD.

## 10. Current status audit — 2026-12-08 02:24 ICT (refreshed)

- Feature head before this report refresh: \`5a56325c8b2be966f798822da086279b5be38a4e\`.
- Main head: \`f11e1997680fa628ab3e55ce263d53eace2bee86\`.
- Current comparison before this documentation commit: **134 commits ahead / 7 behind**, 41 changed paths, **0 deleted paths**.
- Rechecked nine production data/history files against \`main\`; all nine blob SHAs match: \`535.ods\`, \`645.ods\`, \`655.ods\`, \`data.js\`, \`analytics.json\`, \`evaluation.json\`, \`predictions_log.jsonl\`, \`sync_audit.jsonl\`, and \`winners.json\`. No further source-data copy is required.
- Current \`evaluation_v3.json\` SHA: \`b5c3c96262ad8b784aba676de661b2154bc25968\`; generated \`2026-12-08T02:13:22+07:00\`. It remains the old nine-hypothesis snapshot and has no \`two_sided_p_approx\`; this is the remaining stale generated artifact.
- Current engine code emits only the fair Hard-versus-uniform-Lồng-cầu contrast, with two-sided p-values and BH correction across exactly three game-level hypotheses. V3-versus-legacy hit rates are descriptive because portfolio coverage/overlap policies differ.
- V3 Lab suppresses the legacy inferential panel until a family-size-3 snapshot contains p-two-sided and BH q-values for all three games. The legacy five-ticket previews remain available. Playwright checks the same readiness contract.
- Latest completed green checks on the preceding schema: Validation #55 passed 71 tests; E2E #12 passed 7/7 Chromium and 7/7 WebKit. These runs do not verify the final family-size-3 snapshot.
- Snapshot Publisher #26 succeeded but produced the prior nine-hypothesis snapshot. The current publisher run **#47900855009** is queued with no job allocation; #47900706101 and #47900088015 are also queued, and #47899397753 remains pending.
- Latest startup failures before job creation: validation #47900887003 and E2E #47900745938. They are runner startup failures, not failed assertions. No corresponding job logs exist because GitHub did not create jobs.
- No merge, rebase onto \`main\`, production updater execution, or Pages deployment has occurred.

**Current disposition:** Feature implementation is Release-Candidate ready; source-data reconciliation passes; final generated two-sided legacy snapshot and post-snapshot Chromium/WebKit E2E remain open. **Production release remains HOLD.**


---

## Status addendum — 8 December 2026

The earlier queue and family-size-9 statements above are historical and have been superseded.

- Publisher #31 completed successfully and published the refreshed v3 snapshots. The current `evaluation_v3.json` reports a legacy comparison family size of 3, with two-sided p-values for 535, 645 and 655. See [Publisher #31](https://github.com/byetvn-ui/Vietlott2/actions/runs/47906028908).
- The full legacy and v3 unit-test suite now passes **72/72 tests** on the current feature branch validation run. See [V3 validation](https://github.com/byetvn-ui/Vietlott2/actions/runs/47910270896).
- Chromium and WebKit browser E2E both completed successfully: **7/7 Chromium and 7/7 WebKit**. The run is green: [Phase 8 E2E](https://github.com/byetvn-ui/Vietlott2/actions/runs/47910270878).
- Production `main` remains unchanged by this feature-branch work. No merge or GitHub Pages deployment has been performed.
- The publisher workflow concurrency group remains `bigupdate-v3-snapshot-publish-release-candidate`; it was intentionally not changed. The regression test now asserts the live workflow value.

The release candidate is therefore **not yet approved for production**. Close the release gate only after the full-history walk-forward and candidate-pool sensitivity checks are completed, the browser projects pass against the current revision, and the owner authorizes promotion.


### Verification refresh — 8 December 2026, 03:xx +07:00

- Current feature branch head: `2d5bbc05db9f1ad0fe0df61f63706561b44eeb41`. The successful validation and browser runs tested `104a62194add34b47db18af1c7ebf4337d99ecf4`; comparison confirms the only later commit was this documentation status update, with no code or test changes.
- Full validation: **72/72 unit tests passed**, JavaScript syntax passed, and Analytics v3, Prediction v3 and bounded Evaluation v3 smoke validation passed: [Validation run](https://github.com/byetvn-ui/Vietlott2/actions/runs/47910270896).
- Browser gate: **7/7 Chromium and 7/7 WebKit passed**, with successful artifact uploads: [Browser E2E run](https://github.com/byetvn-ui/Vietlott2/actions/runs/47910270878).
- The current published `evaluation_v3.json` has family size **3** and two-sided Hard-versus-uniform-Lồng-cầu p-values with BH q-values for all three games. It was generated at `2026-12-08T03:03:55+07:00`. These are retrospective comparisons, not evidence that lottery outcomes are predictable.
- Full-history walk-forward **has completed** in Snapshot Publisher #31 using candidate pool 320, 120 coverage-matched random portfolios per target and 60 legacy Monte Carlo repetitions. It evaluated 993 targets for 535, 1,538 for 645 and 1,373 for 655. The separate candidate-pool sensitivity sweep at pools 64/320/640/1000 remains unexecuted; the validation workflow gates that sweep behind manual `workflow_dispatch`. The available GitHub connection can inspect runs and rerun failed jobs, but cannot dispatch a new workflow run. Do not mark sensitivity PASS until an authorized manual dispatch completes.
- The latest E2E and validation runs tested the code/test commit immediately before this documentation-only commit. The current in-progress work now adds Vietnamese labels and assertions, which will require a fresh CI run.


### Methodology result note — current family-size-3 snapshot

The published legacy comparison is a paired, two-sided comparison of the five-ticket Hard method against uniform Lồng cầu for the event “at least one ticket hits two or more main numbers”, with Benjamini–Hochberg correction across the three games:

| Game | Hard − Lồng cầu rate difference | Two-sided p | BH q | Interpretation |
|---|---:|---:|---:|---|
| 535 | −0.1981 percentage points | 0.5919 | 0.6835 | No statistically significant difference |
| 645 | −0.7792 percentage points | 0.00719 | 0.02157 | Hard is lower in this historical comparison after BH correction |
| 655 | +0.1238 percentage points | 0.6835 | 0.6835 | No statistically significant difference |

This is retrospective evidence for the specified metric and protocol only. It does not imply future outcomes are predictable or that either method changes the mathematical probability of a draw. The 645 result is a reason not to claim Hard outperforms uniform Lồng cầu.


### Localization and regression refresh — 8 December 2026

- Remaining user-facing English labels in the Vietlott2 3.0 prediction panel were translated: five strategy labels, the preview disclaimer, the active-game status, and terminology in the section introduction.
- Added a unit regression test for the Vietnamese strategy labels and disclaimer. The current v3 validation run completed **73/73 tests successfully**: [Validation #47911797344](https://github.com/byetvn-ui/Vietlott2/actions/runs/47911797344).
- Updated browser assertion for the Vietnamese game-status label. The latest browser run completed **7/7 Chromium and 7/7 WebKit successfully**: [Phase 8 #47911804382](https://github.com/byetvn-ui/Vietlott2/actions/runs/47911804382).
- Snapshot Publisher #47911789013 is still building refreshed v3 snapshots from the translated strategy labels. Its complete legacy/v3 unit suite and source-history integrity gate have passed; build/validate/publish steps have not yet completed: [Publisher run](https://github.com/byetvn-ui/Vietlott2/actions/runs/47911789013).
- Candidate-pool sensitivity remains the only planned quantitative validation not yet executed. It requires manual `workflow_dispatch`; no such dispatch capability is exposed by the connected GitHub tools in this session.
- The source workflow still uses concurrency group `bigupdate-v3-snapshot-publish-release-candidate`, and the regression test matches that exact live workflow. The earlier requested name `bigupdate-v3-snapshot-publish-final-two-sided` is not the current workflow value. The workflow was deliberately not changed.


### Snapshot publication and production-data safety — 8 December 2026

- Snapshot Publisher #47911789013 completed successfully. It ran the full 73-test suite, passed the Phase 0 source-history integrity audit, generated and validated the three additive v3 snapshots, committed only the v3 snapshot allowlist, and uploaded its inspectable audit artifact: [Publisher run and artifact](https://github.com/byetvn-ui/Vietlott2/actions/runs/47911789013).
- The regenerated prediction snapshot contains all five Vietnamese strategy labels for each game. The family-size-3 evaluation snapshot remains intact; its full-history settings are candidate pool 320, 120 matched-random repetitions per target and 60 legacy repetitions.
- Independently compared blob SHAs for all nine production history/data files between `main` and `bigupdate-3.0`: `535.ods`, `645.ods`, `655.ods`, `data.js`, `analytics.json`, `evaluation.json`, `predictions_log.jsonl`, `sync_audit.jsonl` and `winners.json`. **All nine are byte-identical.** The feature branch has not modified production source history.
- `main` remains at `f11e1997680fa628ab3e55ce263d53eace2bee86`; no merge or Pages deployment was performed.
- Added a browser regression asserting that all five Vietnamese strategy labels are rendered from the published preview JSON. The fresh Chromium/WebKit run is [Phase 8 #47912469002](https://github.com/byetvn-ui/Vietlott2/actions/runs/47912469002) and is pending at this documentation update.

### Final verification update — 8 December 2026

This section supersedes the earlier candidate-pool pending statements and refreshes the release-gate disposition.

- **Browser E2E #47912469002: PASS.** Chromium and WebKit both completed successfully against the current UI/test inputs. The current feature branch has identical blob SHAs for `index.html`, `v3_lab.js`, `tests/e2e/vietlott2.spec.js`, `.github/workflows/phase8-browser-e2e.yml`, `analytics_v3.json`, `evaluation_v3.json` and `predictions_v3_preview.json` compared with the tested commit.
- **V3 validation + candidate-pool sensitivity #47915128075: PASS.** Full legacy/v3 unittest suite, JavaScript syntax, analytics schema, prediction previews and bounded walk-forward smoke test passed. The sensitivity step evaluated 200 newest target draws for each of 535/645/655 at candidate pools 64, 320, 640 and 1000, with 40 coverage-matched random portfolios per target. All four outputs reported exact unique-number-coverage matching (1.0).
- **Full-history evaluation:** the production candidate pool 320, 120 coverage-matched random repetitions and 60 legacy repetitions completed successfully in the earlier Snapshot Publisher #47911789013 run.
- **Source-history parity:** the SHA-256 source signatures and per-game source hashes in all four sensitivity outputs are identical. Production source files `535.ods`, `645.ods`, `655.ods`, `data.js`, plus production snapshots/logs `analytics.json`, `evaluation.json`, `predictions_log.jsonl`, `sync_audit.jsonl`, `winners.json` and `.notify_state.json` were checked against `main`; all listed files are byte-identical between branches.
- The sensitivity workflow gate was temporarily opened for a push on this feature branch only, run #47915128075 completed successfully, and the condition was then restored to manual-only. The production updater workflow was not changed.

#### Candidate-pool sensitivity — main hit metric

Metric: production five-ticket portfolio minus its coverage-matched random portfolio for “at least one ticket has two or more main-number hits”. Positive values favour the production portfolio for this retrospective metric; negative values favour the matched random baseline.

| Candidate pool | 535 difference | 535 BH q | 645 difference | 645 BH q | 655 difference | 655 BH q |
|---:|---:|---:|---:|---:|---:|---:|
| 64 | +0.238 pp | 0.8813 | −1.788 pp | 0.8813 | −0.300 pp | 0.8813 |
| 320 | −1.913 pp | 0.9372 | +0.063 pp | 0.9372 | −3.150 pp | 0.9372 |
| 640 | −5.300 pp | 0.9443 | +0.438 pp | 0.9116 | +7.400 pp | 0.0812 |
| 1000 | +3.650 pp | 0.7063 | −0.500 pp | 0.9431 | −1.100 pp | 0.9431 |

No game/pool comparison is significant after Benjamini-Hochberg correction at 0.05. Pool 640 produces a nominal one-sided p≈0.016 for 655, but its adjusted q≈0.081 does not cross the threshold. The direction and magnitude also vary across pools, so this sweep does not establish a stable predictive advantage. It is a robustness check, not a way to increase the mathematical odds of a lottery draw.

**Current release-gate status:** full-history evaluation PASS; candidate-pool sensitivity PASS; Chromium PASS; WebKit PASS; data parity PASS; full test suite PASS. Remaining action is production promotion via PR/merge and confirmation of the GitHub Pages deployment. No merge has been performed in this update.

### Production promotion completed — 8 December 2026

- PR [#1](https://github.com/byetvn-ui/Vietlott2/pull/1) was merged into `main` using merge commit `3873847c6816ef1b4f19ba23848ac10ba252e9c2`.
- GitHub Pages build and deployment run [#47915810681](https://github.com/byetvn-ui/Vietlott2/actions/runs/47915810681) completed with **success**. The deploy action reported success for the exact merge commit and environment URL `https://byetvn-ui.github.io/Vietlott2/`.
- Final gates: Chromium PASS; WebKit PASS; full unittest and integrity/engine validation PASS; full-history walk-forward PASS; candidate-pool sensitivity PASS for 64/320/640/1000.
- Production history/data blob SHAs were rechecked on `main` after deployment and match the previously reconciled values. No draw history, locked prediction log, sync audit or winner data was overwritten by the feature merge.
- The earlier HOLD disposition and pending-promotion language in this historical RC report are superseded by this production-promotion record.
