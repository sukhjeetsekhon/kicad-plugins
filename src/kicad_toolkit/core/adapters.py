"""Editor adapter layer decoupling tool math from KiCad's live API.

`PcbIpcAdapter` connects to KiCad 9+/10 via the official IPC API (`kipy`).
`SchematicAdapterStub` defines the future slot for Schematic Editor support.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .models import BoundingBox, ItemSnapshot, ItemTransform, Vec2


class AdapterError(RuntimeError):
    """Raised when an editor adapter cannot connect or apply edits."""


class EditorAdapter(Protocol):
    """Common interface for live PCB / Schematic editor backends."""

    @property
    def name(self) -> str:
        """Human-readable adapter name."""
        ...

    def get_selected_items(self) -> list[ItemSnapshot]:
        """Return snapshots of currently selected footprints/symbols."""
        ...

    def apply_transforms(self, transforms: Sequence[ItemTransform], description: str) -> int:
        """Apply position/orientation transforms in a single undoable commit.

        Returns the number of items updated.
        """
        ...


class SchematicAdapterStub:
    """Placeholder adapter for future KiCad Schematic Editor support."""

    @property
    def name(self) -> str:
        return "Schematic Editor (planned)"

    def get_selected_items(self) -> list[ItemSnapshot]:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API. "
            "Use the PCB Editor tab for now."
        )

    def apply_transforms(self, transforms: Sequence[ItemTransform], description: str) -> int:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )


class PcbIpcAdapter:
    """Live KiCad 9+/10 PCB Editor adapter using `kipy` (kicad-python)."""

    def __init__(self, socket_path: str | None = None, timeout_ms: int = 5000) -> None:
        self._socket_path = socket_path
        self._timeout_ms = timeout_ms
        self._kicad = None

    @property
    def name(self) -> str:
        return "PCB Editor (IPC)"

    def _connect(self):
        if self._kicad is not None:
            return self._kicad
        try:
            from kipy import KiCad
        except ImportError as exc:
            raise AdapterError(
                "Missing dependency 'kicad-python' (kipy). "
                "Install it with: pip install kicad-python"
            ) from exc

        try:
            kwargs: dict[str, object] = {"timeout_ms": self._timeout_ms}
            if self._socket_path:
                kwargs["socket_path"] = self._socket_path
            self._kicad = KiCad(**kwargs)
            return self._kicad
        except Exception as exc:
            raise AdapterError(
                "Could not connect to KiCad IPC API. "
                "Ensure KiCad is running and 'Enable KiCad API' is checked in "
                "Preferences -> Plugins."
            ) from exc

    def _get_board(self):
        kicad = self._connect()
        try:
            return kicad.get_board()
        except Exception as exc:
            # Reset cached client so the next action retries connection cleanly.
            self._kicad = None
            raise AdapterError(f"Could not access active PCB board: {exc}") from exc

    def get_selected_items(self) -> list[ItemSnapshot]:
        board = self._get_board()
        from kipy.board_types import FootprintInstance

        try:
            selection = board.get_selection(types=[FootprintInstance])
        except TypeError:
            selection = [
                item for item in board.get_selection() if isinstance(item, FootprintInstance)
            ]

        footprints = list(selection)
        if not footprints:
            return []

        bboxes = {}
        try:
            bbox_list = board.get_item_bounding_box(footprints, include_text=False)
            if bbox_list and len(bbox_list) == len(footprints):
                for fp, bb in zip(footprints, bbox_list, strict=True):
                    bboxes[str(fp.id.value)] = bb
        except Exception:
            bboxes = {}

        snapshots: list[ItemSnapshot] = []
        for fp in footprints:
            fp_id = str(fp.id.value)
            pos = Vec2(int(fp.position.x), int(fp.position.y))
            angle = float(getattr(fp.orientation, "degrees", 0.0))
            ref = ""
            try:
                ref = str(fp.reference_field.text.value)
            except Exception:
                ref = fp_id

            raw_bb = bboxes.get(fp_id)
            if raw_bb is None:
                try:
                    raw_bb = board.get_item_bounding_box(fp, include_text=False)
                except Exception:
                    raw_bb = None

            if raw_bb is not None and hasattr(raw_bb, "pos") and hasattr(raw_bb, "size"):
                min_x = int(raw_bb.pos.x)
                min_y = int(raw_bb.pos.y)
                max_x = min_x + int(raw_bb.size.x)
                max_y = min_y + int(raw_bb.size.y)
                bbox = BoundingBox(min_x=min_x, min_y=min_y, max_x=max_x, max_y=max_y)
            else:
                bbox = BoundingBox(min_x=pos.x, min_y=pos.y, max_x=pos.x, max_y=pos.y)

            snapshots.append(
                ItemSnapshot(
                    item_id=fp_id,
                    reference=ref,
                    position=pos,
                    orientation_deg=angle,
                    bbox=bbox,
                )
            )
        return snapshots

    def apply_transforms(self, transforms: Sequence[ItemTransform], description: str) -> int:
        if not transforms:
            return 0

        board = self._get_board()
        from kipy.board_types import FootprintInstance
        from kipy.geometry import Angle, Vector2

        by_id = {t.item_id: t for t in transforms}
        try:
            selection = board.get_selection(types=[FootprintInstance])
        except TypeError:
            selection = [
                item for item in board.get_selection() if isinstance(item, FootprintInstance)
            ]

        to_update = []
        for fp in selection:
            fp_id = str(fp.id.value)
            transform = by_id.get(fp_id)
            if transform is None:
                continue
            fp.position = Vector2.from_xy(transform.new_position.x, transform.new_position.y)
            fp.orientation = Angle.from_degrees(transform.new_orientation_deg)
            to_update.append(fp)

        if not to_update:
            return 0

        commit = board.begin_commit()
        try:
            board.update_items(to_update)
            board.push_commit(commit, description)
        except Exception as exc:
            board.drop_commit(commit)
            raise AdapterError(f"Failed to apply PCB changes: {exc}") from exc

        return len(to_update)
