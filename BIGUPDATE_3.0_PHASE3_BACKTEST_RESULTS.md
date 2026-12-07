# Vietlott2 Big Update 3.0 — Phase 3 Walk-forward results

## Execution record

- Branch: bigupdate-3.0
- Full-history run: [GitHub Actions run #5](https://github.com/byetvn-ui/Vietlott2/actions/runs/47815754959)
- Run head: ce52384ad98e5e10c562a47741b51174089c9182
- Python: 3.11 (GitHub-hosted Ubuntu runner)
- Legacy + v3 test suite: 44 tests passed.
- Full history: candidate pool 320 per strategy, 120 exact-coverage random portfolios per target.
- Sensitivity: pools 64, 320, 640, 1000; 200 newest target draws/game; 40 random portfolios per target.
- All analytics/prediction/evaluation artifacts were written to runner temporary storage and uploaded as a 30-day artifact. No generated v3 outputs were committed into the repository.

## Full-history results — five-ticket main-number portfolio

Metric: proportion of target draws where at least one of five tickets matched two or more main numbers. The random baseline uses five tickets, the same pairwise-overlap cap, and exactly the same unique-main-number coverage as the v3 portfolio on each target draw.

| Game | Target draws | V3 rate | Coverage-matched random | Difference (V3 − random) | Approx. paired 95% CI | Raw p | BH q |
|---|---:|---:|---:|---:|---:|---:|
| Power 6/55 | 1,373 | 52.731% | 53.567% | −0.836 pp | [−3.480, +1.809] pp | 0.7322 | 0.9148 |
| Mega 6/45 | 1,538 | 70.936% | 70.829% | +0.107 pp | [−2.176, +2.390] pp | 0.4633 | 0.9148 |
| Lotto 5/35 | 992 | 58.770% | 60.893% | −2.123 pp | [−5.191, +0.946] pp | 0.9124 | 0.9148 |

The 95% intervals are normal approximations over per-target paired differences. They are not exact randomization intervals. None of the three primary main-number comparisons shows evidence that the v3 five-ticket portfolio outperforms its coverage-matched random control.

## Bonus / special number results

| Game | Metric | V3 rate | Random rate | Difference | Approx. paired 95% CI | Raw p | BH q |
|---|---|---:|---:|---:|---:|---:|---:|
| Power 6/55 | At least one bonus hit in five tickets | 10.634% | 8.843% | +1.791 pp | [+0.156, +3.427] pp | 0.0159 | 0.0796 |
| Lotto 5/35 | At least one special hit in five tickets | 33.165% | 35.221% | −2.056 pp | [−4.994, +0.883] pp | 0.9148 | 0.9148 |

The Power 6/55 bonus result is nominally positive before correction, but it does not pass the 0.05 Benjamini–Hochberg threshold across the five pre-declared primary comparisons (three main-number outcomes and two bonus/special outcomes). It must not be presented as a verified edge.

## Candidate-pool sensitivity — newest 200 target draws/game

Differences are percentage points in the same five-ticket “any ticket >=2 main hits” metric.

| Candidate pool | Power 6/55 | Mega 6/45 | Lotto 5/35 |
|---:|---:|---:|---:|
| 64 | −0.300 pp | −1.788 pp | +0.238 pp |
| 320 | −3.150 pp | +0.063 pp | −1.913 pp |
| 640 | +7.400 pp | +0.438 pp | −4.800 pp |
| 1000 | −1.100 pp | −0.500 pp | +3.150 pp |

All random portfolios matched production coverage exactly. Across the 20 sensitivity hypotheses (main and bonus outcomes across all tested pools/games), the most prominent raw result — Power 6/55 at pool 640, raw p = 0.0162 — has BH q approximately 0.325. It is not statistically robust and is not reproduced at pool 1000. The 200-draw window is a parameter-sensitivity diagnostic, not an independent confirmatory holdout.

## Decision

1. Keep candidate pool 320 as the compatibility default for now; do not promote 640 or 1000 based on one favorable 200-draw slice.
2. Do not claim predictive advantage for any game. On the full-history main-number portfolio metric, v3 is statistically indistinguishable from the coverage-matched random baseline.
3. Retain the exact-coverage conditioned random comparator and report the conditioning explicitly. The generator is randomized under constraints; it is not claimed uniform over every possible valid portfolio arrangement.
4. Keep v3 separate from production. prediction_engine_v3.py produces previews only and does not write to the locked prediction history.
5. The next release gate is UI integration in a read-only/side-by-side mode, followed by explicit workflow fail-closed and allowlisted-persistence work. No v3 live prediction lock or automatic production activation is approved by this report.

## Caveats

- A walk-forward backtest is historical evidence, not a guarantee about future draws.
- The approximate normal p-values and confidence intervals should be treated as exploratory.
- Random bonus picks are drawn uniformly from the game-specific eligible range; Power 6/55 excludes main numbers, while Lotto 5/35 special numbers may overlap main numbers.
- No result in this report changes any historical prediction record, ODS workbook, v2 output, website asset, or production workflow.
