import csv
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from brasswork.review_api import create_app


class ReviewApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        root = Path(self.temporary_directory.name)
        self.input_dir = root / "data"
        self.output_dir = root / "output"
        self.input_dir.mkdir()
        self.output_dir.mkdir()
        self.application = {
            "application_id": "APP-1",
            "submitted_at": "2026-11-01T10:00:00+05:30",
            "channel": "web",
            "applicant": {
                "name": "A Person",
                "email": "a@example.com",
                "phone": "+910000000000",
                "date_of_birth": "2000-01-01",
            },
            "guardian": None,
            "requested_areas": ["WOOD"],
            "availability": {
                "timezone": "Asia/Kolkata",
                "windows": [{"day": "Sat", "from": "10:30", "to": "11:30"}],
            },
            "experience": "I build shelves from wood.",
            "project_idea": "A wooden stool.",
            "inductions": [],
            "emergency_contact": {
                "name": "A Contact",
                "phone": "+910000000001",
                "relationship": "friend",
            },
        }
        earlier_application = json.loads(json.dumps(self.application))
        earlier_application["application_id"] = "APP-0"
        earlier_application["submitted_at"] = "2026-10-01T10:00:00+05:30"
        rejected_application = json.loads(json.dumps(self.application))
        rejected_application["application_id"] = "BAD-1"
        rejected_application["applicant"].pop("email")
        rejected_application["applicant"].pop("phone")
        (self.input_dir / "applications.jsonl").write_text(
            "\n".join(
                json.dumps(application)
                for application in (
                    earlier_application,
                    self.application,
                    rejected_application,
                )
            )
            + "\n",
            encoding="utf-8",
        )
        self.draft = {
            "application_id": "APP-1",
            "tags": ["woodworking"],
            "summary": "The applicant proposes a stool.",
            "suggested_areas": [],
            "evidence": [],
            "questions_for_staff": [],
            "needs_review": False,
            "review_reasons": [],
            "drafted_by": "llm",
            "model": "test-model",
        }
        (self.output_dir / "drafts.jsonl").write_text(
            json.dumps(self.draft) + "\n", encoding="utf-8"
        )
        with (self.output_dir / "rule_checks.csv").open(
            "w", encoding="utf-8", newline=""
        ) as destination:
            writer = csv.DictWriter(
                destination,
                fieldnames=["application_id", "area_id", "check", "result", "detail"],
                lineterminator="\n",
            )
            writer.writeheader()
            writer.writerow(
                {
                    "application_id": "APP-1",
                    "area_id": "WOOD",
                    "check": "area_open",
                    "result": "pass",
                    "detail": "Area is currently open.",
                }
            )
        self.app = create_app(self.input_dir, self.output_dir, frontend_dir=None)
        self.client = TestClient(self.app)

    def tearDown(self):
        self.client.close()
        self.temporary_directory.cleanup()

    def test_list_filters_by_search_area_and_review_flag(self):
        self.assertEqual(len(self.client.get("/api/applications").json()), 1)
        self.assertEqual(
            len(self.client.get("/api/applications?search=wooden").json()), 1
        )
        self.assertEqual(
            len(self.client.get("/api/applications?search=missing").json()), 0
        )
        self.assertEqual(
            len(self.client.get("/api/applications?area_id=WOOD").json()), 1
        )
        self.assertEqual(
            len(self.client.get("/api/applications?area_id=METAL").json()), 0
        )
        self.assertEqual(
            len(self.client.get("/api/applications?needs_review=false").json()), 1
        )

    def test_submission_status_lists_rejected_and_superseded_records(self):
        response = self.client.get("/api/submissions/status")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(
            payload["rejected"],
            [
                {
                    "line_number": 3,
                    "application_id": "BAD-1",
                    "reason": "applicant must have an email address or phone number",
                }
            ],
        )
        self.assertEqual(
            payload["superseded"],
            [
                {
                    "application_id": "APP-0",
                    "replaced_by": "APP-1",
                    "applicant_name": "A Person",
                    "submitted_at": "2026-10-01T10:00:00+05:30",
                    "requested_areas": ["WOOD"],
                }
            ],
        )

    def test_detail_keeps_draft_separate_and_includes_rules_and_history(self):
        response = self.client.get("/api/applications/APP-1")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["draft"], self.draft)
        self.assertEqual(payload["rule_checks"][0]["check"], "area_open")
        self.assertIsNone(payload["current_decision"])
        self.assertEqual(payload["decision_history"], [])
        self.assertNotIn("decision", payload["draft"])

    def test_decision_history_and_csv_export(self):
        invalid = self.client.put(
            "/api/applications/APP-1/decision",
            json={"decision": "decline", "reason": "   "},
        )
        self.assertEqual(invalid.status_code, 422)

        first = self.client.put(
            "/api/applications/APP-1/decision",
            json={"decision": "book_induction", "reason": "Reviewed."},
        )
        self.assertEqual(first.status_code, 200)
        second = self.client.put(
            "/api/applications/APP-1/decision",
            json={
                "decision": "decline",
                "reason": "The applicant withdrew the request.",
            },
        )
        self.assertEqual(second.status_code, 200)

        detail = self.client.get("/api/applications/APP-1").json()
        self.assertEqual(detail["current_decision"]["decision"], "decline")
        self.assertEqual(len(detail["decision_history"]), 2)
        self.assertEqual(detail["draft"], self.draft)

        exported = self.client.get("/api/decisions.csv")
        self.assertEqual(exported.status_code, 200)
        self.assertIn("filename=\"decisions.csv\"", exported.headers["content-disposition"])
        rows = list(csv.DictReader(exported.text.splitlines()))
        self.assertEqual(len(rows), 2)
        self.assertEqual([row["decision"] for row in rows], [
            "book_induction", "decline"
        ])
        self.assertTrue((self.output_dir / "decisions.csv").is_file())

    def test_unknown_application_is_404(self):
        self.assertEqual(
            self.client.get("/api/applications/UNKNOWN").status_code, 404
        )
        response = self.client.put(
            "/api/applications/UNKNOWN/decision",
            json={"decision": "book_induction", "reason": ""},
        )
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
