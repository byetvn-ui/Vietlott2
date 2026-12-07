"""Failure-injection checks for the production updater's actual GitHub step gates.

This suite reads the workflow conditions rather than testing an unrelated copy.
It injects failures and verifies validated draw data remains independently persistable.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "update.yml"


def step_block(source: str, title: str) -> str:
    pattern = re.compile(
        r"(?ms)^      - name: " + re.escape(title)
        + r"\n(?P<body>.*?)(?=^      - name: |\Z)"
    )
    match = pattern.search(source)
    if not match:
        raise AssertionError(f"Workflow step not found: {title}")
    return match.group("body")


def step_condition(source: str, title: str) -> str:
    match = re.search(r"(?m)^        if: (.+)$", step_block(source, title))
    if not match:
        raise AssertionError(f"Workflow step has no explicit if gate: {title}")
    return match.group(1)


def gate_allows(condition: str, outcomes: dict[str, str]) -> bool:
    clauses = re.findall(
        r"steps\.([A-Za-z0-9_]+)\.outcome\s*==\s*'success'", condition
    )
    residue = re.sub(
        r"steps\.[A-Za-z0-9_]+\.outcome\s*==\s*'success'", "", condition
    ).replace("&&", "").strip()
    if not clauses or residue:
        raise AssertionError(f"Unsupported workflow gate expression: {condition}")
    return all(outcomes.get(step) == "success" for step in clauses)


class WorkflowFailureInjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.gates = {
            "validate_data": step_condition(cls.workflow, "Kiểm tra toàn vẹn dữ liệu sau đồng bộ"),
            "analytics": step_condition(cls.workflow, "Analytics Engine — thống kê ba game"),
            "evaluation": step_condition(cls.workflow, "Evaluation Engine — walk-forward và đối chứng ngẫu nhiên"),
            "prediction": step_condition(cls.workflow, "Prediction Engine — khóa 5 bộ và đối chiếu lịch sử"),
            "save": step_condition(cls.workflow, "Lưu thay đổi"),
        }

    def simulate(self, injected_failure: str) -> dict[str, str]:
        outcomes = {"branch_guard": "success"}
        outcomes["sync"] = "failure" if injected_failure == "sync" else "success"

        for stage in ("validate_data", "analytics", "evaluation", "prediction", "save"):
            if not gate_allows(self.gates[stage], outcomes):
                outcomes[stage] = "skipped"
            elif stage == injected_failure:
                outcomes[stage] = "failure"
            else:
                outcomes[stage] = "success"
        return outcomes

    def test_happy_path_allows_all_outputs_to_be_persisted(self):
        outcomes = self.simulate("no_failure")
        self.assertEqual(outcomes["validate_data"], "success")
        self.assertEqual(outcomes["analytics"], "success")
        self.assertEqual(outcomes["evaluation"], "success")
        self.assertEqual(outcomes["prediction"], "success")
        self.assertEqual(outcomes["save"], "success")

    def test_sync_or_validation_failure_blocks_all_persistence(self):
        for stage in ("sync", "validate_data"):
            with self.subTest(failed_stage=stage):
                outcomes = self.simulate(stage)
                self.assertEqual(outcomes[stage], "failure")
                self.assertNotEqual(outcomes["save"], "success")

    def test_engine_failure_keeps_draw_data_but_skips_only_its_own_output(self):
        save = step_block(self.workflow, "Lưu thay đổi")
        base_files = (
            ".notify_state.json", "535.ods", "645.ods", "655.ods",
            "data.js", "winners.json", "sync_audit.jsonl",
        )
        optional_files = {
            "analytics": ("analytics.json",),
            "evaluation": ("evaluation.json",),
            "prediction": ("predictions_log.jsonl", "prediction_metadata_audit.jsonl"),
        }
        for failed in ("analytics", "evaluation", "prediction"):
            with self.subTest(failed_stage=failed):
                outcomes = self.simulate(failed)
                self.assertEqual(outcomes[failed], "failure")
                self.assertEqual(outcomes["save"], "success")
                for stage in ("analytics", "evaluation", "prediction"):
                    if stage != failed:
                        self.assertEqual(outcomes[stage], "success", stage)
                for path in base_files:
                    self.assertIn(path, save)
                for stage, paths in optional_files.items():
                    for path in paths:
                        if stage == failed:
                            self.assertRegex(save, rf"if .*{stage.upper()}_OUTCOME.*success")
                        else:
                            self.assertIn(path, save)
                reporter = step_block(self.workflow, "Báo lỗi nếu thất bại")
                self.assertIn(f"steps.{failed}.outcome == 'failure'", reporter)

    def test_sync_failure_skips_every_downstream_stage(self):
        outcomes = self.simulate("sync")
        for stage in ("validate_data", "analytics", "evaluation", "prediction", "save"):
            self.assertEqual(outcomes[stage], "skipped", stage)

    def test_analytics_failure_does_not_block_evaluation_or_draw_data_save(self):
        outcomes = self.simulate("analytics")
        self.assertEqual(outcomes["analytics"], "failure")
        self.assertEqual(outcomes["evaluation"], "success")
        self.assertEqual(outcomes["prediction"], "success")
        self.assertEqual(outcomes["save"], "success")

    def test_save_failure_is_reported_by_the_final_failure_handler(self):
        save = step_block(self.workflow, "Lưu thay đổi")
        reporter = step_block(self.workflow, "Báo lỗi nếu thất bại")
        self.assertIn("id: save", save)
        self.assertIn("steps.save.outcome == 'failure'", reporter)
        outcomes = self.simulate("no_failure")
        self.assertTrue(gate_allows(self.gates["save"], outcomes))
        outcomes["save"] = "failure"
        self.assertIn("steps.save.outcome == 'failure'", reporter)
        self.assertEqual(outcomes["save"], "failure")

    def test_publisher_serializes_runs_and_uses_non_force_rebase_retry(self):
        publisher = (ROOT / ".github" / "workflows" / "publish-v3-snapshots.yml").read_text(encoding="utf-8")
        self.assertIn("cancel-in-progress: false", publisher)
        self.assertIn("group: bigupdate-v3-snapshot-publish-release-candidate", publisher)
        self.assertNotIn("group: bigupdate-v3-snapshot-publish-${{ github.sha }}", publisher)
        self.assertIn("git fetch origin bigupdate-3.0", publisher)
        self.assertIn("git rebase origin/bigupdate-3.0", publisher)
        self.assertNotIn("git push --force", publisher)
        self.assertNotIn("git push -f", publisher)


if __name__ == "__main__":
    unittest.main()
