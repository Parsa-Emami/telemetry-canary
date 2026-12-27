import argparse
import json
from pathlib import Path

from engine import evaluate
from otlp import evaluate_sinks


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def reject_constant(_):
    raise ValueError("expected a JSON number")


def read_object(path):
    if path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("fixture exceeds size limit")
    data = json.loads(path.read_text(encoding="utf-8"),
                      object_pairs_hook=unique_object, parse_constant=reject_constant)
    if not isinstance(data, dict):
        raise ValueError("fixture must be a JSON object")
    return data


def main():
    parser = argparse.ArgumentParser(description="Check exported logs and traces for synthetic privacy canaries.")
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--otlp-logs", type=Path, help="synthetic resourceLogs JSON file")
    parser.add_argument("--otlp-traces", type=Path, help="synthetic resourceSpans JSON file")
    options = parser.parse_args()
    try:
        data = read_object(options.fixture)
        extra = {}
        if options.otlp_logs or options.otlp_traces:
            if not options.otlp_logs or not options.otlp_traces:
                raise ValueError("both sink files are required")
            findings = evaluate_sinks(data, read_object(options.otlp_logs), read_object(options.otlp_traces))
            extra["counts"] = {signal: sum(f["signal"] == signal for f in findings)
                               for signal in ("logs", "traces")}
        else:
            findings = evaluate(data, options.fixture)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        print(json.dumps({"status": "invalid_input", "findings": []}))
        return 2
    status = "findings" if findings else "ok"
    print(json.dumps({"status": status, "findings": findings, **extra}, sort_keys=True))
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
