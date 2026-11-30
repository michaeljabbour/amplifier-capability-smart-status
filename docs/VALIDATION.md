# Local validation — 2026-11-29

**L0 conformance passes locally on macOS with Python 3.15.2; no harness has been driven in a live session.**
Public source at https://github.com/michaeljabbour/amplifier-capability-smart-status
(2026-11-29). No users or outside usefulness are claimed.

## Checks run

| Check | Command | Result | Date |
| --- | --- | --- | --- |
| Unit tests | `python3 -m unittest discover -s tests` | 60 passed (34 core incl. golden, entry points and `set` validation; 7 install incl. Antigravity discovery, parent cleanup, and `sh`/`fish` one-liner; 19 history) | 2026-11-29 |
| History (0.3.0) | `python3 -m unittest tests.test_history` | 19 passed: only-changes records, no duplicate appends, append-only bytes, removal, malformed lines skipped, read-only project silent, replay by date/milestone, diff (moved, unblocked, newly blocked/waiting incl. new tracks, added, removed), timeline, `show --at` by milestone and date, `git show` fallback for boards older than history, milestone `--tag` and existing-tag refusal (real git), backfill idempotent with no tracked progress, finished-weeks-only counts, merged PRs via a fake `gh` runner, golden unaffected | 2026-11-29 |
| History size budget | `test_size_budget` (8 tracks, 29 single-track reports with a 22-character state) | every line < 300 bytes; measured 70–130 bytes for a typical single-track change in a smoke run | 2026-11-29 |
| Golden output (15 cases from 0.1.0) | `python3 tests/golden_cases.py` | all identical (golden captured from 0.1.0 `status.py` at db80450; only the JSON `version` value is masked) | 2026-11-29 |
| Type check | `pyright` | 0 errors (was 17), pyright 1.1.410, pythonVersion 3.11 | 2026-11-29 |
| Install round trip (temp HOME) | `tests/test_install.py` | 7 passed: install, rerun unchanged, edited file refused, foreign dest refused, Antigravity `~/.gemini/config/skills` discovery, uninstall clean (tidies created `skills/` only), one-liner tested under `sh` and `fish` (fresh, rerun unchanged, clone error surfaced) | 2026-11-29 |
| Installed check | `python3 scripts/capability.py check` | 7 PASS lines in a temp HOME with `~/.claude` and `~/.codex` | 2026-11-29 |
| Verify after install | `status --version`; `status init && status show` in a temp dir | `0.2.0`; board rendered; `install-hooks --harness claude-code` from the installed copy pointed hooks and the copied skill at the installed launcher | 2026-11-29 |
| Runs without git and gh | CLI tests with PATH emptied | covered by `CliTests` (no git, no gh on PATH) | 2026-11-29 |
| Session scoping (0.4.0) | `SessionTests`, `ClaimTests`: two sessions in one project, an untouched session, separate schedules, rename/remove, claim | each session sees only its tracks; an untouched session gets no hook output; `--all` and no-session runs show everything. Not yet observed across real concurrent terminals. | 2026-11-29 |
| Rename migration (0.3.0 -> 0.3.1) | the new README one-liner on the owner's real install | 6 old `status` skill folders removed, `smart-status` installed in all 6, old-name launcher updated, `check` 20 PASS / 0 FAIL; `tests/test_install.py` covers old receipts and the old launcher marker | 2026-11-29 |
| Antigravity global skill discovery | Inspected live Antigravity session `<skills>` list and built-in `agy-customizations/SKILL.md` | Verified: Antigravity discovers global skills from `~/.gemini/config/skills/` and `~/.agents/skills/`, **not** `~/.gemini/skills/`. Installer updated to target `~/.gemini/config/skills/` when `~/.gemini/config` exists. Live invocation of the installed `status` skill inside Antigravity: verified by the Antigravity session itself on 2026-11-29 (self-reported). | 2026-11-29 |

## Verified versus unverified

| Surface | Status |
| --- | --- |
| CLI and library | Verified by unit, golden and CLI tests; `python3 -m amplifier_capability_smart_status` and `status.py` both work. |
| Installer (install / rerun unchanged / check / uninstall) | Verified by hand: install, rerun `unchanged`, verify, check, uninstall then `nothing to uninstall`, no files left in the temp HOME. Not yet run against the real HOME. |
| Claude Code | Verified 2026-11-29: the installed skill was discovered in a live session, and `claude -p` in a fresh fictional project answered "where are we?" by printing the board unprompted. Hooks (`install-hooks`) not exercised live. |
| Amplifier bundle, behavior and hook module | Unverified: not loaded in a live Amplifier session. `behaviors/status.yaml` module `source:` updated from `status:adapters/amplifier/module` to `git+https://github.com/michaeljabbour/amplifier-capability-smart-status@main#subdirectory=adapters/amplifier/module`; live resolution not measured. |
| Antigravity | Global skill discovery paths verified (`~/.gemini/config/skills/` and `~/.agents/skills/`; `~/.gemini/skills/` is not scanned). Live activation: self-reported by the Antigravity session on 2026-11-29. |
| Codex, OpenCode | Verified 2026-11-29: `codex exec` and `opencode run` in a fresh fictional project printed the board for "where are we?" without being told about the skill. |
| Gemini CLI | Not measured: the run stopped at authentication (the account needs `GOOGLE_CLOUD_PROJECT`), before the skill could be used. |
| Amplifier (default bundle) | Not measured: `amplifier run --mode single` produced no answer within 7 minutes. The bundle and hook module have not been loaded live. |
| History and time travel | Verified by unit tests in temp git repos. Not measured: backfill against a real repository's `gh pr list` output, very long histories (thousands of lines), and how agents use milestones in live sessions. |
| git post-commit hook | Covered by one real-git unit test (commit trigger); the installed hook script itself was not exercised. |
| PR and CI triggers | Unit tests with synthetic gh data only; never run against a real repository's gh output. |

## Evidence limits

The golden cases use a fixed clock, `TZ=UTC` and synthetic git/gh signals.
They prove the rendering did not change; they do not prove the triggers fire
at the right moments in a real session. The L1 benchmark in
`docs/PLACEMENT.md` is a plan until a dated run exists.
