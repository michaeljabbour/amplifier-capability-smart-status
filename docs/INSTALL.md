# Install

Needs git and Python 3.11 or newer. No network after the clone, no
dependencies, no daemon. The installer never pipes a download into a shell and
never edits a harness's settings files.

## One line

From a checkout of this repository:

```sh
python3 scripts/capability.py install
```

From GitHub (safe to rerun; it also updates an existing install):

```sh
git -C ~/.local/share/amplifier-capability-smart-status pull -q --ff-only 2>/dev/null || git clone -q https://github.com/michaeljabbour/amplifier-capability-smart-status ~/.local/share/amplifier-capability-smart-status && python3 ~/.local/share/amplifier-capability-smart-status/scripts/capability.py install
```

Run it again whenever you like. An identical rerun prints `unchanged` for
every target and writes nothing.

## Verify

```sh
python3 scripts/capability.py check     # receipts match, installed copy runs; PASS/FAIL lines
status --version
cd "$(mktemp -d)" && status init && status show
```

## Uninstall

```sh
python3 scripts/capability.py uninstall
```

It removes only the files listed in each install receipt and the launcher it
wrote. A rerun prints `nothing to uninstall`.

## What gets written

Skill folders are found automatically. A folder is used only when its harness
folder already exists:

| Harness folder | Skill folder |
| --- | --- |
| `~/.claude` | `~/.claude/skills/smart-status/` |
| `~/.agents` | `~/.agents/skills/smart-status/` |
| `~/.codex` | `~/.codex/skills/smart-status/` |
| `~/.config/opencode` | `~/.config/opencode/skills/smart-status/` |
| `~/.opencode` | `~/.opencode/skills/smart-status/` |
| `~/.gemini/config` | `~/.gemini/config/skills/smart-status/` |
| `~/.gemini` | `~/.gemini/skills/smart-status/` |

When none exists, `~/.agents/skills/smart-status/` is used. Each skill folder gets:

```
status/
  SKILL.md                                  the portable method agents follow
  scripts/status                            launcher (python3)
  scripts/amplifier_capability_smart_status/*.py  the stdlib library
  .capability-receipt.json                  version, source, git revision, sha256 per file
```

Plus one launcher, `~/.local/bin/status`, a three-line shell script that runs
the first skill folder's `scripts/status`. If that folder is not on `PATH`
the installer says so.

The installer prints every path it writes, then one `Next:` line.

## Flags

| Flag | Effect |
| --- | --- |
| `--dest DIR` | Use this skills folder instead of detecting (repeatable). `status/` is created inside it. |
| `--bin-dir DIR` | Put the launcher here instead of `~/.local/bin`. |
| `--bin-name NAME` | Name the launcher something else. fish has a builtin `status`, so fish users want `--bin-name pstatus`. |
| `--no-bin` | Write no launcher. Call `python3 <skill folder>/scripts/status` instead. |
| `--force` | Replace a folder or launcher the installer did not write, or files you edited. |

`python3 scripts/capability.py plan` shows what `install` would do and writes
nothing.

## What it refuses

- A `status/` skill folder with no receipt from this installer.
- Installed files you edited (their hash no longer matches the receipt). Your
  edit is left in place. The same applies to `uninstall`.
- A `status` launcher it did not write, for example another tool's `status`.

Each refusal writes nothing at all and says how to proceed.

## Harness hooks (optional, per project)

The install above makes the skill and the `status` command available. Hooks
that show the board automatically are added per project, and only after
printing exactly what will be written:

```sh
cd your-project
status install-hooks --harness claude-code   # prints the change; add --yes to write it
status install-hooks --harness git --yes
status install-hooks --harness agents-md --yes
```

The Amplifier bundle and the Claude Code plugin are described in the README.

## Verified and not verified

- Verified by `tests/test_install.py` in a temporary HOME: install, idempotent
  rerun, `check`, refusing an edited file, refusing a foreign folder and
  launcher, `--dest`, `plan`, the `~/.agents` fallback and a clean uninstall.
- Verified by hand in a temporary HOME holding `~/.claude` and `~/.codex`.
- Not verified: whether each harness discovers and loads the skill in a live
  session (Claude Code, Codex, OpenCode, Gemini). Installing places the files
  where those tools look; discovery and use are separate checks.
- Not verified on Windows. The launcher is a POSIX shell script.
