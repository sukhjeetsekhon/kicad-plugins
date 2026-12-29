"""Entry point invoked by KiCad 9+/10 IPC plugin manager or CLI."""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

# When KiCad runs this file directly via entrypoint path, ensure `src/` is on sys.path.
_SRC_DIR = Path(__file__).resolve().parent.parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))


def _log_startup_error(exc: BaseException) -> None:
    try:
        log_dir = Path.home() / ".cache" / "kicad-toolkit"
        log_dir.mkdir(parents=True, exist_ok=True)
        (log_dir / "startup.log").write_text(
            "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
            encoding="utf-8",
        )
    except Exception:
        pass


def main() -> None:
    try:
        from kicad_toolkit.gui.main_window import run_gui

        run_gui()
    except Exception as exc:
        _log_startup_error(exc)
        raise


if __name__ == "__main__":
    main()
