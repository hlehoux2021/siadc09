---
title: 'RP cyclic test: short retry after a failed send'
type: 'bugfix'
ticket: ''
created: '2026-12-17'
status: 'built'
baseline_revision: 'ac76a33acdb7960f2cb26d6da82b7a15b4123f1d'
route: 'oneshot'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `_send_rp` makes one attempt per cycle and the next attempt is the next cycle (story 17-3, plan change log 2026-10-18). With `rp_interval` of 2 h, one transient TCP failure (observed 2026-12-17 07:33, connect timeout) leaves the monitoring station without an RP for 2 h; the station tolerates a few minutes.

**Approach:** When the CSR received nothing (timeout, transport error, TCP drop), `_rp_loop` sleeps `min(rp_interval_s, RP_RETRY_DELAY_S)` instead of `rp_interval_s`. Any other outcome keeps `rp_interval_s`.

## Decisions (Herve, 2026-12-17)

- Retry delay: `RP_RETRY_DELAY_S = 60.0`, a named constant, counted from the end of the failed exchange like the normal period.
- Short retry only when the CSR received nothing: timeout, `SIATransportError`, `tcp_drop`. ACK, NAK (after its existing immediate re-sends with corrected timestamp) and DUH keep `rp_interval_s`.
- Each failed RP still counts one SM1 strike (T1 at 1, T3 and reconnect at 3). No in-cycle retry loop and no queue blocking (decision 2026-10-18 kept).
- A retry RP enqueued while SM1 is `TCP_RECONNECTING` waits in the queue (consumer gate) and is sent when the reconnect succeeds; on `NO_NETWORK` the daemon stops and the restart enqueues a first RP. No change there.
- An encode or encryption-key error never schedules a short retry.

</frozen-after-approval>

## Code Map

- `resources/siadc09d/daemon.py:349` -- `RP_SEND_TIMEOUT_S`; add `RP_RETRY_DELAY_S` beside it.
- `resources/siadc09d/daemon.py:637` -- `_rp_exchange_done` init; add `_rp_retry_pending: bool = False` in `__init__`.
- `resources/siadc09d/daemon.py:2691-2775` -- `_send_rp`: reset the flag at entry; set it on the `except (TimeoutError, SIATransportError)` branch, on `status == "timeout"` and on `status == "tcp_drop"`.
- `resources/siadc09d/daemon.py:3177-3194` -- `_rp_loop`: sleep `min(interval, RP_RETRY_DELAY_S)` when the flag is set.
- `tests/level2/test_rp_cyclic_test.py:277` -- existing loop test (expects `sleep:60.0` with interval 60, still valid); add tests next to it.
- Do not change: `_handle_supervision_*`, the queue consumer gate, supervision loop.
- Update the docstrings of `_send_rp` and `_rp_loop`, and the "No in-cycle retry" row in `internal-docs/design/supervision-design.md:43` (mention the short next-cycle delay).

## Tasks & Acceptance

**Execution:**
- [ ] `resources/siadc09d/daemon.py` -- constant, flag, `_send_rp` and `_rp_loop` changes, docstrings -- the fix
- [ ] `tests/level2/test_rp_cyclic_test.py` -- tests below -- cover the matrix
- [ ] `internal-docs/design/supervision-design.md` -- amend row 43 -- keep design doc true

**Tests (with `rp_interval_s` = 7200):**
- timeout, transport error, tcp_drop → next sleep is 60.0
- ACK, NAK on every re-send, DUH → next sleep is 7200.0
- timeout then ACK → 60.0 then 7200.0 (flag cleared)
- interval 60 or less than 60 → `min` keeps the interval
- encode error and bad key → 7200.0

**Acceptance Criteria:**
- Given `rp_interval` 2 h and a RP connect timeout, when the exchange ends, then the next RP is enqueued 60 s later and SM1 holds one strike.
- Given that retry is ACKed, when the exchange ends, then the following RP waits `rp_interval_s` and the strike counter is 0.

## Implementation Notes

Oneshot: about 25 lines in one file plus tests, single behaviour.

Files: `daemon.py` (constant, flag, `_send_rp`, `_rp_loop`, docstrings), `tests/level2/test_rp_cyclic_test.py` (6 parametrized cases + 2 tests), `supervision-design.md:193` (the plan's "row 43" is in the story 17-3 plan, a history file, left as is).
Dropped the "interval below 60 s" test: `rp_interval_s` is bounded to 60-86400, so `min()` is only a guard.
`-m daemon`: 7 failures, identical without this change (connection_test_async x4, update_info_commands x2, e2e retry exhaustion).

## Plan Change Log

## Review Triage Log

- medium, patched: `_send_rp` docstring opening still said "next cycle is the retry" -- reworded; design doc row 193 amended.
- low, rejected: flag stale when an RP is dropped on `NO_NETWORK` -- the daemon stops in that state and restarts with a fresh flag.
- low, rejected: flag left by a cancelled `_send_rp` -- reset at entry of the next call.
- low, rejected: extra test variants (second sleep delay, encode error, strike count after retry ACK) -- covered by the flag tests and existing strike tests.
- false: "line too long" in `_rp_loop` -- split anyway; the file already carries many 100+ lines.

## Verification

**Commands:**
- `python3 -m pytest tests/level2/test_rp_cyclic_test.py tests/level2/test_sm_log_conformity.py` -- expected: pass
- `python3 -m pytest tests/ -m daemon` -- expected: pass
- `python3 -m pylint resources/siadc09d/` -- expected: no new message
