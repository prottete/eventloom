![Two synthetic account timelines with denied and accepted events](overview.svg)

# Eventloom

[![Tests](https://github.com/prottete/eventloom/actions/workflows/test.yml/badge.svg)](https://github.com/prottete/eventloom/actions/workflows/test.yml)  ·  **Python 3.12+**  ·  [Project collection](https://github.com/prottete)

Reconstruct sign-in activity from a local JSON Lines export. The report separates repeated denials from denials followed by an acceptance, even when events arrive out of order.

## Reproduce the timeline

Python 3.12+, standard library only.

```sh
python eventloom.py example.jsonl
python eventloom.py example.jsonl --window 299
python -m unittest -v
```

The [synthetic export](example.jsonl) contains eight rows, including a duplicate and a timestamp with a different UTC offset. Seven distinct events remain after normalization.

| Account in illustration | Timeline in UTC | Default result |
| --- | --- | --- |
| A | Denied at 09:00, 09:01 and 09:04, accepted at 09:05 | High priority for review |
| B | Denied at 09:02, 09:03 and 09:07 | Medium priority for review |

The rolling window includes both endpoints. At 299 seconds, the second account drops out. See [a sample report](findings.json). IDs and aliases vary across runs.

## Input and privacy

Each line is a JSON object with a unique event ID, an offset-aware timestamp, an account label and one of two outcomes.

```json
{"id":"row-1","at":"2026-01-01T09:00:00Z","account":"lab-blue","outcome":"denied"}
```

Use only logs you are authorized to review. Keep raw exports and key files outside the repository. The CLI uses a fresh random key per run and truncated HMAC-SHA256 tags. To correlate reports across runs, provide the same private random file of at least 16 bytes with `--key-file`. A 32-byte random file is a practical choice.

Reports retain timestamps and linkable aliases. Treat them as sensitive. The source files remain unchanged. No network service is contacted.

## Detection model

The parser normalizes to UTC and orders equal timestamps by event ID. Conflicting records with the same ID stop the entire run. Per-account queues retain recent denials. The first threshold crossing opens one case. An acceptance upgrades an active case and clears that account's queue. An expired threshold closes the case without escalation.

The algorithm uses an in-memory sort and targets bounded exports. A successful sign-in after retries can be legitimate. Every finding needs human review. The output can be combined with [KernelScope](https://github.com/prottete/kernelscope) findings in [RelayCrew](https://github.com/prottete/relaycrew).

## Design reference

[GoAccess](https://github.com/allinurl/goaccess) inspired the idea of making local log activity easy to inspect. Eventloom focuses on one rolling-window question and a small JSON report.
