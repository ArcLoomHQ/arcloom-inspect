"""Read local JSONL traces and write a self-contained interactive report."""

from collections import defaultdict
from datetime import datetime
import json
from itertools import zip_longest
from hashlib import sha256
from decimal import Decimal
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
        pending, attempts, seen_steps = set(), 0, set()
        issues = []
        children, settled_children, dispatches = 0, set(), set()
        for event in rows:
            data = event["details"]
            kind = event["kind"]
            tool_key = (data.get("step"), data.get("tool"), data.get("attempt"))
            if kind == "child_started":
                children += 1
            if kind == "child_finished":
                child = data.get("child_run_id")
                if child not in groups or parents.get(child) != key or child in settled_children:
                    issues.append("missing_child_trace")
                settled_children.add(child)
            if kind == "model_dispatched":
                dispatches.add(data.get("step"))
            if kind == "tool_started":
                pending.add(tool_key)
                attempts += 1
            elif kind in ("tool_failed", "tool_completed", "tool_aborted"):
                if tool_key not in pending:
                    issues.append("orphan_tool_outcome")
                pending.discard(tool_key)
                if data.get("invoked") is False:
                    attempts -= 1
            if kind in ("model_decided", "model_failed", "model_interrupted"):
                key_step = data.get("step", event["sequence"])
                if key_step in seen_steps:
                    continue
                seen_steps.add(key_step)
                usage = [data.get(field) for field in ("input_tokens", "output_tokens")]
                known += sum(n for n in usage if type(n) is int and n >= 0)
                unknown += int(any(type(n) is not int or n < 0 for n in usage))
            if event["kind"] in ("context_built", "context_rejected"):
                summary = data.get("budget", {}).get("summary_model", {})
                auxiliary += summary.get("input_tokens", 0) + summary.get("output_tokens", 0)
                unknown += summary.get("missing_usage", 0)
        if children != len(settled_children):
            issues.append("unsettled_child")
        if dispatches - seen_steps:
            issues.append("unsettled_model")
        if pending:
            issues.append("unsettled_tool")
        if not any(e["kind"] == "run_resumed" for e in rows):
            if end.get("steps", len(seen_steps)) != len(seen_steps):
                issues.append("missing_model_outcome")
                unknown += max(0, end.get("steps", 0) - len(seen_steps))
            if end.get("tool_calls", attempts) != attempts:
                issues.append("tool_count_mismatch")
        if not complete:
            issues.append("event_sequence")
        result.append(dict(
            id=key, parent=parents.get(key), profile=start.get("profile", "unknown"),
            status=end.get("status", "incomplete"), complete=not issues, issues=issues, elapsed=end.get("elapsed_ms"),
            steps=len(seen_steps), tools=max(0, attempts),
            tokens=known, missing=unknown, auxiliary=auxiliary, events=rows,
        ))
    return result


def render(runs):
    """Escape HTML metacharacters in embedded JSON. Text is inserted through textContent."""
    template = Path(__file__).with_name("report.html").read_text(encoding="utf8")
    data = json.dumps(runs, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
    return template.replace("__RUNS__", data)


def compare(left, right):
    """Report the first observable behavior difference without exposing tool inputs."""
    def signature(event):
        if event is None:
            return None
        data = event["details"]
        return (event["kind"], *(data.get(key) for key in
                ("model", "tool", "stage", "code", "action", "status", "input_tokens", "output_tokens")))

    for position, (a, b) in enumerate(zip_longest(left["events"], right["events"]), 1):
        if signature(a) != signature(b):
            return {"position": position, "left": signature(a), "right": signature(b)}
    return None


def public_view(events):
    """Drop free text and all extension data, preserving topology and numeric usage."""
    def opaque(value):
        return sha256(str(value).encode()).hexdigest()[:16]

    allowed = {"run_started", "run_finished", "run_resumed", "context_built", "context_rejected",
               "tool_started", "tool_completed", "tool_aborted", "tool_failed", "tool_retrying",
               "tool_rejected", "model_decided", "model_failed", "model_interrupted", "child_finished",
               "child_started", "model_dispatched", "tool_dispatched", "strategy_step", "component_error", "run_paused", "run_waiting"}
    result = []
    for event in events:
        if type(event["sequence"]) is not int or event["sequence"] < 1:
            raise ValueError("Invalid review sequence")
        data = event["details"]
        details = {k: data[k] for k in ("step", "attempt", "steps", "tool_calls", "elapsed_ms", "input_tokens",
                                      "output_tokens", "invoked") if type(data.get(k)) in (int, float, bool)}
        for k in ("parent_run_id", "child_run_id", "previous_run_id", "tool", "model", "profile"):
            if data.get(k):
                details[k] = opaque(data[k])
        summary = data.get("budget", {}).get("summary_model", {})
        if summary:
            details["budget"] = {"summary_model": {k: summary[k] for k in
                                  ("input_tokens","output_tokens","missing_usage")
                                  if type(summary.get(k)) is int and summary[k] >= 0}}
        if data.get("status") in ("completed", "failed", "cancelled", "paused", "timeout", "waiting", "needs_input"):
            details["status"] = data["status"]
        result.append({"run_id": opaque(event["run_id"]), "sequence": event["sequence"],
                       "kind": event["kind"] if event["kind"] in allowed else "other",
                       "timestamp": datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00")).isoformat(),
                       "details": details})
    return result


def totals(runs, rates=None):
    """Use supplied input/output prices per million. Never extrapolate missing prices."""
    price, unpriced = Decimal(0), 0
    by_status = defaultdict(int)
    for row in runs:
        by_status[row["status"]] += 1
        counted = set()
        for e in row["events"]:
            if e["kind"] not in ("model_decided", "model_failed", "model_interrupted"):
                continue
            data = e["details"]
            step = data.get("step", e["sequence"])
            if step in counted:
                continue
            counted.add(step)
            inputs, outputs = data.get("input_tokens"), data.get("output_tokens")
            pair = (rates or {}).get(data.get("model"))
            if not pair or not all(type(n) is int and n >= 0 for n in (inputs, outputs)):
                unpriced += 1
                continue
            cached = data.get("cached_input_tokens")
            if len(pair) == 3 and (type(cached) is not int or not 0 <= cached <= inputs):
                unpriced += 1
                continue
            cached = 0 if len(pair) != 3 else cached
            price += (Decimal(str(pair[0])) * (inputs - cached) + Decimal(str(pair[1])) * outputs
                      + Decimal(str(pair[-1])) * cached) / 1_000_000
    return {"known_main_cost": str(price), "unpriced_requests": unpriced, "statuses": dict(by_status),
            **{k: sum(r[k] for r in runs) for k in ("tokens", "steps", "tools", "missing", "auxiliary")},
            "incomplete": sum(not r["complete"] for r in runs)}


def monitor(runs, *, max_ms=None, max_failure_rate=None):
    """Aggregate terminal latency and report local threshold violations without sending alerts."""
    from math import ceil
    sample = sorted(r["elapsed"] for r in runs if type(r.get("elapsed")) in (float, int))
    p95 = sample[ceil(len(sample) * .95) - 1] if sample else None
    failed = sum(r["status"] not in ("completed","needs_input","waiting","paused") for r in runs)
    rate = failed / len(runs) if runs else None
    alerts = []
    if max_ms is not None and p95 is not None and p95 > max_ms:
        alerts.append("p95_ms")
    if max_failure_rate is not None and rate is not None and rate > max_failure_rate:
        alerts.append("failure_rate")
    return {"p95_ms": p95, "failure_rate": rate, "alerts": alerts, "runs":len(runs)}


def export_review(events, state, *, authorize):
    """Share aggregate state and numeric events only after application authorization."""
    if not callable(authorize) or authorize() is not True:
        raise PermissionError("Review export denied")
    clean = public_view(events)
    runs = summarize(clean)
    return {"schema": 1, "state": {"history_entries":len(state.history)},
            "runs": runs, "summary": totals(runs)}
