"""Contract, isolation and reproducibility tests for the additive v3 engines."""
import unittest

import analytics_engine_v3
import evaluation_engine_v3
import prediction_engine_v3
import server


def fake_rows(game, count=90):
    cfg = server.GAMES[game]
    rows = []
    for index in range(count):
        numbers = sorted({((index * 7 + offset * 11) % cfg["maxn"]) + 1
                          for offset in range(cfg["main"])})
        candidate = 1
        while len(numbers) < cfg["main"]:
            if candidate not in numbers:
                numbers.append(candidate)
            candidate += 1
        numbers = sorted(numbers[:cfg["main"]])
        row = {"d": "2026-02-%02d" % ((index % 28) + 1), "n": numbers, "b": None}
        if cfg["bonus"]:
            bmax = cfg.get("bmax", cfg["maxn"])
            row["b"] = ((index * 3) % bmax) + 1
            if game == "655" and row["b"] in numbers:
                row["b"] = next(number for number in range(1, bmax + 1)
                                if number not in numbers)
            if game == "535":
                row["h"] = 13 if index % 2 == 0 else 21
        rows.append(row)
    return rows


class AnalyticsV3Tests(unittest.TestCase):
    def test_profiles_windows_and_bh_are_present_for_all_games(self):
        for game in ("655", "645", "535"):
            result = analytics_engine_v3.analyze_game(game, fake_rows(game))
            self.assertEqual(result["draw_count"], 90)
            self.assertEqual(result["windows"]["60"]["draws"], 60)
            self.assertEqual(len(result["number_profile"]), server.GAMES[game]["maxn"])
            self.assertTrue(result["pairs"])
            self.assertIn("bh_q_value", result["pairs"][0])
            self.assertTrue(result["triples"])
            if game == "535":
                self.assertEqual(result["draws_by_hour"], {"13": 45, "21": 45})
                self.assertEqual(result["by_hour"]["13"]["draw_count"], 45)
                self.assertEqual(result["by_hour"]["21"]["draw_count"], 45)
                self.assertEqual(len(result["by_hour"]["13"]["bonus_profile"]), 12)

    def test_validation_rejects_invalid_and_duplicate_rows(self):
        rows = fake_rows("645", 3)
        bad = [dict(row) for row in rows]
        bad[0] = dict(bad[0], n=[1, 1, 2, 3, 4, 5])
        with self.assertRaises(ValueError):
            analytics_engine_v3.validate_rows("645", bad)
        duplicate = rows + [dict(rows[0])]
        with self.assertRaises(ValueError):
            analytics_engine_v3.validate_rows("645", duplicate)


class PredictionV3Tests(unittest.TestCase):
    def test_user_facing_strategy_labels_and_disclaimer_are_vietnamese(self):
        labels = [label for _, label in prediction_engine_v3.STRATEGIES]
        self.assertEqual(labels, [
            "Đối chứng ngẫu nhiên",
            "Ưu tiên tần suất gần đây",
            "Xếp hạng theo tần suất gần đây",
            "Điểm tổng hợp lịch sử",
            "Đa dạng hóa độ phủ",
        ])
        preview = prediction_engine_v3.build_preview(
            "645", fake_rows("645"), target_draw="2099-01-01", candidate_count=64)
        self.assertTrue(preview["disclaimer"].startswith("Bản xem trước phục vụ nghiên cứu."))

    def test_five_ticket_portfolios_are_reproducible_and_valid(self):
        for game in ("655", "645", "535"):
            rows = fake_rows(game)
            first, meta = prediction_engine_v3.build_five(game, rows, 314159, 64)
            second, meta2 = prediction_engine_v3.build_five(game, rows, 314159, 64)
            self.assertEqual(first, second)
            self.assertEqual(meta, meta2)
            self.assertEqual(len(first), 5)
            self.assertEqual(len({tuple(ticket["numbers"]) for ticket in first}), 5)
            self.assertGreaterEqual(meta["unique_main_numbers_covered"], server.GAMES[game]["main"])
            for ticket in first:
                nums = ticket["numbers"]
                self.assertEqual(len(nums), server.GAMES[game]["main"])
                self.assertEqual(len(set(nums)), len(nums))
                self.assertTrue(all(1 <= n <= server.GAMES[game]["maxn"] for n in nums))
                if game == "655":
                    self.assertNotIn(ticket["bonus"], nums)
                if game == "535":
                    self.assertTrue(1 <= ticket["bonus"] <= 12)
            cap = max(1, server.GAMES[game]["main"] - 3)
            for i in range(5):
                for j in range(i):
                    self.assertLessEqual(
                        len(set(first[i]["numbers"]).intersection(first[j]["numbers"])), cap)

    def test_preview_is_an_event_not_a_persistent_log_write(self):
        preview = prediction_engine_v3.build_preview(
            "645", fake_rows("645"), target_draw="2099-01-01", candidate_count=64)
        self.assertEqual(preview["event_type"], "prediction_preview_v3")
        self.assertEqual(preview["parameters"]["ticket_count"], 5)
        self.assertEqual(len(preview["legacy_methods"]["lottery_cage"]["tickets"]), 5)
        self.assertEqual(len(preview["legacy_methods"]["lottery_cage_hard"]["tickets"]), 5)
        self.assertNotIn("predictions_log.jsonl", preview)


class EvaluationV3Tests(unittest.TestCase):
    def test_random_portfolio_matches_exact_coverage_and_overlap_cap(self):
        import random
        for game in ("655", "645", "535"):
            cfg = server.GAMES[game]
            target_coverage = 24 if cfg["main"] == 6 else 20
            portfolio = evaluation_engine_v3.coverage_matched_random_portfolio(
                game, random.Random(20261207), target_coverage, 5)
            self.assertEqual(len(set(n for ticket in portfolio for n in ticket)), target_coverage)
            cap = max(1, cfg["main"] - 3)
            for i in range(5):
                for j in range(i):
                    self.assertLessEqual(len(set(portfolio[i]).intersection(portfolio[j])), cap)

    def test_walk_forward_and_coverage_matched_random_baseline(self):
        for game in ("655", "645", "535"):
            result = evaluation_engine_v3.evaluate_game(
                game, fake_rows(game, 75), candidate_count=32,
                random_reps=8, max_targets=10)
            self.assertEqual(result["draws_evaluated"], 10)
            self.assertEqual(result["production_portfolio"]["ticket_count"], 5)
            baseline = result["coverage_matched_random_control"]
            self.assertEqual(baseline["simulations_per_target"], 8)
            self.assertEqual(baseline["coverage_match_rate"], 1.0)
            self.assertTrue(baseline["exact_unique_number_coverage"])
            self.assertEqual(len(result["paired_comparison"]["any_ticket_ge2_rate_diff_ci95_normal"]), 2)
            if server.GAMES[game]["bonus"]:
                self.assertIn("bonus_evaluation", result)
                self.assertIn("matched_random_any_ticket_bonus_hit_rate", result["bonus_evaluation"])

    def test_bh_adjustment_is_monotone_and_bounded(self):
        qvalues = evaluation_engine_v3.bh_adjust({"a": 0.001, "b": 0.02, "c": 0.2})
        self.assertTrue(all(0 <= value <= 1 for value in qvalues.values()))
        self.assertLessEqual(qvalues["a"], qvalues["b"])
        self.assertLessEqual(qvalues["b"], qvalues["c"])
        self.assertAlmostEqual(qvalues["a"], 0.003)

    def test_target_is_excluded_from_training_history(self):
        rows = fake_rows("645", 75)
        training = list(rows[1:])
        original, _ = prediction_engine_v3.build_five("645", training, 1234, 32)
        rows[0]["n"] = [1, 2, 3, 4, 5, 6]
        after, _ = prediction_engine_v3.build_five("645", rows[1:], 1234, 32)
        self.assertEqual(original, after)


if __name__ == "__main__":
    unittest.main()
