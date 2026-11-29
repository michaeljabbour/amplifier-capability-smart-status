# Review brief: UX and capability pass

For a second agent (for example Antigravity) reviewing this repository after
the 0.2.0 reshape. Read `AGENTS.md`, `docs/PLACEMENT.md` and
`docs/VALIDATION.md` first.

## Goal

Make `status` easier and more pleasant to install, use and trust, for both
people and AI agents, **without breaking any of the constraints below**.
Return findings ranked by impact, then implement the ones that don't touch
the grid's output.

## Constraints (owner's, non-negotiable)

1. **The status grid output stays byte-for-byte identical.** The spec is
   `tests/golden/*.txt`; `python3 tests/golden_cases.py` must print
   `all identical`. To propose a visible change, show it as a diff of the
   golden files and **stop for owner approval**. Never regenerate them yourself.
2. **One-line install that any AI can run, safe to rerun**, with verify and
   uninstall (README first screen, `docs/INSTALL.md`). Needs only git and
   Python 3.11+, never pipes a download into a shell, and a rerun says `unchanged`.
3. **Runtime is stdlib only.** git and `gh` are optional. No daemons.
4. **No global side effects.** Never edit `~/.claude/settings.json` or any
   harness's global config. Project hooks are written only after printing
   them, and only with `--yes`.
5. **Placement holds:** a Skill over a deterministic Tool, engine None. Don't
   add a model-powered feature just to qualify as a Smart Tool. If you think one
   is justified, write it up with the L1 benchmark from `docs/PLACEMENT.md`.
6. **Be honest.** Record what you verified, with dates, in `docs/VALIDATION.md`.
   Write "not measured" for anything you didn't verify.
7. **Git:** work on a branch (`review/ux-pass`), commit in small logical
   steps, `make check` green on every commit. Do not push to `main` or open
   a PR without asking the owner.

## Questions to answer

**Installation (an AI is the user):**
- Starting from nothing but the README, how many steps did you need? Where did you hesitate?
- Is the installer output (`installed:` / `unchanged:` / `Next:`) clear enough to act on?
- In this harness: does the skill get discovered from `~/.gemini/skills/status`
  (or wherever Antigravity looks)? Record the result in `docs/VALIDATION.md`.

**Daily use:**
- `status set` ergonomics: flag names, prefix matching, error messages.
- `status show` sections other than the grid (PARALLEL, BLOCKED, WAITING ON
  YOU, EVIDENCE, SIGNALS): wording, ordering, what's missing. Any change there
  also changes the golden files, so propose it first (constraint 1).
- `skills/status/SKILL.md`: would an agent following it report at the right
  moments, and not too often?

**Repository:**
- Does a stranger understand the promise from the first screen of the README?
- Is any file, adapter or doc dead weight? Propose removing it before adding anything.
- Can the Amplifier `behaviors/status.yaml` module `source:` actually be loaded?

## Done looks like

- A short findings list (impact, evidence, proposed fix).
- Commits on `review/ux-pass` for the fixes that leave the output unchanged.
- Golden diffs left as proposals for any visible change.
- `docs/VALIDATION.md` updated with dated harness results.
- `make check` green.
