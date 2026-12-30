"""Offline pure-function classifier: cold start or real crash loop?

Evidence in, verdict out. No I/O, no network, no clock, no process access.

Background (abstracted): a watchdog watches several services on a VM.
When the VM itself is replaced, every service restarts at once and then
health converges -- that is a cold start, not five simultaneous crashes.
A watchdog that only counts restarts misreports it as a crash loop.
This shell encodes the distinguishing evidence as a pure function:

- boot identity changed + at least half the services restarted together
  + health converged  -> cold start (example thresholds)
- boot identity unchanged + repeated non-zero exits concentrated in a
  minority of services -> crash loop (example threshold: 3 exits)
- anything else with valid evidence -> ambiguous, never guessed

Iron rules: missing, malformed, or unknown-field evidence never yields
a confirmed verdict; unknown field names are never echoed back; ints
must be exact ``int`` (``bool`` is not an int); booleans exact ``bool``.
"""

VERDICTS = (
    "insufficient_evidence",
    "cold_start_confirmed",
    "crash_loop_confirmed",
    "ambiguous_restart",
)

FLAG_ORDER = (
    "boot_changed",
    "majority_restarted",
    "health_converged",
    "repeated_crash_exits",
    "misreported_as_crash_loop",
    "misreported_as_cold_start",
    "unknown_field",
    "invalid_evidence",
)

_FIELDS = (
    "boot_id_changed",
    "services_restarted",
    "services_total",
    "health_converged",
    "crash_exit_codes",
    "window_minutes",
    "reported_as",
)
_REPORTED = ("cold_start", "crash_loop", "unknown")
_CRASH_EXIT_THRESHOLD = 3   # example only
_MAX_SERVICES = 10000       # example sanity cap
_MAX_WINDOW_MINUTES = 10080  # example: one week
_MAX_EXIT_CODES = 10000     # example sanity cap


def _result(verdict, flags, reasons):
    return {
        "verdict": verdict,
        "flags": [f for f in FLAG_ORDER if f in flags],
        "reasons": reasons,
    }


def _insufficient(flags, reason):
    return _result("insufficient_evidence", flags | {"invalid_evidence"}, [reason])


def _is_exact_int(value):
    return type(value) is int


def classify_restart(evidence):
    """Classify one recorded restart episode from evidence alone."""
    if type(evidence) is not dict:
        return _insufficient(set(), "evidence must be a dict")
    flags = set()
    if set(evidence) - set(_FIELDS):
        flags.add("unknown_field")
        return _insufficient(flags, "evidence carries unknown fields")
    if set(_FIELDS) - set(evidence):
        return _insufficient(flags, "evidence is missing required fields")

    boot = evidence["boot_id_changed"]
    restarted = evidence["services_restarted"]
    total = evidence["services_total"]
    converged = evidence["health_converged"]
    codes = evidence["crash_exit_codes"]
    window = evidence["window_minutes"]
    reported = evidence["reported_as"]

    if type(boot) is not bool or type(converged) is not bool:
        return _insufficient(flags, "boot_id_changed/health_converged must be bool")
    if not (_is_exact_int(restarted) and _is_exact_int(total)
            and _is_exact_int(window)):
        return _insufficient(flags, "counts and window must be exact ints")
    if not (1 <= total <= _MAX_SERVICES and 0 <= restarted <= total):
        return _insufficient(flags, "service counts out of range")
    if not (1 <= window <= _MAX_WINDOW_MINUTES):
        return _insufficient(flags, "window_minutes out of range")
    if type(codes) is not list or len(codes) > _MAX_EXIT_CODES:
        return _insufficient(flags, "crash_exit_codes must be a bounded list")
    if any(not _is_exact_int(c) or c == 0 or not (-64 <= c <= 255)
           for c in codes):
        return _insufficient(flags, "crash exit codes must be non-zero ints")
    if type(reported) is not str or reported not in _REPORTED:
        return _insufficient(flags, "reported_as is not a known label")

    majority = restarted * 2 >= total
    repeated = len(codes) >= _CRASH_EXIT_THRESHOLD
    if boot:
        flags.add("boot_changed")
    if majority:
        flags.add("majority_restarted")
    if converged:
        flags.add("health_converged")
    if repeated:
        flags.add("repeated_crash_exits")

    if boot and majority and converged:
        verdict = "cold_start_confirmed"
        reasons = ["boot changed, majority restarted together, health converged"]
    elif not boot and repeated and not majority:
        verdict = "crash_loop_confirmed"
        reasons = ["same boot, repeated non-zero exits, minority restarted"]
    else:
        verdict = "ambiguous_restart"
        reasons = ["evidence does not match either confirmed pattern"]

    if verdict == "cold_start_confirmed" and reported == "crash_loop":
        flags.add("misreported_as_crash_loop")
        reasons.append("episode was reported as a crash loop")
    if verdict == "crash_loop_confirmed" and reported == "cold_start":
        flags.add("misreported_as_cold_start")
        reasons.append("episode was reported as a cold start")
    return _result(verdict, flags, reasons)
