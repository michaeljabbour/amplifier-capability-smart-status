---
bundle:
  name: status-report
  version: 0.1.0
  description: Show the STATUS.md project board when a report is due

hooks:
  - module: hooks-status
    source: ./module
    config:
      # Command that runs status.py. Use an absolute path if `status` is not on PATH.
      status_command: ["status"]
      inject_on_prompt: true   # put the due board into context so the agent includes it
      show_on_complete: true   # show the due board to the user when a turn completes
---

# Status report

Counts turns on `prompt:submit` and, when `status due` says a report is due,
injects the board (ephemeral) so the agent includes it in its reply. On
`orchestrator:complete` it shows the board to the user if one is still due.
See the repo README for the STATUS.md format.
