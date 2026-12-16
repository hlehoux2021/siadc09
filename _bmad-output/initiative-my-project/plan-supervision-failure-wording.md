---
title: 'Supervision failure wording: "échec / essai N/3" instead of "timeout / strike"'
type: 'chore'
ticket: ''
created: '2026-12-16'
status: 'in-progress'
baseline_revision: '2ab37a51c382a1154e38aea7693ad3084e922e70'
route: 'oneshot'
route_source: 'auto'
risk: 'low'
review: ''
review_source: ''
lenses_ran: []
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A transport error on supervision (OSError 113, no route to host, 0.65 s) is logged and notified as "Timeout supervision (strike 1/3)", and the Jeedom message says "auto-résolu" while the state is still degraded.

**Approach:** Reword to "Échec supervision, essai N/3" (log lines, DEBUG line, Jeedom message title and body), drop "auto-résolu", update tests and docs. Decisions from the user: the heart of the message is the attempt N/3; "échec", not "timeout". Rule R1 stays: INFO/WARNING/ERROR lines say "télésurveillance", never "centrale"; the Jeedom message body keeps "Centrale: addr (TRANSPORT)".

</frozen-after-approval>

## Implementation Notes

Oneshot: about 40 changed lines, textual only. Targets: `resources/siadc09d/messages.py` (SM1_TIMEOUT_* and SM1_NAK_TIMESTAMP, keep constant names), `daemon.py:2061` (DEBUG "Supervision failure: ... cause="), `error_handler.py:485-506` (title with strike_count, body), tests (`test_daemon_integration.py:647-668`, `test_sm_log_conformity.py:31`, `test_messages.py`, error_handler tests if any), docs (`logging-design.md`, `error-handler-design.md`, `supervision-design.md`).

Decisions while implementing: (1) the Jeedom title stays constant per error type ("siaDC09 — Échec supervision", NAK: "… (trame refusée)") because the notification queue dedups on it (error-handler-design.md); the essai N/3 is in the body. (2) SM1_RECOVERED says "échec(s)" instead of "timeout(s)". (3) SM1_NAK_TIMESTAMP also moved to "essai N/3". (4) SM1_DUH and SM1_NAK_BAD still say "strike" (out of scope). Verification: 2268 tests pass; 6 failures (test_connection_test_async x4, update_info_commands x2) fail identically on the baseline commit. The quick review lens was not run as a subagent; the diff was checked by grep for leftover old wording.

## Plan Change Log

## Review Triage Log

Review: not run (see Implementation Notes).

## Verification

**Commands:**
- `python3 -m pytest tests/level1/ tests/level2/ tests/level2_5/` -- expected: all pass
- `python3 -m pylint resources/siadc09d/` -- expected: no new warning
- `grep -rn "Timeout supervision\|auto-résolu" resources tests internal-docs/design` -- expected: no match
