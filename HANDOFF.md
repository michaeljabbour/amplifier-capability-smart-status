# Handoff: amplifier-capability-status

You're picking this up in a fresh session. Read this file, then `README.md`, `status.py` and `tests/`, before changing anything.

## What the owner wants (in their words)

> "I really like your status report style and approach. It would be great if we built a smart tool or something that enables that for any project... also noting what is parallel, if there is anything that is blocked, etc... simplest capability possible compatible with all harnesses that runs at appropriate intervals a user would expect by time or tokens spent or commits or PRs or whatever."

> "Regardless of the shape we choose, it needs to be super easy for any AI to install it."

They like the grid **exactly as it renders today** (see `examples/STATUS.md` and `README.md`):

```
TRACK                              PROGRESS                 STATE
─────────────────────────────────────────────────────────────────────────
Plain terminal 0.4.0               █████████░  90%          Done; needs tablet test
Warp: runs on emulator             ████████░░  75%          Live now on your screen
Warp: on your tablet               ░░░░░░░░░░   0%          Waiting on you
─────────────────────────────────────────────────────────────────────────
WARP PORT OVERALL                  ██████░░░░  60%
```

It's followed by RUNNING IN PARALLEL, BLOCKED (with who unblocks), WAITING ON YOU, EVIDENCE and SIGNALS. Keep that output byte-for-byte unless your placement requires a change, and capture golden output from the current code first so you can prove it.

## Current state (commit `5581260`, local only, no remote)

- **Source of truth:** `status.py`, one stdlib-only file (Python 3.11+). The board is `STATUS.md` with a TOML block between `+++` lines.
- **Commands:** `show`, `init`, `set`, `due`, `json`, `watch`, `tick`, `sync`, `hook`, `install-hooks`.
- **Due triggers (all configurable in `[due]`):**
  - 30 minutes, only if there was activity
  - 3 commits
  - 10 turns
  - 100k tokens, if a harness passes a count
  - a PR opened or merged, or CI finished (via `gh`)
  - newly blocked or waiting-on-user
- **Adapters:** an AGENTS.md snippet, a Claude Code plugin (`.claude-plugin/`, `hooks/hooks.json`, `skills/status-report/`), `adapters/claude-code/settings.example.json`, `adapters/amplifier/` (bundle + hooks module), `adapters/git/post-commit`.
- **Tests:** `python3 -m unittest discover -s tests` gives 31 passing, about 20 s (Python startup is slow on this Mac).
- **Known problems:** 17 Pyright errors (`Path | None` passed where `Path` is expected in status.py, roughly lines 630–760; the tests' `import status` is unresolved).
- **Unverified:** not loaded in a live Claude Code or Amplifier session; Codex, OpenCode and Gemini only through the AGENTS.md text; PR/CI triggers tested only by unit tests.

## Your job

### 1. Apply Right Shape first
The skill is installed at `~/.claude/skills/right-shape/`; ask for it by name.
- **Placement card:** Shape (Tool / Smart Tool / Skill / Agent / Team), Freedom rung, Engine, the safety ceiling, and the test the result must pass. Save it as `docs/PLACEMENT.md`.
- **Expect a small answer:** most of this is a deterministic **Tool** plus a **Skill** that tells agents to keep `STATUS.md` current.
- **Don't invent an AI feature to qualify as a Smart Tool.** The smart-tools spec *requires* a genuinely model-powered capability, and requires deterministic paths to work with no provider configured.
- **If the placement does say Smart Tool,** an honest candidate is turning git/CI/agent signals plus a free-text log into *suggested* track updates and percentages with cited evidence, behind an optional provider.

### 2. Reshape to the owner's capability shape
Reference: https://github.com/michaeljabbour/amplifier-capability-right-shape (clone it read-only; a copy may still be at `/tmp/ref-rs`).
- **Manifest:** `capability.json` with `contract_version: amplifier-capability/v1`, `kind`, `promise`, `surfaces`, `portable_method`, `interfaces`, `install_commands`, `engine`.
- **Amplifier:** `bundle.md`, `behaviors/status.yaml`.
- **Portable method:** `skills/status/SKILL.md`.
- **Install:** `scripts/capability.py` with `install` / `check` / `uninstall` (refuses conflicts, no global side effects).
- **Docs and plumbing:** `AGENTS.md`, `CHANGELOG.md`, `docs/INSTALL.md`, `docs/VALIDATION.md`, `Makefile` (`test`, `check`), `tests/`. The static site is optional and can come later.

### 3. If and only if it's a Smart Tool
Follow https://github.com/microsoft/amplifier-smart-tools (clone it read-only; a copy may be at `/tmp/ref-st`). Read `spec/` and `conformance/`.
- **Library and CLI:** the library is the tool, e.g. `src/amplifier_capability_status/` with a `pyproject.toml`. The CLI is a thin wrapper with no domain logic, and `--help` text comes from the library.
- **Manifest:** `SMART_TOOL.md` (YAML front matter) beside the code, named by `smart-tool.json` at the distribution root.
- **Conformance:** pass `uv run <ref-st>/conformance/run.py .` and record the verdict in `docs/VALIDATION.md`.

### 4. Make it trivially easy for any AI to install (hard requirement)
- **One copy-paste line** on the README's first screen. It needs only git and Python 3.11+, works offline after clone and never pipes a download into a shell.
- **Idempotent:** a rerun reports "unchanged".
- **Auto-detect skill folders:** `~/.claude/skills`, `~/.agents/skills`, and Codex/OpenCode/Gemini equivalents when they exist. `--dest` overrides.
- **Print exactly what was written,** then the single next step.
- **An "If you are an AI installing this" section** at the top of README.md and in AGENTS.md: install, verify (`status --version`; `status init && status show` in a temp dir), uninstall.
- **A test** that installs into a temp dir, reruns idempotently, verifies, then uninstalls.

### 5. Finish
- **Port all 31 tests and keep them passing;** add tests for any new API or AI path, with a mocked provider.
- **Fix the Pyright errors.**
- **Prove the grid is byte-identical** to the golden output.
- **Rewrite this HANDOFF.md** with what you did, what's verified, and ranked next steps.
- **Commit** in logical steps.

## Constraints
- **Local only:** don't create a GitHub repo or push without the owner saying so.
- **No global changes:** don't modify `~/.claude/settings.json` or any global config. Hooks go into a target project only after printing what will be written.
- **Keep it simple:** no daemons; the runtime stays stdlib-only (optional `git` and `gh`).
- **Be honest:** report what's verified versus unverified.

## Context
This came out of a session building **Pocket Workbench** (`~/dev/pocket-workbench`), an Android tablet terminal with a Warp port in progress. Its status grid is the original example. That project is separate; don't edit it from here.
