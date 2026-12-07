from __future__ import annotations

import csv
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .pipeline import latest_applications, read_applications


DecisionKind = Literal[
    "book_induction", "ask_for_more_information", "decline"
]
DecisionFilter = Literal[
    "undecided", "book_induction", "ask_for_more_information", "decline"
]


@contextmanager
def _decision_connection(path: Path) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(path, timeout=10)
    try:
        yield connection
    except BaseException:
        connection.rollback()
        raise
    else:
        connection.commit()
    finally:
        connection.close()


class DecisionRequest(BaseModel):
    decision: DecisionKind
    reason: str = Field(default="", max_length=2000)


def _read_jsonl(path: Path) -> list[dict]:
    records = []
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, start=1):
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{path} contains invalid JSON on line {line_number}"
                ) from exc
            if not isinstance(record, dict):
                raise ValueError(f"{path} line {line_number} is not a JSON object")
            records.append(record)
    return records


def _initialize_decision_db(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with _decision_connection(path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS decision_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                application_id TEXT NOT NULL,
                decision TEXT NOT NULL CHECK (
                    decision IN (
                        'book_induction',
                        'ask_for_more_information',
                        'decline'
                    )
                ),
                reason TEXT NOT NULL,
                changed_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_decision_history_application
            ON decision_history(application_id, id)
            """
        )


def _latest_decisions(path: Path) -> dict[str, dict[str, str]]:
    with _decision_connection(path) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT application_id, decision, reason, changed_at
            FROM decision_history
            ORDER BY id DESC
            """
        ).fetchall()
    latest = {}
    # History is append-only, so the first descending row per application is current.
    for row in rows:
        latest.setdefault(
            row["application_id"],
            {
                "decision": row["decision"],
                "reason": row["reason"],
                "changed_at": row["changed_at"],
            },
        )
    return latest


def create_app(
    input_dir: Path,
    output_dir: Path,
    database_path: Path | None = None,
    frontend_dir: Path | None = None,
) -> FastAPI:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    database_path = database_path or output_dir / "decisions.sqlite3"

    accepted, rejected_submissions = read_applications(input_dir / "applications.jsonl")
    current_applications, superseded_submissions = latest_applications(accepted)
    applications_by_id = {
        application["application_id"]: application for application in accepted
    }
    current_by_id = {
        application["application_id"]: {
            key: value
            for key, value in application.items()
            if not key.startswith("_")
        }
        for application in current_applications
    }

    drafts_by_id = {}
    for draft in _read_jsonl(output_dir / "drafts.jsonl"):
        application_id = draft.get("application_id")
        if not isinstance(application_id, str) or application_id in drafts_by_id:
            raise ValueError("drafts.jsonl contains a missing or duplicate application_id")
        drafts_by_id[application_id] = draft

    missing_drafts = current_by_id.keys() - drafts_by_id.keys()
    if missing_drafts:
        raise ValueError(
            f"drafts.jsonl is missing {len(missing_drafts)} current application drafts"
        )

    checks_by_id: dict[str, list[dict[str, str]]] = {
        application_id: [] for application_id in current_by_id
    }
    with (output_dir / "rule_checks.csv").open(
        encoding="utf-8", newline=""
    ) as source:
        for check in csv.DictReader(source):
            application_id = check["application_id"]
            if application_id in checks_by_id:
                checks_by_id[application_id].append(check)

    records = {
        application_id: {
            "application": application,
            "draft": drafts_by_id[application_id],
            "rule_checks": checks_by_id[application_id],
        }
        for application_id, application in current_by_id.items()
    }
    superseded_records = []
    for submission in superseded_submissions:
        application = applications_by_id[submission["application_id"]]
        superseded_records.append(
            {
                "application_id": submission["application_id"],
                "replaced_by": submission["replaced_by"],
                "applicant_name": application["applicant"].get("name", ""),
                "submitted_at": application.get("submitted_at", ""),
                "requested_areas": application.get("requested_areas", []),
            }
        )
    _initialize_decision_db(database_path)

    app = FastAPI(title="Brasswork Application Review", version="1.0.0")
    app.state.records = records
    app.state.rejected_submissions = rejected_submissions
    app.state.superseded_submissions = superseded_records
    app.state.database_path = database_path
    app.state.output_dir = output_dir

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/applications")
    def list_applications(
        search: str = Query(default="", max_length=200),
        area_id: str | None = Query(default=None, max_length=50),
        needs_review: bool | None = None,
        decision: DecisionFilter | None = None,
    ) -> list[dict]:
        decisions = _latest_decisions(app.state.database_path)
        query = search.casefold().strip()
        results = []
        for application_id, record in app.state.records.items():
            application = record["application"]
            applicant = application.get("applicant", {})
            searchable = " ".join(
                str(value)
                for value in (
                    applicant.get("name", ""),
                    applicant.get("email", ""),
                    application.get("experience", ""),
                    application.get("project_idea", ""),
                )
            ).casefold()
            requested_areas = application.get("requested_areas", [])
            draft = record["draft"]
            current_decision = decisions.get(application_id)
            if query and query not in searchable:
                continue
            if area_id and area_id not in requested_areas:
                continue
            if needs_review is not None and draft.get("needs_review") is not needs_review:
                continue
            if decision == "undecided" and current_decision is not None:
                continue
            if decision not in (None, "", "undecided"):
                if current_decision is None or current_decision["decision"] != decision:
                    continue
            results.append(
                {
                    "application_id": application_id,
                    "applicant_name": applicant.get("name", ""),
                    "email": applicant.get("email", ""),
                    "submitted_at": application.get("submitted_at", ""),
                    "requested_areas": requested_areas,
                    "needs_review": bool(draft.get("needs_review")),
                    "drafted_by": draft.get("drafted_by", ""),
                    "current_decision": current_decision,
                }
            )
        return results

    @app.get("/api/submissions/status")
    def list_submission_status() -> dict[str, list[dict]]:
        return {
            "rejected": app.state.rejected_submissions,
            "superseded": app.state.superseded_submissions,
        }

    @app.get("/api/applications/{application_id}")
    def get_application(application_id: str) -> dict:
        record = app.state.records.get(application_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Application not found")
        decisions = _latest_decisions(app.state.database_path)
        with _decision_connection(app.state.database_path) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT decision, reason, changed_at
                FROM decision_history
                WHERE application_id = ?
                ORDER BY id
                """,
                (application_id,),
            ).fetchall()
        return {
            "application_id": application_id,
            **record,
            "current_decision": decisions.get(application_id),
            "decision_history": [dict(row) for row in rows],
        }

    @app.put("/api/applications/{application_id}/decision")
    def save_decision(application_id: str, payload: DecisionRequest) -> dict:
        if application_id not in app.state.records:
            raise HTTPException(status_code=404, detail="Application not found")
        reason = payload.reason.strip()
        if payload.decision == "decline" and not reason:
            raise HTTPException(
                status_code=422, detail="A reason is required to decline an application"
            )
        changed_at = datetime.now(timezone.utc).isoformat()
        with _decision_connection(app.state.database_path) as connection:
            connection.execute(
                """
                INSERT INTO decision_history
                    (application_id, decision, reason, changed_at)
                VALUES (?, ?, ?, ?)
                """,
                (application_id, payload.decision, reason, changed_at),
            )
        return {
            "application_id": application_id,
            "decision": payload.decision,
            "reason": reason,
            "changed_at": changed_at,
        }

    @app.get("/api/decisions.csv")
    def export_decisions() -> FileResponse:
        export_path = app.state.output_dir / "decisions.csv"
        with _decision_connection(app.state.database_path) as connection:
            rows = connection.execute(
                """
                SELECT application_id, decision, reason, changed_at
                FROM decision_history
                ORDER BY id
                """
            ).fetchall()
        with export_path.open("w", encoding="utf-8", newline="") as destination:
            writer = csv.writer(destination, lineterminator="\n")
            writer.writerow(
                ["application_id", "decision", "reason", "changed_at"]
            )
            writer.writerows(rows)
        return FileResponse(
            export_path,
            media_type="text/csv",
            filename="decisions.csv",
        )

    if frontend_dir is not None:
        frontend_dir = Path(frontend_dir)
        if not frontend_dir.is_dir():
            raise FileNotFoundError(
                f"Built frontend not found at {frontend_dir}; run npm ci and npm run build "
                "inside frontend/"
            )
        app.mount(
            "/",
            StaticFiles(directory=frontend_dir, html=True),
            name="frontend",
        )

    return app
