# Handoff: amplifier-capability-smart-status

Read this, then `AGENTS.md` (repo rules), `docs/PLACEMENT.md` (why it is shaped
this way) and `docs/VALIDATION.md` (what is and is not proven). This repository
keeps its own board in `STATUS.md` and its history in `status/history.jsonl`:
run `status show`, `status log` or `status timeline` here.

## State (0.3.1, 2026-11-29)

- **Renamed in 0.3.1:** repository `amplifier-capability-smart-status` (GitHub redirects
  the old URL; the old Pages URL does not redirect), package
  `amplifier_capability_smart_status`, skill `smart-status` (Claude Code's built-in
  `/status` shadowed `status`). The `status` command is unchanged. Rerunning the
  one-liner migrates an old install; verified on the owner's machine.

- **Public:** https://github.com/michaeljabbour/amplifier-capability-smart-status (MIT),
  site at https://michaeljabbour.github.io/amplifier-capability-smart-status/ (built by
  `scripts/build_site.py` from repository sources; Pages workflow on push to main).
- **Shape:** a Skill over a deterministic Tool, engine None (right-shape placement).
  Not a Smart Tool; stdlib only; no daemon; no global settings changes.
- **Install:** the README one-liner (sh, zsh, fish; rerun says `unchanged`),
  `scripts/capability.py install | plan | check | uninstall`.
- **Board output:** the grid is byte-identical to the original 0.1.0 output.
  The sections below it changed once, with owner approval (proposals A-C):
  WAITING ON YOU and BLOCKED first, evidence gaps as one count line, a specific
  `gh: not used` reason. `tests/golden/` is the spec; `make check` enforces it.
- **History (0.3.0):** `status/history.jsonl`, append-only, ~70-100 bytes per
  change; `show --at`, `log`, `diff`, `timeline`, `milestone [--tag]`, `backfill`
  (inferred points are always marked inferred).
- **Checks:** 62 tests, golden identical, Pyright 0 errors, site check ok.

## Who did what

Claude Code: placement, reshape into a package and capability, installer, site,
proposals A-C, merging. Antigravity: the UX review (installer polish, Antigravity
skill path, `status set` validation and short flags, SKILL.md checkpoint rules,
fish-safe one-liner) and the history feature spec. A Claude subagent built the
history feature on `feature/history`.

## Verified versus unverified

Verified (dated in `docs/VALIDATION.md`): the GitHub one-liner in clean home folders
under sh, zsh and fish with an old `python3` first on PATH; the owner's real
install (6 skill folders, `check` 20/20); Claude Code, Codex and OpenCode finding
the skill and printing the board unprompted; Antigravity (self-reported).

Not measured: Gemini CLI (account needs `GOOGLE_CLOUD_PROJECT`), Amplifier (no
answer in 7 minutes; bundle and hook module never loaded live), hooks over a long
real session, real `gh` PR/CI triggers, the L1 behavior benchmark (planned in
`docs/PLACEMENT.md`, deliberately out of the 0.3.0 scope), any outside user.

## Next steps, if wanted

1. Run the L1 benchmark from `docs/PLACEMENT.md` and date it.
2. Load `behaviors/status.yaml` in Amplifier; fix the module `source:` if needed.
3. Set `GOOGLE_CLOUD_PROJECT` and repeat the Gemini CLI check.
4. Known edge: the history folder is `status/`, which would collide with an
   existing `status/` package in some projects; recording is then skipped silently.
