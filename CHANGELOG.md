# Changelog

## 0.2.0 (unreleased, 2026-11-29)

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

## 0.1.0 (2026-11-29)

- Initial `status.py`: STATUS.md board, due triggers (time, commits, turns,
  tokens, PR, CI, newly blocked), Claude Code / Amplifier / git / AGENTS.md
  adapters, 31 tests.
