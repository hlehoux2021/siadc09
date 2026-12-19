# Release process

**TLDR:** work on `dev`; `beta` is generated from `dev` by a manual workflow. Before each publication, bump `pluginVersion` and `DAEMON_VERSION` together, add a changelog entry, push `dev`, then run `publish-beta`.

## Branches

```mermaid
flowchart LR
    dev["dev (working branch, everything)"] -->|"fast-forward"| master["master (default branch)"]
    dev -->|"workflow publish-beta: copy, remove dev-only files, force-push"| beta["beta (published on the Jeedom Market)"]
```

| Branch | Role | Rule |
|---|---|---|
| `dev` | Working branch, contains everything | Commit here |
| `master` | Default branch, follows `dev` by fast-forward | Needed so GitHub shows the workflow's "Run workflow" button |
| `beta` | Published on the Market | **Generated.** Never edited, never merged by hand, never merged back into `dev` |

`beta` always has one more commit than the `dev` it was built from: the workflow's `beta: publish dev@<sha> ...` commit, which removes the dev-only files.

## Publish a beta

Prerequisite: `dev` is pushed (the workflow reads `dev` on GitHub, not your local copy).

```
gh workflow run publish-beta.yml -R hlehoux2021/siadc09
gh run watch -R hlehoux2021/siadc09
```

- `-R` is required: remotes `origin` and `upstream` (jeedom-aiodemo) make `gh` ambiguous.
- The workflow is `.github/workflows/publish-beta.yml`, manual only, and force-pushes `beta`.
- Check the result: `git fetch origin && git ls-tree --name-only origin/beta` must list only runtime files.

### Files removed from `beta`

`.agents`, `.claude`, `_bmad-output`, `internal-docs`, `scripts`, `tests`, `CLAUDE.md`, `package.json`, `package-lock.json`, `pytest.ini`, `skills-lock.json`.

New dev-only file or directory at the repo root: add it to the `git rm` list of the workflow, otherwise it reaches `beta` at the next run. Kept on purpose: `core`, `desktop`, `resources`, `plugin_info`, `docs` (user documentation), `.github`, `LICENSE`, `README.md`, `.gitignore`.

## Version number

Numeric semver only (`X.Y.Z`), no pre-release suffix.

| Change | Bump |
|---|---|
| Fix, icon, text; no configuration change | Patch `0.1.0` to `0.1.1` |
| New feature, or configuration format change (migration in `install.php`) | Minor `0.1.1` to `0.2.0` |
| First announced stable, or breaking change | Major `1.0.0` |

Two places, changed in the same commit (a Level 1 test fails if they differ):

| Where | Field |
|---|---|
| `plugin_info/info.json` | `pluginVersion` |
| `resources/siadc09d/__init__.py` | `DAEMON_VERSION` |

Why the number matters even though Jeedom does not show it: on the Market and in the Update Center, beta and stable alike, plugins show an **update date**, not a version, and updates are detected from the Market's update dates (only the Jeedom core shows its number). The version number is visible in two other places: the daemon log line `Démon SIA DC-09 version X.Y.Z` (users check it after an update, see the changelog notice) and the changelog headings.

## Changelog

File: `docs/fr_FR/changelog.md`, French, newest version first.

- One section per version: `# Version X.Y.Z (beta)`, later `(stable)`.
- List what users notice; say explicitly when nothing changes functionally ("pas de migration").
- If the daemon needs a restart or a reconfiguration, say it in the entry.

## Publication order

1. Review the user documentation (`docs/fr_FR/`) against the changes since the last beta; update the pages that describe changed behaviour. Say "doc unchanged" when nothing applies.
2. One commit on `dev`: `pluginVersion`, `DAEMON_VERSION`, changelog entry (and the doc updates from step 1, if any).
3. `python3 -m pytest tests/level1/` (at least `test_daemon_version.py`).
4. `git push`.
5. Run `publish-beta` (above) and check `origin/beta`. The documentation site follows (see "Documentation site").
5b. On the plugin page of the Jeedom Market, click **Synchroniser beta**. Without it the Market keeps serving the previous beta, even though `origin/beta` is up to date.
6. Once the Market is synchronised and `/fr_FR/changelog` shows the new section, post an announcement on community.jeedom.com: link to the changelog, two or three highlights, and the daemon restart instruction. Draft it for the author to review; never publish it unasked.
7. Stable release only: fast-forward `master`, tag `vX.Y.Z` on the published commit, then follow the Market procedure.

## Documentation site

GitHub Pages (`https://hlehoux2021.github.io/siadc09/fr_FR/`, linked from `plugin_info/info.json`) deploys from branch **`beta`**, folder `/docs` (Settings → Pages, legacy branch build). The site therefore always matches the published plugin and updates by itself when `publish-beta` runs: no manual step.

- Docs written on `dev` stay offline until the next `publish-beta`.
- Stable release only: switch the Pages source to `master` (`/docs`), since a stable does not come from `beta`.
- `master` stays the default branch for the "Run workflow" button; that is unrelated to the Pages source.
- Check after a publication: `/fr_FR/changelog` shows the new version section (rebuild takes one to two minutes).

## Market listing text

The description shown in Jeedom (and presumably on the Market page) comes from `description.fr_FR` in `plugin_info/info.json`. Jeedom applies `nl2br()` to it, so `\n` gives a line break. The Market page may keep its own hand-edited text: check it after a publication.
