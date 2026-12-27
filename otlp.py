"""Read the structural subset used by the synthetic OTLP JSON sink fixtures."""
from engine import strings, validate_markers


def objects(container, field):
    items = container.get(field)
    if not isinstance(items, list) or not items or any(not isinstance(i, dict) or not i for i in items):
        raise ValueError("expected a nonempty array of objects")
    return items


def matches(markers, item, children=None):
    # Scan shared resource and scope metadata once, without attributing sibling hits.
    metadata = {k: v for k, v in item.items() if k != children}
    values = tuple(strings(metadata))
    return {i for i, marker in enumerate(markers) if any(marker in text for text in values)}


def evaluate_sinks(config, logs, traces):
    if (set(config) != {"schema_version", "canaries"} or type(config["schema_version"]) is not int
            or config["schema_version"] != 1):
        raise ValueError("expected a version 1 marker configuration")
    markers = config["canaries"]
    validate_markers(markers)
    if len(markers) > 64 or len(set(markers)) != len(markers):
        raise ValueError("expected at most 64 distinct canaries")

    findings = []
    for signal, data, resources, scopes, records in (
        ("logs", logs, "resourceLogs", "scopeLogs", "logRecords"),
        ("traces", traces, "resourceSpans", "scopeSpans", "spans"),
    ):
        if set(data) != {resources}:
            raise ValueError("wrong sink envelope")
        for r, resource in enumerate(objects(data, resources)):
            shared = matches(markers, resource, scopes)
            for s, scope in enumerate(objects(resource, scopes)):
                inherited = shared | matches(markers, scope, records)
                for i, record in enumerate(objects(scope, records)):
                    positions = inherited | matches(markers, record)
                    if len(findings) + len(positions) > 10_000:
                        raise ValueError("too many findings")
                    for marker in sorted(positions):
                        findings.append({"code": "synthetic_canary_observed", "signal": signal,
                                         "resource": r, "scope": s, "record": i, "canary": marker})
    return findings
