#!/usr/bin/env python3
"""Read-only Phase 0 audit: compare canonical ODS workbooks with published data.js."""
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import server


def load_published():
    path = os.path.join(server.BASE, "data.js")
    raw = open(path, encoding="utf-8").read()
    marker = "window.LOTTO_DATA="
    if marker not in raw:
        raise RuntimeError("window.LOTTO_DATA assignment not found")
    payload = raw.split(marker, 1)[1].strip()
    if payload.endswith(";"):
        payload = payload[:-1]
    return json.loads(payload)


def key(game, row):
    return row["d"] + ("T%02d" % row["h"] if server.multi(game) else "")


def audit():
    published = load_published()["games"]
    report = {"audit": "phase0-read-only", "games": {}, "ods_files": {}}
    failures = []
    for game, cfg in server.GAMES.items():
        path = server.ods_path(game)
        with open(path, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        ods_rows = server.read_ods(game)
        js_rows = published[game]["rows"]
        keys = [key(game, row) for row in ods_rows]
        duplicates = sorted({k for k in keys if keys.count(k) > 1})
        invalid = []
        for index, row in enumerate(ods_rows):
            nums = row["n"]
            if len(nums) != cfg["main"] or len(set(nums)) != len(nums):
                invalid.append({"index": index, "reason": "main_count_or_duplicate"})
            elif any(not isinstance(n, int) or n < 1 or n > cfg["maxn"] for n in nums):
                invalid.append({"index": index, "reason": "main_range"})
            if cfg["bonus"] and (not isinstance(row.get("b"), int) or row["b"] < 1 or row["b"] > cfg.get("bmax", cfg["maxn"])):
                invalid.append({"index": index, "reason": "bonus_range"})
        normalized_ods = [{k: row.get(k) for k in ("d", "n", "b", "h")} for row in ods_rows]
        normalized_js = [{k: row.get(k) for k in ("d", "n", "b", "h")} for row in js_rows]
        mismatch = None
        if normalized_ods != normalized_js:
            first = next((i for i, pair in enumerate(zip(normalized_ods, normalized_js)) if pair[0] != pair[1]), min(len(normalized_ods), len(normalized_js)))
            mismatch = {"first_mismatch_index": first, "ods_rows": len(ods_rows), "data_js_rows": len(js_rows)}
            failures.append(game + ": ods_data_js_mismatch")
        if duplicates:
            failures.append(game + ": duplicate_draw_keys")
        if invalid:
            failures.append(game + ": invalid_rows")
        if len(ods_rows) != len(js_rows):
            failures.append(game + ": row_count_mismatch")
        report["ods_files"][cfg["file"]] = {"bytes": os.path.getsize(path), "sha256": digest}
        report["games"][game] = {
            "ods_rows": len(ods_rows), "data_js_rows": len(js_rows),
            "latest_key": keys[0] if keys else None, "oldest_key": keys[-1] if keys else None,
            "duplicate_draw_keys": len(duplicates), "invalid_rows": invalid,
            "exact_history_match": normalized_ods == normalized_js, "mismatch": mismatch,
        }
    report["passed"] = not failures
    report["failures"] = failures
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(audit())
