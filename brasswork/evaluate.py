from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path
from typing import Any

from .pipeline import (
    _model_configuration,
    _model_drafts,
    _offline_draft,
)


def read_samples(path: Path) -> list[dict[str, Any]]:
    samples = []
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, start=1):
            try:
                sample = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}: {exc.msg}") from exc
            if (
                not isinstance(sample, dict)
                or not isinstance(sample.get("sample_id"), str)
                or not isinstance(sample.get("expected_tags"), list)
                or any(not isinstance(tag, str) for tag in sample["expected_tags"])
                or not isinstance(sample.get("expected_needs_review"), bool)
            ):
                raise ValueError(f"Invalid labelled sample on line {line_number}")
            samples.append(sample)
    if not samples:
        raise ValueError("The labelled sample file contains no records")
    return samples


def draft_samples(
    samples: list[dict[str, Any]],
    offline: bool,
    batch_size: int,
) -> tuple[list[dict[str, Any]], float, str]:
    applications = [
        {
            "application_id": sample["sample_id"],
            "requested_areas": [],
            "experience": sample.get("experience", ""),
            "project_idea": sample.get("project_idea", ""),
        }
        for sample in samples
    ]
    checks_by_id = {application["application_id"]: [] for application in applications}
    started = time.perf_counter()
    if offline:
        drafts = [
            _offline_draft(application, [])
            for application in applications
        ]
        model = "offline"
    else:
        base_url, model, api_key = _model_configuration()
        drafts = []
        total_batches = (len(applications) + batch_size - 1) // batch_size
        for batch_index, start in enumerate(
            range(0, len(applications), batch_size), start=1
        ):
            batch = applications[start : start + batch_size]
            drafts.extend(
                _model_drafts(
                    batch,
                    checks_by_id,
                    {},
                    base_url,
                    model,
                    api_key,
                    f"evaluation batch {batch_index}/{total_batches}",
                )
            )
    elapsed = time.perf_counter() - started
    return drafts, elapsed, model


def _metrics(
    samples: list[dict[str, Any]], drafts: list[dict[str, Any]]
) -> dict[str, Any]:
    drafts_by_id = {draft["application_id"]: draft for draft in drafts}
    true_positive = false_positive = false_negative = true_negative = 0
    model_true_positive = model_false_positive = 0
    model_false_negative = model_true_negative = 0
    tag_true_positive = tag_false_positive = tag_false_negative = 0
    exact_tag_matches = 0
    errors = []
    for sample in samples:
        sample_id = sample["sample_id"]
        draft = drafts_by_id.get(sample_id, {})
        expected_tags = set(sample["expected_tags"])
        predicted_tags = set(draft.get("tags", []))
        expected_review = sample["expected_needs_review"]
        predicted_review = bool(draft.get("needs_review", False))
        model_review = draft.get("model_needs_review")
        if not isinstance(model_review, bool):
            model_review = predicted_review
        exact_tags = expected_tags == predicted_tags
        exact_tag_matches += exact_tags
        tag_true_positive += len(expected_tags & predicted_tags)
        tag_false_positive += len(predicted_tags - expected_tags)
        tag_false_negative += len(expected_tags - predicted_tags)
        if expected_review and predicted_review:
            true_positive += 1
        elif predicted_review:
            false_positive += 1
        elif expected_review:
            false_negative += 1
        else:
            true_negative += 1
        if expected_review and model_review:
            model_true_positive += 1
        elif model_review:
            model_false_positive += 1
        elif expected_review:
            model_false_negative += 1
        else:
            model_true_negative += 1
        if not exact_tags or expected_review != predicted_review:
            errors.append(
                {
                    "sample_id": sample_id,
                    "expected_tags": sorted(expected_tags),
                    "predicted_tags": sorted(predicted_tags),
                    "expected_needs_review": expected_review,
                    "predicted_needs_review": predicted_review,
                    "model_needs_review": model_review,
                    "predicted_review_reasons": [
                        reason
                        for reason in draft.get("review_reasons", [])
                        if isinstance(reason, str)
                    ],
                }
            )

    sample_count = len(samples)
    precision = (
        tag_true_positive / (tag_true_positive + tag_false_positive)
        if tag_true_positive + tag_false_positive
        else 0.0
    )
    recall = (
        tag_true_positive / (tag_true_positive + tag_false_negative)
        if tag_true_positive + tag_false_negative
        else 0.0
    )
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    review_precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive
        else 0.0
    )
    review_recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative
        else 0.0
    )
    review_f1 = (
        2 * review_precision * review_recall / (review_precision + review_recall)
        if review_precision + review_recall
        else 0.0
    )
    model_review_precision = (
        model_true_positive / (model_true_positive + model_false_positive)
        if model_true_positive + model_false_positive
        else 0.0
    )
    model_review_recall = (
        model_true_positive / (model_true_positive + model_false_negative)
        if model_true_positive + model_false_negative
        else 0.0
    )
    model_review_f1 = (
        2
        * model_review_precision
        * model_review_recall
        / (model_review_precision + model_review_recall)
        if model_review_precision + model_review_recall
        else 0.0
    )
    return {
        "tag_exact_match": exact_tag_matches / sample_count,
        "tag_precision": precision,
        "tag_recall": recall,
        "tag_f1": f1,
        "needs_review_accuracy": (true_positive + true_negative) / sample_count,
        "needs_review_precision": review_precision,
        "needs_review_recall": review_recall,
        "needs_review_f1": review_f1,
        "needs_review_confusion": {
            "true_positive": true_positive,
            "false_positive": false_positive,
            "false_negative": false_negative,
            "true_negative": true_negative,
        },
        "model_needs_review_accuracy": (
            model_true_positive + model_true_negative
        ) / sample_count,
        "model_needs_review_precision": model_review_precision,
        "model_needs_review_recall": model_review_recall,
        "model_needs_review_f1": model_review_f1,
        "model_needs_review_confusion": {
            "true_positive": model_true_positive,
            "false_positive": model_false_positive,
            "false_negative": model_false_negative,
            "true_negative": model_true_negative,
        },
        "errors": errors,
        "draft_sources": dict(Counter(draft.get("drafted_by", "unknown") for draft in drafts)),
        "drafts_by_id": drafts_by_id,
    }


def build_report(
    samples: list[dict[str, Any]],
    runs: list[tuple[list[dict[str, Any]], float, str]],
    offline: bool,
) -> str:
    if len(runs) < 2:
        raise ValueError("At least two drafting runs are required")
    metrics = [_metrics(samples, drafts) for drafts, _, _ in runs]
    lines = [
        "# Drafting evaluation",
        "",
        f"- Mode: {'offline deterministic' if offline else 'configured model API'}",
        f"- Model: {runs[0][2]}",
        f"- Labelled samples: {len(samples)}",
        f"- Runs: {len(runs)}",
        "",
        "## Agreement with staff labels",
        "",
        "| Run | Exact tag-set match | Tag precision | Tag recall | Tag F1 | Final pipeline flag accuracy | Final pipeline flag precision | Final pipeline flag recall | Final pipeline flag F1 | Draft sources |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for run_number, metric in enumerate(metrics, start=1):
        source_text = ", ".join(
            f"{source}: {count}"
            for source, count in sorted(metric["draft_sources"].items())
        )
        lines.append(
            f"| {run_number} | {metric['tag_exact_match']:.1%} | "
            f"{metric['tag_precision']:.1%} | {metric['tag_recall']:.1%} | "
            f"{metric['tag_f1']:.1%} | "
            f"{metric['needs_review_accuracy']:.1%} | "
            f"{metric['needs_review_precision']:.1%} | "
            f"{metric['needs_review_recall']:.1%} | "
            f"{metric['needs_review_f1']:.1%} | {source_text} |"
        )
    lines.extend(["", "## Final pipeline flag confusion matrix", ""])
    for run_number, metric in enumerate(metrics, start=1):
        counts = metric["needs_review_confusion"]
        lines.append(
            f"- Run {run_number}: TP={counts['true_positive']}, "
            f"FP={counts['false_positive']}, FN={counts['false_negative']}, "
            f"TN={counts['true_negative']}."
        )

    lines.extend(
        [
            "",
            "## Model flag before pipeline validation",
            "",
            "This measures the model's own needs_review boolean separately from "
            "the final flag, which can also be raised by validation warnings.",
            "",
            "| Run | Accuracy | Precision | Recall | F1 | TP | FP | FN | TN |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for run_number, metric in enumerate(metrics, start=1):
        counts = metric["model_needs_review_confusion"]
        lines.append(
            f"| {run_number} | {metric['model_needs_review_accuracy']:.1%} | "
            f"{metric['model_needs_review_precision']:.1%} | "
            f"{metric['model_needs_review_recall']:.1%} | "
            f"{metric['model_needs_review_f1']:.1%} | "
            f"{counts['true_positive']} | {counts['false_positive']} | "
            f"{counts['false_negative']} | {counts['true_negative']} |"
        )

    lines.extend(["", "## Cases that disagree with staff labels", ""])
    for run_number, metric in enumerate(metrics, start=1):
        lines.append(f"### Run {run_number}")
        if not metric["errors"]:
            lines.append("- No disagreements.")
            continue
        for error in metric["errors"]:
            lines.append(
                f"- `{error['sample_id']}`: tags expected "
                f"{error['expected_tags']}, got {error['predicted_tags']}; "
                f"needs_review expected {error['expected_needs_review']}, "
                f"final flag {error['predicted_needs_review']}, "
                f"model flag {error['model_needs_review']}."
            )
            if error["predicted_review_reasons"]:
                lines.append(
                    "  - Model review reasons: "
                    + json.dumps(
                        error["predicted_review_reasons"], ensure_ascii=False
                    )
                )
            elif error["predicted_needs_review"]:
                lines.append("  - Model review reasons: []")

    first_drafts = metrics[0]["drafts_by_id"]
    last_drafts = metrics[-1]["drafts_by_id"]
    tag_changes = review_changes = model_review_changes = any_changes = 0
    for sample in samples:
        sample_id = sample["sample_id"]
        first = first_drafts.get(sample_id, {})
        last = last_drafts.get(sample_id, {})
        tags_changed = set(first.get("tags", [])) != set(last.get("tags", []))
        review_changed = bool(first.get("needs_review", False)) != bool(
            last.get("needs_review", False)
        )
        first_model_review = first.get("model_needs_review")
        last_model_review = last.get("model_needs_review")
        if not isinstance(first_model_review, bool):
            first_model_review = bool(first.get("needs_review", False))
        if not isinstance(last_model_review, bool):
            last_model_review = bool(last.get("needs_review", False))
        model_review_changed = first_model_review != last_model_review
        tag_changes += tags_changed
        review_changes += review_changed
        model_review_changes += model_review_changed
        any_changes += tags_changed or review_changed or model_review_changed

    lines.extend(
        [
            "",
            "## Run-to-run variation",
            "",
            f"- Samples with changed tags between run 1 and run {len(runs)}: "
            f"{tag_changes}/{len(samples)} ({tag_changes / len(samples):.1%}).",
            f"- Samples with changed needs_review flags: "
            f"{review_changes}/{len(samples)} "
            f"({review_changes / len(samples):.1%}).",
            f"- Samples with changed model needs_review flags: "
            f"{model_review_changes}/{len(samples)} "
            f"({model_review_changes / len(samples):.1%}).",
            f"- Samples with any changed evaluated output: "
            f"{any_changes}/{len(samples)} ({any_changes / len(samples):.1%}).",
            "",
            "## Draft latency",
            "",
        ]
    )
    for run_number, (_, elapsed, _) in enumerate(runs, start=1):
        lines.append(
            f"- Run {run_number}: {elapsed:.6f} seconds total; "
            f"{elapsed / len(samples):.6f} seconds per sample on average."
        )
    return "\n".join(lines) + "\n"


def run_evaluation(
    input_path: Path,
    output_path: Path,
    offline: bool = False,
    batch_size: int = 10,
) -> None:
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    samples = read_samples(input_path)
    runs = [
        draft_samples(samples, offline, batch_size),
        draft_samples(samples, offline, batch_size),
    ]
    report = build_report(samples, runs, offline)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")
    print(
        f"Wrote evaluation for {len(samples)} labelled samples across "
        f"{len(runs)} runs to {output_path}."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate Brasswork draft quality.")
    parser.add_argument(
        "--input", type=Path, default=Path("data/labelled_sample.jsonl")
    )
    parser.add_argument("--output", type=Path, default=Path("output/eval.md"))
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--batch-size", type=int, default=10)
    args = parser.parse_args()
    try:
        run_evaluation(args.input, args.output, args.offline, args.batch_size)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"evaluation error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
