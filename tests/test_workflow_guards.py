"""Regression tests for fail-closed production workflow and safe persistence.

The updater must run only on main, gate derived outputs on validated data,
and persist validated draw data even when an optional engine fails.
"""
from pathlib import Path
import ast
import os
import subprocess
import textwrap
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

    def test_branch_guard_executes_before_sync_and_rejects_feature_branch(self):
        workflow = self.workflow
        guard_index = workflow.index("id: branch_guard")
        sync_index = workflow.index("id: sync")
        self.assertLess(guard_index, sync_index)
        guard_block = workflow.split("id: branch_guard", 1)[1].split("\n      - name:", 1)[0]
        script = guard_block.split("run: |\n", 1)[1]
        script = textwrap.dedent(script)
        feature_env = dict(os.environ, GITHUB_REF="refs/heads/bigupdate-3.0")
        feature = subprocess.run(
            ["bash", "-e", "-c", script], env=feature_env,
            text=True, capture_output=True, check=False)
        self.assertNotEqual(feature.returncode, 0)
        self.assertIn("chỉ được chạy trên refs/heads/main", feature.stdout + feature.stderr)
        main_env = dict(os.environ, GITHUB_REF="refs/heads/main")
        main = subprocess.run(
            ["bash", "-e", "-c", script], env=main_env,
            text=True, capture_output=True, check=False)
        self.assertEqual(main.returncode, 0, main.stderr)

    def test_post_sync_validator_checks_tests_and_exact_history(self):
        workflow = self.workflow
        self.assertIn("id: validate_data", workflow)
        self.assertIn("if: steps.sync.outcome == 'success'", workflow)
        self.assertIn("python3 -m unittest tests.test_data_integrity -v", workflow)
        self.assertIn("python3 scripts/phase0_audit.py", workflow)
        self.assertIn('result.get("exact_history_match") is True', workflow)
        self.assertIn('result.get("duplicate_draw_keys") == 0', workflow)
        self.assertNotIn("steps.integrity", workflow, "stale step id must not return")

    def test_engines_require_validated_data_and_prediction_runs_independently(self):
        workflow = self.workflow
        strict_gate = "if: steps.sync.outcome == 'success' && steps.validate_data.outcome == 'success'"
        self.assertGreaterEqual(workflow.count(strict_gate), 2)
        prediction_block = workflow.split("- name: Prediction Engine", 1)[1].split("\n      - name:", 1)[0]
        self.assertIn(strict_gate, prediction_block)
        self.assertNotIn("steps.analytics.outcome == 'success'", prediction_block)
        self.assertNotIn("steps.evaluation.outcome == 'success'", prediction_block)
        self.assertNotIn("steps.sync.outcome != 'success' ||", workflow)

    def test_persistence_is_explicitly_gated_and_allowlisted(self):
        workflow = self.workflow
        self.assertIn("id: branch_guard", workflow)
        save_index = workflow.index("- name: Lưu thay đổi")
        report_index = workflow.index("- name: Báo lỗi nếu thất bại")
        save_block = workflow[save_index:report_index]
        self.assertIn("if: steps.branch_guard.outcome == 'success'", save_block)
        for outcome in ("steps.sync.outcome == 'success'",
                        "steps.validate_data.outcome == 'success'"):
            self.assertIn(outcome, save_block)
        for outcome in ("ANALYTICS_OUTCOME", "EVALUATION_OUTCOME", "PREDICTION_OUTCOME"):
            self.assertIn(outcome, save_block)
        self.assertIn('if [[ "$ANALYTICS_OUTCOME" == "success" && -f analytics.json ]]', save_block)
        self.assertIn('if [[ "$EVALUATION_OUTCOME" == "success" && -f evaluation.json ]]', save_block)
        self.assertIn('if [[ "$PREDICTION_OUTCOME" == "success" ]]', save_block)
        self.assertIn('git add -- "$path"', save_block)
        self.assertNotIn("git add -A", save_block)
        self.assertIn("535.ods", save_block)
        self.assertIn("analytics.json", save_block)
        self.assertIn("predictions_log.jsonl", save_block)
        self.assertNotIn("sync.log", save_block)
        self.assertNotIn(".bak", save_block)
        self.assertIn("git push origin HEAD:main", save_block)

    def test_shell_and_python_persistence_allowlists_are_identical(self):
        workflow = self.workflow
        save_index = workflow.index("- name: Lưu thay đổi")
        report_index = workflow.index("- name: Báo lỗi nếu thất bại")
        save_block = workflow[save_index:report_index]
        shell_block = save_block.split("ALLOWLIST=(", 1)[1].split(")", 1)[0]
        python_block = save_block.split("allowed = {", 1)[1].split("\n          }", 1)[0]
        shell_allowlist = {
            line.strip() for line in shell_block.splitlines() if line.strip()
        }
        python_allowlist = ast.literal_eval("{" + python_block + "}")
        self.assertTrue(shell_allowlist.issubset(python_allowlist))
        self.assertEqual(shell_allowlist, {
            ".notify_state.json", "535.ods", "645.ods", "655.ods",
            "data.js", "sync_audit.jsonl", "winners.json",
        })
        self.assertTrue({
            "analytics.json", "evaluation.json",
            "predictions_log.jsonl", "prediction_metadata_audit.jsonl",
        }.issubset(python_allowlist))
        self.assertNotIn("sync.log", python_allowlist)
        self.assertFalse(any(path.endswith(".bak") for path in python_allowlist))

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
        trigger_paths = workflow.split("    paths:\n", 1)[1].split("\n\npermissions:", 1)[0]
        for source in ("analytics_engine_v3.py", "prediction_engine_v3.py",
                       "evaluation_engine_v3.py", "legacy_random_methods.py",
                       "scripts/phase0_audit.py", "655.ods", "645.ods",
                       "535.ods", "data.js"):
            self.assertIn(source, trigger_paths)
        # The publisher validates its own workflow changes but excludes UI/test-only work.
        self.assertIn("publish-v3-snapshots.yml", trigger_paths)
        for unrelated in ("tests/", "index.html", "sw.js", "v3_lab.js"):
            self.assertNotIn(unrelated, trigger_paths)

    def test_five_existing_continue_on_error_directives_are_preserved(self):
        # Hợp đồng mới: năm bước cũ (sync, AI tùy chọn, analytics, evaluation, prediction)
        # vẫn phải có continue-on-error; bốn bước v3 được phép có; tổng là 9.
        # Bước kiểm tra toàn vẹn dữ liệu (validate_data) KHÔNG được có continue-on-error.
        blocks = self.workflow.split("      - name: ")[1:]
        def has_coe(prefix):
            found = [b for b in blocks if b.startswith(prefix)]
            self.assertEqual(len(found), 1, prefix)
            return "continue-on-error: true" in found[0]
        legacy = [
            "Lấy kết quả mới",
            "Phân tích AI (tuỳ chọn)",
            "Analytics Engine — thống kê ba game",
            "Evaluation Engine — walk-forward và đối chứng ngẫu nhiên",
            "Prediction Engine — khóa 5 bộ và đối chiếu lịch sử",
        ]
        v3 = [
            "Analytics Engine v3",
            "Prediction Engine v3",
            "Evaluation Engine v3",
            "Kiểm định snapshot v3",
        ]
        for name in legacy + v3:
            self.assertTrue(has_coe(name), name)
        self.assertFalse(has_coe("Kiểm tra toàn vẹn dữ liệu sau đồng bộ"))
        self.assertEqual(self.workflow.count("continue-on-error: true"), 9)


if __name__ == "__main__":
    unittest.main()
