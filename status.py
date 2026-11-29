#!/usr/bin/env python3
"""Compatibility entry point: `python3 status.py ...` runs the `status` CLI from this checkout.

The implementation lives in src/amplifier_capability_smart_status/. The Claude Code plugin
hooks and older install-hooks output call this file, so it stays.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from amplifier_capability_smart_status.core import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
