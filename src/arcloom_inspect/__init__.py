"""Read local JSONL traces and write a self-contained interactive report."""

from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path


def read_events(path):
    source = Path(path)
    files = sorted(source.glob("*.jsonl")) if source.is_dir() else [source]
    events = []
    for file in files:
        for line_number, line in enumerate(file.read_text(encoding="utf-8-sig").splitlines(), 1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
                if not isinstance(event["run_id"], str) or not isinstance(event["details"], dict):
                    raise ValueError()
                if type(event["sequence"]) is not int or not isinstance(event["kind"], str):
                    raise ValueError()
                datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
                events.append(event)
            except (TypeError, AttributeError, KeyError, ValueError) as error:
                raise ValueError(f"Invalid event at {file.name} line {line_number}") from error
    if not events:
        raise ValueError("No events found")
    return events


def summarize(events, run_id=None):
    groups = defaultdict(list)
    parents = {}
    for event in events:
        key = event["run_id"]
        groups[key].append(event)
        if event["kind"] == "run_started" and event["details"].get("parent_run_id"):
            parents[key] = event["details"]["parent_run_id"]
    if run_id is not None and run_id not in groups:
        raise ValueError("Unknown run ID")
    chosen = set(groups) if run_id is None else {run_id}
    while True:
        children = {key for key, parent in parents.items() if parent in chosen} - chosen
        if not children:
            break
        chosen.update(children)
    result = []
    for key in sorted(chosen, key=lambda ident: min(row["timestamp"] for row in groups[ident])):
        rows = sorted(groups[key], key=lambda event: event["sequence"])
        start = next((e["details"] for e in rows if e["kind"] == "run_started"), {})
        end = next((e["details"] for e in reversed(rows) if e["kind"] == "run_finished"), {})
        numbers = [event["sequence"] for event in rows]
        complete = bool(start and end and numbers == list(range(1, len(numbers) + 1)))
        known, unknown, auxiliary = 0, 0, 0
        for event in rows:
            data = event["details"]
            if event["kind"] in ("model_decided", "model_failed"):
                usage = [data.get(field) for field in ("input_tokens", "output_tokens")]
                known += sum(n for n in usage if type(n) is int and n >= 0)
                unknown += int(any(type(n) is not int or n < 0 for n in usage))
            if event["kind"] in ("context_built", "context_rejected"):
                summary = data.get("budget", {}).get("summary_model", {})
                auxiliary += summary.get("input_tokens", 0) + summary.get("output_tokens", 0)
                unknown += summary.get("missing_usage", 0)
        result.append(dict(
            id=key, parent=parents.get(key), profile=start.get("profile", "unknown"),
            status=end.get("status", "incomplete"), complete=complete, elapsed=end.get("elapsed_ms"),
            steps=sum(e["kind"] in ("model_decided", "model_failed") for e in rows),
            tools=sum(e["kind"] == "tool_started" for e in rows),
            tokens=known, missing=unknown, auxiliary=auxiliary, events=rows,
        ))
    return result


def render(runs):
    """Escape HTML metacharacters in embedded JSON. Text is inserted through textContent."""
    template = Path(__file__).with_name("report.html").read_text(encoding="utf8")
    data = json.dumps(runs, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
    return template.replace("__RUNS__", data)
