# CLI contract

Run `python3 check.py <fixture.json>` from the repository or pass the absolute path to `check.py`. Inputs are UTF-8 JSON objects up to 2 MiB. The [passing fixture](../examples/pass.json) and [finding fixture](../examples/finding.json) define the current project inputs. This is a pre-1.0 interface.

| Exit | JSON status | Meaning |
| --- | --- | --- |
| 0 | ok | No findings |
| 1 | findings | One or more observations need review |
| 2 | invalid_input | Input could not be evaluated |

The output contains a `findings` array. The negative fixture demonstrates `synthetic_canary_observed`.

The input must be JSON. Bare `NaN`, `Infinity` and `-Infinity` tokens are invalid, even inside nested attributes. Quoted strings are still scanned. Reports identify matches by signal, record and marker position without returning the original values.

Run `python3 scripts/benchmark.py` for 100 measured evaluator invocations against the checked-in negative fixture after one warm-up. Results are machine-specific. See R12 before comparing performance across systems.

## Synthetic OTLP JSON files

Use the [version 1 marker configuration](../examples/otlp/canaries.json) with both file options.

```sh
python3 check.py examples/otlp/canaries.json --otlp-logs examples/otlp/logs.json --otlp-traces examples/otlp/traces.json
```

Each local UTF-8 JSON object has a 2 MiB limit. Supply one to 64 distinct synthetic markers using the existing `tc-test-` format. The two examples contain original synthetic data under the repository license.

| Signal | Required nonempty arrays | Example position as resource, scope, record, canary |
| --- | --- | --- |
| Logs | `resourceLogs` → `scopeLogs` → `logRecords` | 0, 0, 1, 0 |
| Traces | `resourceSpans` → `scopeSpans` → `spans` | 0, 0, 0, 1 |

Each sink must contain only its expected root field. Array entries must be nonempty objects. The adapter checks this structure and recursively scans string keys and values, including nested attributes and span events. It does not implement full OTLP schema validation, decode binary data or parse multi-document streams.

Positions are zero-based within each parent. A resource or scope marker applies to all its descendants. Repeated matches of one marker in the same record count once. The report lists log positions before trace positions and uses configured marker order. `counts` gives the number of findings per signal. Missing, swapped or invalid files and results above 10,000 findings return exit 2 with an empty findings array. Input values and filenames stay out of the JSON report.

These local checks use synthetic fixtures only. A clean report says nothing about delivery completeness or a running Collector's filtering behavior.
