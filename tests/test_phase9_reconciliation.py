"""Regression tests for the Phase 9 data reconciliation and append-only guarantees."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unittest
import os

import server

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "docs" / "PHASE9_RECONCILIATION_BASELINE.json").read_text(encoding="utf-8"))


def git_blob_sha(data: bytes) -> str:
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    return hashlib.sha1(header + data).hexdigest()


def read_jsonl(path: str) -> tuple[list[bytes], list[dict]]:
    raw_lines = (ROOT / path).read_bytes().splitlines(keepends=True)
    parsed = []
    for index, line in enumerate(raw_lines, start=1):
        try:
            parsed.append(json.loads(line))
        except Exception as exc:
            raise AssertionError(f"{path}:{index} is not valid JSON: {exc}") from exc
    return raw_lines, parsed


def load_data_js() -> dict:
    source = (ROOT / "data.js").read_text(encoding="utf-8")
    prefix = "window.LOTTO_DATA="
    if not source.startswith(prefix):
        raise AssertionError("data.js does not start with window.LOTTO_DATA=")
    return json.loads(source[len(prefix):].strip().removesuffix(";"))


class Phase9ReconciliationTests(unittest.TestCase):
    def test_locked_prediction_history_prefix_is_byte_identical(self):
        spec = MANIFEST["append_only_prefixes"]["predictions_log.jsonl"]
        lines, events = read_jsonl("predictions_log.jsonl")
        self.assertGreaterEqual(len(lines), spec["prefix_line_count"])
        prefix = b"".join(lines[:spec["prefix_line_count"]])
        self.assertEqual(git_blob_sha(prefix), spec["prefix_git_blob_sha"])

        tail = events[spec["prefix_line_count"]:]
        prediction = spec["appended_prediction"]
        evaluation = spec["appended_evaluation"]
        self.assertTrue(any(
            e.get("event_type") == prediction["event_type"]
            and e.get("prediction_id") == prediction["prediction_id"]
            and e.get("game") == prediction["game"]
            and e.get("target_draw") == prediction["target_draw"]
            and e.get("source_latest_draw") == prediction["source_latest_draw"]
            for e in tail
        ))
        self.assertTrue(any(
            e.get("event_type") == evaluation["event_type"]
            and e.get("prediction_id") == evaluation["prediction_id"]
            and e.get("game") == evaluation["game"]
            and e.get("target_draw") == evaluation["target_draw"]
            and e.get("result_numbers") == evaluation["result_numbers"]
            and e.get("result_bonus") == evaluation["result_bonus"]
            for e in tail
        ))
        prediction_ids = [
            e["prediction_id"] for e in events if e.get("event_type") == "prediction"
        ]
        self.assertEqual(len(prediction_ids), len(set(prediction_ids)))

    def test_sync_audit_prefix_is_byte_identical_and_new_draw_has_source_consensus(self):
        spec = MANIFEST["append_only_prefixes"]["sync_audit.jsonl"]
        lines, events = read_jsonl("sync_audit.jsonl")
        self.assertGreaterEqual(len(lines), spec["prefix_line_count"])
        prefix = b"".join(lines[:spec["prefix_line_count"]])
        self.assertEqual(git_blob_sha(prefix), spec["prefix_git_blob_sha"])

        expected = spec["appended_draw"]
        matched = []
        for event in events[spec["prefix_line_count"]:]:
            for check in event.get("draw_checks", []):
                if check.get("draw") == expected["draw"] and event.get("game") == expected["game"]:
                    matched.append((event, check))
        self.assertTrue(matched, "The reconciled 535 draw must remain in the append-only audit.")
        event, check = matched[0]
        self.assertEqual(event.get("outcome"), "success")
        self.assertEqual(event.get("draws_added"), expected["draws_added"])
        self.assertEqual(check.get("sources_present"), expected["sources_present"])
        self.assertEqual(check.get("agreement"), expected["agreement"])
        fingerprints = list(check.get("source_fingerprints", {}).values())
        self.assertEqual(len(fingerprints), 2)
        self.assertTrue(fingerprints[0])
        self.assertEqual(fingerprints[0], fingerprints[1])

    def test_reconciled_535_result_is_retained_in_history_and_winners_cache_respects_retention(self):
        expected = MANIFEST["reconciled_draw"]
        data = load_data_js()
        rows = data["games"]["535"]["rows"]
        row = next(
            r for r in rows
            if r.get("d") == expected["date"] and r.get("h") == expected["hour"]
        )
        self.assertEqual(row["n"], expected["numbers"])
        self.assertEqual(row.get("b"), expected["bonus"])

        # winners.json is deliberately a rolling cache, not the permanent draw history.
        # Older winner records are pruned after WIN_KEEP entries; the canonical draw
        # must remain in data.js even after its prize-count record leaves that cache.
        winners = json.loads((ROOT / "winners.json").read_text(encoding="utf-8"))
        cached = winners["535"]
        self.assertLessEqual(len(cached), server.WIN_KEEP)
        key = f'{expected["date"]}-{expected["hour"]:02d}'
        if key in cached:
            self.assertEqual(cached[key]["id"], expected["winner_draw_id"])
        else:
            self.assertTrue(cached, "winner cache should retain recent draws")
            self.assertLess(key, min(cached), "a missing reconciled draw must be older than the retained cache window")

    def test_v2_outputs_are_generated_from_the_reconciled_data(self):
        data = load_data_js()
        analytics = json.loads((ROOT / "analytics.json").read_text(encoding="utf-8"))
        evaluation = json.loads((ROOT / "evaluation.json").read_text(encoding="utf-8"))
        self.assertEqual(analytics["source_signature"], evaluation["source_signature"])
        for game in ("535", "645", "655"):
            self.assertEqual(
                analytics["games"][game]["draw_count"],
                len(data["games"][game]["rows"])
            )

    @unittest.skipIf(os.environ.get("VIETLOTT_SKIP_V3_FRESHNESS") == "1", "V3 snapshots are refreshed after successful result sync.")
    def test_v3_snapshots_track_current_history_for_all_games(self):
        data = load_data_js()
        analytics = json.loads((ROOT / "analytics_v3.json").read_text(encoding="utf-8"))
        evaluation = json.loads((ROOT / "evaluation_v3.json").read_text(encoding="utf-8"))
        prediction = json.loads((ROOT / "predictions_v3_preview.json").read_text(encoding="utf-8"))
        for game in ("535", "645", "655"):
            rows = data["games"][game]["rows"]
            minimum_training = evaluation["games"][game]["minimum_training_draws"]
            latest = rows[0]
            latest_key = f'{latest["d"]}T{latest["h"]}' if game == "535" else latest["d"]

            self.assertEqual(analytics["games"][game]["draw_count"], len(rows))
            self.assertEqual(analytics["games"][game]["latest_draw"], latest_key)
            self.assertEqual(
                evaluation["games"][game]["draws_evaluated"],
                len(rows) - minimum_training
            )
            self.assertEqual(prediction["games"][game]["source_latest_draw"], latest_key)
            self.assertEqual(len(prediction["games"][game]["tickets"]), 5)
            legacy_preview = prediction["games"][game]["legacy_methods"]
            self.assertEqual(len(legacy_preview["lottery_cage"]["tickets"]), 5)
            self.assertEqual(len(legacy_preview["lottery_cage_hard"]["tickets"]), 5)


if __name__ == "__main__":
    unittest.main()
