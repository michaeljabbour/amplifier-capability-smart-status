"""amplifier-capability-smart-status: a harness-agnostic project status board.

The library is `core`; the `status` command is a thin wrapper around `main`.
"""

from .core import VERSION, StatusError, main, parse_status, render_board, render_full, render_grid

__version__ = VERSION
__all__ = ["VERSION", "StatusError", "main", "parse_status", "render_board", "render_full",
           "render_grid", "__version__"]
