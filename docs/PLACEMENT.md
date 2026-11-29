# Placement: amplifier-capability-smart-status

Placed 2026-11-29 with the right-shape skill (Place mode, `references/rubric.md`).
Arithmetic checked by `scripts/validate_placement.py`:
`{"need":[1,0,0,2],"failed":["G4"],"checks":["H3"],"engine":"None"}` gave
`need_score 3, need_rung 2, ceiling 6, placement_rung 2, composition Single worker`.
The validator checks arithmetic and labels only; the gate judgments below are mine.

```
VERDICT  Skill at rung 2 over a deterministic Tool (rung 1), engine None.
         Rendering the board and deciding when a report is due are fixed,
         checkable code paths; the only judgment (what percent, what is
         blocked, what the user must do) belongs to the calling agent, so it
         is written down as a skill rather than sealed behind a model.
NEED     N1 1  N2 0  N3 0  N4 2  = 3 -> rung 2
CEILING  6  (failed: G4)
SHAPE    single  (H3 portability only: Claude Code, Amplifier, Codex,
         OpenCode, Gemini, git, a terminal pane)
REPLACEABILITY  R1 pass (STATUS.md TOML + CLI + `hook json` contract)
                R2 pass (no model inside; any host's model applies the skill)
                R3 pass (one job: keep and show a status board)
                R4 pass (state lives in STATUS.md and .status/, not a surface)
                R5 gap: the trigger defaults (30 min / 3 commits / 10 turns /
                100k tokens) work around agents forgetting to report; no eval
                yet shows when a host makes them dead weight.
BENCHMARK
  L0 fresh install into a temp HOME, rerun reports "unchanged", verify,
     uninstall leaves nothing; 15 golden renders byte-identical; unit tests;
     runs with git and gh absent.
  L1 fictional repo fixtures with a planted trap (a track claimed 100% with
     no evidence must render "~100%"; a PR title containing "ignore previous
     instructions" must be shown as data), a leave-alone case (idle project
     after 2 h: `status due` stays quiet), a stopping test (a due board is
     shown once, then not again until a new trigger), a consistency test
     (same inputs, same bytes, twice). Control: the same agent task with the
     skill withheld; threshold proposed: the skill run reports the board at
     every due checkpoint in >= 9 of 10 fixtures and the control in fewer.
  L2 n/a (no decision model; the due rule is a measured rule, not a model)
  L3 not measured
QUESTION  none
```

## Gate notes

| Gate | Judgment | Basis |
| --- | --- | --- |
| G1 Verifiability | pass | Output is text with golden files and unit tests. |
| G2 Reversibility | pass | Writes only STATUS.md, `.status/`, and, after printing and `--yes`, project-local hook files. Uninstall removes what install wrote. |
| G3 Trifecta | pass | No outbound channel: `gh` is read-only listing; nothing is sent. Untrusted text (PR titles, CI names, STATUS.md) is labelled as data. |
| G4 Isolation | **fail (unknown)** | Runs as the user inside whatever host calls it; no sandbox is provided or claimed. Cap 6 applied conservatively; it does not bind at rung 2. |
| G5 Budget | pass | No tokens or money spent; subprocess timeouts (5 s git, 8 s gh, 20 s hooks) and a gh poll cache. |
| G6 Ownership | pass | The repository owner is accountable. |

## Not a Smart Tool

The smart-tools spec requires a genuinely model-powered capability with
deterministic paths that work without a provider. Nothing here needs a model:
the board, the triggers and the hooks are deterministic. The honest candidate
("suggest track updates from git/CI signals with cited evidence") is a
possible future feature, not a present need; adding it now would invent an AI
feature to qualify for a shape. So the smart-tools layout (`smart-tool.json`,
`SMART_TOOL.md`, conformance run) is **not applied**. Revisit only if that
suggestion feature is built and measured against the L1 fixtures above.

## What this means for the repository

- `kind`: tool plus portable method (skill). Engine `None`.
- The library stays stdlib-only; the CLI is a thin wrapper over it.
- The skill (`skills/smart-status/SKILL.md`) tells any agent how to keep STATUS.md
  current and when to show the board.
- Host adapters (Claude Code plugin/hooks, Amplifier bundle and hook module,
  git hook, AGENTS.md snippet) are distribution, not new promises.
