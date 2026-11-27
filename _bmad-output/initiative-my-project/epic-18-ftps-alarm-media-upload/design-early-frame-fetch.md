# Design — Segment-driven early frame fetch for the photo series (FTP/FTPS)

Status: **draft v3, 2026-11-27.** Not built. Follows ticket 18.15.
**2026-11-27: the manual alarm event is the single media source (§16): the search for an existing
event, the variable window (§7.1) and the clip case C are gone.** 18.16 is rewritten on that basis.
**2026-11-25: 18.17 (§5–§11) on hold, see §18**; its window is now fixed (30 frames from the
manual event's start). Several close trips: §19.
**2026-11-27 (user): Frigate is assumed sized for the need; slowness, concurrency, FTP upload delays and waves are not treated (§9 and §11 are the record of the 2026-11-23 analysis, relevant only if 18.17 is reopened). The trigger delay must be 30 s at least.**
v1 (fixed availability lag "L = 12 s", paced 1 frame per second) is replaced: frames are now
requested only once Frigate lists the recording segment that holds them.

## TLDR

The photo series of a BA alarm reaches the FTP server 16 to 34 s after the BA today, because the
30 frames are cut from Frigate's recordings only once the BA arrives. Frigate records
continuously, so the frames exist long before the BA. This design starts cutting at the sensor
trip, **one recording segment at a time, as soon as Frigate lists that segment**, holds the
frames in memory, and at the BA only uploads them, dropping the few frames not yet cut.

| | Today (18.15) | Target |
|---|---|---|
| BA → end of upload, one alarm | 16 s | about 7 s (upload only) |
| BA → end of upload, 3 alarms within 9 s | 33 to 34 s | about 7 s each |
| Frame requested before it exists | n/a (all old at the BA) | never: only frames of listed segments |
| Retries of a refused frame | 1, 0.2 s later | none |
| Cancelled alarm | nothing fetched, nothing sent | frames fetched, dropped, nothing sent (rare: the normal case is a disarm with no trip) |

The metric is **BA → end of upload**. The 40 s before the BA (about 10 s of event lead + 30 s
trigger delay) are fixed by the user. The ideal is the photos available as the operator gets
the BA.

## 1. Problem, from the 2026-11-23 field run

Three BA alarms on three zones within 9 s, plain FTP, production Frigate.

| | Zone 2 (reolink_108) | Zone 6 (reolink_106) | Zone 3 (reolink_105) |
|---|---|---|---|
| Sensor trip (`prefetchEvent`) | 18:57:57 | 18:58:03 | 18:58:06 |
| Event `start_time` = first frame | 18:57:47.86 | 18:57:53.73 | 18:57:56.03 |
| Last frame (`start_time` + 29 s) | 18:58:16.86 | 18:58:22.73 | 18:58:25.03 |
| BA | 18:58:27 | 18:58:33 | 18:58:36 |
| Upload starts / ends | 18:58:36 / 18:58:43 | 18:59:00 / 18:59:07 | 18:59:02 / 18:59:09 |
| **BA → end of upload** | **16 s** | **34 s** | **33 s** |
| of which frame fetch / upload | 9 s / 7 s | 27 s / 7 s | 26 s / 7 s |
| Photos | 28 / 30 (frames 13, 14 refused twice) | 30 / 30 | 30 / 30 |

- The **upload is not the issue**: 6.3 to 7.2 s with one or two connections at once.
- The **fetch is the issue**: 0.3 s per frame for zone 2 alone, about 0.9 s per frame for zones
  6 and 3 together. Aggregate throughput fell (about 3.3 to 2.2 frames per second), so the cost
  per frame depends on the recorded stream (resolution: 180 to 380 KB per frame) and on the
  Frigate host's CPU shared with live decoding. Not on the camera hardware: Frigate records
  every stream continuously in 10 s segments.
- The manual event starts **10 s** before its creation (667.86 vs 677.86), not 5 s as the 18.15
  notes say. To correct in the story.

## 2. Frigate facts the design relies on

Read in the Frigate sources (`master`, 2026-11-23); production runs 0.17.x.

| Fact | Source | Consequence |
|---|---|---|
| `GET /api/<camera>/recordings/<ts>/snapshot.jpg` looks up the segment in the `Recordings` table, then runs **one ffmpeg process per frame**: `ffmpeg -ss <t> -i <segment> -frames:v 1 -c:v mjpeg -f image2pipe -` (in `asyncio.to_thread`, no timeout). Optional `height` scales the output. | `frigate/api/media.py` `get_snapshot_from_recording`, `frigate/util/image.py` `run_ffmpeg_snapshot` | Each frame costs a process start, a file open, a seek back to the previous keyframe, a decode and a full-resolution encode. 90 frames = 90 ffmpeg runs. |
| Its 404 has two messages: «Recording not found at …» (no segment) and «Unable to parse frame at …» (ffmpeg returned nothing). | same | The daemon must log the body to know which. |
| ffmpeg writes 10 s segments into a cache dir, **aligned on the wall clock**. | Frigate recording config | A 30 s series spans **4 segments**, not 3. All cameras close a segment at the same moment. |
| The recording maintainer runs a pass **about every 5 s**; it skips files ffmpeg still has open and waits until detection has processed up to the segment end; it copies the segment to storage (`-c copy`), **then** inserts the `Recordings` row (batched, by IPC). | `frigate/record/maintainer.py` | A frame at time *t* becomes fetchable between the end of its segment and about 5 s later: worst case about *t* + 15 s. |
| `GET /api/<camera>/recordings?after=<s>&before=<e>` returns the **inserted** segments (`id`, `start_time`, `end_time`, `duration`, …) ordered by `start_time`. A database query, no ffmpeg. | `frigate/api/record.py` | The exact readiness signal: a frame is requested only when its segment is listed. No guessed lag, no clock skew (Frigate's clock on both sides). |

## 3. Today's flow

```mermaid
sequenceDiagram
    participant AL as Alarm plugin
    participant PHP as siaDC09 PHP
    participant D as Daemon
    participant F as Frigate
    participant R as FTP receiver
    AL->>PHP: immediate action (sensor trip)
    PHP->>D: prefetchEvent(camera, run_id)
    D->>F: create manual event, poll events (25 s max)
    D-->>PHP: prefetch_result(event_id, rank)
    Note over D: nothing kept
    Note over AL: trigger delay 30 s
    AL->>PHP: standard action burglarAlarm
    PHP->>D: BA + ftps_upload(frigate_host, event_id)
    D->>F: GET event row, then 30 x recordings/ts/snapshot.jpg
    D->>R: 30 x STOR (one connection)
```

## 4. Target flow

```mermaid
sequenceDiagram
    participant AL as Alarm plugin
    participant PHP as siaDC09 PHP
    participant D as Daemon
    participant S as Frame store
    participant F as Frigate
    participant R as FTP receiver
    AL->>PHP: immediate action (sensor trip)
    PHP->>D: prefetchEvent(camera, run_id, series=true)
    D->>F: one query for an existing event, then create the manual event
    D-->>PHP: one prefetch_result(event_id, rank)
    D->>S: open entry(event_id)
    loop every 2 s until the 4 segments are done
        S->>F: GET recordings?after&before (database only)
        S->>F: frames of each newly listed segment
    end
    Note over AL: trigger delay 30 s
    AL->>PHP: standard action burglarAlarm
    PHP->>D: BA + ftps_upload(frigate_host, event_id)
    D->>S: take(zone)
    D->>R: STOR the frames held (no wait for the rest)
```

## 5. Timeline, event created at the trip

`start_time` = trip − 10 s, BA = trip + 30 s, frame n at `start_time` + n.

| Frames | Time span | Fetchable at the latest (segment end + about 5 s) |
|---|---|---|
| 1–10 | trip − 10 → − 1 s | about trip + 15 s, often at once |
| 11–20 | trip → + 9 s | about trip + 25 s |
| 21–30 | trip + 10 → + 19 s | about trip + 35 s, usually before trip + 30 |

- **Usual case:** the 30 frames are in memory at the BA; BA → end ≈ upload ≈ 7 s.
- **Worst case:** a few frames of the last segment arrive 1 to 5 s after the BA. The upload
  starts at the BA with the frames held and takes the late ones on the same connection, so
  BA → end stays close to 7 s.
- **Existing event (camera saw the approach):** the window starts up to 30 s before the trip
  (§7.1); the frames before the trip are in listed segments and are cut at once after the trip;
  any frames after the trip follow the table above.

## 6. Components

```mermaid
graph LR
    subgraph php["Jeedom PHP"]
        CMD["siaDC09Cmd prefetchEvent / burglarAlarm"]
        CACHE["sia_prefetch_cache (per camera)"]
    end
    subgraph daemon["siadc09d (Python asyncio)"]
        ON["on_message"]
        PRE["_run_prefetch"]
        STORE["FrameStore (new)"]
        FETCH["SegmentFetcher task (new)"]
        UP["_run_ftps_upload"]
    end
    FR["Frigate REST"]
    FTP["FTP / FTPS receiver"]
    CMD -- "prefetchEvent + series flag" --> ON
    ON --> PRE
    PRE -- "event chosen" --> STORE
    STORE --> FETCH
    FETCH -- "recordings list, then frames" --> FR
    PRE -- "prefetch_result" --> CACHE
    CMD -- "BA + event_id from cache" --> ON
    ON --> UP
    UP -- "take(zone)" --> STORE
    UP -- "STOR frames held" --> FTP
```

| Component | Change |
|---|---|
| `siaDC09Cmd::execute()` `prefetchEvent` | Adds `series: true` when the equipment wants the photo by FTP/FTPS (same test as the BA path: media on, photo on, FTP/FTPS transport). |
| `daemon.on_message` `prefetchEvent` | Reads `series`, passes it to `_run_prefetch`. |
| `frigate_prefetch.prefetch_alarm_media` | One query for an existing event, the manual event, one result; no 25 s polling (§16). |
| `daemon._run_prefetch` | On the single result, when `series`, calls `FrameStore.open(event_id, frigate_host)`. |
| `FrameStore` (new, daemon) | In-memory entries keyed by the zone; TTL, memory cap, purge on disarm. |
| `SegmentFetcher` (new, `frigate_prefetch.py`) | One tracked task per entry: polls the segment list, cuts the frames of each new segment in time order, exposes frames as they come. **Also the at-BA path**: on a store miss, the same fetcher starts at the BA (all segments then already listed), which replaces `fetch_event_frames`. |
| `fetch_recording_frame` | Returns the 404 body for the log; no retry by the caller. |
| `ftps_upload` | Unchanged: `upload_many()` sends the frames held at the BA over one login (user 2026-11-24: no wait for late frames, so no `upload_stream`). |
| `daemon._run_ftps_upload` / `_upload_series` | `take(zone)` (or run the fetcher at the BA on a miss), then `upload_many()`. Snapshot fallback and clip path unchanged. |
| `daemon` `disarm` handling | Calls `FrameStore.purge_idle()`. |
| File names, SIA URL transport, `[V...]` tag | Unchanged. |

## 7. Segment fetcher

### 7.1 Series window (user decision 2026-11-27, replaces the variable window of 2026-11-23)

The CSR only wants −10 s to +20 s around the trip. The window is fixed: **`s` = the start of the
trip's manual event, 30 frames from `s`** (trip − 10 s to trip + 19 s on production). No search
for an existing event, so no `max(min(...))` rule and no frames before trip − 10 s. The old rule
and its Q7 table are superseded.

`trip` is in Frigate's clock: the creation time of the manual event. Frigate names it
`<creation epoch>-<suffix>` and sets `start_time` = creation − pre-capture (10 s on production,
5 s on test-frigate: a Frigate setting, not a constant). The daemon reads `start_time` from the
event row and never assumes 10 s; it logs a WARNING when `start_time` is not 10 s before the
creation epoch of the create response (Q8, answered for 0.17.0).

### 7.2 Fetch loop

```text
window = [s, s + 29]                              (Frigate clock, §7.1)
next_frame = 0
every SEGMENT_POLL_INTERVAL_S:
    segments = GET /api/<camera>/recordings?after=window.start&before=window.end
    for each listed segment, in start_time order, not yet processed:
        if an earlier part of the window has no segment and a later one exists:
            that part is a gap: skip its frames
        for each frame n with start_time + n inside this segment, n >= next_frame:
            fetch it once; refused -> skip it, log the 404 body
            next_frame = n + 1
    stop when next_frame == 30, or dropped, or the series deadline passed
```

| Constant | Proposed | Note |
|---|---|---|
| `SEGMENT_POLL_INTERVAL_S` | 2 s | A database query on Frigate; at most 20 per series. |
| Frame requests | sequential within a series; **no cap across series** (user 2026-11-24: Frigate must be able to provide; three simultaneous zones on three cameras is marginal) | Each is one ffmpeg run on Frigate; see §9. |
| Retries | none | A frame refused while its segment is listed is a real gap or an ffmpeg failure; asking again costs another ffmpeg run. The 2026-11-23 retries at +0.2 s all failed. |
| Wait after the BA | none | The BA uploads what it holds (user 2026-11-24: nominal delay is 30 s; a shorter delay means the user wants the alarm earlier). Late frames are dropped; numbers stay consecutive. |

Frames are taken in time order and refused ones are skipped, so image numbers stay
consecutive over the frames obtained, as 18.15 requires, even when they are uploaded as they
come.

## 8. Frame store

### 8.1 Entry

| Field | Meaning |
|---|---|
| zone | Key: the zone of the trip and of its BA; `event_id` is kept in the entry and checked. |
| `frigate_host`, `camera`, `start_time` | From `fetch_event_info`, read once when the entry opens. |
| `frames` | Frames obtained, in time order, plus a "closed" flag. |
| `created` | Monotonic time when the entry opened (TTL). |
| `users` | Uploads reading the entry (purge skips an entry in use). |
| `task` | The fetcher task (tracked in `_tasks`). |

### 8.2 Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Fetching: open(event_id)
    Fetching --> Closed: 30 frames, or window done
    Fetching --> Delivering: take at the BA
    Closed --> Delivering: take at the BA
    Delivering --> Delivered: upload ends
    Delivered --> Delivering: another BA on the same event
    Fetching --> Dropped: TTL, disarm, memory cap
    Closed --> Dropped: TTL, disarm, memory cap
    Delivered --> Dropped: TTL, or disarm when no upload reads it
    Dropped --> [*]
```

### 8.3 Rules

| Rule | Value | Why |
|---|---|---|
| TTL | 120 s after `open` | Same as `PREFETCH_CACHE_TTL` in PHP: past that PHP no longer sends this `event_id`. |
| Memory cap | `FRAME_STORE_MAX_BYTES` = 128 MB, oldest idle entry evicted first | 7 to 11.5 MB per series on production: about 11 series. |
| Key | The **zone** (user 2026-11-24): trips and BA are per zone, not per camera | A BA with no entry for its zone starts the fetcher at the BA. |
| Disarm | Any `disarm` purges every entry not in use | TTL is the backstop. |
| Same camera, two zones | Two entries, two series, two uploads | The PHP cache moves from the camera to the zone (story 18.16). |
| Re-trip on a zone before its BA | The new trip **replaces** the zone's entry (fetcher stopped, frames dropped) | One trip = one BA; the BA, once sent, clears the entry so a new alert can start (user 2026-11-24). |
| Daemon restart | Store empty: fetcher starts at the BA | No persistence, nothing on disk. |

## 9. Load on Frigate with 3 alarms

Segments of every camera close at the same clock second, so extractions come in waves: about
10 frames per camera every 10 s. At 0.3 to 0.9 s per frame (2026-11-23), a wave takes 3 to 9 s,
inside the 10 s before the next one. **This is the tightest margin of the design**: with more
zones, or a slower Frigate host, a wave can overrun and the last frames slip past the BA.

**Feedback loop (table review 2026-11-23):** the maintainer lists a segment only once
detection has processed up to its end. Many ffmpeg runs at once on the host that also runs live
detection can slow detection, so they delay the very segments the fetcher waits for. Today the
90 runs fall after the BA, on segments already listed; here they fall while the last segments
are pending. **User decision 2026-11-24: no cap on concurrent extractions.** Frigate must be
able to provide, its capacity being unknown; three simultaneous zones on three cameras is a
marginal case, two cameras on one zone is the plausible one. The segment age logged at listing
(§10) shows whether the loop is real.

Remedies if the margin is still short: fewer frames after the trip, a user decision; option D
(§12) as the fallback. No `height` parameter and no resizing: the stream is used as Frigate
receives it (user 2026-11-24).

With an existing event (§7.1), most frames are older than the trip, their segments already
listed: they are cut at once after the trip and spread the load ahead of the waves.

## 10. Observability

| Line | Level | Content |
|---|---|---|
| `frame store: open` | DEBUG | `event_id`, camera, `start_time` |
| `segment fetcher: segment listed` | DEBUG | segment start/end, age at listing (`now_frigate - end_time` from the poll), frames cut, time spent |
| `segment fetcher: frame n refused` | DEBUG | n, the 404 body («Recording not found» or «Unable to parse frame») |
| `frame store: take` | DEBUG | `event_id`, frames held at the BA, frames still due |
| `frame store: drop` | DEBUG | `event_id`, reason (TTL, disarm, cap) |
| `FTPS upload ... done` | INFO (exists) | adds **BA → end** in seconds and frames held at the BA |

## 11. Edge cases

| Case | Behaviour |
|---|---|
| Alarm cancelled during the delay | No BA, nothing sent; `disarm` purges; TTL otherwise. Rare: the normal disarm happens with no trip. |
| Person detected after the trip | Not chosen any more (§16); its frames are inside the manual event's window. |
| Trigger delay shorter than 30 s, or last segment not listed at the BA | The BA uploads the frames held; the series is shorter, numbers consecutive. At the nominal 30 s delay the last frames (trip + 10 to + 19 s) can still be missing in the worst case (listing 0 to about 5 s after the segment end, extractions 3 to 9 s): measured by the §10 logs. |
| Recording gap (camera offline, Frigate restart) | Missing segment skipped once a later one is listed; shorter series, consecutive numbers. |
| No segment at all by the deadline | Snapshot alone, as in 18.15. |
| BA with no prefetch (action not wired, media off at the trip) | Fetcher starts at the BA: today's timing, today's results. |
| Frigate down during the delay | Polls fail quietly; at the BA the 18.15 fallback rules apply. |
| Memory cap reached | Oldest idle entry evicted (one WARNING); its BA starts the fetcher at the BA. |

## 12. Alternatives considered

| Option | BA → end, 3 alarms | Why not |
|---|---|---|
| A. Today: fetch at the BA, sequential | 33 to 34 s | The issue. |
| B. Fetch at the BA, k frames in parallel | Bounded by Frigate's CPU: 90 ffmpeg runs after the BA | Moves the queue into Frigate. |
| C. One queue for all alarms | about 7 s, then 40 s for the third | The user wants every alarm on time. |
| D. One `clip.mp4` per series (stream copy) and local single-pass extraction | Unknown | Adds ffmpeg to the plugin and moves decoding to the Jeedom box. Kept as the fallback if §9's margin turns out too tight. |
| E. Early fetch with a guessed lag (v1 of this design) | about 7 s | Requests frames that may not exist; Jeedom/Frigate clock skew. |
| **F. Segment-driven early fetch (this design)** | **about 7 s each** | Chosen. |

## 13. Decisions to reopen in 18.15

| 18.15 decision | New decision |
|---|---|
| 2026-11-14: nothing captured at the prefetch, nothing held between the prefetch and the alarm | Frames are cut from the recordings from the trip on, segment by segment, and held in memory with TTL, cap and purge. Content identical to today's series (same source, same times). |
| 2026-11-14: a refused frame is retried once 0.2 s later | No retry; the 404 body is logged. |
| 2026-11-15: if the recordings do not cover 30 s at the BA, the series is shorter; no wait | Unchanged: no wait. |
| One upload per series over one connection, `upload_many` | Unchanged. |
| Note: a created event starts 5 s before its creation | 10 s on production Frigate (2026-11-23). |

The 25 s event search is removed: see §16.

## 16. The manual alarm event as the single source

**TLDR (user decisions 2026-11-23 and 2026-11-27, every transport):** at the trip, the prefetch
creates **one manual event labelled `alarm`, lasting 20 s**, and reports it as the only result.
No search for an existing event, no polling for 25 s, no ranking. The snapshot, the `[V]` clip
and the FTP/FTPS photo series all come from that event: −10 s to +20 s around the trip, which is
all the CSR wants. Frigate keeps a manual event in its archive, so it is also an independent trace
of what was uploaded, which the continuous recording does not guarantee.

### 16.1 Today (14-4, ADR-17 Amendment 4)

`prefetch_alarm_media` creates the manual event (rank 3), then polls `GET /api/events` every 2 s
for 25 s for any-label events that started after trip − 30 s, ranked person (1) > other label
(2), and upgrades the result on each better rank and when a rank 1/2 clip becomes ready. PHP
keeps the best result per camera (`run_id`/rank rule). The result feeds both the URL transport
(`[U]`/`[V]` links) and FTP/FTPS (`event_id`).

### 16.2 Why it is not needed

| Need | Covered by |
|---|---|
| Case 1: nothing seen before the trip | The manual event, created at the trip, starting 10 s before it. |
| Case 2: the camera saw the approach | Not needed (2026-11-27): the CSR wants −10 s/+20 s around the trip, which the manual event gives. An approach seen earlier stays in Frigate's own events and recordings. |
| An event appearing after the trip | Same camera, same recordings: its frames are inside the series window. Nothing to gain. |
| Keeping the recordings | **Prerequisite of the plugin**: Frigate records every mapped camera continuously and keeps at least 1 to 2 minutes (user, 2026-11-23). To state in the user documentation. |

### 16.3 New prefetch

1. `POST` the manual event (label `alarm`, forced capture, `MANUAL_EVENT_DURATION_S` = **20**,
   was 30) as today: the trip snapshot never waits. In Frigate 0.17.0 the event spans creation
   − pre-capture to creation + 20 s: −10/+20 on production, −5/+20 on test-frigate.
2. One `prefetch_result` with the manual event (id, `start_time`). When the frame store exists
   (18.17), it opens one entry from it.

No event query. The PHP cache and the BA are keyed by the zone and the manual event id (§19).

### 16.4 What changes for each transport

| Transport | Before | After |
|---|---|---|
| URL `[U]` | Snapshot of the best event within 25 s (person preferred) | Manual event snapshot, taken at the trip. User: the best photo when there is no clip. |
| URL `[V]` | Clip of the best event, upgraded when ready | Manual event clip. |
| FTP/FTPS photo | Series from the chosen event's `start_time` | 30 frames from the manual event's `start_time` (§7.1). |
| FTP/FTPS clip | Clip of the chosen event | The manual event's clip, 20 s plus pre-capture. The clip is fetched after the BA, so the event has ended (BA at trip + 30 s, event ends at + 20 s); `clip_wait_s` and the 18.5 retries are unchanged. |

`[V]` is built in PHP as `<template>/api/events/<event_id>/clip.mp4`: with the manual event its
length is the −10/+20 s the CSR wants, so the long-clip problem (case C) disappears.

The BA frame is queued before any upload work, and the upload runs as a tracked task: a clip
wait (up to `CLIP_MAX_WAIT_S`) never delays the BA nor the photos, which go first (daemon.py
`on_message`, `_run_ftps_upload`). Unchanged by this design; a test pins it (§15).

Code that goes: the polling loop, the any-label ranking as a result (kept only to recognise
the manual event), the clip-ready upgrade. ADR-17 Amendment 4 gets a superseding amendment, not
an edit.

### 16.5 Edge cases

| Case | Behaviour |
|---|---|
| The create call fails (Frigate refused) | No event id for PHP: no media, as today. |
| `start_time` is not 10 s before the creation epoch | WARNING (pre-capture differs from the documented prerequisite); the window follows the real `start_time`. |
| Frigate slow, several alarms at once, FTP upload delay | Not handled (user 2026-11-27): Frigate is configured and sized for the need. The BA never waits for images. |
| Trigger delay under 30 s | Outside the supported setup (user 2026-11-27): the delay must be 30 s at least, so the manual event (+20 s) has ended and its clip exists at the BA. 18.5 retries unchanged. |

## 14. Open questions

| # | Question | Blocked on |
|---|---|---|
| Q1, Q2, Q12 | Listing delay, wave margin, camera-or-concurrency slowness | **Dropped 2026-11-27 (user):** Frigate is configured and sized for the need; the plugin does not treat slowness, concurrency, upload delays or waves. Relevant only if 18.17 is reopened. |
| Q10 | Several manual events at once on one camera | **Answered 2026-11-27:** allowed in Frigate 0.17.0 (`ongoing_manual_events` keyed by event id); one run on test-frigate in 18.16's verification. |
| Q11 | How does each BA find its own trip's event on repeated trips? | **Decided 2026-11-27 (user):** queue per zone, the BA takes the oldest entry within the TTL and removes it, disarm empties it (§19). |

Closed 2026-11-27: Q8 = answered for Frigate 0.17.0 (event id = creation epoch, dash, 6 random
characters; implementation detail, not a contract; the daemon reads `start_time` from the event row).
Q7 and Q9 no longer apply: the manual event is the only source (§16).

Closed 2026-11-24 (user): Q3 = no wait after the BA, the upload sends what it holds; Q4 = no
`height`, no resizing. Also: no cap on concurrent extractions; trips and BA keyed by zone.
Superseded 2026-11-27: the existing-event search (5 minute look-back, no end criterion, most
recently ended wins) and Q7/Q9.

Decided 2026-11-23 (user): the 25 s search goes for every transport, the snapshot is the one
taken at the trip (§16); (series window = approach up to the trip: superseded 2026-11-27, §7.1);
continuous recording of 1 to 2 minutes is a prerequisite (§16.2).

## 15. Tests

| Level | Test |
|---|---|
| 1 | `SegmentFetcher` with a fake Frigate: frames requested only for listed segments; segments listed late; a gap skipped; no retry; time order and consecutive numbers; stop at 30 frames or deadline. |
| 1 | `FrameStore`: open, take, TTL, cap eviction order, purge skips an entry in use. |
| 1 | Window §7.1: the series starts at the manual event's `start_time` (10 s and 5 s pre-capture), 30 frames; WARNING when `start_time` is not 10 s before the creation epoch. |
| 1 | Prefetch: one create (label `alarm`, duration 20), no event query, one result with the manual event; no polling. |
| 1 | Trip state keyed by zone and manual event id (§19): two trips on one zone keep two entries, each BA takes its own; a trip never stops an upload in progress; only an entry whose BA is not sent is replaced; the BA clears its entry. |
| 2 | BA with a complete entry: no frame request after the BA, 30 STOR, BA → end logged. |
| 2 | BA with 3 frames still due: the upload starts at once with the frames held, the 3 are dropped, numbers consecutive. |
| 2 | BA with a miss: fetcher starts at the BA; same files as 18.15. |
| 2 | Three BA within 9 s on three cameras; disarm during the delay; `prefetchEvent` without `series`. |
| 2 | The BA frame is queued before the first Frigate call of the upload; a clip wait of `CLIP_MAX_WAIT_S` delays neither the BA nor the end of the photo series. |
| 1 | Clip and snapshot source: always the manual event, even when another event is running on the camera. |
| PHP | `prefetchEvent` carries `series` only for FTP/FTPS + media on + photo on. |
| Field | Repeat the 2026-11-23 run: BA → end ≤ 10 s on each of three zones. |

## 17. Delivery

Two stories (ticket entries 16 and 17 of epic 18, 2026-11-24), in this order:

| Story | Content | Gain |
|---|---|---|
| 18.16 | §16, §19: the manual `alarm` event (20 s) as the single source for snapshot, `[V]` clip and photo series; no event search; one entry per trip keyed by zone and event id | Simpler prefetch; −10/+20 s exactly what the CSR wants; archived trace |
| 18.17 (on hold, §18) | §5–§11: segment fetcher, frame store, start at the trip, upload of the frames held, no retry, no cap, no wait | BA → end about 7 s |

A fetcher that starts at the BA is not a story of its own: it is the miss path of 18.17.
18.16 first, since 18.17's window is the manual event's. The cheaper option P1 (§18) would be a
third story if the user asks. Each story updates its tests, `internal-docs/design/daemon-design.md`,
the user docs and the changelog.

## 18. On hold (user 2026-11-25): cheaper options to debate

18.17 is on hold: the user accepts that the FTP/FTPS photo series is slower than the alarm
(16 s single alarm, about 34 s with 3 alarms in 9 s). No CSR delay requirement is known. Options
to debate before reopening, all at the BA with no state held between the trip and the BA:

| Option | Expected BA → end, one alarm (estimate, unmeasured) | Change |
|---|---|---|
| P1. Pipeline fetch and STOR: send frame n while frame n+1 is cut, same connection | about max(fetch 9 s, upload 7 s), so ~10 s instead of 16 | Local to `_upload_series`; no store, no TTL |
| P2. Cut 2 or 3 frames at once at the BA | fetch 9 s → 3 to 5 s if Frigate has free cores | Bounded parallelism in the fetch; Frigate-bound with 3 alarms |
| P1 + P2 | ~7 to 8 s | Both |

With 3 simultaneous alarms these options stay bound by Frigate's CPU, as does the early fetch
(it only spreads the same load in time). Before reopening: ask the CSR for a media delay target.

## 19. Several close trips

**TLDR:** each trip has its own manual event and appends an entry to the queue of its zone; the
BA takes the oldest entry and removes it. Which of these cases occurs is the alarm plugin's
configuration (read in plugin-alarm `alarm.class.php`, 2026-11-27):

| Plugin mode (user, 2026-11-27) | Immediate and standard actions | What the daemon sees |
|---|---|---|
| One trip (no auto rearm, zones not split) | Run once for the whole alarm | One trip, one BA. |
| One trip per zone (zones split) | Run once per zone | One trip and one BA per zone; zones are independent. |
| Repeated trips (auto rearm on) | Run again at every trip, each with its own trigger delay | Several trips on a zone before or after its BA: several manual events, several BA, possibly overlapping uploads. |

| Situation | Behaviour |
|---|---|
| Two trips on two zones (different cameras) | Two entries and two uploads; the load on Frigate is not treated (Frigate is sized for the need). |
| Two zones on one camera | Two events with overlapping windows, duplicated frames: accepted (one camera serves one zone; overlapping views are two sensors). |
| Repeated trips on one zone, BA not sent | Each trip appends an entry (event id, time) to its zone's queue. The BA takes the oldest entry within the TTL and removes it. The plugin gives the BA no trip id (only `#zone#`, `#mode#`, `#alarm_trigger#`), so the pairing is by order; with different trigger delays on one zone it can shift (accepted). Today's single cache entry per camera plus the placeholder would leave the first BA without an event: replaced (Q11). |
| A trip while an upload is in progress | The upload is never stopped; the new trip appends an entry. |
| BA sent | Its entry is out of the queue; a later trip starts clean. Disarm empties the queue. |
| Several manual events at once on one camera | Allowed by Frigate 0.17.0 (Q10); verified once on test-frigate. |

## Run Cost

On-premises, no cloud service, no monthly bill; the cost is in resources on the user's machines.

| Resource | Baseline (1 trip, 1 BA) | Peak (3 zones within 10 s) | Driver | Against budget |
|---|---|---|---|---|
| Daemon memory | 7 to 11.5 MB for up to 120 s | about 35 MB | frame size × 30 × open entries | Cap 128 MB |
| Frigate ffmpeg runs | 30, in waves of about 10 | 90, in waves of about 30 | trips (cancelled ones included, rare) | §9 margin, Q2 |
| Frigate database queries | up to 20 segment polls | up to 60 | open entries | negligible |
| LAN Frigate → Jeedom | 7 to 11.5 MB | about 35 MB | frames | negligible |
| WAN to the receiver | unchanged | unchanged | photos sent | unchanged |

## References

- Ticket — story-18-15-photo-burst-by-ftp-and-ftps.md (this folder)
- Daemon design — internal-docs/design/daemon-design.md, "Ticket 18.15 - Photo series by FTP and FTPS"
- Frigate facts — internal-docs/ftps-test-server.md, "Photo series source"; Frigate sources `frigate/api/media.py`, `frigate/api/record.py`, `frigate/record/maintainer.py`, `frigate/util/image.py`
- Code — resources/siadc09d/frigate_prefetch.py, resources/siadc09d/daemon.py (`_run_prefetch`, `_run_ftps_upload`), resources/siadc09d/ftps_upload.py (`upload_many`), core/class/siaDC09Cmd.class.php (`prefetchEvent`, `_resolveFtpsUpload`, `PREFETCH_CACHE_TTL`)
