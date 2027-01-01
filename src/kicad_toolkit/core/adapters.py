"""Editor adapter layer decoupling tool math from KiCad's live API.

`PcbIpcAdapter` connects to KiCad 9+/10 via the official IPC API (`kipy`).
`SchematicAdapterStub` defines the future slot for Schematic Editor support.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .models import (
    BoardFootprintInfo,
    BoardStatsSnapshot,
    BoardTextSpec,
    BomFootprint,
    BoundingBox,
    FieldTidySpec,
    Footprint3DInfo,
    HeaderSnapshot,
    ItemSnapshot,
    ItemTransform,
    PadSnapshot,
    RefPlacement,
    SilkLayer,
    TextJustify,
    Vec2,
)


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

    def get_items_by_ids(self, item_ids: Sequence[str]) -> list[ItemSnapshot]:
        """Return fresh snapshots for the given item IDs."""
        ...

    def apply_transforms(self, transforms: Sequence[ItemTransform], description: str) -> int:
        """Apply position/orientation transforms in a single undoable commit.

        Returns the number of items updated.
        """
        ...

    def get_selected_header(self) -> HeaderSnapshot | None:
        """Return pad/net snapshot for the currently selected footprint, if any."""
        ...

    def create_board_texts(
        self,
        texts: Sequence[BoardTextSpec],
        description: str,
        replace_group_name: str | None = None,
    ) -> int:
        """Create silkscreen text items in a single undoable commit.

        When `replace_group_name` is provided, previously created items in that
        named PCB group are removed before adding the new labels.
        """
        ...

    def get_visible_layers(self) -> list[str]:
        """Return names of currently visible board layers (e.g. 'F.SilkS')."""
        ...

    def set_visible_layers(self, layer_names: Sequence[str]) -> None:
        """Set the visible board layers in the active editor viewport."""
        ...

    def get_bom_footprints(self) -> list[BomFootprint]:
        """Return BOM metadata (ref, value, LCSC ID, pad count) for all footprints."""
        ...

    def select_items_by_ids(self, item_ids: Sequence[str]) -> int:
        """Select the specified footprints on the active PCB canvas."""
        ...

    def tidy_footprint_fields(self, spec: FieldTidySpec, description: str) -> int:
        """Batch update Reference/Value field size, angle, position, and visibility."""
        ...

    def get_board_stats_snapshot(self) -> BoardStatsSnapshot:
        """Return Edge.Cuts bounding box, copper layer count, and footprint metadata."""
        ...

    def get_all_items(self) -> list[ItemSnapshot]:
        """Return snapshots of all footprints on the active board."""
        ...

    def get_board_schematic_path(self) -> str | None:
        """Return the likely sibling `.kicad_sch` path for the open board, if known."""
        ...

    def get_footprints_3d_info(self, *, selected_only: bool = False) -> list[Footprint3DInfo]:
        """Return 3D model metadata and bounding boxes for board footprints."""
        ...

    def attach_3d_models(
        self,
        model_paths_by_id: dict[str, str],
        description: str,
        *,
        replace_existing: bool = True,
    ) -> int:
        """Attach 3D model files to the given footprints in a single undoable commit."""
        ...

    def get_board_edge_and_silkscreen(
        self,
    ) -> tuple[BoundingBox | None, list[tuple[str, BoundingBox]]]:
        """Return `(edge_bbox, [(text, bbox), ...])` for PCB case generation."""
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

    def get_items_by_ids(self, item_ids: Sequence[str]) -> list[ItemSnapshot]:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )

    def apply_transforms(self, transforms: Sequence[ItemTransform], description: str) -> int:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )

    def get_selected_header(self) -> HeaderSnapshot | None:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )

    def create_board_texts(
        self,
        texts: Sequence[BoardTextSpec],
        description: str,
        replace_group_name: str | None = None,
    ) -> int:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )

    def get_visible_layers(self) -> list[str]:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )

    def set_visible_layers(self, layer_names: Sequence[str]) -> None:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )

    def get_bom_footprints(self) -> list[BomFootprint]:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )

    def select_items_by_ids(self, item_ids: Sequence[str]) -> int:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )

    def tidy_footprint_fields(self, spec: FieldTidySpec, description: str) -> int:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )

    def get_board_stats_snapshot(self) -> BoardStatsSnapshot:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )

    def get_all_items(self) -> list[ItemSnapshot]:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )

    def get_board_schematic_path(self) -> str | None:
        raise AdapterError(
            "Live Schematic Editor editing is not yet available via the KiCad IPC API."
        )

    def get_footprints_3d_info(self, *, selected_only: bool = False) -> list[Footprint3DInfo]:
        raise AdapterError(
            "3D model management is only available in the PCB Editor."
        )

    def attach_3d_models(
        self,
        model_paths_by_id: dict[str, str],
        description: str,
        *,
        replace_existing: bool = True,
    ) -> int:
        raise AdapterError(
            "3D model management is only available in the PCB Editor."
        )

    def get_board_edge_and_silkscreen(
        self,
    ) -> tuple[BoundingBox | None, list[tuple[str, BoundingBox]]]:
        raise AdapterError("Case generation is only available in the PCB Editor.")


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

    def _expand_footprints(self, board, items) -> list:
        """Recursively expand FootprintInstance and Group items into unique footprints."""
        from kipy.board_types import FootprintInstance, Group

        footprints = []
        seen_fp_ids: set[str] = set()
        seen_group_ids: set[str] = set()
        stack = list(items)

        while stack:
            item = stack.pop(0)
            if isinstance(item, FootprintInstance):
                fp_id = str(item.id.value)
                if fp_id not in seen_fp_ids:
                    seen_fp_ids.add(fp_id)
                    footprints.append(item)
            elif isinstance(item, Group):
                gid = str(item.id.value)
                if gid in seen_group_ids:
                    continue
                seen_group_ids.add(gid)
                members = None
                try:
                    members = board.get_items_in_group(item)
                except Exception:
                    members = getattr(item, "items", None)
                if members:
                    stack.extend(members)
        return footprints

    def _snapshot_footprints(self, board, footprints) -> list[ItemSnapshot]:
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

    def get_selected_items(self) -> list[ItemSnapshot]:
        board = self._get_board()
        selection = board.get_selection()
        footprints = self._expand_footprints(board, selection)
        return self._snapshot_footprints(board, footprints)

    def get_items_by_ids(self, item_ids: Sequence[str]) -> list[ItemSnapshot]:
        if not item_ids:
            return []
        board = self._get_board()
        wanted = set(item_ids)
        try:
            all_fps = board.get_footprints()
        except Exception:
            all_fps = []
        matched = [fp for fp in all_fps if str(fp.id.value) in wanted]
        return self._snapshot_footprints(board, matched)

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

        matched: dict[str, FootprintInstance] = {}
        for fp in selection:
            fp_id = str(fp.id.value)
            if fp_id in by_id:
                matched[fp_id] = fp

        # When operating on previously captured groups (e.g. Pair Align),
        # some target footprints may not be in the current live selection.
        if len(matched) < len(by_id):
            try:
                all_fps = board.get_footprints()
            except Exception:
                all_fps = []
            for fp in all_fps:
                fp_id = str(fp.id.value)
                if fp_id in by_id and fp_id not in matched:
                    matched[fp_id] = fp

        to_update = []
        for fp_id, fp in matched.items():
            transform = by_id[fp_id]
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

    def get_selected_header(self) -> HeaderSnapshot | None:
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
            return None

        fp = footprints[0]
        fp_id = str(fp.id.value)
        angle = float(getattr(fp.orientation, "degrees", 0.0))
        try:
            ref = str(fp.reference_field.text.value)
        except Exception:
            ref = fp_id

        layer_val = str(getattr(fp, "layer", ""))
        is_bottom = "BL_B_" in layer_val or "B_Cu" in layer_val or "B.Cu" in layer_val

        raw_pads = []
        try:
            definition = getattr(fp, "definition", None)
            if definition is not None and hasattr(definition, "pads"):
                raw_pads = list(definition.pads)
            elif hasattr(fp, "pads"):
                raw_pads = list(fp.pads)
        except Exception:
            raw_pads = []

        pads: list[PadSnapshot] = []
        for idx, pad in enumerate(raw_pads, start=1):
            number = str(getattr(pad, "number", idx))
            pos = Vec2(int(pad.position.x), int(pad.position.y))
            size_x = 0
            size_y = 0
            padstack = getattr(pad, "padstack", None)
            if padstack is not None:
                copper_layers = getattr(padstack, "copper_layers", None)
                if copper_layers:
                    first_size = getattr(copper_layers[0], "size", None)
                    if first_size is not None:
                        size_x = int(first_size.x)
                        size_y = int(first_size.y)
            net_obj = getattr(pad, "net", None)
            net_name = str(getattr(net_obj, "name", "") or "") if net_obj is not None else ""
            pads.append(
                PadSnapshot(
                    number=number,
                    position=pos,
                    size_x=size_x,
                    size_y=size_y,
                    net_name=net_name,
                )
            )

        return HeaderSnapshot(
            item_id=fp_id,
            reference=ref,
            is_bottom_side=is_bottom,
            orientation_deg=angle,
            pads=tuple(pads),
        )

    def create_board_texts(
        self,
        texts: Sequence[BoardTextSpec],
        description: str,
        replace_group_name: str | None = None,
    ) -> int:
        if not texts:
            return 0

        board = self._get_board()
        from kipy.board_types import BoardText
        from kipy.geometry import Vector2
        from kipy.proto.board.board_types_pb2 import BoardLayer
        from kipy.proto.common.types import HorizontalAlignment, VerticalAlignment

        justify_map = {
            TextJustify.LEFT: HorizontalAlignment.HA_LEFT,
            TextJustify.CENTER: HorizontalAlignment.HA_CENTER,
            TextJustify.RIGHT: HorizontalAlignment.HA_RIGHT,
        }
        layer_map = {
            SilkLayer.F_SILKS: BoardLayer.BL_F_SilkS,
            SilkLayer.B_SILKS: BoardLayer.BL_B_SilkS,
        }

        items_to_create: list[BoardText] = []
        for spec in texts:
            bt = BoardText()
            bt.value = spec.text
            bt.position = Vector2.from_xy(spec.position.x, spec.position.y)
            bt.layer = layer_map[spec.layer]
            attrs = bt.attributes
            # kipy 0.9.x expects a float (degrees) for TextAttributes.angle, not Angle.
            attrs.angle = float(spec.orientation_deg)
            attrs.size = Vector2.from_xy(spec.height_nm, spec.height_nm)
            attrs.stroke_width = spec.thickness_nm
            attrs.horizontal_alignment = justify_map[spec.justify]
            attrs.vertical_alignment = VerticalAlignment.VA_CENTER
            attrs.mirrored = spec.mirrored
            items_to_create.append(bt)

        commit = board.begin_commit()
        try:
            if replace_group_name:
                self._remove_group_items(board, replace_group_name)
            created = board.create_items(items_to_create)
            if replace_group_name and created:
                self._assign_group(board, replace_group_name, created)
            board.push_commit(commit, description)
        except Exception as exc:
            board.drop_commit(commit)
            raise AdapterError(f"Failed to create silkscreen labels: {exc}") from exc

        return len(items_to_create)

    @staticmethod
    def _remove_group_items(board, group_name: str) -> None:
        try:
            groups = board.get_groups()
        except Exception:
            return
        for group in groups:
            if getattr(group, "name", None) == group_name:
                try:
                    raw_ids = list(getattr(getattr(group, "proto", None), "items", []))
                    if raw_ids:
                        board.remove_items_by_id(raw_ids)
                except Exception:
                    try:
                        members = list(group.items)
                        if members:
                            board.remove_items(members)
                    except Exception:
                        pass
                try:
                    board.remove_items([group])
                except Exception:
                    pass

    @staticmethod
    def _assign_group(board, group_name: str, items) -> None:
        try:
            from kipy.board_types import Group

            group = Group()
            group.name = group_name
            # kipy 0.9.x uses the `group.items` property setter (no add_item() method).
            group.items = list(items)
            board.create_items([group])
        except Exception:
            # Older kipy builds may not expose Group; labels are still created cleanly.
            pass

    def get_visible_layers(self) -> list[str]:
        board = self._get_board()
        try:
            layers = board.get_visible_layers()
            return [board.get_layer_name(layer) for layer in layers]
        except Exception as exc:
            raise AdapterError(f"Could not read visible layers: {exc}") from exc

    def set_visible_layers(self, layer_names: Sequence[str]) -> None:
        board = self._get_board()
        try:
            layer_ids = []
            for name in layer_names:
                lid = board.get_layer_by_name(name)
                if lid is not None:
                    layer_ids.append(lid)
            board.set_visible_layers(layer_ids)
        except Exception as exc:
            raise AdapterError(f"Could not update visible layers: {exc}") from exc

    def get_bom_footprints(self) -> list[BomFootprint]:
        board = self._get_board()
        lcsc_keys = ("lcsc", "lcsc part", "lcsc#", "lcsc_part", "jlcpcb", "part number")
        try:
            footprints = board.get_footprints()
        except Exception as exc:
            raise AdapterError(f"Could not read board footprints: {exc}") from exc

        results: list[BomFootprint] = []
        for fp in footprints:
            fp_id = str(fp.id.value)
            try:
                ref = str(fp.reference_field.text.value)
            except Exception:
                ref = fp_id
            try:
                value = str(fp.value_field.text.value)
            except Exception:
                value = ""

            lcsc = ""
            try:
                for item in getattr(fp, "texts_and_fields", ()):
                    name = str(getattr(item, "name", "") or "").strip().lower()
                    if name in lcsc_keys:
                        text_obj = getattr(item, "text", None)
                        raw = str(getattr(text_obj, "value", "") or "").strip().upper()
                        if raw:
                            lcsc = raw
                            break
            except Exception:
                pass

            pad_count = 0
            try:
                definition = getattr(fp, "definition", None)
                if definition is not None and hasattr(definition, "pads"):
                    pad_count = len(list(definition.pads))
                elif hasattr(fp, "pads"):
                    pad_count = len(list(fp.pads))
            except Exception:
                pad_count = 0

            exclude = bool(getattr(fp, "exclude_from_bom", False))
            attrs = getattr(fp, "attributes", None)
            if attrs is not None:
                if bool(getattr(attrs, "exclude_from_bom", False)) or bool(
                    getattr(attrs, "do_not_populate", False)
                ):
                    exclude = True

            layer_val = str(getattr(fp, "layer", ""))
            is_bottom = "BL_B_" in layer_val or "B_Cu" in layer_val or "B.Cu" in layer_val
            side = "B" if is_bottom else "F"

            results.append(
                BomFootprint(
                    item_id=fp_id,
                    reference=ref,
                    value=value,
                    lcsc=lcsc,
                    pad_count=pad_count,
                    exclude_from_bom=exclude,
                    side=side,
                )
            )
        return results

    def select_items_by_ids(self, item_ids: Sequence[str]) -> int:
        if not item_ids:
            return 0
        board = self._get_board()
        wanted = set(item_ids)
        try:
            all_fps = board.get_footprints()
            targets = [fp for fp in all_fps if str(fp.id.value) in wanted]
            if not targets:
                return 0
            board.clear_selection()
            board.add_to_selection(targets)
            return len(targets)
        except Exception as exc:
            raise AdapterError(f"Could not select footprints on PCB: {exc}") from exc

    def tidy_footprint_fields(self, spec: FieldTidySpec, description: str) -> int:
        board = self._get_board()
        from kipy.board_types import FootprintInstance
        from kipy.geometry import Vector2

        if spec.scope_all:
            footprints = list(board.get_footprints())
        else:
            try:
                selection = board.get_selection(types=[FootprintInstance])
            except TypeError:
                selection = [
                    item for item in board.get_selection() if isinstance(item, FootprintInstance)
                ]
            footprints = list(selection)

        if not footprints:
            return 0

        bboxes: dict[str, BoundingBox] = {}
        if spec.ref_placement is not RefPlacement.KEEP:
            for snap in self._snapshot_footprints(board, footprints):
                bboxes[snap.item_id] = snap.bbox

        for fp in footprints:
            ref_field = fp.reference_field
            ref_text = ref_field.text
            attrs = ref_text.attributes
            if spec.ref_height_nm is not None:
                attrs.size = Vector2.from_xy(spec.ref_height_nm, spec.ref_height_nm)
            if spec.ref_thickness_nm is not None:
                attrs.stroke_width = spec.ref_thickness_nm
            if spec.ref_angle_deg is not None:
                attrs.angle = float(spec.ref_angle_deg)
            if spec.ref_visible is not None:
                ref_field.visible = spec.ref_visible
            if spec.value_visible is not None:
                fp.value_field.visible = spec.value_visible

            bb = bboxes.get(str(fp.id.value))
            if bb is not None and spec.ref_placement is not RefPlacement.KEEP:
                c = bb.center
                off = spec.ref_offset_nm
                if spec.ref_placement is RefPlacement.CENTER:
                    nx, ny = c.x, c.y
                elif spec.ref_placement is RefPlacement.ABOVE:
                    nx, ny = c.x, bb.min_y - off
                elif spec.ref_placement is RefPlacement.BELOW:
                    nx, ny = c.x, bb.max_y + off
                elif spec.ref_placement is RefPlacement.LEFT:
                    nx, ny = bb.min_x - off, c.y
                else:
                    nx, ny = bb.max_x + off, c.y
                ref_text.position = Vector2.from_xy(nx, ny)

        commit = board.begin_commit()
        try:
            board.update_items(footprints)
            board.push_commit(commit, description)
        except Exception as exc:
            board.drop_commit(commit)
            raise AdapterError(f"Failed to tidy footprint fields: {exc}") from exc
        return len(footprints)

    def get_board_stats_snapshot(self) -> BoardStatsSnapshot:
        board = self._get_board()
        try:
            copper_layers = int(board.get_copper_layer_count())
        except Exception:
            copper_layers = 2

        edge_bbox: BoundingBox | None = None
        try:
            edge_layer = board.get_layer_by_name("Edge.Cuts")
            shapes = [s for s in board.get_shapes() if getattr(s, "layer", None) == edge_layer]
            if shapes:
                bbs = board.get_item_bounding_box(shapes, include_text=False)
                if bbs:
                    min_x = min(int(b.pos.x) for b in bbs)
                    min_y = min(int(b.pos.y) for b in bbs)
                    max_x = max(int(b.pos.x) + int(b.size.x) for b in bbs)
                    max_y = max(int(b.pos.y) + int(b.size.y) for b in bbs)
                    edge_bbox = BoundingBox(min_x, min_y, max_x, max_y)
        except Exception:
            edge_bbox = None

        try:
            footprints = list(board.get_footprints())
        except Exception as exc:
            raise AdapterError(f"Could not read board footprints: {exc}") from exc

        snaps = {s.item_id: s for s in self._snapshot_footprints(board, footprints)}
        lcsc_keys = ("lcsc", "lcsc part", "lcsc#", "lcsc_part", "jlcpcb", "part number")
        infos: list[BoardFootprintInfo] = []
        for fp in footprints:
            fp_id = str(fp.id.value)
            snap = snaps.get(fp_id)
            if snap is None:
                continue
            try:
                value = str(fp.value_field.text.value)
            except Exception:
                value = ""

            lcsc = ""
            try:
                for item in getattr(fp, "texts_and_fields", ()):
                    name = str(getattr(item, "name", "") or "").strip().lower()
                    if name in lcsc_keys:
                        text_obj = getattr(item, "text", None)
                        raw = str(getattr(text_obj, "value", "") or "").strip().upper()
                        if raw:
                            lcsc = raw
                            break
            except Exception:
                pass

            layer_val = str(getattr(fp, "layer", ""))
            is_bottom = "BL_B_" in layer_val or "B_Cu" in layer_val or "B.Cu" in layer_val
            side = "B" if is_bottom else "F"

            attrs = getattr(fp, "attributes", None)
            mount_type = "Other"
            if attrs is not None:
                mt = str(getattr(attrs, "mount_type", "")).upper()
                if "SMD" in mt:
                    mount_type = "SMD"
                elif "THT" in mt or "THROUGH" in mt:
                    mount_type = "THT"

            nets: set[str] = set()
            try:
                defn = getattr(fp, "definition", None)
                pads = list(defn.pads) if defn is not None and hasattr(defn, "pads") else []
                for pad in pads:
                    net_obj = getattr(pad, "net", None)
                    nname = str(getattr(net_obj, "name", "") or "").strip()
                    if nname:
                        nets.add(nname)
            except Exception:
                pass

            infos.append(
                BoardFootprintInfo(
                    item_id=fp_id,
                    reference=snap.reference,
                    value=value,
                    lcsc=lcsc,
                    side=side,
                    mount_type=mount_type,
                    bbox=snap.bbox,
                    nets=tuple(sorted(nets)),
                )
            )

        return BoardStatsSnapshot(
            edge_bbox=edge_bbox,
            copper_layers=copper_layers,
            footprints=tuple(infos),
        )

    def get_all_items(self) -> list[ItemSnapshot]:
        board = self._get_board()
        try:
            footprints = list(board.get_footprints())
        except Exception as exc:
            raise AdapterError(f"Could not read board footprints: {exc}") from exc
        return self._snapshot_footprints(board, footprints)

    def get_board_schematic_path(self) -> str | None:
        from pathlib import Path

        board = self._get_board()
        try:
            doc = board.document
            proj = getattr(doc, "project", None)
            proj_path = str(getattr(proj, "path", "") or "")
            board_name = str(getattr(board, "name", "") or "")
            if proj_path and board_name:
                candidate = Path(proj_path) / f"{Path(board_name).stem}.kicad_sch"
                if candidate.exists():
                    return str(candidate)
            if proj_path:
                schs = sorted(Path(proj_path).glob("*.kicad_sch"))
                if schs:
                    return str(schs[0])
        except Exception:
            return None
        return None

    def get_footprints_3d_info(self, *, selected_only: bool = False) -> list[Footprint3DInfo]:
        board = self._get_board()
        from kipy.board_types import FootprintInstance

        if selected_only:
            try:
                selection = board.get_selection(types=[FootprintInstance])
            except TypeError:
                selection = [
                    item for item in board.get_selection() if isinstance(item, FootprintInstance)
                ]
            footprints = list(selection)
        else:
            footprints = list(board.get_footprints())

        snaps = {s.item_id: s for s in self._snapshot_footprints(board, footprints)}
        lcsc_keys = ("lcsc", "lcsc part", "lcsc#", "lcsc_part", "jlcpcb", "part number")
        results: list[Footprint3DInfo] = []
        for fp in footprints:
            fp_id = str(fp.id.value)
            snap = snaps.get(fp_id)
            if snap is None:
                continue
            try:
                value = str(fp.value_field.text.value)
            except Exception:
                value = ""
            try:
                desc = str(fp.description_field.text.value)
            except Exception:
                desc = ""
            lcsc = ""
            try:
                for item in getattr(fp, "texts_and_fields", ()):
                    name = str(getattr(item, "name", "") or "").strip().lower()
                    if name in lcsc_keys:
                        text_obj = getattr(item, "text", None)
                        raw = str(getattr(text_obj, "value", "") or "").strip().upper()
                        if raw:
                            lcsc = raw
                            break
            except Exception:
                pass

            defn = getattr(fp, "definition", None)
            fp_name = ""
            models: list[str] = []
            if defn is not None:
                lib_id = getattr(defn, "id", None)
                if lib_id is not None:
                    lib = str(getattr(lib_id, "library", "") or "")
                    name = str(getattr(lib_id, "name", "") or "")
                    fp_name = f"{lib}:{name}" if lib and name else (name or lib)
                try:
                    for m in getattr(defn, "models", ()):
                        fname = str(getattr(m, "filename", "") or "").strip()
                        if fname:
                            models.append(fname)
                except Exception:
                    pass

            results.append(
                Footprint3DInfo(
                    item_id=fp_id,
                    reference=snap.reference,
                    value=value,
                    lcsc=lcsc,
                    footprint_name=fp_name,
                    description=desc,
                    bbox=snap.bbox,
                    existing_models=tuple(models),
                )
            )
        return results

    def attach_3d_models(
        self,
        model_paths_by_id: dict[str, str],
        description: str,
        *,
        replace_existing: bool = True,
    ) -> int:
        if not model_paths_by_id:
            return 0
        board = self._get_board()
        from kipy.board_types import Footprint3DModel, Vector3D

        all_fps = list(board.get_footprints())
        to_update = []
        for fp in all_fps:
            fp_id = str(fp.id.value)
            target_path = model_paths_by_id.get(fp_id)
            if not target_path:
                continue
            defn = getattr(fp, "definition", None)
            if defn is None:
                continue
            model = Footprint3DModel()
            model.filename = target_path
            model.scale = Vector3D.from_xyz(1.0, 1.0, 1.0)
            model.rotation = Vector3D.from_xyz(0.0, 0.0, 0.0)
            model.offset = Vector3D.from_xyz(0.0, 0.0, 0.0)
            model.visible = True
            model.opacity = 1.0
            if replace_existing:
                defn._unwrapped_items = [
                    item for item in defn._unwrapped_items if not isinstance(item, Footprint3DModel)
                ]
            defn.add_item(model)
            to_update.append(fp)

        if not to_update:
            return 0

        commit = board.begin_commit()
        try:
            board.update_items(to_update)
            board.push_commit(commit, description)
        except Exception as exc:
            board.drop_commit(commit)
            raise AdapterError(f"Failed to attach 3D models: {exc}") from exc
        return len(to_update)

    def get_board_edge_and_silkscreen(
        self,
    ) -> tuple[BoundingBox | None, list[tuple[str, BoundingBox]]]:
        board = self._get_board()
        edge_bbox: BoundingBox | None = None
        try:
            edge_layer = board.get_layer_by_name("Edge.Cuts")
            shapes = [s for s in board.get_shapes() if getattr(s, "layer", None) == edge_layer]
            if shapes:
                bbs = board.get_item_bounding_box(shapes, include_text=False)
                if bbs:
                    edge_bbox = BoundingBox(
                        min(int(b.pos.x) for b in bbs),
                        min(int(b.pos.y) for b in bbs),
                        max(int(b.pos.x) + int(b.size.x) for b in bbs),
                        max(int(b.pos.y) + int(b.size.y) for b in bbs),
                    )
        except Exception:
            edge_bbox = None

        silk_items: list[tuple[str, BoundingBox]] = []
        try:
            silk_layers = set()
            for name in ("F.Silkscreen", "F.SilkS"):
                try:
                    silk_layers.add(board.get_layer_by_name(name))
                except Exception:
                    continue
            if silk_layers and hasattr(board, "get_text"):
                texts = [t for t in board.get_text() if getattr(t, "layer", None) in silk_layers]
                if texts:
                    bbs = board.get_item_bounding_box(texts, include_text=True)
                    for txt, bb in zip(texts, bbs, strict=False):
                        val = str(getattr(txt, "value", "") or "").strip()
                        if val:
                            box = BoundingBox(
                                int(bb.pos.x),
                                int(bb.pos.y),
                                int(bb.pos.x) + int(bb.size.x),
                                int(bb.pos.y) + int(bb.size.y),
                            )
                            silk_items.append((val, box))
        except Exception:
            pass
        return edge_bbox, silk_items
