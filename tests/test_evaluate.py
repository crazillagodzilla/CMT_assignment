import json
import re
import tempfile
import unittest
from pathlib import Path

from brasswork.evaluate import run_evaluation


class EvaluationTests(unittest.TestCase):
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
        self.assertRegex(
            report,
            re.compile(r"Run 1: \d+\.\d{6} seconds total;"),
        )


if __name__ == "__main__":
    unittest.main()
