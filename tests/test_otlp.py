import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from otlp import evaluate_sinks

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples" / "otlp"
CONFIG, LOGS, TRACES = [EXAMPLES / name for name in ("canaries.json", "logs.json", "traces.json")]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def cli(*args):
    result = subprocess.run([sys.executable, str(ROOT / "check.py"), CONFIG, *args],
                            text=True, capture_output=True, timeout=10)
    return result.returncode, result.stderr, json.loads(result.stdout)


class SinkTests(unittest.TestCase):
    def test_nested_attributes_and_events_only_return_positions(self):
        code, stderr, report = cli("--otlp-logs", LOGS, "--otlp-traces", TRACES)
        self.assertEqual((code, stderr), (1, ""))
        self.assertEqual(report, {"status": "findings", "counts": {"logs": 1, "traces": 1},
                                  "findings": [
            {"code": "synthetic_canary_observed", "signal": "logs", "resource": 0,
             "scope": 0, "record": 1, "canary": 0},
            {"code": "synthetic_canary_observed", "signal": "traces", "resource": 0,
             "scope": 0, "record": 0, "canary": 1},
        ]})

    def test_inherited_markers_stay_with_their_resource_and_scope(self):
        logs = read(LOGS)
        group = logs["resourceLogs"][0]
        group["resource"]["attributes"][0]["value"]["stringValue"] = "tc-test-log"
        group["scopeLogs"][0]["scope"]["name"] = "tc-test-trace"
        group["scopeLogs"].append({"logRecords": [{"body": {"stringValue": "clean"}}]})
        logs["resourceLogs"].append(read(LOGS)["resourceLogs"][0])
        result = evaluate_sinks(read(CONFIG), logs, read(TRACES))
        self.assertEqual([(f["resource"], f["scope"], f["record"], f["canary"])
                          for f in result if f["signal"] == "logs"], [
            (0, 0, 0, 0), (0, 0, 0, 1), (0, 0, 1, 0), (0, 0, 1, 1),
            (0, 1, 0, 0), (1, 0, 1, 0),
        ])
        self.assertNotIn("tc-test-", json.dumps(result))

    def test_clean_sinks_and_one_affected_sink(self):
        with tempfile.TemporaryDirectory() as folder:
            logs, traces = Path(folder) / "logs.json", Path(folder) / "traces.json"
            logs.write_text(LOGS.read_text().replace("tc-test-log", "filtered"))
            traces.write_text(TRACES.read_text().replace("tc-test-trace", "filtered"))
            self.assertEqual(cli("--otlp-logs", logs, "--otlp-traces", traces),
                             (0, "", {"status": "ok", "counts": {"logs": 0, "traces": 0}, "findings": []}))
            for log, trace, counts in [(logs, TRACES, {"logs": 0, "traces": 1}),
                                       (LOGS, traces, {"logs": 1, "traces": 0})]:
                code, stderr, report = cli("--otlp-logs", log, "--otlp-traces", trace)
                self.assertEqual((code, stderr, report["counts"]), (1, "", counts))

    def test_missing_swapped_and_mixed_sinks_are_invalid(self):
        for args in [("--otlp-logs", LOGS), ("--otlp-traces", TRACES),
                     ("--otlp-logs", TRACES, "--otlp-traces", LOGS),
                     ("--otlp-logs", LOGS, "--otlp-traces", LOGS)]:
            self.assertEqual(cli(*args), (2, "", {"status": "invalid_input", "findings": []}))
        with self.assertRaises(ValueError):
            evaluate_sinks(read(CONFIG), {**read(LOGS), **read(TRACES)}, read(TRACES))

    def test_malformed_second_sink_never_returns_partial_results_or_content(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "PRIVATE.json"
            for raw in ['{"PRIVATE":1,"PRIVATE":2}', '{"resourceSpans":[]}',
                        TRACES.read_text().replace('"tc-test-trace"', "NaN"),
                        '{"resourceSpans":[{"scopeSpans":[{"spans":[{}]}]}]}',
                        '{"resourceSpans":[{"scopeSpans":"PRIVATE"}]}', " " * 2097153]:
                path.write_text(raw)
                self.assertEqual(cli("--otlp-logs", LOGS, "--otlp-traces", path),
                                 (2, "", {"status": "invalid_input", "findings": []}))

    def test_configuration_and_output_bounds(self):
        for change in [{"schema_version": True}, {"schema_version": 2}, {"canaries": ["private"]},
                       {"canaries": ["tc-test-foo"] * 2},
                       {"canaries": [f"tc-test-{i:03}" for i in range(65)]}]:
            with self.assertRaises(ValueError):
                evaluate_sinks({**read(CONFIG), **change}, read(LOGS), read(TRACES))
        logs = read(LOGS)
        scope = logs["resourceLogs"][0]["scopeLogs"][0]
        scope["scope"]["name"] = "tc-test-log"
        scope["logRecords"] = [{"body": {"stringValue": "filtered"}}] * 10001
        with self.assertRaises(ValueError):
            evaluate_sinks(read(CONFIG), logs, read(TRACES))
