# cold-start-restart-classifier

Offline, pure-function classification of **recorded** restart episodes.
It answers one question: *was that burst of restarts a machine cold
start, or a real crash loop?*

> This project does **not** watch processes, read logs, or touch the
> network. It judges evidence a watchdog already recorded, so a
> misclassification can be caught in review, CI, or a post-mortem.

## Why

When a VM is replaced, every service on it restarts at once and then
health converges. A watchdog that only counts restarts reports "five
services keep crashing" -- and someone gets paged for a healthy cold
start. The distinguishing evidence is the combination, not any single
signal: boot identity changed, at least half the services restarted
together, and health converged afterwards.

## Verdicts (example thresholds)

| Verdict | Meaning |
|---|---|
| `cold_start_confirmed` | Boot changed + majority restarted together + health converged. |
| `crash_loop_confirmed` | Same boot + repeated non-zero exits (example: 3+) concentrated in a minority of services. |
| `ambiguous_restart` | Valid evidence matching neither pattern. Never guessed. |
| `insufficient_evidence` | Missing, malformed, or unknown-field evidence. Never a pass. |

Flags additionally mark `misreported_as_crash_loop` /
`misreported_as_cold_start` when the recorded label disagrees with the
evidence. All numbers are examples; see `config.example.yaml`.

## Iron rules

- Missing, malformed, or unknown-field evidence is **never** confirmed.
- Unknown field names are never echoed back in reasons or errors.
- `bool` is not an `int`, and `1` is not a `bool`.

## Usage (shell)

```python
from cold_start_restart import classify_restart

result = classify_restart({
    "boot_id_changed": True,        # example
    "services_restarted": 5,        # example
    "services_total": 5,            # example
    "health_converged": True,       # example
    "crash_exit_codes": [],         # example
    "window_minutes": 15,           # example
    "reported_as": "crash_loop",    # example: the misreport
})
# -> verdict cold_start_confirmed, flag misreported_as_crash_loop
```

Run tests: `python3 -m unittest discover -s tests -v`

## Scope

Shell project: interface, evidence shape, verdict policy, and tests.
No real hostnames, addresses, accounts, or deployment data.
MIT licensed.
