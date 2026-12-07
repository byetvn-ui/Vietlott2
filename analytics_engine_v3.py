#!/usr/bin/env python3
"""Analytics Engine v3: richer descriptive statistics, additive to the v2 contract."""
import argparse
import hashlib
import itertools
import json
import math
import os
import statistics
from collections import Counter

import server

GAMES = ("655", "645", "535")
WINDOWS = (20, 60, 120)


def stable_signature():
    digest = hashlib.sha256()
    for game in GAMES:
        with open(server.ods_path(game), "rb") as handle:
            digest.update(game.encode("ascii"))
            digest.update(handle.read())
    return digest.hexdigest()


def validate_rows(game, rows):
    """Fail closed on malformed rows; never repairs or writes source workbooks."""
    cfg = server.GAMES[game]
    keys = []
    for index, row in enumerate(rows):
        nums = row.get("n")
        if not isinstance(nums, list) or len(nums) != cfg["main"]:
            raise ValueError("%s row %d: invalid main-number count" % (game, index))
        if any(type(n) is not int or n < 1 or n > cfg["maxn"] for n in nums):
            raise ValueError("%s row %d: main number outside range" % (game, index))
        if len(set(nums)) != len(nums):
            raise ValueError("%s row %d: duplicate main number" % (game, index))
        if not row.get("d"):
            raise ValueError("%s row %d: missing draw date" % (game, index))
        if cfg["bonus"]:
            bonus = row.get("b")
            bmax = cfg.get("bmax", cfg["maxn"])
            if type(bonus) is not int or not 1 <= bonus <= bmax:
                raise ValueError("%s row %d: invalid bonus number" % (game, index))
            if game == "655" and bonus in nums:
                raise ValueError("%s row %d: Power 6/55 bonus overlaps main numbers" % (game, index))
        if game == "535" and row.get("h") not in (13, 21):
            raise ValueError("%s row %d: invalid 5/35 draw hour" % (game, index))
        keys.append(server.rowkey(game, row))
    if len(keys) != len(set(keys)):
        raise ValueError("%s: duplicate draw keys" % game)
    if any(keys[i] < keys[i + 1] for i in range(len(keys) - 1)):
        raise ValueError("%s: source rows are not newest-first" % game)
    return {"draw_count": len(rows), "latest_draw": keys[0] if keys else None,
            "oldest_draw": keys[-1] if keys else None}


def _bh_adjust(pvalues):
    ordered = sorted(pvalues.items(), key=lambda item: item[1])
    total = len(ordered)
    adjusted = {}
    running = 1.0
    for rank in range(total, 0, -1):
        key, pvalue = ordered[rank - 1]
        running = min(running, pvalue * total / rank)
        adjusted[key] = min(1.0, running)
    return adjusted


def _cooccurrence(rows, maximum, main_count, order, limit):
    if not rows:
        return []
    observed = Counter()
    for row in rows:
        observed.update(itertools.combinations(sorted(row["n"]), order))
    event_p = (math.comb(main_count, order) / math.comb(maximum, order)
               if main_count >= order else 0.0)
    expected = len(rows) * event_p
    sd = math.sqrt(len(rows) * event_p * (1.0 - event_p)) if event_p < 1 else 0.0
    pvalues = {}
    records = []
    for numbers in itertools.combinations(range(1, maximum + 1), order):
        count = observed.get(numbers, 0)
        zscore = (count - expected) / sd if sd else 0.0
        pvalue = math.erfc(abs(zscore) / math.sqrt(2.0)) if sd else 1.0
        key = ",".join(map(str, numbers))
        pvalues[key] = pvalue
        records.append({"numbers": list(numbers), "count": count,
                        "expected_uniform": round(expected, 5),
                        "z_approx": round(zscore, 4), "_key": key})
    qvalues = _bh_adjust(pvalues)
    records.sort(key=lambda item: (-item["count"], item["numbers"]))
    return [{"numbers": item["numbers"], "count": item["count"],
             "expected_uniform": item["expected_uniform"],
             "z_approx": item["z_approx"],
             "p_approx_two_sided": round(pvalues[item["_key"]], 8),
             "bh_q_value": round(qvalues[item["_key"]], 8)}
            for item in records[:limit]]


def _number_profile(rows, maximum):
    counts = Counter(number for row in rows for number in row["n"])
    positions = {number: [] for number in range(1, maximum + 1)}
    for index, row in enumerate(rows):
        for number in row["n"]:
            positions[number].append(index)
    profile = []
    for number in range(1, maximum + 1):
        seen = positions[number]
        intervals = [seen[i + 1] - seen[i] for i in range(len(seen) - 1)]
        mean_interval = statistics.mean(intervals) if intervals else None
        sd_interval = statistics.pstdev(intervals) if len(intervals) > 1 else 0.0
        ordered = sorted(intervals)
        p90 = ordered[math.ceil(.9 * len(ordered)) - 1] if ordered else None
        profile.append({
            "number": number, "count": counts[number],
            "rate_per_draw": round(counts[number] / len(rows), 6) if rows else 0.0,
            "current_gap": seen[0] if seen else len(rows),
            "cycle": {
                "observed_intervals": len(intervals),
                "mean": round(mean_interval, 3) if mean_interval is not None else None,
                "median": statistics.median(intervals) if intervals else None,
                "p90": p90, "sd": round(sd_interval, 3) if intervals else None,
                "cv": round(sd_interval / mean_interval, 4)
                      if mean_interval and len(intervals) > 1 else None
            }
        })
    return profile


def _distribution(rows, maximum, main_count):
    sums = [sum(row["n"]) for row in rows]
    odd = Counter(sum(number % 2 for number in row["n"]) for row in rows)
    low = Counter(sum(number <= maximum // 2 for number in row["n"]) for row in rows)
    bucket_width = 10
    buckets = Counter("%02d-%02d" % (
        ((number - 1) // bucket_width) * bucket_width + 1,
        min(maximum, ((number - 1) // bucket_width + 1) * bucket_width))
        for row in rows for number in row["n"])
    return {
        "sum": {"min": min(sums) if sums else None, "max": max(sums) if sums else None,
                "mean": round(statistics.mean(sums), 4) if sums else None,
                "median": statistics.median(sums) if sums else None},
        "odd_count": [{"count": key, "draws": odd[key]} for key in sorted(odd)],
        "low_half_count": [{"count": key, "draws": low[key]} for key in sorted(low)],
        "number_buckets": [{"range": key, "appearances": buckets[key]}
                           for key in sorted(buckets)],
        "draw_count": len(rows), "main_numbers_per_draw": main_count
    }


def _bonus_profile(rows, bmax):
    counts = Counter(row["b"] for row in rows if row.get("b") is not None)
    positions = {number: [] for number in range(1, bmax + 1)}
    for index, row in enumerate(rows):
        value = row.get("b")
        if value in positions:
            positions[value].append(index)
    return [{
        "number": number, "count": counts[number],
        "current_gap": positions[number][0] if positions[number] else len(rows),
        "mean_interval": round(statistics.mean([
            positions[number][i + 1] - positions[number][i]
            for i in range(len(positions[number]) - 1)]), 3)
            if len(positions[number]) > 1 else None
    } for number in range(1, bmax + 1)]


def analyze_game(game, rows):
    cfg = server.GAMES[game]
    maximum, main_count = cfg["maxn"], cfg["main"]
    profile = _number_profile(rows, maximum)
    windows = {}
    for width in WINDOWS:
        sample = rows[:min(width, len(rows))]
        freq = Counter(number for row in sample for number in row["n"])
        windows[str(width)] = {
            "draws": len(sample),
            "frequency": [{"number": number, "count": freq[number]}
                          for number in range(1, maximum + 1)],
            "top": sorted([{"number": number, "count": freq[number]}
                           for number in range(1, maximum + 1)],
                          key=lambda item: (-item["count"], item["number"]))[:15]
        }
    all_freq = Counter(number for row in rows for number in row["n"])
    windows["all"] = {
        "draws": len(rows),
        "frequency": [{"number": number, "count": all_freq[number]}
                      for number in range(1, maximum + 1)],
        "top": sorted([{"number": number, "count": all_freq[number]}
                       for number in range(1, maximum + 1)],
                      key=lambda item: (-item["count"], item["number"]))[:15]
    }
    gaps = sorted(profile, key=lambda item: (-item["current_gap"], item["number"]))
    cycles = sorted([item for item in profile if item["cycle"]["observed_intervals"]],
                    key=lambda item: (item["cycle"]["cv"] if item["cycle"]["cv"] is not None else 999,
                                      item["number"]))
    result = {
        "name": cfg["name"], "draw_count": len(rows),
        "latest_draw": server.rowkey(game, rows[0]) if rows else None,
        "windows": windows, "number_profile": profile,
        "largest_current_gaps": gaps[:15], "cycle_profile": cycles,
        "pairs": _cooccurrence(rows, maximum, main_count, 2, 20),
        "triples": _cooccurrence(rows, maximum, main_count, 3, 20),
        "distribution": _distribution(rows, maximum, main_count),
        "methodology": {
            "history_order": "newest-first",
            "window_sizes": list(WINDOWS) + ["all"],
            "cooccurrence_null": "uniform draws without replacement within each draw",
            "multiple_testing": "Benjamini-Hochberg across all possible pairs and triples separately",
            "interpretation": "Descriptive history only. Frequency, gaps, cycles and co-occurrence do not raise the probability of a future combination."
        }
    }
    if cfg["bonus"]:
        bmax = cfg.get("bmax", maximum)
        result["bonus"] = {
            "range": [1, bmax], "profile": _bonus_profile(rows, bmax),
            "rule": "655 bonus excludes main numbers; 535 special number may overlap main numbers."
        }
    if game == "535":
        result["draws_by_hour"] = {
            str(hour): sum(1 for row in rows if row.get("h") == hour) for hour in (13, 21)
        }
        result["by_hour"] = {}
        for hour in (13, 21):
            subset = [row for row in rows if row.get("h") == hour]
            counts = Counter(number for row in subset for number in row["n"])
            result["by_hour"][str(hour)] = {
                "draw_count": len(subset),
                "frequency": [{"number": number, "count": counts[number]}
                              for number in range(1, maximum + 1)],
                "bonus_profile": _bonus_profile(subset, 12),
                "sum_mean": round(statistics.mean(sum(row["n"]) for row in subset), 4)
                            if subset else None
            }
    return result


def build_payload():
    games, validations = {}, {}
    for game in GAMES:
        rows = server.read_ods(game)
        validations[game] = validate_rows(game, rows)
        games[game] = analyze_game(game, rows)
    return {
        "schema_version": 3, "engine_version": 3,
        "source_signature": stable_signature(),
        "generated_at": server.now_vn().isoformat(timespec="seconds"),
        "history_validation": validations, "games": games,
        "disclaimer": "Thống kê mô tả; không phải dự báo xác suất hay khẳng định có lợi thế."
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="analytics_v3.json",
                        help="Output path. Never overwrites analytics.json.")
    args = parser.parse_args()
    payload = build_payload()
    target = os.path.abspath(args.output)
    if os.path.basename(target) == "analytics.json":
        raise SystemExit("Refusing to overwrite protected v2 analytics.json")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    temporary = target + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
    os.replace(temporary, target)
    print("Analytics Engine v3: wrote %s" % target)
    print(json.dumps({game: data["draw_count"] for game, data in payload["games"].items()}))


if __name__ == "__main__":
    main()
