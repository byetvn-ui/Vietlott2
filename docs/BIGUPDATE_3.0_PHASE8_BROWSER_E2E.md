# Big Update 3.0 — Phase 8: Browser E2E & Regression

Date: 2026-12-08  
Branch: `bigupdate-3.0` only  
Primary validation run: [Phase 8 run #5](https://github.com/byetvn-ui/Vietlott2/actions/runs/47884974505)

## Objective

Move beyond static HTML/JavaScript checks and exercise the actual branch site in browser engines. The workflow launches a local static HTTP server over the checked-out source tree and tests the UI and versioned v3 snapshots without calling the production updater or writing to production history.

## Browser matrix and result

| Engine | Viewports exercised | Tests | Result |
|---|---|---:|---|
| Chromium (Playwright 1.55.0) | 390×844 and 1280×900 | 6 | PASS |
| WebKit (Playwright 1.55.0) | 390×844 and 1280×900 | 6 | PASS |
| **Total** | | **12** | **12 passed** |

Runner: Ubuntu 24.04. Browser binaries were installed explicitly by the workflow. Each test fixture also collects uncaught page-level JavaScript exceptions; all tests passed with no such exception.

## Test coverage

1. **Legacy navigation:** all six existing tabs are clickable and expose the expected sections; core Dò số controls remain mounted and visible.
2. **Game selector:** Mega 6/45, Power 6/55 and Lotto 5/35 all update the active-game state.
3. **V3 Lab:** Analytics v3, Evaluation v3 and five preview tickets load for each of the three games; changing game refreshes the displayed data.
4. **Snapshot integrity:** the three v3 JSON files return HTTP 200; schema versions and game sets are checked; each game has five tickets; main-number uniqueness and 655/535 bonus constraints are checked.
5. **Service Worker:** the active worker installs the `vietlott-v9` cache and caches `index.html` plus `v3_lab.js`.
6. **Responsive navigation:** primary navigation, game picker, history and Dò số sections remain usable at mobile and desktop viewports.

The run uploaded the Playwright report and diagnostics as artifact `vietlott2-phase8-browser-e2e` (artifact ID `16090120884`).

## CI issues found and corrected

- The first attempt used `ubuntu-latest`, which resolved to Ubuntu 26.04. Playwright 1.55.0 did not support installing Chromium on that runner. The job was pinned to Ubuntu 24.04.
- During the Chromium/WebKit expansion, one intermediate run had the WebKit project configured before the workflow installed the WebKit browser binary. Chromium's six tests passed; WebKit could not launch because its executable was absent. The workflow was corrected to install both browser binaries.
- Checkout is now pinned to `${{ github.sha }}`, and the successful run log confirms it checked out exactly `bf241c298b660ac88fd784eae1f277578c15a464`. This prevents a run triggered by one commit from silently testing a newer branch head.

Final run #5 completed successfully:
https://github.com/byetvn-ui/Vietlott2/actions/runs/47884974505

Chromium-only baseline run #4 also succeeded (6/6):
https://github.com/byetvn-ui/Vietlott2/actions/runs/47884320457

## Scope limitations

- The app is served from a local static HTTP server in CI. This validates the checked-out front-end and branch snapshots, not the production backend endpoints such as `/api/data`, `/api/sync`, or the Anthropic-backed assistant.
- WebKit is the browser engine used by Playwright on Linux, not Safari running on a physical iPhone. The 390×844 viewport is mobile-layout emulation, not device-level iOS validation.
- The suite does not perform a production GitHub Pages deployment or change the service-worker cache on the live site.

## Production branch drift discovered

At final Phase 8 comparison:
- `main`: `726010ba193048f6323560009b194b7b81e35114`
- Phase branch head at comparison: `bf241c298b660ac88fd784eae1f277578c15a464`
- `bigupdate-3.0` was **86 commits ahead and 3 commits behind** `main`.
- Compare showed 27 changed paths and 0 deleted paths.

The three commits on `main` after the Phase 0 baseline are bot-generated result updates dated 2026-12-07. They update the production draw data and derived v2 files, including `535.ods`, `data.js`, `analytics.json`, `evaluation.json`, `predictions_log.jsonl`, `sync_audit.jsonl` and `winners.json`. The latest sync audit records a new 535 21h draw. These commits were not authored by Phase 8 and must not be overwritten by promoting the stale feature branch.

No merge, rebase onto `main`, production sync, or deployment was performed. The feature branch must be reconciled with the three new main commits under an explicit data-preservation plan before any release decision.

## Release decision

**Front-end browser gate: PASS. Overall release: HOLD.**

The front-end behavior tested in the feature-branch snapshot passes Chromium and WebKit. Overall promotion remains on hold until:
1. the three production data-update commits on `main` are reconciled without rewriting locked history or losing new draws;
2. backend/API integration is tested separately;
3. actual iPhone Safari testing is performed if device-specific certification is required;
4. the owner explicitly authorizes promotion.

