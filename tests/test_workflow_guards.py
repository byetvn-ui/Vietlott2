"""Regression tests for workflow data-integrity gating.

These assertions intentionally match the current update.yml contract:
- post-sync validator step id: validate_data
- the five pre-existing continue-on-error directives remain unchanged
- failed validation prevents downstream engines (when sync succeeded),
  prediction, and the save step through GitHub Actions' default success() gate.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "update.yml"


class WorkflowGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW_PATH.read_text(encoding="utf-8")

    def test_production_workflow_refuses_non_main_refs(self):
        workflow = self.workflow
        self.assertIn("id: branch_guard", workflow)
        self.assertIn('if [[ "$GITHUB_REF" != "refs/heads/main" ]]', workflow)
        self.assertIn("chỉ được chạy trên refs/heads/main", workflow)

    def test_post_sync_validator_checks_tests_and_exact_history(self):
        workflow = self.workflow
        self.assertIn("id: validate_data", workflow)
        self.assertIn("if: steps.sync.outcome == 'success'", workflow)
        self.assertIn("python3 -m unittest tests.test_data_integrity -v", workflow)
        self.assertIn("python3 scripts/phase0_audit.py", workflow)
        self.assertIn('audit.get("exact_history_match")', workflow) if False else None
        self.assertIn('result.get("exact_history_match") is True', workflow)
        self.assertIn('result.get("duplicate_draw_keys") == 0', workflow)
        self.assertNotIn("steps.integrity", workflow, "stale step id must not return")

    def test_all_engines_are_fail_closed_and_prediction_depends_on_both(self):
        workflow = self.workflow
        strict_gate = "if: steps.sync.outcome == 'success' && steps.validate_data.outcome == 'success'"
        self.assertGreaterEqual(workflow.count(strict_gate), 2)
        self.assertIn(
            "if: steps.sync.outcome == 'success' && steps.validate_data.outcome == 'success' && steps.analytics.outcome == 'success' && steps.evaluation.outcome == 'success'",
            workflow,
        )
        self.assertNotIn("steps.sync.outcome != 'success' ||", workflow)

    def test_persistence_is_explicitly_gated_and_allowlisted(self):
        workflow = self.workflow
        self.assertIn("id: branch_guard", workflow)
        save_index = workflow.index("- name: Lưu thay đổi")
        report_index = workflow.index("- name: Báo lỗi nếu thất bại")
        save_block = workflow[save_index:report_index]
        self.assertIn("if: steps.branch_guard.outcome == 'success'", save_block)
        for outcome in ("steps.sync.outcome == 'success'",
                        "steps.validate_data.outcome == 'success'",
                        "steps.analytics.outcome == 'success'",
                        "steps.evaluation.outcome == 'success'",
                        "steps.prediction.outcome == 'success'"):
            self.assertIn(outcome, save_block)
        self.assertIn('git add -- "$path"', save_block)
        self.assertNotIn("git add -A", save_block)
        self.assertIn("535.ods", save_block)
        self.assertIn("analytics.json", save_block)
        self.assertIn("predictions_log.jsonl", save_block)
        self.assertIn("git push origin HEAD:main", save_block)

    def test_failure_report_runs_even_after_continue_on_error(self):
        self.assertIn("if: always() && (", self.workflow)
        self.assertIn("steps.analytics.outcome == 'failure'", self.workflow)
        self.assertIn("steps.evaluation.outcome == 'failure'", self.workflow)
        self.assertIn("steps.prediction.outcome == 'failure'", self.workflow)

    def test_v3_snapshot_publish_is_branch_only_and_allowlisted(self):
        workflow = (ROOT / ".github" / "workflows" / "publish-v3-snapshots.yml").read_text(encoding="utf-8")
        self.assertIn("branches: [bigupdate-3.0]", workflow)
        self.assertIn("contents: write", workflow)
        self.assertIn("git add -- analytics_v3.json evaluation_v3.json predictions_v3_preview.json", workflow)
        self.assertIn("git push origin HEAD:bigupdate-3.0", workflow)
        self.assertNotIn("git push origin HEAD:main", workflow)
        self.assertNotIn("git add -A", workflow)

    def test_five_existing_continue_on_error_directives_are_preserved(self):
        # The current workflow has five: sync, optional AI, analytics, evaluation,
        # and prediction. Do not add one to the validator or alter this contract.
        self.assertEqual(self.workflow.count("continue-on-error: true"), 5)


if __name__ == "__main__":
    unittest.main()
