---
title: '18.16 — Manual alarm event as the single media source, one entry per trip'
type: 'feature'
ticket: '16'
created: '2026-11-27'
status: 'built'
baseline_revision: 'b49b39cce59ac97503535a85193ad3161cc04f7c'
route: 'full'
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

**Problem:** The prefetch polls Frigate for 25 s, ranks events and upgrades the result, and PHP keeps one cache entry per camera guarded by `run_id`/rank and a placeholder; a repeated trip overwrites the first trip's entry, so its BA sends no media.

**Approach:** At the trip the daemon creates one manual `alarm` event (20 s) and sends one `prefetch_result` with its id; PHP appends it to the queue of its zone; each BA/FA/PA takes the oldest entry of its zone within 120 s; disarm empties the queues. Snapshot, `[V]` clip and photo series all come from that event.

**Decisions (user, 2026-11-27, at planning):** keep the full plan, no split. Only `disarm` empties the queues (`arm` and `alarmReset` do not; leftovers expire after 120 s). Queues are keyed by zone, one Jeedom cache key per zone (`siaDC09_prefetch_<eqLogic id>_<md5 of the normalized zone_name>`), not by camera and not in the shared `sia_prefetch_cache` attribute: two zones on one camera never exchange events, and simultaneous results of two zones never overwrite each other. `prefetchEvent` carries the zone, the daemon echoes it in `prefetch_result`.

## Boundaries & Constraints

**Always:** the SIA frame is queued before any upload work; a new trip never stops an upload in progress; the series starts at the event row's `start_time` (never an assumed 10 s); WARNING when `start_time` is not 10 s (±1 s) before the creation epoch taken from the create response (never parsed from the event id), the message naming the setting to fix (Frigate record pre-capture of X s instead of 10 s, to set on the camera); the 18.5 clip retries and the refused-frame retry stay.

**Never:** no event query or polling at the prefetch; no rank, `run_id`, placeholder or clip-ready upgrade left in code, payloads or schema; no handling of Frigate slowness, concurrency or FTP delays; no change to 18.17 scope (no frame store).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Trip, photo on over FTPS, camera has a person event | prefetchEvent | one create (label `alarm`, duration 20), no event query, one `prefetch_result` | none |
| Create refused | Frigate 4xx/5xx | `found=false`, nothing queued; BA sends no media as today | WARNING (existing) |
| BA after one trip | queue [e1] | snapshot, `[V]` and series from e1; 30 frames 0001.. from e1 `start_time`; queue empty | none |
| Two trips, one zone, before BAs | queue [e1, e2] | BA1 → e1, BA2 → e2 | none |
| Second trip before first result arrives | queue [] at BA1 | BA1 takes nothing only if no result yet; never a placeholder | existing "no event" warning |
| Two zones | one queue per zone | two uploads, each its own frames | none |
| Two zones on one camera | two trips, two queues | each BA takes its own zone's event | none |
| Result without zone, or zone unknown | malformed `prefetch_result` | nothing queued | WARNING |
| Entry older than 120 s | queue [old] | pruned, not used | none |
| Disarm | any queues | all queues of the equipment emptied; uploads in progress continue | none |
| Pre-capture 5 s | `start_time` = creation − 5 | series from real `start_time`; WARNING | WARNING |

</frozen-after-approval>

## Code Map

- `resources/siadc09d/frigate_prefetch.py` -- delete `PREFETCH_AFTER_BUFFER_S`, `PREFETCH_MAX_WAIT_S`, `PREFETCH_POLL_INTERVAL_S` (:43-49), `MANUAL_EVENT_API_TYPE`, `EVENTS_QUERY_LIMIT`, `_PERSON_LABEL`, `RANK_*` (:64-92), `_is_real_candidate`, `_query_candidate_events`, `_best_candidate`, `_check_clip_ready`, `_maybe_upgrade_clip` (:555-664, :722-747), `replace` import. `MANUAL_EVENT_DURATION_S` 30→20 (:61). `PrefetchResult` (:97) drops `rank`, `clip_found`. `_create_forced_capture` (:690) loses deadline/rank. `prefetch_alarm_media` (:750) = create then one `on_result`. Add the WARNING in `fetch_event_frames` (:251) after `fetch_event_info`, comparing `start_time` with the creation epoch of the create response (carried from `create_manual_event`). Keep `_create_manual_event`, `_post_json`, `_run_with_deadline_timeout`, fetch_* functions, series constants.
- `resources/siadc09d/daemon.py` -- `prefetchEvent` in `on_message` (:3048-3081) stops requiring `run_id`, requires `zone`; `_run_prefetch` (:3193-3238) sends `{type, camera_eqlogic_id, zone, found, event_id}`; IPC TypedDict (:330-352). `ftps_upload` path (:3154-3189), `_run_ftps_upload`, `_upload_series` unchanged.
- `core/class/siaDC09Cmd.class.php` -- `prefetchEvent` (:46-110): add `zone` (the zone entry's `zone_name`) to the payload; drop `run_id` (:101), `_writePrefetchPlaceholder` (:525-549), `PREFETCH_RANK_NONE` (:35). `_readPrefetchCacheEntry` (:489) becomes take-oldest-and-remove from the zone's queue, called once at :133 for BA/FA/PA (zone from `$_options['title']`, entry via `_findZoneEntry` :768, which matches `zone_name` lower-cased and trimmed). Resolvers (:251, :564, :637) read `event_id`/`ts` only; drop the `clip_found` check and their self-read fallback. `disarm` (:186) deletes the queue key of every zone in `_getZoneMapping()`. One shared helper builds the queue key from the normalized `zone_name`. Keep `PREFETCH_CACHE_TTL = 120` (:27), `_resolvePrefetchTarget`.
- `core/class/siaDC09.class.php` -- `_handlePrefetchResult` (:1101-1151) appends `{event_id, ts}` to the zone's queue when `found`, pruning expired entries; stops reading/writing `sia_prefetch_cache`; delete `_prefetchResultShouldReplace` (:1163-1180) and rank constants (:96-101). Dispatch at :1000 unchanged.
- Tests (pytest; PHP run via subprocess `php`): delete `tests/level1/test_frigate_prefetch_cache_replace.py`; rewrite rank/poll/upgrade tests in `tests/level1/test_frigate_prefetch.py` (:55-693, keep :644, :710-811), `tests/level2/test_frigate_prefetch_dispatch.py` (:97, :136, :163, :191), `tests/level1/test_frigate_prefetch_trigger.py` (run_id, placeholder), `tests/level1/test_php_eqlogic_stub.py` (:948-1007), `tests/level1/test_frigate_snapshot_resolution.py` (:182-193, :443-453, :801-877), `tests/level1/test_ftps_photo_burst.py` (:240-272; rename stale "three_per_second" :103), `tests/level2_5/test_callback_schema.py` (:492, drop :568, :584), `tests/fixtures/ipc_schema.py` (:39-41).
- Docs: `internal-docs/design/daemon-design.md` (new 18.16 section after :1487), superseding Amendment to ADR-17 in `_bmad-output/initiative-my-project/architecture-my-project/architecture-my-project.md` (:517; append, never edit Amendment 4), `docs/fr_FR/media-ftps.md` + Frigate media user doc (prerequisites: continuous recording 1-2 min, pre-capture 10 s, trigger delay ≥ 30 s), `docs/fr_FR/changelog.md`.

## Tasks & Acceptance

**Execution:**
- [ ] Spike first, before any rewrite: on test-frigate (pre-capture set to 10 s), two manual `alarm` events within 20 s on one camera give two events, each with its own clip -- confirms Q10 (source reading only so far)
- [ ] `resources/siadc09d/frigate_prefetch.py` -- single create, 20 s, delete search/rank/upgrade, start_time WARNING -- single source
- [ ] `resources/siadc09d/daemon.py` -- one `prefetch_result` without run_id/rank -- matches PHP
- [ ] `core/class/siaDC09.class.php` -- queue append with TTL prune; delete replace rule -- one entry per trip
- [ ] `core/class/siaDC09Cmd.class.php` -- no run_id/placeholder; take-oldest at BA; disarm empties -- pairing by order
- [ ] tests listed in Code Map -- delete replaced, cover every matrix row
- [ ] docs listed in Code Map -- prerequisites, design, ADR amendment, changelog

**Acceptance Criteria:**
- Given URL transport, when the BA fires, then `[U]` and `[V]` use the same manual event id.
- Given a trip during an upload in progress, when its result arrives, then the running upload completes unchanged.
- Given a BA took its entry, when a later trip fires, then the queue holds only the new entry.

## Implementation Notes

House rules: `.claude/rules/python-style.md`, `.claude/rules/testing.md`, the php-style rule, `CLAUDE.md`, `~/.claude/CLAUDE.md` (Bash: no `cd`, relative paths from root, no redirections, no inline interpreters, `$TMPDIR`). No Grep tool in this session: `grep` via Bash. Do not commit or push.

## Plan Change Log

- 2026-11-27 (party mode, user OK): 10 s WARNING computed from the create-response epoch, not the event id prefix; message names the pre-capture setting; Q10 spike on test-frigate moved first; test-frigate pre-capture to be set to 10 s by the user. Accepted without code: late `prefetch_result` after a disarm (disarm already empties every queue of the equipment); long trigger delays (plugin-alarm config, possible wizard warning in another story).

## Review Triage Log

First build (2026-11-27), quick lens:

| # | Finding (quick) | Verdict | Route |
|---|---|---|---|
| 1 | Creation epoch lost on daemon restart; never popped when only the clip is wanted | low: bounded dict (32), WARNING only | reject |
| 2 | FA/PA consume the zone's entry | false: the frozen intent says "each BA/FA/PA takes the oldest entry" | reject |
| 3 | Entry taken before the media path can use it | false: every BA/FA/PA takes exactly one entry, so the pairing by order holds; with media off no prefetch is triggered | reject |
| 4 | Disarm clears only zones of the current mapping | low: a zone renamed within 120 s | reject |
| 5 | Same-zone append vs take race, no lock | false: accepted in the plan (Design Notes, same-zone race) | reject |
| 6 | `SIA_SEQ_MAX` comment lost a space | low, real | patch (done) |
| 7 | No test for the 32 bound, the pop in `_run_ftps_upload`, AC2 | low: the stored epoch and the empty-queue BA are tested; the pop and the bound are not | defer |
| 8 | Spike on test-frigate not done | maybe-false: done by hand by the user on 2026-11-27 for two events 30 s apart; the overlap under 20 s, the pre-capture and the label/duration stay unchecked | defer |
| 9 | `docs/fr_FR/frigate.md` still speaks of ranks and ignored events | medium (user doc), real | patch (done) |
| 10 | Creation epoch is the daemon's clock after the POST: skew or latency can give a false or missed WARNING | maybe-false, medium if the clock gap exceeds 1 s | defer |

Also: `daemon-design.md` line 396 has a mermaid parse error from before this change (hook flag); full suite 2229 passed and 6 failed in untouched areas (`test_connection_test_async`, `event_state` in `info_update`).

## Design Notes

Queue storage: one Jeedom cache key per (alarm eqLogic, zone) via `cache::set/byKey/delete` (helpers/jeedom/core/core/class/cache.class.php :49-79), instead of the shared `sia_prefetch_cache` attribute that Jeedom's `setCache` rewrites whole and unlocked. The zone part is `md5(mb_strtolower(trim(zone_name)))`, so any label is a safe key and matches `_findZoneEntry`. A same-zone race (trips seconds apart) remains, which is accepted. Order = append order of the results.

```php
// append (on prefetch_result found=true)
$q = array_values(array_filter($q, fn($e) => time() - $e['ts'] <= self::PREFETCH_CACHE_TTL));
$q[] = ['event_id' => $id, 'ts' => time()];
```

## Verification

**Commands:**
- `python3 -m pytest tests/level1/ tests/level2/ tests/level2_5/` -- expected: all pass
- `python3 -m pylint resources/siadc09d/` -- expected: no new message
- `php -l core/class/siaDC09.class.php` and `php -l core/class/siaDC09Cmd.class.php` -- expected: no syntax error
- `grep -rn -E "run_id|RANK_|PREFETCH_MAX_WAIT|_prefetchResultShouldReplace|_writePrefetchPlaceholder|sia_prefetch_cache" resources core tests` -- expected: no match

**Manual checks (if no CLI):**
- test-frigate: two trips on one camera within 20 s give two manual events, each with its own clip and series; the event shows label `alarm`, 20 s after creation.
