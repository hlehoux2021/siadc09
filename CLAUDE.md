# SIA DC-09 Jeedom Plugin

SIA DC-09-2021.17 protocol implementation (Internet Protocol Event Reporting).

## Commands
- Test (Python): `python3 -m pytest tests/level1/ tests/level2/ tests/level2_5/` (level3 needs a live Jeedom; levels detailed in `internal-docs/developer-guide.md`)
- Test one domain only (append `-m <marker>` to the command above): `daemon` (`resources/siadc09d/`), `wizard`, `widget`, `debug_ui`, `plugin` (PHP/JSON metadata). A daemon change needs only `-m daemon`; the full run (about 50 s) is for commits spanning domains. Table in `internal-docs/developer-guide.md`
- Lint (Python): `python3 -m pylint resources/siadc09d/`
- Syntax check (PHP): `php -l core/class/siaDC09.class.php`
- Syntax check all PHP: `find core/ desktop/ -name "*.php" | xargs -n1 php -l`

## Git
- Commit only when the user asks, or after the user has approved it beforehand. This holds inside a workflow too (BMad "Commit" step included): finish the work, report it, and wait for the go-ahead.
- Always show the full commit message (and the file list) and wait for the user's validation of that message before committing; a general "commit" request does not validate a message the user has not seen.
- Never push without an explicit request.

## Architecture
- Daemon: `resources/siadc09d/` (Python async)
- Plugin: `core/` + `desktop/` (PHP/JS, Jeedom framework)

## Key References (read on demand, not pre-loaded)
- Release process (branches, `beta` is generated, version, changelog): `internal-docs/release-process.md`
- Protocol spec: `internal-docs/SIA-DC-09-Internet-Protocol-Event-Reporting-2021.md`
- Architecture decisions: `_bmad-output/initiative-my-project/architecture-my-project/architecture-my-project.md`
- PRD (product goals): `_bmad-output/initiative-my-project/prd-my-project/prd-my-project.md`
- Initiative, epics and stories (BMad v7 ticket tree): `_bmad-output/initiative-my-project/` — `initiative-my-project.md`, one `epic-N-<slug>/` folder per epic (epic file, `tickets.toml`, story plans, retrospective)
- Sprint status: no `sprint-status.yaml` any more. Ask the tree: `uv run _bmad/method/scripts/tickets.py --project-root . next` (what is ready; `status` lists every ticket, output is large)
- Deferred work: `_bmad-output/initiative-my-project/deferred-work.md`
- v6 history (old `epics.md`, `sprint-status.yaml`, folded story cards, read-only): `_bmad-output/initiative-my-project/archive-v6/`; migration notes: `_bmad-output/migration-v6-v7/migration-v6-v7.md`

## Reference Sources (`helpers/`, read-only, untracked)
Upstream sources to grep before trusting any Jeedom API signature (core, JS helpers, ajax actions):

| Folder | Content |
|--------|---------|
| `helpers/jeedom/core` | Jeedom core (e.g. `core/ajax/plugin.ajax.php`, `core/js/plugin.class.js`) |
| `helpers/jeedom/plugin-calendar` | Calendar plugin |
| `helpers/plugin-template` | Official plugin template (structure reference) |
| `helpers/plugin-alarm` | Alarm plugin (zones, modes, `#zone#` tags) |
| `helpers/plugin-frigate` | Frigate plugin (cameras, snapshots, events) |
| `helpers/plugin-ajaxSystem` | Ajax Systems plugin |
| `helpers/plugin-z2m`, `helpers/plugin-zwavejs` | Zigbee2MQTT / Z-Wave JS plugins (daemon patterns) |
| `helpers/jeedom-aiodemo` | Model async plugin (aiodemo) |
| `helpers/jeedom-daemon-py` | Model Python daemon framework (`jeedomdaemon`, daemon.py patterns) |

Never edit or commit these; not present in git worktrees.

## Domain Skills (invoke for expert questions)
- `/sia-dc09-expert` — protocol format, CRC, encryption, timestamps, ACK/NAK
- `/jeedom-plugin` — plugin structure, eqLogic/cmd, daemon framework, Market
- `/jeedom-alarm` — alarm plugin zones, modes, triggers, scenario integration
- `/jeedom-camera` — camera URLs, RTSP, snapshots, Synology integration

## Design Docs (load the relevant one for the task)
| Component | File |
|-----------|------|
| Daemon core + protocol | `internal-docs/design/daemon-design.md` |
| PHP plugin core | `internal-docs/design/php-core-design.md` |
| Supervision & health | `internal-docs/design/supervision-design.md` |
| Error handler | `internal-docs/design/error-handler-design.md` |
| Logging | `internal-docs/design/logging-design.md` |
| Config wizard | `internal-docs/design/wizard-design.md` |
| Widget | `internal-docs/design/widget-design.md` |
| Debug UI | `internal-docs/design/debug-ui-design.md` |
