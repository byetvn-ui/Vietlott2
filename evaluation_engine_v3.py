#!/usr/bin/env python3
"""Evaluation Engine v3: strict walk-forward with coverage-matched random portfolios."""
import argparse
import hashlib
import json
import math
import os
import random
import statistics

import server
from prediction_engine_v3 import build_five, stable_seed

GAMES = ("655", "645", "535")
MIN_TRAIN = 60


def random_portfolio(game, rng, ticket_count=5):
    cfg = server.GAMES[game]
    maximum, main_count = cfg["maxn"], cfg["main"]
    cap = max(1, main_count - 3) if main_count >= 5 else main_count - 1
    selected = []
    for _ in range(ticket_count):
        chosen = None
        for _attempt in range(300):
            candidate = tuple(sorted(rng.sample(range(1, maximum + 1), main_count)))
            if candidate in selected:
                continue
            if all(len(set(candidate).intersection(old)) <= cap for old in selected):
                chosen = candidate
                break
        if chosen is None:
            available = [number for number in range(1, maximum + 1)
                         if all(number not in old for old in selected)]
            if len(available) < main_count:
                raise RuntimeError("Cannot construct a valid random portfolio")
            chosen = tuple(sorted(rng.sample(available, main_count)))
        selected.append(chosen)
    return selected


def _portfolio_metrics(portfolio, actual):
    hits = [len(set(ticket).intersection(actual)) for ticket in portfolio]
    return {
        "any_ticket_ge2": int(any(value >= 2 for value in hits)),
        "ge2_ticket_count": sum(value >= 2 for value in hits),
        "mean_hits_per_ticket": statistics.mean(hits),
        "best_ticket_hits": max(hits)
    }


def _normal_ci(values):
    if not values:
        return [None, None]
    mean = statistics.mean(values)
    if len(values) < 2:
        return [round(mean, 6), round(mean, 6)]
    margin = 1.959963984540054 * statistics.stdev(values) / math.sqrt(len(values))
    return [round(mean - margin, 6), round(mean + margin, 6)]


def _normal_one_sided_p(values):
    if len(values) < 2:
        return 1.0
    mean = statistics.mean(values)
    deviation = statistics.stdev(values)
    if deviation == 0:
        return 0.0 if mean > 0 else 1.0
    zscore = mean / (deviation / math.sqrt(len(values)))
    return round(max(0.0, min(1.0, 0.5 * math.erfc(zscore / math.sqrt(2.0)))), 8)


def evaluate_game(game, rows, candidate_count=64, random_reps=120,
                  max_targets=None, match_tolerance=1, seed_namespace="evaluation-v3"):
    if random_reps < 1 or match_tolerance < 0:
        raise ValueError("random_reps must be positive and match_tolerance nonnegative")
    target_count = max(0, len(rows) - MIN_TRAIN)
    if max_targets is not None:
        target_count = min(target_count, max_targets)
    production, random_matched = [], []
    paired_any_diff, paired_best_diff = [], []
    match_exact = match_within = total_distance = 0

    # For target index t, only strictly older rows[t+1:] are passed to the predictor.
    for target_index in range(target_count):
        target = rows[target_index]
        training = rows[target_index + 1:]
        target_key = server.rowkey(game, target)
        seed = stable_seed(seed_namespace, game, target_key)
        tickets, diversity = build_five(game, training, seed, candidate_count)
        portfolio = [tuple(ticket["numbers"]) for ticket in tickets]
        actual = set(target["n"])
        prod = _portfolio_metrics(portfolio, actual)
        production.append(prod)

        target_coverage = diversity["unique_main_numbers_covered"]
        rng = random.Random(stable_seed("coverage-matched-random-v3", game, target_key))
        sampled = []
        budget = max(random_reps * 12, 120)
        for _ in range(budget):
            random_set = random_portfolio(game, rng, 5)
            coverage = len(set(number for ticket in random_set for number in ticket))
            metrics = _portfolio_metrics(random_set, actual)
            metrics["coverage"] = coverage
            metrics["coverage_distance"] = abs(coverage - target_coverage)
            sampled.append(metrics)
        within = [item for item in sampled if item["coverage_distance"] <= match_tolerance]
        if len(within) >= random_reps:
            chosen = within[:random_reps]
        else:
            chosen = sorted(sampled, key=lambda item: (
                item["coverage_distance"], item["coverage"]))[:random_reps]
        match_exact += sum(item["coverage_distance"] == 0 for item in chosen)
        match_within += sum(item["coverage_distance"] <= match_tolerance for item in chosen)
        total_distance += sum(item["coverage_distance"] for item in chosen)
        random_avg = {
            key: statistics.mean(item[key] for item in chosen)
            for key in ("any_ticket_ge2", "ge2_ticket_count",
                        "mean_hits_per_ticket", "best_ticket_hits")
        }
        random_matched.append(random_avg)
        paired_any_diff.append(prod["any_ticket_ge2"] - random_avg["any_ticket_ge2"])
        paired_best_diff.append(prod["best_ticket_hits"] - random_avg["best_ticket_hits"])

    n = len(production)
    if not n:
        raise ValueError("%s: not enough historical rows for minimum training window %d"
                         % (game, MIN_TRAIN))

    def aggregate(items, key):
        return round(statistics.mean(item[key] for item in items), 6)

    segments = []
    for start in range(0, n, 100):
        stop = min(n, start + 100)
        prod_part, rand_part = production[start:stop], random_matched[start:stop]
        segments.append({
            "target_offset": [start + 1, stop], "draws": stop - start,
            "production_any_ticket_ge2_rate": aggregate(prod_part, "any_ticket_ge2"),
            "matched_random_any_ticket_ge2_rate": aggregate(rand_part, "any_ticket_ge2")
        })
    total_simulations = n * random_reps
    return {
        "name": server.GAMES[game]["name"], "draws_evaluated": n,
        "minimum_training_draws": MIN_TRAIN,
        "candidate_pool_per_strategy": candidate_count,
        "production_portfolio": {
            "ticket_count": 5,
            "any_ticket_ge2_rate": aggregate(production, "any_ticket_ge2"),
            "mean_ge2_ticket_count": aggregate(production, "ge2_ticket_count"),
            "mean_hits_per_ticket": aggregate(production, "mean_hits_per_ticket"),
            "mean_best_ticket_hits": aggregate(production, "best_ticket_hits")
        },
        "coverage_matched_random_control": {
            "simulations_per_target": random_reps,
            "ticket_count_per_portfolio": 5,
            "same_pairwise_overlap_cap": True,
            "target_coverage_tolerance": match_tolerance,
            "exact_coverage_match_rate": round(match_exact / total_simulations, 6),
            "within_tolerance_match_rate": round(match_within / total_simulations, 6),
            "mean_absolute_coverage_difference": round(total_distance / total_simulations, 6),
            "any_ticket_ge2_rate": aggregate(random_matched, "any_ticket_ge2"),
            "mean_ge2_ticket_count": aggregate(random_matched, "ge2_ticket_count"),
            "mean_hits_per_ticket": aggregate(random_matched, "mean_hits_per_ticket"),
            "mean_best_ticket_hits": aggregate(random_matched, "best_ticket_hits")
        },
        "paired_comparison": {
            "any_ticket_ge2_rate_diff": round(statistics.mean(paired_any_diff), 6),
            "any_ticket_ge2_rate_diff_ci95_normal": _normal_ci(paired_any_diff),
            "any_ticket_ge2_one_sided_p_approx": _normal_one_sided_p(paired_any_diff),
            "best_ticket_hits_diff": round(statistics.mean(paired_best_diff), 6),
            "best_ticket_hits_diff_ci95_normal": _normal_ci(paired_best_diff),
            "best_ticket_hits_one_sided_p_approx": _normal_one_sided_p(paired_best_diff)
        },
        "segments": segments,
        "methodology": {
            "walk_forward": "Target at index t sees rows[t+1:] only.",
            "random_baseline": "Uniform random five-ticket portfolios obey the same pairwise overlap cap; closest unique-number coverage to production is selected.",
            "matching": "Sample budget is max(12x requested, 120). If too few portfolios are within tolerance, closest available portfolios are used; match rates and mean coverage distance are reported.",
            "uncertainty": "Normal-approximation CI and one-sided p-values on per-target paired differences; exploratory, not confirmatory.",
            "limits": "Historical backtests do not establish future predictive advantage."
        }
    }


def build_payload(candidate_count=64, random_reps=120, max_targets=None, match_tolerance=1):
    games, signatures = {}, {}
    for game in GAMES:
        rows = server.read_ods(game)
        games[game] = evaluate_game(
            game, rows, candidate_count, random_reps, max_targets, match_tolerance)
        digest = hashlib.sha256()
        with open(server.ods_path(game), "rb") as handle:
            digest.update(handle.read())
        signatures[game] = digest.hexdigest()
    combined = hashlib.sha256(
        "".join(signatures[game] for game in GAMES).encode("ascii")).hexdigest()
    return {
        "schema_version": 3, "engine_version": 3,
        "source_signature": combined, "source_sha256_by_game": signatures,
        "generated_at": server.now_vn().isoformat(timespec="seconds"),
        "parameters": {"candidate_count": candidate_count, "random_reps": random_reps,
                       "max_targets": max_targets, "coverage_match_tolerance": match_tolerance},
        "games": games
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="evaluation_v3.json",
                        help="Output path. Never overwrites evaluation.json.")
    parser.add_argument("--candidate-count", type=int, default=64)
    parser.add_argument("--random-reps", type=int, default=120)
    parser.add_argument("--max-targets", type=int)
    parser.add_argument("--match-tolerance", type=int, default=1)
    args = parser.parse_args()
    if args.candidate_count < 32 or args.random_reps < 1:
        parser.error("candidate-count must be >=32 and random-reps must be positive")
    if args.max_targets is not None and args.max_targets < 1:
        parser.error("max-targets must be positive")
    payload = build_payload(args.candidate_count, args.random_reps,
                            args.max_targets, args.match_tolerance)
    target = os.path.abspath(args.output)
    if os.path.basename(target) == "evaluation.json":
        raise SystemExit("Refusing to overwrite protected v2 evaluation.json")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    temporary = target + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
    os.replace(temporary, target)
    print("Evaluation Engine v3: wrote %s" % target)
    print(json.dumps({game: {
        "draws": data["draws_evaluated"],
        "production_any_ge2": data["production_portfolio"]["any_ticket_ge2_rate"],
        "matched_random_any_ge2": data["coverage_matched_random_control"]["any_ticket_ge2_rate"],
        "coverage_match_rate": data["coverage_matched_random_control"]["within_tolerance_match_rate"]
    } for game, data in payload["games"].items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
