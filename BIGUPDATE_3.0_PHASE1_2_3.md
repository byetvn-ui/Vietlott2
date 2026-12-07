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
- Adds a coverage-matched random comparison: random portfolios are sampled under the same overlap cap and the closest unique-number coverage to the v3 portfolio is selected within a stated tolerance. If the sample budget cannot supply enough portfolios inside tolerance, the closest available portfolios are used; match rate and mean coverage distance are reported.
- Reports paired per-target differences, normal-approximation confidence intervals/p-values and 100-draw stability segments.
- These are exploratory historical diagnostics, not proof of predictive advantage.

## Validation

The dedicated workflow bigupdate-v3-validation.yml:
1. Runs the complete legacy and v3 unittest suite.
2. Builds analytics v3 into the runner temporary directory and checks all three game schemas.
3. Builds five-ticket prediction previews without touching prediction history.
4. Runs a bounded 12-target walk-forward smoke evaluation for all three games.

Full historical evaluation and candidate-pool sensitivity (64/320/640/1000) remain release gates before connecting v3 to the UI or live prediction workflow.
