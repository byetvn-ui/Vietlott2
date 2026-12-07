"""Faithful, reproducible simulations of Vietlott2's legacy Lồng cầu methods.

This is a port of the default algorithms in index.html:
- five tickets per spin;
- distinct=False across ticket lines by default;
- uniform main-number sampling without replacement within each line;
- five Lồng cầu Hard weighting vectors from lhWeights()/lhGen();
- Power 6/55 auxiliary ball excludes that line's six main numbers;
- Lotto 5/35 special number may overlap its five main numbers.

A seeded PRNG is used for reproducible research/backtests. It matches the original
browser sampling distributions, not the exact crypto entropy stream.
"""
from __future__ import annotations

import math
import random
from bisect import bisect_left

import server

# Keep the legacy Hard window aligned with the browser PRED_N/getN() default.
DEFAULT_WINDOW = 20
TICKET_COUNT = 5
HARD_METHODS = (
    ("hot", "🔥 Số nóng"),
    ("overdue", "⏳ Lâu chưa ra"),
    ("all_time", "📚 Toàn thời gian"),
    ("composite", "⚖️ Điểm tổng hợp"),
    ("hot_overdue", "🔀 Nóng + lâu chưa ra"),
)


def _validate_game_rows(game: str, rows: list[dict]) -> dict:
    if game not in server.GAMES:
        raise ValueError("Unknown game: %s" % game)
    if not rows:
        raise ValueError("Historical rows are empty for %s" % game)
    return server.GAMES[game]


def _z_scores(values: list[int | float], maximum: int) -> list[float]:
    selected = values[1:maximum + 1]
    mean = sum(selected) / maximum
    deviation = math.sqrt(
        sum((value - mean) ** 2 for value in selected) / maximum
    ) or 1.0
    return [(value - mean) / deviation for value in values]


def legacy_hard_weights(game: str, rows: list[dict],
                        window: int = DEFAULT_WINDOW) -> list[list[float]]:
    """Port of lhWeights() in index.html. Input rows are newest-first."""
    cfg = _validate_game_rows(game, rows)
    maximum = cfg["maxn"]
    n_recent = max(5, min(len(rows), int(window)))
    recent = [0] * (maximum + 1)
    all_time = [0] * (maximum + 1)
    gap = [-1] * (maximum + 1)

    for index, row in enumerate(rows):
        for number in row["n"]:
            all_time[number] += 1
            if index < n_recent:
                recent[number] += 1
            if gap[number] < 0:
                gap[number] = index

    for number in range(1, maximum + 1):
        if gap[number] < 0:
            gap[number] = len(rows)

    z_recent = _z_scores(recent, maximum)
    z_all = _z_scores(all_time, maximum)
    z_gap = _z_scores(gap, maximum)
    recent_total = sum(recent) + maximum
    gap_total = sum(gap[1:]) + maximum

    hot = [0.0] + [recent[n] + 1 for n in range(1, maximum + 1)]
    overdue = [0.0] + [gap[n] + 1 for n in range(1, maximum + 1)]
    all_frequency = [0.0] + [all_time[n] + 1 for n in range(1, maximum + 1)]
    composite = [0.0] + [
        math.exp(0.4 * z_recent[n] + 0.3 * z_all[n] + 0.3 * z_gap[n])
        for n in range(1, maximum + 1)
    ]
    hot_overdue = [0.0] + [
        (recent[n] + 1) / recent_total + (gap[n] + 1) / gap_total
        for n in range(1, maximum + 1)
    ]
    return [hot, overdue, all_frequency, composite, hot_overdue]


def _weighted_pick_without_replacement(
    weights: list[float],
    maximum: int,
    count: int,
    rng: random.Random,
    excluded: set[int] | None = None,
) -> list[int]:
    """Port of browser weightedPick(): sequential weighted choices, no repeats.

    Prefix sums plus binary search preserve the exact inverse-CDF selection
    for each rng.random() value while reducing the per-pick scan from O(maxn)
    to O(log(maxn)). Regression tests compare the optimized picker to the
    legacy linear scan over 250 deterministic seeds.
    """
    current = list(weights)
    for number in excluded or ():
        current[number] = 0.0

    selected = []
    for _ in range(count):
        cumulative = []
        total = 0.0
        for number in range(1, maximum + 1):
            total += current[number]
            cumulative.append(total)
        if total <= 0:
            raise ValueError("No positive weighted candidates remain")

        marker = rng.random() * total
        index = bisect_left(cumulative, marker)
        while index < maximum and current[index + 1] <= 0:
            index += 1
        if index >= maximum:
            index = max(
                number - 1 for number in range(1, maximum + 1)
                if current[number] > 0
            )
        chosen = index + 1
        selected.append(chosen)
        current[chosen] = 0.0
    return sorted(selected)


def _bonus_range(cfg: dict) -> int:
    return int(cfg.get("bmax", cfg["maxn"]))


def _bonus_exclusions(game: str, numbers: list[int]) -> set[int]:
    # In legacy G[game].bdist, only Power 6/55 excludes main numbers.
    return set(numbers) if game == "655" else set()


def build_lottery_cage_five(
    game: str,
    rows: list[dict],
    rng: random.Random,
    distinct: bool = False,
) -> list[dict]:
    """Port lcGen(): five uniform lines; no cross-line constraint by default."""
    cfg = _validate_game_rows(game, rows)
    maximum, main_count = cfg["maxn"], cfg["main"]
    bmax = _bonus_range(cfg) if cfg["bonus"] else 0
    used: set[int] = set()
    tickets = []

    for index in range(TICKET_COUNT):
        pool = [
            number for number in range(1, maximum + 1)
            if not distinct or number not in used
        ]
        if len(pool) < main_count:
            raise ValueError("Lồng cầu distinct mode has too few unused main numbers")
        numbers = sorted(rng.sample(pool, main_count))
        used.update(numbers)

        bonus = None
        if cfg["bonus"]:
            eligible = [
                number for number in range(1, bmax + 1)
                if number not in _bonus_exclusions(game, numbers)
            ]
            bonus = rng.choice(eligible)

        tickets.append({
            "strategy": "uniform",
            "label": "Lồng cầu · Dãy %d" % (index + 1),
            "numbers": numbers,
            "bonus": bonus,
        })
    return tickets


def legacy_bonus_weights(game: str, rows: list[dict]) -> list[float] | None:
    """Return the all-history auxiliary-ball weights used by legacy lhGen()."""
    cfg = _validate_game_rows(game, rows)
    if not cfg["bonus"]:
        return None
    bmax = _bonus_range(cfg)
    bonus_counts = [0] * (bmax + 1)
    for row in rows:
        value = row.get("b")
        if value:
            bonus_counts[value] += 1
    return [0.0] + [bonus_counts[n] + 1 for n in range(1, bmax + 1)]


def build_lottery_cage_hard_from_weights(
    game: str,
    rng: random.Random,
    weight_sets: list[list[float]],
    bonus_weights: list[float] | None,
    distinct: bool = False,
) -> list[dict]:
    """Draw five Hard lines using precomputed history weights.

    Callers evaluating many random replicates for the same walk-forward target
    should compute the five history vectors and auxiliary-ball weights once,
    then reuse them here. The probability distribution is unchanged.
    """
    if game not in server.GAMES:
        raise ValueError("Unknown game: %s" % game)
    cfg = server.GAMES[game]
    maximum, main_count = cfg["maxn"], cfg["main"]
    if len(weight_sets) != len(HARD_METHODS):
        raise ValueError("Hard strategy weight count does not equal five")
    used: set[int] = set()
    tickets = []

    for index, (strategy, label) in enumerate(HARD_METHODS):
        excluded = used if distinct else set()
        numbers = _weighted_pick_without_replacement(
            weight_sets[index], maximum, main_count, rng, excluded
        )
        used.update(numbers)

        bonus = None
        if bonus_weights is not None:
            bmax = _bonus_range(cfg)
            bonus = _weighted_pick_without_replacement(
                bonus_weights, bmax, 1, rng, _bonus_exclusions(game, numbers)
            )[0]

        tickets.append({
            "strategy": strategy,
            "label": label,
            "numbers": numbers,
            "bonus": bonus,
        })
    return tickets


def build_lottery_cage_hard_five(
    game: str,
    rows: list[dict],
    rng: random.Random,
    window: int = DEFAULT_WINDOW,
    distinct: bool = False,
) -> list[dict]:
    """Port lhWeights()+lhGen(): compute history weights, then draw five lines."""
    _validate_game_rows(game, rows)
    return build_lottery_cage_hard_from_weights(
        game,
        rng,
        legacy_hard_weights(game, rows, window),
        legacy_bonus_weights(game, rows),
        distinct=distinct,
    )

def build_legacy_previews(
    game: str,
    rows: list[dict],
    cage_seed: int,
    hard_seed: int,
    window: int = DEFAULT_WINDOW,
) -> dict:
    """Build deterministic previews using legacy sampling distributions."""
    return {
        "default_distinct": False,
        "lottery_cage": {
            "name": "Lồng cầu",
            "distinct": False,
            "tickets": build_lottery_cage_five(
                game, rows, random.Random(cage_seed), distinct=False
            ),
        },
        "lottery_cage_hard": {
            "name": "Lồng cầu Hard",
            "window": max(5, min(len(rows), int(window))),
            "distinct": False,
            "tickets": build_lottery_cage_hard_five(
                game, rows, random.Random(hard_seed), window=window, distinct=False
            ),
        },
        "disclaimer": (
            "Preview nghiên cứu, không phải vé đã khóa. Lồng cầu bốc đều; "
            "Lồng cầu Hard dùng năm bộ trọng số lịch sử. Các kỳ quay độc lập."
        ),
    }
