#!/usr/bin/env python3
"""Evaluation Engine v3: strict walk-forward with exact-coverage random portfolios."""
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
    """Unconditioned random portfolio under the same pairwise overlap cap."""
    cfg = server.GAMES[game]
    maximum, main_count = cfg["maxn"], cfg["main"]
    cap = max(1, main_count - 3) if main_count >= 5 else main_count - 1
    selected = []
    for _ in range(ticket_count):
        chosen = None
        for _attempt in range(300):
            candidate = tuple(sorted(rng.sample(range(1, maximum + 1), main_count)))
            if candidate not in selected and all(
                    len(set(candidate).intersection(old)) <= cap for old in selected):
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


def coverage_matched_random_portfolio(game, rng, target_coverage, ticket_count=5):
    """Build a randomized portfolio with exact union size and the production overlap cap."""
    cfg = server.GAMES[game]
    maximum, main_count = cfg["maxn"], cfg["main"]
    cap = max(1, main_count - 3) if main_count >= 5 else main_count - 1
    if not main_count <= target_coverage <= min(maximum, main_count * ticket_count):
        raise ValueError("Target coverage is outside the feasible bounds")
    for _restart in range(100):
        universe = set(rng.sample(range(1, maximum + 1), target_coverage))
        used, selected = set(), []
        failed = False
        for _ticket_index in range(ticket_count):
            new_pool = sorted(universe - used)
            new_count = min(main_count, len(new_pool))
            new_numbers = rng.sample(new_pool, new_count)
            reuse_count = main_count - new_count
            reused = None
            if reuse_count == 0:
                reused = []
            elif len(used) >= reuse_count:
                old_pool = sorted(used)
                for _attempt in range(1000):
                    candidate_reuse = rng.sample(old_pool, reuse_count)
                    candidate = set(new_numbers + candidate_reuse)
                    if all(len(candidate.intersection(old)) <= cap for old in selected):
                        reused = candidate_reuse
                        break
            if reused is None:
                failed = True
                break
            ticket = tuple(sorted(new_numbers + reused))
            if len(ticket) != main_count or len(set(ticket)) != main_count:
                failed = True
                break
            selected.append(ticket)
            used.update(ticket)
        if not failed and len(used) == target_coverage:
            if any(len(set(selected[i]).intersection(selected[j])) > cap
                   for i in range(ticket_count) for j in range(i)):
                continue
            return selected
    raise RuntimeError("Could not construct exact-coverage random portfolio for %s (coverage=%d)"
                       % (game, target_coverage))


def _portfolio_metrics(portfolio, actual):
    hits = [len(set(ticket).intersection(actual)) for ticket in portfolio]
    return {
        "any_ticket_ge2": int(any(value >= 2 for value in hits)),
        "ge2_ticket_count": sum(value >= 2 for value in hits),
        "mean_hits_per_ticket": statistics.mean(hits),
        "best_ticket_hits": max(hits)
    }


def _bonus_values(game, portfolio, rng):
    cfg = server.GAMES[game]
    if not cfg["bonus"]:
        return []
    bmax = cfg.get("bmax", cfg["maxn"])
    values = []
    for ticket in portfolio:
        eligible = [number for number in range(1, bmax + 1)
                    if game != "655" or number not in ticket]
        values.append(rng.choice(eligible))
    return values


def _bonus_metrics(values, actual_bonus):
    hits = sum(value == actual_bonus for value in values)
    return {"any_ticket_bonus_hit": int(hits > 0), "bonus_hit_count": hits}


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


def bh_adjust(pvalues):
    """Benjamini-Hochberg FDR correction over a declared family of hypotheses."""
    ordered = sorted(pvalues.items(), key=lambda item: item[1])
    total = len(ordered)
    adjusted, running = {}, 1.0
    for rank in range(total, 0, -1):
        key, pvalue = ordered[rank - 1]
        running = min(running, pvalue * total / rank)
        adjusted[key] = min(1.0, running)
    return adjusted


def evaluate_game(game, rows, candidate_count=64, random_reps=120,
                  max_targets=None, seed_namespace="evaluation-v3"):
    if random_reps < 1:
        raise ValueError("random_reps must be positive")
    cfg = server.GAMES[game]
    target_count = max(0, len(rows) - MIN_TRAIN)
    if max_targets is not None:
        target_count = min(target_count, max_targets)
    production, random_matched = [], []
    paired_any_diff, paired_best_diff = [], []
    production_bonus, random_bonus = [], []
    paired_bonus_any_diff = []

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

        rng = random.Random(stable_seed("coverage-matched-random-v3", game, target_key))
        target_coverage = diversity["unique_main_numbers_covered"]
        per_target_random, per_target_bonus = [], []
        for _ in range(random_reps):
            random_set = coverage_matched_random_portfolio(
                game, rng, target_coverage, ticket_count=5)
            metrics = _portfolio_metrics(random_set, actual)
            per_target_random.append(metrics)
            if cfg["bonus"]:
                bonus_values = _bonus_values(game, random_set, rng)
                per_target_bonus.append(_bonus_metrics(bonus_values, target.get("b")))
        random_avg = {
            key: statistics.mean(item[key] for item in per_target_random)
            for key in ("any_ticket_ge2", "ge2_ticket_count",
                        "mean_hits_per_ticket", "best_ticket_hits")
        }
        random_matched.append(random_avg)
        paired_any_diff.append(prod["any_ticket_ge2"] - random_avg["any_ticket_ge2"])
        paired_best_diff.append(prod["best_ticket_hits"] - random_avg["best_ticket_hits"])

        if cfg["bonus"]:
            prod_bonus = _bonus_metrics(
                [ticket.get("bonus") for ticket in tickets], target.get("b"))
            random_bonus_avg = {
                key: statistics.mean(item[key] for item in per_target_bonus)
                for key in ("any_ticket_bonus_hit", "bonus_hit_count")
            }
            production_bonus.append(prod_bonus)
            random_bonus.append(random_bonus_avg)
            paired_bonus_any_diff.append(
                prod_bonus["any_ticket_bonus_hit"] - random_bonus_avg["any_ticket_bonus_hit"])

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
    result = {
        "name": cfg["name"], "draws_evaluated": n,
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
            "exact_unique_number_coverage": True,
            "coverage_match_rate": 1.0,
            "unique_number_coverage": "exactly matched to production portfolio on each target draw",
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
            "random_baseline": "Randomized constrained five-ticket portfolios use the same pairwise overlap cap and exactly the same unique-main-number coverage as the v3 production portfolio for each target.",
            "sampling": "The random baseline is randomized under explicit constraints; it is not claimed to be a uniform sample over every feasible portfolio arrangement.",
            "uncertainty": "Normal-approximation CI and one-sided p-values on per-target paired differences; exploratory, not confirmatory.",
            "limits": "Historical backtests do not establish future predictive advantage."
        }
    }
    if cfg["bonus"]:
        result["bonus_evaluation"] = {
            "production_any_ticket_bonus_hit_rate": aggregate(
                production_bonus, "any_ticket_bonus_hit"),
            "production_mean_bonus_hits_per_draw": aggregate(
                production_bonus, "bonus_hit_count"),
            "matched_random_any_ticket_bonus_hit_rate": aggregate(
                random_bonus, "any_ticket_bonus_hit"),
            "matched_random_mean_bonus_hits_per_draw": aggregate(
                random_bonus, "bonus_hit_count"),
            "any_ticket_bonus_hit_rate_diff": round(statistics.mean(paired_bonus_any_diff), 6),
            "any_ticket_bonus_hit_rate_diff_ci95_normal": _normal_ci(paired_bonus_any_diff),
            "any_ticket_bonus_hit_one_sided_p_approx": _normal_one_sided_p(
                paired_bonus_any_diff),
            "bonus_rule": "655 random bonus excludes its six main numbers; 535 special number may overlap main numbers."
        }
    return result


def build_payload(candidate_count=64, random_reps=120, max_targets=None):
    games, signatures = {}, {}
    for game in GAMES:
        rows = server.read_ods(game)
        games[game] = evaluate_game(
            game, rows, candidate_count, random_reps, max_targets)
        digest = hashlib.sha256()
        with open(server.ods_path(game), "rb") as handle:
            digest.update(handle.read())
        signatures[game] = digest.hexdigest()
    combined = hashlib.sha256(
        "".join(signatures[game] for game in GAMES).encode("ascii")).hexdigest()
    # One pre-declared primary family across the three games and available bonus tests.
    primary_pvalues = {}
    for game, data in games.items():
        primary_pvalues[game + ".main.any_ticket_ge2"] = data["paired_comparison"]["any_ticket_ge2_one_sided_p_approx"]
        if "bonus_evaluation" in data:
            primary_pvalues[game + ".bonus.any_ticket_bonus_hit"] = data["bonus_evaluation"]["any_ticket_bonus_hit_one_sided_p_approx"]
    primary_qvalues = bh_adjust(primary_pvalues)
    for game, data in games.items():
        main_key = game + ".main.any_ticket_ge2"
        data["paired_comparison"]["any_ticket_ge2_bh_q_value"] = primary_qvalues[main_key]
        data["paired_comparison"]["any_ticket_ge2_significant_after_bh_0_05"] = primary_qvalues[main_key] < 0.05
        bonus_key = game + ".bonus.any_ticket_bonus_hit"
        if bonus_key in primary_qvalues:
            data["bonus_evaluation"]["any_ticket_bonus_hit_bh_q_value"] = primary_qvalues[bonus_key]
            data["bonus_evaluation"]["any_ticket_bonus_hit_significant_after_bh_0_05"] = primary_qvalues[bonus_key] < 0.05
    return {
        "schema_version": 3, "engine_version": 3,
        "source_signature": combined, "source_sha256_by_game": signatures,
        "generated_at": server.now_vn().isoformat(timespec="seconds"),
        "parameters": {"candidate_count": candidate_count, "random_reps": random_reps,
                       "max_targets": max_targets},
        "multiple_testing": {
            "method": "Benjamini-Hochberg",
            "family": sorted(primary_pvalues),
            "family_size": len(primary_pvalues),
            "alpha": 0.05,
            "q_values": primary_qvalues,
            "interpretation": "Primary one-sided tests across games and bonus outcomes are corrected jointly; approximate p-values remain exploratory."
        },
        "games": games
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="evaluation_v3.json",
                        help="Output path. Never overwrites evaluation.json.")
    parser.add_argument("--candidate-count", type=int, default=64)
    parser.add_argument("--random-reps", type=int, default=120)
    parser.add_argument("--max-targets", type=int)
    args = parser.parse_args()
    if args.candidate_count < 32 or args.random_reps < 1:
        parser.error("candidate-count must be >=32 and random-reps must be positive")
    if args.max_targets is not None and args.max_targets < 1:
        parser.error("max-targets must be positive")
    payload = build_payload(args.candidate_count, args.random_reps, args.max_targets)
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
        "coverage_match_rate": data["coverage_matched_random_control"]["coverage_match_rate"],
        "production_bonus_any_hit": data.get("bonus_evaluation", {}).get(
            "production_any_ticket_bonus_hit_rate")
    } for game, data in payload["games"].items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
