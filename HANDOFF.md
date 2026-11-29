# Handoff: amplifier-capability-status

Read this, then `AGENTS.md` (repo rules), `docs/PLACEMENT.md` (why it is shaped
this way) and `docs/VALIDATION.md` (what is and is not proven).

## What was done (2026-11-29, local only, nothing pushed)

1. **Golden output captured first** from the untouched 0.1.0 `status.py`
   (commit `db80450`): 15 deterministic cases in `tests/golden/`, driven by
   `tests/golden_cases.py` (fixed clock, `TZ=UTC`, synthetic git/gh). The only
   later edit to the golden files masks the JSON `"version"` value.
2. **Placed with right-shape** (`docs/PLACEMENT.md`): a Skill at rung 2 over a
   deterministic Tool, engine None. Need 3 → rung 2, ceiling 6 (G4 unknown).
   **Not a Smart Tool**, so the smart-tools spec was deliberately not applied.
3. **Reshaped to the capability contract:**
   - Library `src/amplifier_capability_status/` (`core.py` is the old
     `status.py`, stdlib only); `python3 -m amplifier_capability_status`;
     `pyproject.toml` exposes a `status` console script.
   - `status.py` at the root is now a thin wrapper (plugin hooks still call it).
   - `capability.json` (`amplifier-capability/v1`, kind `tool` + portable
     method, engine `None`), `bundle.md`, `behaviors/status.yaml`.
   - Portable method `skills/status/SKILL.md` + launcher `skills/status/scripts/status`.
     The skill was renamed from `status-report`; the plugin is now `status`.
   - `scripts/capability.py install | plan | check | uninstall`: auto-detects
     `~/.claude`, `~/.agents`, `~/.codex`, OpenCode and Gemini skill folders
     (`--dest` overrides), writes SHA-256 receipts, refuses foreign or edited
     files without `--force`, rerun prints `unchanged`, writes a `status`
     launcher to `~/.local/bin` (`--no-bin`, `--bin-name pstatus` for fish).
   - `AGENTS.md`, `CHANGELOG.md`, `docs/INSTALL.md`, `docs/VALIDATION.md`,
     `Makefile` (`make check` = tests + golden + pyright), `pyrightconfig.json`.
4. **Pyright: 17 errors → 0.** `_root()` now always returns `Path`; `_find()` is
   the optional variant. Also fixed a latent `None - float` in `render_sections`.
5. **Tests: 37 pass** (the original 31, plus golden, entry points and 4 install tests).

## Verified versus unverified

Verified locally: tests, golden byte-identity, pyright, install round trip
in a temp HOME (install → `unchanged` → verify → check → uninstall → clean).

Unverified: any live Claude Code, Amplifier, Codex, OpenCode or Gemini
session; the Amplifier `status:adapters/amplifier/module` source form; real
`gh` PR/CI data; the installer against your real HOME. Details in `docs/VALIDATION.md`.

## Try it with your tools

```sh
python3 scripts/capability.py plan        # preview, writes nothing
python3 scripts/capability.py install     # into every detected skill folder
status --version && cd "$(mktemp -d)" && status init && status show
python3 scripts/capability.py uninstall
```

Claude Code without installing: `claude --plugin-dir .` (skill appears as
`/status:status`). Per project: `status install-hooks --harness claude-code`.

## Next steps, ranked

1. Drive one live session each in Claude Code and Codex after `install`;
   record discovery, hook firing and a reported board in `docs/VALIDATION.md`.
2. Load `behaviors/status.yaml` in Amplifier and fix the module `source:` if
   the bundle-relative form does not resolve.
3. Publish (owner decision): create the repo, then the README one-liner works.
4. Run the L1 benchmark in `docs/PLACEMENT.md` (trap, leave-alone, stopping,
   consistency, skill-withheld control) and date it.
5. `uninstall` leaves an empty `skills/` folder it created; tidy that.

## Brief for a reviewer (for example Anti Gravity)

Goal: refine the UX and capabilities without breaking the contract.

- **Hard rules (from `AGENTS.md`):** stdlib only at runtime; `make check` must
  pass; the golden files are the spec for the grid. Do not regenerate them
  unless the owner approves a visible change. Propose changes to the output as
  a diff of `tests/golden/*.txt` first.
- **Worth reviewing:** wording of the installer output and the `Next:` line;
  the SKILL.md instructions (are agents reliably reporting at checkpoints?);
  `status set` ergonomics (fuzzy track matching, multiple flags); whether the
  README's first screen is enough for a stranger to install.
- **Capability ideas, not yet justified:** a `status suggest` that proposes
  track updates from git/CI signals with cited evidence. It would make this
  a Smart Tool and needs an optional provider plus the L1 fixtures first.
  Don't add it just to qualify for the shape.
- **Out of scope:** daemons, global settings edits, network calls beyond `gh`.
