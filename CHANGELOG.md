# Changelog

## 0.4.1 (2026-11-30)

- Fix: in an agent session the board was shown twice per turn (once in the reply,
  again by the Stop hook in grey) with "N commits since last report" right after a
  report. Commits were counted from the project's last report instead of the
  session's. They now count from the session's own report; a regression test with
  real git covers it.

## 0.4.0 (2026-11-29)

- Several terminals, one project: each agent session has its own report schedule
  and sees only the tracks it set or claimed. A session that never touched the
  board gets no automatic report (observed: a session doing unrelated maintenance in
  the same folder received the whole project board, and its report consumed the
  other session's). `status show --all` shows everything; outside a session nothing
  changes. New `status claim [TRACK ...] [--all]`. The session id comes from the hook
  payload, `CLAUDE_CODE_SESSION_ID`, or `STATUS_SESSION`.
- Fix: a bare date in `status show --at`/`diff` now means that day in local time, not
  UTC (in a US evening, `--at today` missed the evening's reports).

## 0.3.1 (2026-11-29)

- The project is renamed amplifier-capability-status -> amplifier-capability-smart-status
  (repository, checkout folder `~/.local/share/amplifier-capability-smart-status`,
  Python package `amplifier_capability_smart_status`, site URL). The installer still
  recognises receipts and the launcher written under the old name, so a rerun of the
  new one-liner migrates an existing install. GitHub redirects the old repository URL.
- The skill is renamed `status` -> `smart-status` (owner's choice): Claude Code has a
  built-in `/status` command, so `/status` never reached the skill. The `status`
  terminal command is unchanged. Rerunning the installer removes the old `status`
  skill folders it wrote (an edited copy is kept and reported) and installs
  `smart-status`; `uninstall` removes either.
- `install-hooks --harness claude-code` no longer copies the skill into the project
  when it is already installed in `~/.claude/skills`, so it is not loaded twice.
- `install-hooks --harness claude-code` adds `.claude/settings.local.json` to the clone's
  `.git/info/exclude` when git does not already ignore it (shown in the plan first), so
  the personal file with an absolute path is not committed by accident.
- SKILL.md: the description now says to use it whenever a project has a STATUS.md
  and the user says "status", and never to hand-draw a status table or grid
  (observed: an agent drew its own release-gate grid instead of the board). It also
  tells the agent to mention `install-hooks` once where no hooks are installed.

## 0.3.0 (2026-11-29)

- History: `status/history.jsonl`, committed and append-only. Reports, `status set`
  and report-marking hooks append one compact line (only the changed fields, about
  100 bytes) when the tracked state changed; never duplicated, never rewritten.
- Time travel: `status show --at <date|commit|milestone>` (replays history, falls back
  to `git show <rev>:STATUS.md`), `status log`, `status diff A [B]`, `status timeline`.
- Milestones: `status milestone NAME [--track T] [--tag]`; `--tag` creates
  `status/<slug>` and refuses an existing tag.
- `status backfill`: git-only inference (first commit, tags, finished weeks' commit
  counts, merged PRs through gh). Always marked inferred; never tracked progress.
- Board sections, approved by the owner 2026-11-29 (proposals A-C from the Antigravity
  review): WAITING ON YOU and BLOCKED now come before RUNNING IN PARALLEL; tracks
  without evidence collapse into one count line; `gh: not used` names the actual
  reason. The grid itself is byte-identical; the golden files were regenerated only
  for those sections.
- Released: `status/history.jsonl`, the board and this repo's own `STATUS.md` are
  committed; the review's skill-discovery fixes from 0.2.x are included.

## 0.2.0 (2026-11-29)

- Placed with right-shape: a Skill over a deterministic Tool, engine None
  (`docs/PLACEMENT.md`). Not a Smart Tool.
- Reshaped into an amplifier capability: `capability.json`
  (`amplifier-capability/v1`), root `bundle.md` and `behaviors/status.yaml`,
  `AGENTS.md`, `docs/INSTALL.md`, `docs/VALIDATION.md`, `Makefile`.
- Logic moved into the stdlib package `src/amplifier_capability_status/`;
  `status.py` is now a thin wrapper, so existing hook commands keep working.
- Skill renamed `status-report` to `status` (`skills/status/SKILL.md`); the
  Claude Code plugin is now named `status`.
- One-line, idempotent installer `scripts/capability.py`
  (`install` / `check` / `uninstall`) that auto-detects skill folders, prints
  what it wrote and refuses files it did not write.
- Golden output (`tests/golden/`) captured from 0.1.0 before the move; the
  board renders byte for byte the same.
- Fixed the Pyright errors (`Path | None` passed where `Path` was expected; the
  tests' unresolved import).
- UX review pass (`review/ux-pass`):
  - Installer detects Antigravity's `~/.gemini/config/skills/` folder, tidies
    installer-created empty `skills/` folders on `uninstall`, and normalizes
    `PATH` checks.
  - Install one-liner in `README.md` and `docs/INSTALL.md` works in `sh`,
    `zsh`, and `fish` and surfaces `git clone` errors (tested under `sh` and
    `fish`); `README.md` opens with the project promise above the install block.
  - `status set` validates `--percent` (rejects non-numeric values instead of
    silently writing `0`), applies `--clear-evidence` / `--unblock` /
    `--done-waiting` before setting replacement values, rejects blank track
    names, and adds `-p`, `-s`, `-o`, `-e` short flags.
  - `skills/status/SKILL.md` separates on-demand status requests from silent
    checkpoint checks (`STATUS due && STATUS show`) and reminds agents to mark
    finished tracks `--inactive`.
  - Fixed `behaviors/status.yaml` hook module `source:` to a valid `git+https`
    subdirectory URI, synced `adapters/amplifier/module/pyproject.toml` to
    `0.2.0`, and removed stale `adapters/amplifier/bundle.md`.

## 0.1.0 (2026-11-29)

- Initial `status.py`: STATUS.md board, due triggers (time, commits, turns,
  tokens, PR, CI, newly blocked), Claude Code / Amplifier / git / AGENTS.md
  adapters, 31 tests.
