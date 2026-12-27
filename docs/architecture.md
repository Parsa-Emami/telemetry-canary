# Architecture

The CLI parses one local fixture or a marker configuration and two synthetic sink files and delegates to a deterministic project-specific evaluator. Findings are serialized as structured JSON on stdout. Exit status allows local scripts and CI to distinguish pass, findings and invalid input.

The repository uses synthetic fixtures at two boundaries. Unit tests call the evaluator, while process tests run the checked-in CLI. No product server or cloud service is required for these paths.

The offline [R07](../ROADMAP.md) adapter walks resource, scope and record arrays in file order. It scans metadata at each parent once and passes only matching marker indices to children. Sibling records remain independent. Both inputs must validate before the CLI prints any result. Collector execution and sink provenance are still unverified. Planned stack includes Go, OpenTelemetry Collector and optional Presidio. [ADR 0001](adr/0001-local-evidence.md) records the offline boundary for the proof of concept.
