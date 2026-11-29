---
bundle:
  name: status
  version: 0.3.0
  description: >-
    Keeps a plain STATUS.md project board and shows it (progress grid, parallel
    work, blockers, what waits on you) when a report is due: the status skill
    plus a hook that counts turns and injects the board.

# Thin root: a lean host plus this bundle's behavior. Most users should add only
# the behavior to their existing host (see docs/INSTALL.md).
includes:
  - bundle: git+https://github.com/microsoft/amplifier-foundation@main#subdirectory=bundles/anchors/bundle.md
  - bundle: status:behaviors/status
---

@anchors:context/system.md
