import io
import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

from brasswork.pipeline import (
    MAX_MODEL_REQUEST_ATTEMPTS,
    _add_twelve_months,
    _availability_overlap,
    _model_configuration,
    _model_drafts,
    _offline_draft,
    _request_chat_completion,
    _validate_model_draft,
    evaluate_application,
    latest_applications,
    read_applications,
    run_pipeline,
)


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.areas = {
            "as_of": "2026-12-01",
            "slot_timezone": "Asia/Kolkata",
            "areas": [
                {
                    "area_id": "WOOD",
                    "name": "Woodshop",
                    "min_age": 16,
                    "guardian_below": 18,
                    "induction": "IND-WOOD",
                    "open_slots": [["Sat", "10:00", "16:00"]],
                    "status": "open",
                },
                {
                    "area_id": "LASER",
                    "name": "Laser cutter",
                    "min_age": 16,
                    "guardian_below": 18,
                    "induction": "IND-LASER",
                    "open_slots": [["Fri", "17:00", "20:00"]],
                    "status": "closed",
                },
            ],
        }
        self.application = {
            "application_id": "APP-1",
            "submitted_at": "2026-11-01T10:00:00+05:30",
            "applicant": {
                "name": "A Person",
                "email": "a@example.com",
                "date_of_birth": "2000-01-01",
            },
            "guardian": None,
            "requested_areas": ["WOOD"],
            "availability": {
                "timezone": "Asia/Kolkata",
                "windows": [{"day": "Sat", "from": "10:30", "to": "11:30"}],
            },
            "inductions": [{"induction": "IND-WOOD", "completed_on": "2026-03-01"}],
            "experience": "I build shelves from wood.",
            "project_idea": "A small wooden stool.",
        }

    def test_model_configuration_loads_dotenv_and_preserves_environment_values(self):
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text(
                "\n".join(
                    (
                        "LLM_BASE_URL=https://example.test/v1",
                        "LLM_MODEL=from-file",
                        "LLM_API_KEY=file-key",
                    )
                ),
                encoding="utf-8",
            )
            with (
                patch("brasswork.pipeline.PROJECT_ENV_FILE", env_file),
                patch.dict(os.environ, {"LLM_MODEL": "from-environment"}, clear=True),
            ):
                configuration = _model_configuration()

        self.assertEqual(
            configuration,
            ("https://example.test/v1", "from-environment", "file-key"),
        )

    def test_bad_json_and_duplicate_ids_are_rejected_without_stopping(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "applications.jsonl"
            source.write_text(
                json.dumps(self.application)
                + "\n{bad json\n"
                + json.dumps(self.application)
                + "\n",
                encoding="utf-8",
            )
            accepted, rejected = read_applications(source)
        self.assertEqual(len(accepted), 1)
        self.assertEqual([row["line_number"] for row in rejected], [2, 3])
        self.assertEqual(rejected[1]["reason"], "duplicate application_id")

    def test_latest_repeat_replaces_prior_but_shared_family_email_does_not_merge(self):
        earlier = dict(self.application, _line_number=1)
        earlier["_submitted_at"] = datetime.fromisoformat(earlier["submitted_at"])
        later = dict(self.application, application_id="APP-2", _line_number=2)
        later["submitted_at"] = "2026-11-02T10:00:00+05:30"
        later["_submitted_at"] = datetime.fromisoformat(later["submitted_at"])
        family_member = dict(later, application_id="APP-3", _line_number=3)
        family_member["applicant"] = dict(
            later["applicant"], name="Another Person"
        )
        current, superseded = latest_applications(
            [earlier, later, family_member]
        )
        self.assertEqual(
            {row["application_id"] for row in current}, {"APP-2", "APP-3"}
        )
        self.assertEqual(
            superseded,
            [{"application_id": "APP-1", "replaced_by": "APP-2"}],
        )

    def test_area_checks_include_all_rules_for_open_area_only(self):
        checks = evaluate_application(self.application, self.areas)
        self.assertEqual([row["check"] for row in checks], [
            "area_open", "age", "induction", "availability"
        ])
        self.assertTrue(all(row["result"] == "pass" for row in checks))
        self.application["requested_areas"] = ["LASER"]
        closed_checks = evaluate_application(self.application, self.areas)
        self.assertEqual([row["check"] for row in closed_checks], ["area_open"])
        self.assertEqual(closed_checks[0]["result"], "fail")
        self.application["requested_areas"] = ["UNKNOWN"]
        unknown_checks = evaluate_application(self.application, self.areas)
        self.assertEqual([row["check"] for row in unknown_checks], ["area_open"])
        self.assertEqual(unknown_checks[0]["result"], "fail")

    def test_availability_converts_from_applicant_timezone(self):
        availability = {
            "timezone": "Asia/Dubai",
            "windows": [{"day": "Sat", "from": "08:30", "to": "10:00"}],
        }
        result, _ = _availability_overlap(
            availability, self.areas["areas"][0], "Asia/Kolkata",
            datetime.fromisoformat("2026-12-01").date(),
        )
        self.assertEqual(result, "pass")

    def test_expiry_date_uses_calendar_months(self):
        self.assertEqual(
            _add_twelve_months(datetime.fromisoformat("2024-02-29").date()),
            datetime.fromisoformat("2025-02-28").date(),
        )

    def test_offline_draft_is_labelled_and_does_not_make_decision(self):
        checks = evaluate_application(self.application, self.areas)
        draft = _offline_draft(self.application, checks)
        self.assertEqual(draft["drafted_by"], "offline")
        self.assertEqual(draft["model"], "")
        self.assertEqual(draft["tags"], ["woodworking"])
        self.assertNotIn("decision", draft)

    def test_offline_pipeline_writes_outputs_without_network_calls(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_dir = root / "input"
            output_dir = root / "output"
            input_dir.mkdir()
            (input_dir / "areas.json").write_text(
                json.dumps(self.areas), encoding="utf-8"
            )
            (input_dir / "applications.jsonl").write_text(
                json.dumps(self.application) + "\n", encoding="utf-8"
            )
            with patch(
                "brasswork.pipeline.urllib.request.urlopen",
                side_effect=AssertionError("offline mode attempted a network call"),
            ):
                run_pipeline(input_dir, output_dir, offline=True)
            self.assertEqual(
                {path.name for path in output_dir.iterdir()},
                {
                    "rejected.csv",
                    "superseded.csv",
                    "rule_checks.csv",
                    "drafts.jsonl",
                },
            )
            draft = json.loads((output_dir / "drafts.jsonl").read_text())
            self.assertEqual(draft["drafted_by"], "offline")

    def test_model_draft_omits_unrequested_areas_and_flags_for_review(self):
        response = {
            "tags": ["woodworking"],
            "summary": "The applicant proposes a wooden stool.",
            "suggested_areas": [
                {"area_id": "WOOD", "reason": "Matches the project."},
                {"area_id": "METAL", "reason": "The model also suggested this."},
                {"area_id": "WOOD", "reason": ""},
            ],
            "evidence": [],
            "questions_for_staff": [],
            "needs_review": False,
            "review_reasons": [],
        }
        draft = _validate_model_draft(
            response, self.application, [], "test-model"
        )
        self.assertEqual(
            draft["suggested_areas"],
            [{"area_id": "WOOD", "reason": "Matches the project."}],
        )
        self.assertTrue(draft["needs_review"])
        self.assertEqual(len(draft["review_reasons"]), 2)

    def test_model_batch_maps_drafts_by_request_id(self):
        applications = []
        for index in range(3):
            application = json.loads(json.dumps(self.application))
            application["application_id"] = f"APP-{index}"
            application["applicant"]["name"] = f"Person {index}"
            application["applicant"]["email"] = f"person{index}@example.test"
            applications.append(application)
        model_response = {
            "drafts": [
                {
                    "request_id": str(index),
                    "tags": ["woodworking"],
                    "summary": f"Draft for person {index}.",
                    "suggested_areas": [
                        {"area_id": "WOOD", "reason": "Area requested."}
                    ],
                    "evidence": [],
                    "questions_for_staff": [],
                    "needs_review": False,
                    "review_reasons": [],
                }
                for index in reversed(range(3))
            ]
        }
        request_payloads = []

        def fake_request(request, batch_label):
            request_payloads.append(json.loads(request.data))
            return {
                "choices": [
                    {"message": {"content": json.dumps(model_response)}}
                ]
            }

        with patch(
            "brasswork.pipeline._request_chat_completion",
            side_effect=fake_request,
        ):
            drafts = _model_drafts(
                applications,
                {application["application_id"]: [] for application in applications},
                {area["area_id"]: area for area in self.areas["areas"]},
                "https://example.test/v1",
                "test-model",
                "test-key",
                "batch 1/1",
            )
        self.assertEqual(
            [draft["application_id"] for draft in drafts],
            ["APP-0", "APP-1", "APP-2"],
        )
        self.assertEqual(
            [draft["summary"] for draft in drafts],
            ["Draft for person 0.", "Draft for person 1.", "Draft for person 2."],
        )
        sent = json.loads(request_payloads[0]["messages"][1]["content"])
        system_prompt = request_payloads[0]["messages"][0]["content"]
        self.assertEqual(len(sent["applications"]), 3)
        self.assertEqual(
            [item["request_id"] for item in sent["applications"]], ["0", "1", "2"]
        )
        self.assertNotIn("APP-0", request_payloads[0]["messages"][1]["content"])
        self.assertIn("health, safety, or access concern", system_prompt)
        self.assertIn("Do not flag someone merely for being a beginner", system_prompt)
        self.assertIn("lacking an induction", system_prompt)

    def test_pipeline_splits_model_work_into_configured_batches(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_dir = root / "input"
            output_dir = root / "output"
            input_dir.mkdir()
            (input_dir / "areas.json").write_text(
                json.dumps(self.areas), encoding="utf-8"
            )
            applications = []
            for index in range(11):
                application = json.loads(json.dumps(self.application))
                application["application_id"] = f"APP-{index}"
                application["applicant"]["name"] = f"Person {index}"
                application["applicant"]["email"] = f"person{index}@example.test"
                applications.append(application)
            (input_dir / "applications.jsonl").write_text(
                "".join(json.dumps(item) + "\n" for item in applications),
                encoding="utf-8",
            )
            batch_sizes = []

            def fake_model_drafts(batch, checks_by_id, *args):
                batch_sizes.append(len(batch))
                return [
                    _offline_draft(
                        application,
                        checks_by_id[application["application_id"]],
                    )
                    for application in batch
                ]

            with (
                patch(
                    "brasswork.pipeline._model_configuration",
                    return_value=("https://example.test/v1", "test-model", "test-key"),
                ),
                patch(
                    "brasswork.pipeline._model_drafts",
                    side_effect=fake_model_drafts,
                ),
            ):
                run_pipeline(input_dir, output_dir, offline=False, batch_size=10)
            self.assertEqual(batch_sizes, [10, 1])
            self.assertEqual(
                len((output_dir / "drafts.jsonl").read_text().splitlines()), 11
            )

    def test_model_draft_omits_nonverbatim_evidence_and_flags_for_review(self):
        response = {
            "tags": ["woodworking"],
            "summary": "The applicant proposes a wooden stool.",
            "suggested_areas": [
                {"area_id": "WOOD", "reason": "Matches the project."}
            ],
            "evidence": [
                {"field": "experience", "quote": "I make furniture."},
                {
                    "field": "project_idea",
                    "quote": "A small wooden stool.",
                },
            ],
            "questions_for_staff": [],
            "needs_review": False,
            "review_reasons": [],
        }
        draft = _validate_model_draft(
            response, self.application, [], "test-model"
        )
        self.assertEqual(
            draft["evidence"],
            [{"field": "project_idea", "quote": "A small wooden stool."}],
        )
        self.assertFalse(draft["model_needs_review"])
        self.assertTrue(draft["needs_review"])
        self.assertIn("exact source-text quote", draft["review_reasons"][0])

    def test_null_model_fields_are_filled_and_flagged_not_fatal(self):
        response = {
            "tags": ["woodworking"],
            "summary": "The applicant proposes a wooden stool.",
            "suggested_areas": [
                {"area_id": "WOOD", "reason": "Matches the project."}
            ],
            "evidence": None,
            "questions_for_staff": None,
            "needs_review": None,
            "review_reasons": None,
        }
        draft = _validate_model_draft(
            response, self.application, [], "test-model"
        )
        self.assertEqual(draft["drafted_by"], "llm+offline")
        self.assertTrue(draft["needs_review"])
        self.assertEqual(draft["evidence"], [])
        self.assertTrue(draft["review_reasons"])

    def test_model_request_retries_429_then_succeeds(self):
        error = HTTPError(
            "https://example.test",
            429,
            "Too Many Requests",
            {"Retry-After": "0"},
            io.BytesIO(b'{"error":{"message":"rate exceeded"}}'),
        )
        success = io.BytesIO(b'{"choices":[]}')
        with (
            patch(
                "brasswork.pipeline.urllib.request.urlopen",
                side_effect=[error, success],
            ),
            patch("brasswork.pipeline.time_module.sleep") as sleep,
        ):
            result = _request_chat_completion(
                Request("https://example.test", data=b"{}", method="POST"),
                "APP-1",
            )
        self.assertEqual(result, {"choices": []})
        sleep.assert_called_once_with(0.0)

    def test_model_request_exhaustion_includes_quota_guidance(self):
        errors = [
            HTTPError(
                "https://example.test",
                429,
                "Too Many Requests",
                {"Retry-After": "0"},
                io.BytesIO(b'{"error":{"message":"request quota exceeded"}}'),
            )
            for _ in range(MAX_MODEL_REQUEST_ATTEMPTS)
        ]
        with (
            patch(
                "brasswork.pipeline.urllib.request.urlopen",
                side_effect=errors,
            ),
            patch("brasswork.pipeline.time_module.sleep"),
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "request quota exceeded.*aistudio.google.com/rate-limit",
            ):
                _request_chat_completion(
                    Request("https://example.test", data=b"{}", method="POST"),
                    "APP-1",
                )


if __name__ == "__main__":
    unittest.main()
