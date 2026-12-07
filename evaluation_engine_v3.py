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
from legacy_random_methods import (
    DEFAULT_WINDOW as LEGACY_DEFAULT_WINDOW,
    build_lottery_cage_five,
    build_lottery_cage_hard_five,
    build_lottery_cage_hard_from_weights,
    legacy_hard_weights,
    legacy_bonus_weights,
)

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



def _legacy_prize_tier(game, ticket, target):
    """Mirror tierFor() in the legacy browser UI (index.html)."""
    cfg = server.GAMES[game]
    main_numbers = set(ticket["numbers"])
    main_hits = len(main_numbers.intersection(target["n"]))
    if game == "535":
        special_hit = ticket.get("bonus") is not None and ticket.get("bonus") == target.get("b")
        if main_hits == 5:
            return "j1" if special_hit else "g1"
        if main_hits == 4:
            return "g2" if special_hit else "g3"
        if main_hits == 3:
            return "g4" if special_hit else "g5"
        return "kk" if special_hit else None
    if main_hits == cfg["main"]:
        return "j1"
    if (game == "655" and main_hits == cfg["main"] - 1
            and target.get("b") and target["b"] in main_numbers):
        return "j2"
    if main_hits >= 3:
        return "m%d" % main_hits
    return None


def _legacy_portfolio_metrics(game, portfolio, target):
    cfg = server.GAMES[game]
    hits = [len(set(ticket["numbers"]).intersection(target["n"])) for ticket in portfolio]
    tiers = [_legacy_prize_tier(game, ticket, target) for ticket in portfolio]
    first_prize_or_better = {
        "655": {"j1", "j2", "m5"},
        "645": {"j1", "m5"},
        "535": {"j1", "g1"},
    }[game]
    pairwise = [
        len(set(portfolio[i]["numbers"]).intersection(portfolio[j]["numbers"]))
        for i in range(len(portfolio)) for j in range(i)
    ]
    bonus_hits = (
        sum(ticket.get("bonus") is not None and ticket.get("bonus") == target.get("b")
            for ticket in portfolio)
        if cfg["bonus"] else 0
    )
    return {
        "any_ticket_ge2": int(any(value >= 2 for value in hits)),
        "ge2_ticket_count": sum(value >= 2 for value in hits),
        "mean_hits_per_ticket": statistics.mean(hits),
        "best_ticket_hits": max(hits),
        "unique_main_number_coverage": len(set(
            number for ticket in portfolio for number in ticket["numbers"])),
        "mean_pairwise_overlap": statistics.mean(pairwise) if pairwise else 0.0,
        "any_ticket_prize": int(any(tier is not None for tier in tiers)),
        "first_prize_or_better": int(any(tier in first_prize_or_better for tier in tiers)),
        "top_prize": int(any(tier == "j1" for tier in tiers)),
        "prize_ticket_count": sum(tier is not None for tier in tiers),
        "bonus_hit_rate": bonus_hits / len(portfolio) if portfolio else 0.0,
        "bonus_hits_per_draw": bonus_hits,
    }


# Inferential legacy family: two-sided Hard-versus-uniform-Lồng-cầu only; V3 uses a separate coverage-matched random control.
def evaluate_legacy_game(game, rows, random_reps=60, max_targets=None,
                         legacy_window=LEGACY_DEFAULT_WINDOW, candidate_count=320,
                         v3_target_metrics=None,
                         seed_namespace="legacy-lottery-methods-v1"):
    """Walk-forward evaluation of the exact legacy default Lồng cầu and Hard algorithms."""
    if random_reps < 1:
        raise ValueError("legacy random_reps must be positive")
    if legacy_window < 5:
        raise ValueError("legacy window must be at least 5")
    target_count = max(0, len(rows) - MIN_TRAIN)
    if max_targets is not None:
        target_count = min(target_count, max_targets)
    if not target_count:
        raise ValueError("%s: not enough history for legacy walk-forward" % game)
    if v3_target_metrics is not None and len(v3_target_metrics) != target_count:
        raise ValueError("V3 target metric count must match the legacy walk-forward window")

    methods = ("lottery_cage", "lottery_cage_hard")
# Fair legacy inference: Hard vs uniform Lồng cầu only; V3 has a different coverage policy and is evaluated against its own coverage-matched random control.
    comparisons = (
        ("hard_minus_cage", "lottery_cage_hard", "lottery_cage"),
    )
    metric_keys = (
        "any_ticket_ge2", "ge2_ticket_count", "mean_hits_per_ticket",
        "best_ticket_hits", "unique_main_number_coverage",
        "mean_pairwise_overlap", "any_ticket_prize",
        "first_prize_or_better", "top_prize", "prize_ticket_count",
        "bonus_hit_rate", "bonus_hits_per_draw",
    )
    by_target = {method: [] for method in methods}
    by_target["v3_current"] = []
    paired_differences = {
        pair_name: {key: [] for key in metric_keys}
        for pair_name, _, _ in comparisons
    }

    for target_index in range(target_count):
        target = rows[target_index]
        training = rows[target_index + 1:]
        target_key = server.rowkey(game, target)
        # Match the exact deterministic V3 portfolio generated by evaluate_game().
        if v3_target_metrics is None:
            v3_seed = stable_seed("evaluation-v3", game, target_key)
            v3_tickets, _ = build_five(game, training, v3_seed, candidate_count)
            v3_metrics = _legacy_portfolio_metrics(game, v3_tickets, target)
        else:
            v3_metrics = v3_target_metrics[target_index]
        by_target["v3_current"].append(v3_metrics)

        # History-dependent Hard weights are invariant across Monte Carlo replicates
        # for a given target; calculate them once, not once per simulated portfolio.
        hard_weights = legacy_hard_weights(game, training, legacy_window)
        hard_bonus_weights = legacy_bonus_weights(game, training)
        per_method = {method: [] for method in methods}
        for replicate in range(random_reps):
            cage_rng = random.Random(stable_seed(
                seed_namespace, game, target_key, "lottery_cage", replicate))
            hard_rng = random.Random(stable_seed(
                seed_namespace, game, target_key, "lottery_cage_hard", replicate))
            cage = build_lottery_cage_five(game, training, cage_rng, distinct=False)
            hard = build_lottery_cage_hard_from_weights(
                game, hard_rng, hard_weights, hard_bonus_weights, distinct=False)
            per_method["lottery_cage"].append(
                _legacy_portfolio_metrics(game, cage, target))
            per_method["lottery_cage_hard"].append(
                _legacy_portfolio_metrics(game, hard, target))

        target_averages = {}
        for method in methods:
            target_averages[method] = {
                key: statistics.mean(item[key] for item in per_method[method])
                for key in metric_keys
            }
            by_target[method].append(target_averages[method])
        per_target = {
            "lottery_cage": target_averages["lottery_cage"],
            "lottery_cage_hard": target_averages["lottery_cage_hard"],
        }
        for pair_name, left, right in comparisons:
            for key in metric_keys:
                paired_differences[pair_name][key].append(
                    per_target[left][key] - per_target[right][key]
                )

    def aggregate(items, key):
        return statistics.mean(item[key] for item in items)

    def method_summary(method):
        samples = by_target[method]
        return {
            "ticket_count": 5,
            "simulations_per_target": 1 if method == "v3_current" else random_reps,
            "draws_evaluated": target_count,
            "any_ticket_ge2_rate": round(aggregate(samples, "any_ticket_ge2"), 6),
            "mean_ge2_ticket_count": round(aggregate(samples, "ge2_ticket_count"), 6),
            "mean_hits_per_ticket": round(aggregate(samples, "mean_hits_per_ticket"), 6),
            "mean_best_ticket_hits": round(aggregate(samples, "best_ticket_hits"), 6),
            "mean_unique_main_number_coverage": round(
                aggregate(samples, "unique_main_number_coverage"), 6),
            "mean_pairwise_overlap": round(aggregate(samples, "mean_pairwise_overlap"), 6),
            "any_ticket_prize_rate": round(aggregate(samples, "any_ticket_prize"), 6),
            "first_prize_or_better_rate": round(
                aggregate(samples, "first_prize_or_better"), 6),
            "top_prize_rate": round(aggregate(samples, "top_prize"), 6),
            "mean_prize_tickets_per_draw": round(
                aggregate(samples, "prize_ticket_count"), 6),
            "auxiliary_bonus_hit_rate": round(aggregate(samples, "bonus_hit_rate"), 6),
            "mean_auxiliary_bonus_hits_per_draw": round(
                aggregate(samples, "bonus_hits_per_draw"), 6),
        }

    def compare_summary(differences):
        one_sided = _normal_one_sided_p(differences)
        two_sided = min(1.0, 2.0 * min(one_sided, 1.0 - one_sided))
        return {
            "rate_diff": round(statistics.mean(differences), 6),
            "ci95_normal": _normal_ci(differences),
            "one_sided_p_approx": one_sided,
            "two_sided_p_approx": round(two_sided, 8),
        }

    paired = {
        pair_name: {
            key: compare_summary(differences)
            for key, differences in metrics.items()
        }
        for pair_name, metrics in paired_differences.items()
    }

    return {
        "protocol": {
            "source": "Legacy browser algorithms in index.html: lcGen()/lhWeights()/lhGen().",
            "walk_forward": "Target at index t uses only strictly older rows[t+1:].",
            "ticket_count": 5,
            "distinct_default": False,
            "legacy_hard_window": max(5, min(len(rows) - 1, legacy_window)),
            "simulations_per_target": random_reps,
            "sampling": (
                "Seeded Python PRNG for reproducibility; sampling distributions mirror "
                "the browser crypto sampler. This is not the exact entropy stream."
            ),
            "lottery_cage": (
                "Five independent uniform lines; main numbers are sampled without "
                "replacement within a line; no cross-line overlap restriction."
            ),
            "lottery_cage_hard": (
                "Five weighted lines: recent hot, longest gap, all-time frequency, "
                "40/30/30 composite z-score, and normalized hot-plus-gap weights. "
                "Weighted picks are without replacement within a line."
            ),
            "bonus_rules": (
                "Power 6/55 auxiliary ball excludes that line's main numbers. Lotto 5/35 "
                "special number may overlap its main numbers. Mega 6/45 has no bonus."
            ),
            "prize_scoring": (
                "Mirrors legacy tierFor(): Power 6/55 Jackpot 2 requires the official "
                "supplementary ball among the ticket's six main numbers; Lotto 5/35 "
                "uses the separately picked special number."
            ),
            "inferential_comparison": (
                "Only Hard versus Lồng cầu is tested directly because both use the legacy "
                "five-line distinct=False rule. V3 summary rates are descriptive here: V3 "
                "uses a pairwise-overlap cap and actively targets higher unique-number "
                "coverage; its inference comes from the separate coverage-matched random control."
            ),
            "uncertainty": (
                "Normal approximation on per-target paired differences is exploratory; "
                "rolling historical windows may create temporal dependence."
            ),
        },
        "draws_evaluated": target_count,
        "lottery_cage": method_summary("lottery_cage"),
        "lottery_cage_hard": method_summary("lottery_cage_hard"),
        "v3_current": {
            "ticket_count": 5,
            "simulations_per_target": 1,
            "draws_evaluated": target_count,
            "any_ticket_ge2_rate": round(aggregate(by_target["v3_current"], "any_ticket_ge2"), 6),
            "mean_ge2_ticket_count": round(aggregate(by_target["v3_current"], "ge2_ticket_count"), 6),
            "mean_hits_per_ticket": round(aggregate(by_target["v3_current"], "mean_hits_per_ticket"), 6),
            "mean_best_ticket_hits": round(aggregate(by_target["v3_current"], "best_ticket_hits"), 6),
            "mean_unique_main_number_coverage": round(aggregate(by_target["v3_current"], "unique_main_number_coverage"), 6),
            "mean_pairwise_overlap": round(aggregate(by_target["v3_current"], "mean_pairwise_overlap"), 6),
            "any_ticket_prize_rate": round(aggregate(by_target["v3_current"], "any_ticket_prize"), 6),
            "first_prize_or_better_rate": round(aggregate(by_target["v3_current"], "first_prize_or_better"), 6),
            "top_prize_rate": round(aggregate(by_target["v3_current"], "top_prize"), 6),
            "mean_prize_tickets_per_draw": round(aggregate(by_target["v3_current"], "prize_ticket_count"), 6),
            "auxiliary_bonus_hit_rate": round(aggregate(by_target["v3_current"], "bonus_hit_rate"), 6),
            "mean_auxiliary_bonus_hits_per_draw": round(aggregate(by_target["v3_current"], "bonus_hits_per_draw"), 6),
        },
        "paired_comparisons": paired,
        "paired_hard_minus_cage": paired["hard_minus_cage"],
        "comparison_note": (
            "Lồng cầu is the unconditioned uniform legacy reference. Hard is compared "
            "directly against it under the same five-line distinct=False rule. Raw V3 "
            "versus legacy rates are descriptive only because V3 constrains pairwise "
            "overlap and increases unique-number coverage; use V3's separate "
            "coverage-matched random control for inferential evaluation."
        ),
    }



def evaluate_game(game, rows, candidate_count=64, random_reps=120,
                  max_targets=None, seed_namespace="evaluation-v3",
                  include_target_metrics=False):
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
    v3_target_metrics = [] if include_target_metrics else None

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
        if v3_target_metrics is not None:
            v3_target_metrics.append(
                _legacy_portfolio_metrics(game, tickets, target)
            )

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
    if v3_target_metrics is not None:
        # Internal hand-off only. build_payload removes it before JSON serialization.
        result["_v3_target_metrics"] = v3_target_metrics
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


def build_payload(candidate_count=64, random_reps=120, max_targets=None,
                 legacy_window=LEGACY_DEFAULT_WINDOW, legacy_random_reps=60):
    games, signatures = {}, {}
    for game in GAMES:
        rows = server.read_ods(game)
        games[game] = evaluate_game(
            game, rows, candidate_count, random_reps, max_targets,
            include_target_metrics=bool(legacy_random_reps))
        if legacy_random_reps:
            v3_target_metrics = games[game].pop("_v3_target_metrics")
            games[game]["legacy_method_comparison"] = evaluate_legacy_game(
                game, rows, legacy_random_reps, max_targets, legacy_window,
                candidate_count=candidate_count,
                v3_target_metrics=v3_target_metrics)
        digest = hashlib.sha256()
        with open(server.ods_path(game), "rb") as handle:
            digest.update(handle.read())
        signatures[game] = digest.hexdigest()
    combined = hashlib.sha256(
        "".join(signatures[game] for game in GAMES).encode("ascii")).hexdigest()
    # V3's primary family includes the game-level V3-versus-matched-random tests
    # and its available bonus tests. Keep legacy inference separate: Hard versus
    # uniform Lồng cầu is the only directly comparable legacy contrast because
    # both portfolios use five lines and the same distinct=False policy.
    # Use two-sided p-values and exactly one legacy hypothesis per game.
    # This keeps the legacy BH family fixed at three hypotheses for publisher/E2E gates.
    primary_pvalues = {}
    legacy_primary_pvalues = {}
    for game, data in games.items():
        primary_pvalues[game + ".main.any_ticket_ge2"] = data["paired_comparison"]["any_ticket_ge2_one_sided_p_approx"]
        if "bonus_evaluation" in data:
            primary_pvalues[game + ".bonus.any_ticket_bonus_hit"] = data["bonus_evaluation"]["any_ticket_bonus_hit_one_sided_p_approx"]
        if "legacy_method_comparison" in data:
            comparison = data["legacy_method_comparison"]["paired_comparisons"]
            legacy_primary_pvalues[game + ".legacy_hard_vs_cage.any_ticket_ge2"] = (
                comparison["hard_minus_cage"]["any_ticket_ge2"]["two_sided_p_approx"])
    primary_qvalues = bh_adjust(primary_pvalues)
    legacy_qvalues = bh_adjust(legacy_primary_pvalues) if legacy_primary_pvalues else {}
    for game, data in games.items():
        main_key = game + ".main.any_ticket_ge2"
        data["paired_comparison"]["any_ticket_ge2_bh_q_value"] = primary_qvalues[main_key]
        data["paired_comparison"]["any_ticket_ge2_significant_after_bh_0_05"] = primary_qvalues[main_key] < 0.05
        bonus_key = game + ".bonus.any_ticket_bonus_hit"
        if bonus_key in primary_qvalues:
            data["bonus_evaluation"]["any_ticket_bonus_hit_bh_q_value"] = primary_qvalues[bonus_key]
            data["bonus_evaluation"]["any_ticket_bonus_hit_significant_after_bh_0_05"] = primary_qvalues[bonus_key] < 0.05
        if "legacy_method_comparison" in data:
            comparison = data["legacy_method_comparison"]["paired_comparisons"]
            legacy_keys = {
                "hard_minus_cage": game + ".legacy_hard_vs_cage.any_ticket_ge2",
            }
            for comparison_name, key in legacy_keys.items():
                metric = comparison[comparison_name]["any_ticket_ge2"]
                metric["bh_q_value"] = legacy_qvalues[key]
                metric["significant_after_bh_0_05"] = legacy_qvalues[key] < 0.05
            data["legacy_method_comparison"]["paired_hard_minus_cage"] = comparison["hard_minus_cage"]
    return {
        "schema_version": 3, "engine_version": 3,
        "source_signature": combined, "source_sha256_by_game": signatures,
        "generated_at": server.now_vn().isoformat(timespec="seconds"),
        "parameters": {"candidate_count": candidate_count, "random_reps": random_reps,
                       "max_targets": max_targets, "legacy_window": legacy_window,
                       "legacy_random_reps": legacy_random_reps},
        "legacy_multiple_testing": {
            "method": "Benjamini-Hochberg",
            "family": sorted(legacy_primary_pvalues),
            "family_size": len(legacy_primary_pvalues),
            "alpha": 0.05,
            "q_values": legacy_qvalues,
            "interpretation": "Exploratory two-sided tests of Hard versus uniform Lồng cầu for any-ticket-at-least-two-main-hit rate, BH-corrected jointly across the three games."
        },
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
    parser.add_argument("--legacy-window", type=int, default=LEGACY_DEFAULT_WINDOW,
                        help="Lồng cầu Hard recent window (legacy UI default: 20)")
    parser.add_argument("--legacy-random-reps", type=int, default=60,
                        help="Seeded legacy Monte Carlo repetitions per target; 0 disables")
    args = parser.parse_args()
    if args.candidate_count < 32 or args.random_reps < 1:
        parser.error("candidate-count must be >=32 and random-reps must be positive")
    if args.max_targets is not None and args.max_targets < 1:
        parser.error("max-targets must be positive")
    if args.legacy_window < 5 or args.legacy_random_reps < 0:
        parser.error("legacy-window must be >=5 and legacy-random-reps must be >=0")
    payload = build_payload(args.candidate_count, args.random_reps, args.max_targets,
                            args.legacy_window, args.legacy_random_reps)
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
