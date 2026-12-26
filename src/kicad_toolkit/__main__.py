"""Entry point invoked by KiCad 9+/10 IPC plugin manager or CLI."""

from __future__ import annotations

import sys
from pathlib import Path

# When KiCad runs this file directly via entrypoint path, ensure `src/` is on sys.path.
_SRC_DIR = Path(__file__).resolve().parent.parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from kicad_toolkit.gui.main_window import run_gui  # noqa: E402


def main() -> None:
    run_gui()


if __name__ == "__main__":
    main()
