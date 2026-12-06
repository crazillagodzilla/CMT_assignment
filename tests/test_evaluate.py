import json
import re
import tempfile
import unittest
from pathlib import Path

from brasswork.evaluate import _metrics, build_report, run_evaluation


class EvaluationTests(unittest.TestCase):
    def test_needs_review_precision_recall_and_f1_report_imbalance(self):
        samples = [
            {"sample_id": "S01", "expected_tags": [], "expected_needs_review": True},
            {"sample_id": "S02", "expected_tags": [], "expected_needs_review": False},
        ]
        drafts = [
            {
                "application_id": "S01",
                "tags": [],
                "model_needs_review": True,
                "needs_review": True,
            },
            {
                "application_id": "S02",
                "tags": [],
                "model_needs_review": False,
                "needs_review": True,
            },
        ]

        metrics = _metrics(samples, drafts)

        self.assertEqual(metrics["needs_review_accuracy"], 0.5)
        self.assertEqual(metrics["needs_review_precision"], 0.5)
        self.assertEqual(metrics["needs_review_recall"], 1.0)
        self.assertAlmostEqual(metrics["needs_review_f1"], 2 / 3)
        self.assertEqual(metrics["model_needs_review_accuracy"], 1.0)
        self.assertEqual(metrics["model_needs_review_precision"], 1.0)
        self.assertEqual(metrics["model_needs_review_recall"], 1.0)

    def test_report_includes_review_reasons_for_flag_disagreements(self):
        samples = [
            {"sample_id": "S01", "expected_tags": [], "expected_needs_review": False}
        ]
        drafts = [
            {
                "application_id": "S01",
                "tags": [],
                "needs_review": True,
                "review_reasons": ["Possible safety concern."],
            }
        ]

        report = build_report(samples, [(drafts, 1.0, "test-model")] * 2, False)

        self.assertIn('Model review reasons: ["Possible safety concern."]', report)

    def test_offline_evaluation_computes_metrics_cases_and_variation(self):
        samples = [
            {
                "sample_id": "S01",
                "experience": "I fix small appliances.",
                "project_idea": "A repair table.",
                "expected_tags": ["repair"],
                "expected_needs_review": False,
            },
            {
                "sample_id": "S02",
                "experience": "I write Python scripts.",
                "project_idea": "A sensor dashboard.",
                "expected_tags": ["software"],
                "expected_needs_review": True,
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "labels.jsonl"
            output_path = root / "output" / "eval.md"
            input_path.write_text(
                "".join(json.dumps(sample) + "\n" for sample in samples),
                encoding="utf-8",
            )
            run_evaluation(input_path, output_path, offline=True)
            report = output_path.read_text(encoding="utf-8")
        self.assertIn("- Labelled samples: 2", report)
        self.assertIn("`S02`", report)
        self.assertIn("changed evaluated output: 0/2", report)
        self.assertIn("Final pipeline flag precision", report)
        self.assertIn("Model flag before pipeline validation", report)
        self.assertRegex(
            report,
            re.compile(r"Run 1: \d+\.\d{6} seconds total;"),
        )


if __name__ == "__main__":
    unittest.main()
