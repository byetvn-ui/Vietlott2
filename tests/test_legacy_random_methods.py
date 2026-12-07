"""Faithfulness and walk-forward tests for the legacy random methods."""
import random
import unittest
from unittest import mock

import evaluation_engine_v3
import prediction_engine_v3
import server
from legacy_random_methods import (
    DEFAULT_WINDOW, HARD_METHODS, build_lottery_cage_five,
    build_lottery_cage_hard_five, build_legacy_previews, legacy_hard_weights,
)


def synthetic_rows(game, count=90):
    cfg = server.GAMES[game]
    rows = []
    for index in range(count):
        selected = []
        candidate = 1
        while len(selected) < cfg["main"]:
            number = ((index * 7 + candidate) % cfg["maxn"]) + 1
            if number not in selected:
                selected.append(number)
            candidate += 1
        row = {"d": "2026-03-%02d" % ((index % 28) + 1),
               "n": sorted(selected), "b": None}
        if cfg["bonus"]:
            bmax = cfg.get("bmax", cfg["maxn"])
            row["b"] = ((index * 3) % bmax) + 1
            if game == "655" and row["b"] in row["n"]:
                row["b"] = next(n for n in range(1, bmax + 1) if n not in row["n"])
            if game == "535":
                row["h"] = 13 if index % 2 == 0 else 21
        rows.append(row)
    return rows


class LegacyLottoTests(unittest.TestCase):
    def test_lottery_cage_is_reproducible_and_valid_for_all_games(self):
        for game in ("655", "645", "535"):
            rows = synthetic_rows(game)
            first = build_lottery_cage_five(game, rows, random.Random(20261208))
            second = build_lottery_cage_five(game, rows, random.Random(20261208))
            self.assertEqual(first, second)
            self.assertEqual(len(first), 5)
            for ticket in first:
                self.assertEqual(len(ticket["numbers"]), server.GAMES[game]["main"])
                self.assertEqual(len(set(ticket["numbers"])), len(ticket["numbers"]))
                self.assertEqual(ticket["numbers"], sorted(ticket["numbers"]))
                if game == "655":
                    self.assertNotIn(ticket["bonus"], ticket["numbers"])
                elif game == "535":
                    self.assertTrue(1 <= ticket["bonus"] <= 12)
                else:
                    self.assertIsNone(ticket["bonus"])

    def test_lottery_cage_default_permits_cross_line_overlap(self):
        rows = synthetic_rows("655")
        found_overlap = False
        for seed in range(100):
            tickets = build_lottery_cage_five("655", rows, random.Random(seed))
            if any(set(tickets[i]["numbers"]).intersection(tickets[j]["numbers"])
                   for i in range(5) for j in range(i)):
                found_overlap = True
                break
        self.assertTrue(found_overlap)

    def test_lottery_cage_distinct_toggle_removes_cross_line_reuse(self):
        tickets = build_lottery_cage_five(
            "535", synthetic_rows("535"), random.Random(17), distinct=True)
        all_numbers = [n for ticket in tickets for n in ticket["numbers"]]
        self.assertEqual(len(all_numbers), len(set(all_numbers)))

    def test_fast_weighted_picker_matches_legacy_linear_inverse_cdf(self):
        from legacy_random_methods import _weighted_pick_without_replacement

        def linear_reference(weights, maximum, count, rng, excluded=None):
            current = list(weights)
            for number in excluded or ():
                current[number] = 0.0
            selected = []
            for _ in range(count):
                total = sum(current[1:maximum + 1])
                marker = rng.random() * total
                chosen = None
                for number in range(1, maximum + 1):
                    marker -= current[number]
                    if marker <= 0 and current[number] > 0:
                        chosen = number
                        break
                if chosen is None:
                    chosen = max(n for n in range(1, maximum + 1) if current[n] > 0)
                selected.append(chosen)
                current[chosen] = 0.0
            return sorted(selected)

        weights = [0.0, 0.0, 3.0, 2.0, 0.0, 7.0, 1.0, 5.0, 0.0]
        for seed in range(250):
            excluded = {2, 7} if seed % 3 == 0 else set()
            fast = _weighted_pick_without_replacement(
                weights, 8, 3, random.Random(seed), excluded)
            reference = linear_reference(weights, 8, 3, random.Random(seed), excluded)
            self.assertEqual(fast, reference, "seed=%d" % seed)

    def test_hard_weights_match_the_legacy_weight_formulas(self):
        rows = synthetic_rows("645", 90)
        weights = legacy_hard_weights("645", rows, window=20)
        self.assertEqual(len(weights), 5)
        self.assertTrue(all(len(vector) == 46 for vector in weights))
        recent = [sum(n in row["n"] for row in rows[:20]) for n in range(1, 46)]
        all_time = [sum(n in row["n"] for row in rows) for n in range(1, 46)]
        gaps = [
            next((i for i, row in enumerate(rows) if number in row["n"]), len(rows))
            for number in range(1, 46)
        ]
        number = 12
        self.assertEqual(weights[0][number], recent[number - 1] + 1)
        self.assertEqual(weights[2][number], all_time[number - 1] + 1)
        self.assertEqual(weights[1][number], gaps[number - 1] + 1)

    def test_hard_five_lines_have_legacy_strategy_order_and_rules(self):
        rows = synthetic_rows("655")
        first = build_lottery_cage_hard_five("655", rows, random.Random(42), window=20)
        second = build_lottery_cage_hard_five("655", rows, random.Random(42), window=20)
        self.assertEqual(first, second)
        self.assertEqual([ticket["strategy"] for ticket in first],
                         [item[0] for item in HARD_METHODS])
        self.assertEqual([ticket["label"] for ticket in first],
                         [item[1] for item in HARD_METHODS])
        self.assertEqual(len(first), 5)
        for ticket in first:
            self.assertEqual(len(ticket["numbers"]), 6)
            self.assertEqual(len(set(ticket["numbers"])), 6)
            self.assertNotIn(ticket["bonus"], ticket["numbers"])

    def test_535_special_can_overlap_and_645_has_no_bonus(self):
        rows = synthetic_rows("535")
        overlap_found = False
        for seed in range(100):
            tickets = build_lottery_cage_hard_five(
                "535", rows, random.Random(seed), window=20)
            if any(ticket["bonus"] in ticket["numbers"] for ticket in tickets):
                overlap_found = True
                break
        self.assertTrue(overlap_found)
        tickets_645 = build_lottery_cage_hard_five(
            "645", synthetic_rows("645"), random.Random(1), window=20)
        self.assertTrue(all(ticket["bonus"] is None for ticket in tickets_645))

    def test_legacy_previews_are_deterministic_and_separate_from_v3_five(self):
        rows = synthetic_rows("535")
        first = build_legacy_previews("535", rows, 10, 20)
        second = build_legacy_previews("535", rows, 10, 20)
        self.assertEqual(first, second)
        self.assertFalse(first["default_distinct"])
        self.assertEqual(len(first["lottery_cage"]["tickets"]), 5)
        self.assertEqual(len(first["lottery_cage_hard"]["tickets"]), 5)
        self.assertEqual(first["lottery_cage_hard"]["window"], DEFAULT_WINDOW)
        preview = prediction_engine_v3.build_preview(
            "535", rows, target_draw="2099-01-01", candidate_count=64, seed=31)
        self.assertEqual(len(preview["tickets"]), 5)
        self.assertEqual(len(preview["legacy_methods"]["lottery_cage"]["tickets"]), 5)
        self.assertEqual(len(preview["legacy_methods"]["lottery_cage_hard"]["tickets"]), 5)

    def test_legacy_walk_forward_reuses_supplied_v3_target_metrics(self):
        rows = synthetic_rows("645", 72)
        v3_metrics = [
            evaluation_engine_v3._legacy_portfolio_metrics(
                "645",
                [{"numbers": [1, 2, 3, 4, 5, 6], "bonus": None}] * 5,
                rows[index],
            )
            for index in range(4)
        ]
        with mock.patch.object(evaluation_engine_v3, "build_five",
                               side_effect=AssertionError("V3 portfolio must be reused")):
            result = evaluation_engine_v3.evaluate_legacy_game(
                "645", rows, random_reps=2, max_targets=4,
                legacy_window=20, candidate_count=64,
                v3_target_metrics=v3_metrics)
        self.assertEqual(result["draws_evaluated"], 4)
        self.assertEqual(result["v3_current"]["ticket_count"], 5)

    def test_legacy_walk_forward_uses_older_rows_only(self):
        rows = synthetic_rows("645", 75)
        seen_training_lengths = []
        original = evaluation_engine_v3.build_lottery_cage_five

        def recorder(game, training, rng, distinct=False):
            seen_training_lengths.append(len(training))
            return original(game, training, rng, distinct)

        with mock.patch.object(evaluation_engine_v3, "build_lottery_cage_five",
                               side_effect=recorder), \
             mock.patch.object(evaluation_engine_v3, "legacy_hard_weights",
                               wraps=evaluation_engine_v3.legacy_hard_weights) as hard_weight_builder:
            result = evaluation_engine_v3.evaluate_legacy_game(
                "645", rows, random_reps=3, max_targets=4, legacy_window=20)
        self.assertEqual(hard_weight_builder.call_count, 4)
        self.assertEqual(result["draws_evaluated"], 4)
        self.assertEqual(seen_training_lengths, [74] * 3 + [73] * 3 + [72] * 3 + [71] * 3)
        self.assertFalse(result["protocol"]["distinct_default"])
        self.assertEqual(result["lottery_cage"]["ticket_count"], 5)
        self.assertEqual(result["lottery_cage_hard"]["ticket_count"], 5)
        self.assertIn("first_prize_or_better_rate", result["lottery_cage"])
        self.assertIn("ci95_normal", result["paired_hard_minus_cage"]["any_ticket_ge2"])
        self.assertIn("two_sided_p_approx", result["paired_hard_minus_cage"]["any_ticket_ge2"])
        self.assertEqual(result["v3_current"]["ticket_count"], 5)
        self.assertEqual(set(result["paired_comparisons"]), {"hard_minus_cage"})
        self.assertEqual(result["lottery_cage"]["simulations_per_target"], 3)
        self.assertEqual(result["v3_current"]["simulations_per_target"], 1)


if __name__ == "__main__":
    unittest.main()
