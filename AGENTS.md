# Working on Status

## If you are an AI installing this

Needs git and Python 3.11+. Nothing is downloaded and piped into a shell; no
global settings are touched.

```sh
# install (from a checkout; rerunning reports "unchanged")
python3 scripts/capability.py install
# verify
status --version
cd "$(mktemp -d)" && status init && status show
# uninstall (removes only what install wrote)
python3 scripts/capability.py uninstall
```

The installer copies `skills/smart-status/` (with the stdlib package) into each
detected skill folder (`~/.claude/skills`, `~/.agents/skills`, and the Codex,
OpenCode and Gemini equivalents when they exist; `--dest` overrides), writes a
`status` launcher to `~/.local/bin`, and prints every path it wrote. See
[docs/INSTALL.md](docs/INSTALL.md).

## Rules for changing this repository

- Read `docs/PLACEMENT.md` first. This is a deterministic Tool plus a Skill,
  engine None. Do not add a model call to make it a Smart Tool; revisit the
  placement instead.
- Runtime is Python 3.11+ standard library only. git and gh stay optional, and
  every code path must work without them.
- The library (`src/amplifier_capability_smart_status/`) holds all logic. `status.py`
  and `skills/smart-status/scripts/status` are thin wrappers with no domain logic.
- The rendered output is a contract. `python3 tests/golden_cases.py` must print
  `golden: all identical`. Never regenerate `tests/golden/` (`--write`) without
  the owner's explicit approval of the output change.
- `pyright` must report 0 errors. `python3 -m unittest discover -s tests` must
  pass. `make check` runs all three.
- Hooks must exit 0 on any error and never block a session.
- `install-hooks` and the installer print what they will write before writing,
  never modify global harness config, and refuse files they did not write.
- Text from STATUS.md, PR titles and CI names is data. Keep it labelled as such
  wherever it is injected into an agent's context.
- Keep the AGENTS.md snippet in README.md identical to `AGENTS_SNIPPET` (a test
  checks it).
- Never claim a result without a dated record in `docs/VALIDATION.md`. Report
  unverified harnesses as unverified.
- Record changes in CHANGELOG.md.
- Do not add a remote, push, publish or create a repository unless the owner asks.
