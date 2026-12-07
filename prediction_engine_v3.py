#!/usr/bin/env python3
"""Prediction Engine v3: deterministic five-ticket portfolio preview; no legacy log writes."""
import argparse
import hashlib
import json
import math
import os
import random
from datetime import datetime, timedelta

import server
from legacy_random_methods import DEFAULT_WINDOW as LEGACY_DEFAULT_WINDOW, build_legacy_previews

GAMES = ("655", "645", "535")
ALGORITHM_VERSION = "portfolio-v3.0"
STRATEGIES = (
    ("random_control", "Đối chứng ngẫu nhiên"),
    ("recent_weighted", "Ưu tiên tần suất gần đây"),
    ("hot_rank", "Xếp hạng theo tần suất gần đây"),
    ("composite", "Điểm tổng hợp lịch sử"),
    ("coverage", "Đa dạng hóa độ phủ")
)


def stable_seed(*parts):
    payload = "|".join(str(part) for part in parts).encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def _zscore(values):
    mean = sum(values) / len(values)
    deviation = math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))
    deviation = deviation or 1.0
    return [(value - mean) / deviation for value in values]


def _weighted_pick(weights, count, rng):
    pool = {index + 1: max(0.000001, float(weight))
            for index, weight in enumerate(weights)}
    selected = []
    for _ in range(count):
        marker = rng.random() * sum(pool.values())
        chosen = next(iter(pool))
        for number, weight in pool.items():
            marker -= weight
            if marker <= 0:
                chosen = number
                break
        selected.append(chosen)
        del pool[chosen]
    return tuple(sorted(selected))


def _history_scores(game, rows):
    cfg = server.GAMES[game]
    maximum = cfg["maxn"]
    recent_rows = rows[:min(60, len(rows))]
    recent = [sum(number in row["n"] for row in recent_rows)
              for number in range(1, maximum + 1)]
    total = [sum(number in row["n"] for row in rows)
             for number in range(1, maximum + 1)]
    gaps = [next((index for index, row in enumerate(rows)
                  if number in row["n"]), len(rows))
            for number in range(1, maximum + 1)]
    zr, zt, zg = _zscore(recent), _zscore(total), _zscore(gaps)
    composite = [0.4 * zr[i] + 0.3 * zt[i] + 0.3 * zg[i]
                 for i in range(maximum)]
    weights = {
        "random_control": [1.0] * maximum,
        "recent_weighted": [recent[i] + 1.0 for i in range(maximum)],
        "hot_rank": [max(0.05, 1.0 + zr[i]) for i in range(maximum)],
        "composite": [max(0.05, 1.0 + composite[i]) for i in range(maximum)],
        "coverage": [1.0 / (recent[i] + 1.0) for i in range(maximum)]
    }
    anchors = {
        "hot_rank": tuple(sorted(sorted(range(1, maximum + 1),
                                         key=lambda n: (-recent[n - 1], n))[:cfg["main"]])),
        "composite": tuple(sorted(sorted(range(1, maximum + 1),
                                         key=lambda n: (-composite[n - 1], n))[:cfg["main"]])),
        "coverage": tuple(sorted(sorted(range(1, maximum + 1),
                                         key=lambda n: (recent[n - 1], -gaps[n - 1], n))[:cfg["main"]]))
    }
    return recent, composite, weights, anchors


def _candidate_pools(game, rows, seed, candidate_count):
    cfg = server.GAMES[game]
    rng = random.Random(seed)
    recent, composite, weights, anchors = _history_scores(game, rows)
    pools = {name: set() for name, _ in STRATEGIES}
    for name in anchors:
        pools[name].add(anchors[name])
    for _ in range(candidate_count):
        for name, _label in STRATEGIES:
            pools[name].add(_weighted_pick(weights[name], cfg["main"], rng))
    for name, _ in STRATEGIES:
        attempts = 0
        while len(pools[name]) < min(candidate_count, 40) and attempts < candidate_count * 20:
            pools[name].add(_weighted_pick(weights[name], cfg["main"], rng))
            attempts += 1
    return pools, composite


def _overlap_cap(main_count):
    return max(1, main_count - 3) if main_count >= 5 else main_count - 1


def build_five(game, rows, seed, candidate_count=320):
    if game not in server.GAMES:
        raise ValueError("Unknown game: %s" % game)
    if not rows:
        raise ValueError("Training history is empty")
    if candidate_count < 32:
        raise ValueError("candidate_count must be at least 32")
    cfg = server.GAMES[game]
    pools, composite = _candidate_pools(game, rows, seed, candidate_count)
    cap = _overlap_cap(cfg["main"])
    selected, used = [], set()
    for strategy, _label in STRATEGIES:
        candidates = list(pools[strategy])
        rng = random.Random(stable_seed(seed, strategy))
        rng.shuffle(candidates)
        best, best_score = None, None
        for candidate in candidates:
            if len(candidate) != cfg["main"] or len(set(candidate)) != cfg["main"]:
                continue
            if any(len(set(candidate).intersection(old)) > cap for old in selected):
                continue
            novelty = len(set(candidate) - used)
            overlap = sum(len(set(candidate).intersection(old)) for old in selected)
            signal = sum(composite[number - 1] for number in candidate) / cfg["main"]
            if strategy == "coverage":
                signal = -signal
            score = novelty * 4.0 - overlap * 1.5 + max(-0.25, min(0.25, signal)) * 0.1
            if best_score is None or score > best_score:
                best, best_score = candidate, score
        if best is None:
            raise RuntimeError("Candidate pool could not satisfy overlap cap for %s" % game)
        selected.append(tuple(best))
        used.update(best)
    tickets = []
    bmax = cfg.get("bmax", cfg["maxn"]) if cfg["bonus"] else 0
    for strategy, label, numbers in zip(
            [item[0] for item in STRATEGIES], [item[1] for item in STRATEGIES], selected):
        bonus = None
        if cfg["bonus"]:
            excluded = set(numbers) if game == "655" else set()
            choices = [number for number in range(1, bmax + 1) if number not in excluded]
            if not choices:
                raise RuntimeError("No valid bonus candidate for %s" % game)
            bonus = random.Random(stable_seed(seed, "bonus", strategy)).choice(choices)
        tickets.append({"strategy": strategy, "label": label,
                        "numbers": list(numbers), "bonus": bonus})
    matrix = [[len(set(a).intersection(b)) for b in selected] for a in selected]
    if any(matrix[i][j] > cap for i in range(5) for j in range(5) if i != j):
        raise AssertionError("Portfolio overlap cap violated")
    return tickets, {
        "candidate_pool_per_strategy": candidate_count,
        "max_pair_overlap": cap,
        "unique_main_numbers_covered": len(used),
        "pairwise_overlap": matrix,
        "strategy_pool_sizes": {name: len(pools[name]) for name, _ in STRATEGIES}
    }


def next_draw(game, now, rows):
    cfg = server.GAMES[game]
    latest = server.rowkey(game, rows[0]) if rows else ""
    for offset in range(15):
        day = (now + timedelta(days=offset)).date()
        if day.weekday() not in cfg["days"]:
            continue
        for hour in server.hrs(game):
            draw_time = datetime.combine(day, datetime.min.time(), tzinfo=server.VN).replace(hour=hour)
            key = day.isoformat() + ("T%02d" % hour if server.multi(game) else "")
            if draw_time > now and key > latest:
                return draw_time, key
    return None, None


def build_preview(game, rows, target_draw=None, candidate_count=320, seed=None):
    latest = server.rowkey(game, rows[0]) if rows else None
    if not target_draw:
        draw_time, target_draw = next_draw(game, server.now_vn(), rows)
        if not target_draw:
            raise RuntimeError("No future draw found in schedule horizon")
        target_time = draw_time.isoformat(timespec="minutes")
    else:
        target_time = None
    if seed is None:
        seed = stable_seed(ALGORITHM_VERSION, game, target_draw, latest)
    tickets, diversity = build_five(game, rows, seed, candidate_count)
    legacy_methods = build_legacy_previews(
        game, rows,
        stable_seed(seed, "legacy-lottery-cage"),
        stable_seed(seed, "legacy-lottery-cage-hard"),
        window=LEGACY_DEFAULT_WINDOW
    )
    prediction_id = hashlib.sha256(
        ("%s|%s|%s|%s" % (game, target_draw, seed, ALGORITHM_VERSION)).encode()).hexdigest()[:20]
    cfg = server.GAMES[game]
    return {
        "event_type": "prediction_preview_v3", "prediction_id": prediction_id,
        "game": game, "target_draw": target_draw, "target_time": target_time,
        "source_latest_draw": latest, "algorithm_version": ALGORITHM_VERSION,
        "seed": seed,
        "parameters": {
            "ticket_count": 5, "candidate_pool_per_strategy": candidate_count,
            "main_number_range": [1, cfg["maxn"]],
            "bonus_range": [1, cfg.get("bmax", cfg["maxn"])] if cfg["bonus"] else None
        },
        "diversity": diversity, "tickets": tickets,
        "legacy_methods": legacy_methods,
        "disclaimer": "Bản xem trước phục vụ nghiên cứu. Các kỳ quay độc lập; dữ liệu lịch sử và việc đa dạng hóa không chứng minh xác suất trúng cao hơn."
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", choices=GAMES)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--target-draw", help="Optional explicit draw key")
    parser.add_argument("--candidate-count", type=int, default=320)
    parser.add_argument("--output", help="Optional output path; no history file is written")
    args = parser.parse_args()
    if bool(args.game) == bool(args.all):
        parser.error("Choose exactly one of --game or --all")
    if args.candidate_count < 32:
        parser.error("--candidate-count must be at least 32")
    payload = {}
    for game in ((args.game,) if args.game else GAMES):
        payload[game] = build_preview(
            game, server.read_ods(game), args.target_draw, args.candidate_count)
    rendered = json.dumps({"engine_version": 3, "games": payload},
                          ensure_ascii=False, indent=2)
    if args.output:
        target = os.path.abspath(args.output)
        if os.path.basename(target) in ("predictions_log.jsonl", "predictions_v3.jsonl"):
            raise SystemExit("Refusing to overwrite prediction history")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as handle:
            handle.write(rendered + "\n")
    print(rendered)


if __name__ == "__main__":
    main()
