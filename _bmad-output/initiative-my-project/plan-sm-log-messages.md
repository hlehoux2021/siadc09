---
title: 'SM1/SM2 log messages: French, one line per transition, correct levels'
type: 'refactor'
ticket: ''
created: '2026-12-15'
status: 'built'
baseline_revision: 'caf0157ed21d55b5874d723298d9df4d6a4d1c82'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context:
  - '{project-root}/.cleanup/sm-log-messages.md'
  - '{project-root}/.cleanup/sm-log-plan.md'
  - '{project-root}/internal-docs/design/logging-design.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** SM1/SM2 INFO/WARNING/ERROR lines are partly English, say "centrale", bypass the `_log_sm1_supervision()`/`_log_sm2_event()` helpers, and some levels are wrong (strike 3 logs ERROR on every cycle, two lines on recovery, ERROR on a retried transport error, SM2 `event_received` and `SM2_IDLE` never emitted).

**Approach:** Apply the validated message table `.cleanup/sm-log-messages.md` (lines 1-41): `messages.py` holds every French text, all SM1/SM2 INFO/WARNING/ERROR lines go through the two helpers, causes go to English DEBUG, then align tests and docs.

## Boundaries & Constraints

**Always:** INFO/WARNING/ERROR in French with "télésurveillance"; DEBUG in English `KEY: field=val`; one INFO line per SM1 transition (ADR message when it exists, else generic line with French state labels); ring buffer level equals logger level; a retried transport error is a WARNING, a lost state or impossible send is an ERROR; strike 3 is ERROR once (`t3_just_fired`), then WARNING `SM1_STILL_ABSENT`; TCP probe failures WARNING, ERROR only on abandon.

**Never:** touch widget `event_label`s, wizard/PHP notifications, `docs/fr_FR`, or any "centrale" outside logging; commit; change IPC payloads; migrate the persisted ring buffer.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| First ACK | INITIALIZING → HEALTHY | one INFO `SM1_CONNECTED` | none |
| Recovery | strike 2 → ACK | one INFO `SM1_RECOVERED` (no generic line) | none |
| Strike 3 repeated | UDP no answer, cycles 3, 4, 5 | ERROR `SM1_LOST` once, then WARNING `SM1_STILL_ABSENT` | ring buffer same levels |
| Transport error | send raises OSError, strike 1 | DEBUG cause + one WARNING strike line "erreur réseau" | no ERROR line |
| Frame not built | encode raises | ERROR French, nothing sent | no retry |
| Alarm received / confirmed | alarm accepted, ACK | INFO `SM2_EVENT_RECEIVED` then INFO `SM2_CONFIRMED` | none |
| Retries exhausted | all attempts fail | ERROR `SM2_FAILED` with real attempt count | cause in DEBUG |
| Media refused | alarm sent, media rejected | WARNING French | none |

</frozen-after-approval>

## Code Map

- `resources/siadc09d/messages.py` -- French constants (l.34-87, 101-126); to rewrite: "centrale", `SM1_STATE_CHANGE` (French labels `SM1_*_FR`), `SM2_CONFIRMED`, `SM1_TCP_RECONNECT_FAIL_1`; add constants for table rows 7, 16-21, 22-27, 38, 39; drop unused ones at the end.
- `resources/siadc09d/daemon.py` -- `_log_sm1_supervision` (l.1878, events ack/timeout/nak_timestamp/nak_bad/duh; add new events), `_set_sm1_state` (l.1051), `_refresh_sm1_on_ack` (l.1550), `_update_sm1_from_strike` (l.1267, returns `t3_just_fired`), supervision send (l.1470-1510), NAK re-send (l.1378-1382), TCP drop/reconnect (l.1782-1864), RP send (l.2599-2622), `_log_sm2_event` (l.2641), `_send_with_retry` (l.2315), media refused (l.2474), frame build errors (l.2513, 2545), start/stop (l.3288-3392), key rejected (l.576, 1340).
- `internal-docs/design/logging-design.md`, `logging-developer-guide.md`, `design/debug-ui-design.md` (l.59), `design/supervision-design.md` -- docs to align.
- Reuse: existing helper structure and `message_trace` callbacks; do not change them. Do not change `ring_buffer.py`.

## Tasks & Acceptance

**Execution:**
- [ ] `resources/siadc09d/messages.py` -- French texts, new constants, remove dead ones -- single source of text
- [ ] `resources/siadc09d/daemon.py` -- route all SM1/SM2 lines through the helpers; strike-3 rule; one line per transition; transport-error fusion; emit `event_received` and `SM2_IDLE`; real attempt count in `SM2_FAILED`; DEBUG for `_send_with_retry` cause -- table lines 1-41
- [ ] `tests/level2/test_sm1_log_levels.py`, `test_sm2_extended_coverage.py`, `test_supervision_loop_integration.py` (l.1634-1647), `test_sm2_frame_building.py` (l.415), `test_daemon_integration.py` (l.647) -- update texts and add the I/O matrix cases
- [ ] `tests/level2/test_sm_log_conformity.py` (new) -- helper INFO/WARNING/ERROR texts contain no "centrale" and no English marker
- [ ] `internal-docs/design/logging-design.md`, `logging-developer-guide.md`, `design/debug-ui-design.md`, `design/supervision-design.md`, `CHANGELOG` -- align docs, one short non-detailed changelog line

**Acceptance Criteria:**
- Given strike stays at 3 over several cycles, when supervision keeps timing out, then exactly one ERROR is logged and later cycles log WARNING.
- Given a recovery after strikes, when the ACK arrives, then exactly one INFO line is logged for the transition.
- Given any INFO/WARNING/ERROR emitted by SM1/SM2, then it is French, free of "centrale", and the ring buffer entry has the same level.
- Given the full suite, then only the 6 known baseline failures remain and pylint reports no E-level message.

## Implementation Notes

## Plan Change Log

## Review Triage Log

Pass 1 (quick): 14 findings. Verdicts: medium x3 (patch), low x5 (patch), false x1, low rejected x3, defer x1, plan conflict x1.

| Verdict | Route | Finding and evidence |
|---|---|---|
| medium | patch | `event_received` sent a message_trace with a stale `request_hex` -- fixed, no trace for that transition |
| medium | patch | SM2_RETRY / SM2_NAK_RETRY used `MAX_RETRY_DEFAULT` -- fixed, `max_retries` from the context |
| medium | patch | frame-build error logged two ERROR lines -- fixed with a `frame_not_built` flag |
| low | patch | logger mocked in two tests, vacuous TCP assertion, missing matrix tests, import order, docs rows (CRITIQUE prefix, SM2_NAK_RETRY, SM2_IDLE, SM2_MEDIA_REFUSED, RP encode error) -- all fixed |
| false | none | stale "(0/3)" previous label: DEGRADED always has strike > 0, so the dedicated line is used |
| low | rejected | transport error at strike 3 shows no network wording (cause in DEBUG, as designed); `Literal \| str` typing; `SM2_TIMESTAMP_HEAL` unused (test pins it) |
| low | defer | English internal error lines and on_stop warnings -- recorded in deferred-work.md |
| none | note | changelog sits in `docs/fr_FR/changelog.md` while the plan's Never list names docs/fr_FR: plan contradiction, one line kept |

Verification after patches: 12 targeted test files, 304 passed, 1 failed (known baseline `test_update_info_commands_full_payload_healthy`); pylint on daemon.py: no E-level message.

## Design Notes

Strike 3 inside `_log_sm1_supervision`: `strike < 3` → WARNING `SM1_TIMEOUT_WARNING`; `strike == 3 and t3_fired` → ERROR `SM1_LOST`; else WARNING `SM1_STILL_ABSENT`. `t3_fired` is already in `SM1TimeoutLogCtx`.

## Verification

**Commands:**
- `python3 -m pytest tests/level1/ tests/level2/ tests/level2_5/` -- expected: only the 6 baseline failures (4 `test_send_raw_once_*`, `test_update_info_commands_full_payload_healthy`, `test_update_info_commands_emits_info_update`)
- `python3 -m pylint resources/siadc09d/` -- expected: no E-level message
