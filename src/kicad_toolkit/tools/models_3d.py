"""Tool 13: 3D Model Auto-Importer & Procedural Placeholder Generator."""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from ..core.models import Footprint3DInfo

_MM_PER_VRML_UNIT = 2.54  # KiCad VRML convention: 1 unit = 0.1 inch = 2.54 mm
_ENV_VAR_RE = re.compile(r"\$\{([^}]+)\}")


class ModelStatus(str, Enum):
    """Current 3D model state of a footprint or deduplicated group."""

    PRESENT = "Present"
    MISSING = "Missing"
    BROKEN = "Broken path"
    SKIPPED = "Skipped (non-part)"


class ModelSource(str, Enum):
    """Where an attached/resolved 3D model originated."""

    EXISTING = "Existing"
    EASYEDA_STEP = "EasyEDA STEP"
    EASYEDA_WRL = "EasyEDA WRL"
    KICAD_LIB = "KiCad Lib"
    PLACEHOLDER = "Placeholder"
    SKIPPED = "Skipped"


@dataclass(frozen=True)
class Model3DGroup:
    """Deduplicated group of footprints sharing the same LCSC code or package."""

    group_key: str
    label: str
    lcsc: str
    footprint_name: str
    value: str
    description: str
    references: tuple[str, ...]
    item_ids: tuple[str, ...]
    width_mm: float
    height_mm: float
    status: ModelStatus
    existing_paths: tuple[str, ...] = ()

    @property
    def needs_fix(self) -> bool:
        return self.status in (ModelStatus.MISSING, ModelStatus.BROKEN)


_NON_PART_RE = re.compile(
    r"(mounting[_\s-]?hole|fiducial|test[_\s-]?point|net[_\s-]?tie|"
    r"\blogo\b|\bgraphic\b|oshw|ce_logo|rohs)",
    re.IGNORECASE,
)
_NON_PART_REF_RE = re.compile(r"^(mh|fid|tp|nt)\d*$", re.IGNORECASE)


def is_non_component_footprint(
    footprint_name: str,
    reference: str = "",
    value: str = "",
    description: str = "",
) -> str | None:
    """Return a short reason if a footprint is mechanical/non-part and shouldn't get a 3D model."""
    ref = reference.strip()
    if ref and _NON_PART_REF_RE.match(ref):
        return f"Non-part ref ({ref})"
    hay = f"{footprint_name} {value} {description}"
    match = _NON_PART_RE.search(hay)
    if match:
        return match.group(1)
    return None


def resolve_kicad_model_path(raw_path: str, env: dict[str, str] | None = None) -> Path | None:
    """Expand `${VAR}` placeholders in a KiCad 3D model path and return a `Path`."""
    text = raw_path.strip()
    if not text:
        return None
    mapping = env if env is not None else dict(os.environ)

    def _replace(match: re.Match[str]) -> str:
        var = match.group(1)
        return mapping.get(var, match.group(0))

    expanded = _ENV_VAR_RE.sub(_replace, text)
    if "${" in expanded:
        return None
    return Path(expanded)


def default_kicad_3dmodel_dirs() -> list[Path]:
    """Discover installed KiCad built-in 3D model directories."""
    candidates: list[Path] = []
    for env_key in (
        "KICAD10_3DMODEL_DIR",
        "KICAD9_3DMODEL_DIR",
        "KICAD8_3DMODEL_DIR",
        "KICAD7_3DMODEL_DIR",
    ):
        val = os.environ.get(env_key)
        if val:
            candidates.append(Path(val))
    for p in (
        Path(r"C:\Program Files\KiCad\10.0\share\kicad\3dmodels"),
        Path(r"C:\Program Files\KiCad\9.0\share\kicad\3dmodels"),
        Path(r"C:\Program Files\KiCad\8.0\share\kicad\3dmodels"),
        Path("/usr/share/kicad/3dmodels"),
        Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels"),
    ):
        candidates.append(p)
    seen: set[Path] = set()
    result: list[Path] = []
    for p in candidates:
        try:
            rp = p.resolve()
        except OSError:
            continue
        if rp not in seen and rp.is_dir():
            seen.add(rp)
            result.append(rp)
    return result


def inspect_model_status(
    existing_models: Sequence[str],
    *,
    treat_broken_as_missing: bool = True,
    env: dict[str, str] | None = None,
) -> ModelStatus:
    """Classify a footprint's 3D model status from its attached model filenames."""
    if not existing_models:
        return ModelStatus.MISSING
    if not treat_broken_as_missing:
        return ModelStatus.PRESENT
    any_valid = False
    for raw in existing_models:
        p = resolve_kicad_model_path(raw, env=env)
        if p is not None and p.exists():
            any_valid = True
            break
    return ModelStatus.PRESENT if any_valid else ModelStatus.BROKEN


def group_footprints_for_3d(
    footprints: Sequence[Footprint3DInfo],
    *,
    treat_broken_as_missing: bool = True,
    env: dict[str, str] | None = None,
) -> list[Model3DGroup]:
    """Deduplicate footprints by LCSC code (or footprint name + rounded size)."""
    buckets: dict[str, list[tuple[Footprint3DInfo, ModelStatus]]] = {}
    for fp in footprints:
        status = inspect_model_status(
            fp.existing_models,
            treat_broken_as_missing=treat_broken_as_missing,
            env=env,
        )
        if status is not ModelStatus.PRESENT and is_non_component_footprint(
            fp.footprint_name, fp.reference, fp.value, fp.description
        ):
            status = ModelStatus.SKIPPED
        w_mm = round(fp.bbox.width / 1_000_000, 1)
        h_mm = round(fp.bbox.height / 1_000_000, 1)
        key = fp.lcsc.upper() if fp.lcsc else f"{fp.footprint_name}|{w_mm}x{h_mm}"
        group_key = f"{key}|{status.value}"
        buckets.setdefault(group_key, []).append((fp, status))

    groups: list[Model3DGroup] = []
    for gkey, items in buckets.items():
        first, status = items[0]
        refs = tuple(sorted((fp.reference for fp, _ in items), key=str.lower))
        ids = tuple(fp.item_id for fp, _ in items)
        w_mm = max(0.2, round(first.bbox.width / 1_000_000, 2))
        h_mm = max(0.2, round(first.bbox.height / 1_000_000, 2))
        label = first.lcsc if first.lcsc else (first.footprint_name or first.value or "Unknown")
        groups.append(
            Model3DGroup(
                group_key=gkey,
                label=label,
                lcsc=first.lcsc,
                footprint_name=first.footprint_name,
                value=first.value,
                description=first.description,
                references=refs,
                item_ids=ids,
                width_mm=w_mm,
                height_mm=h_mm,
                status=status,
                existing_paths=first.existing_models,
            )
        )

    order = {
        ModelStatus.MISSING: 0,
        ModelStatus.BROKEN: 1,
        ModelStatus.SKIPPED: 2,
        ModelStatus.PRESENT: 3,
    }
    groups.sort(key=lambda g: (order[g.status], g.label.lower()))
    return groups


def guess_package_profile(
    footprint_name: str,
    value: str = "",
    description: str = "",
    width_mm: float = 2.0,
    height_mm: float = 2.0,
) -> tuple[float, tuple[float, float, float], str]:
    """Guess `(z_height_mm, (r, g, b), category)` for a procedural placeholder box."""
    hay = f"{footprint_name} {value} {description}".lower()
    if any(k in hay for k in ("pinheader", "header", "socket", "jst", "conn", "usb")):
        if "usb" in hay:
            return 3.2, (0.72, 0.74, 0.77), "Connector"
        return 8.5, (0.14, 0.14, 0.16), "Header/Connector"
    if "led" in hay:
        return 1.2, (0.95, 0.85, 0.35), "LED"
    is_cap = "c" in footprint_name.lower()
    smd_color = (0.58, 0.42, 0.24) if is_cap else (0.18, 0.18, 0.2)
    if any(k in hay for k in ("0201",)):
        return 0.35, (0.22, 0.22, 0.24), "SMD 0201"
    if any(k in hay for k in ("0402",)):
        return 0.45, smd_color, "SMD 0402"
    if any(k in hay for k in ("0603",)):
        return 0.55, smd_color, "SMD 0603"
    if any(k in hay for k in ("0805",)):
        return 0.85, smd_color, "SMD 0805"
    if any(k in hay for k in ("1206",)):
        return 1.1, smd_color, "SMD 1206"
    if any(k in hay for k in ("sot-23", "sot23", "sot-223", "sot223")):
        return 1.2, (0.16, 0.16, 0.18), "SOT"
    if any(k in hay for k in ("qfn", "dfn", "bga")):
        return 0.9, (0.16, 0.16, 0.18), "IC/QFN"
    if any(k in hay for k in ("soic", "sop", "tssop", "ssop", "msop", "qfp", "lqfp")):
        return 1.6, (0.15, 0.15, 0.17), "IC"
    if any(k in hay for k in ("ind", "coil", "l_")):
        return max(1.2, min(4.5, min(width_mm, height_mm) * 0.6)), (0.32, 0.32, 0.35), "Inductor"
    if any(k in hay for k in ("sw", "button", "switch", "tact")):
        return 3.5, (0.25, 0.25, 0.28), "Switch"
    # Generic fallback scaled reasonably to footprint size
    span = min(width_mm, height_mm)
    est_h = max(0.6, min(3.0, span * 0.45))
    return round(est_h, 2), (0.28, 0.3, 0.34), "Generic"


def generate_vrml_box(
    width_mm: float,
    height_mm: float,
    z_height_mm: float,
    rgb: tuple[float, float, float] = (0.2, 0.2, 0.22),
) -> str:
    """Generate a KiCad-compatible VRML 2.0 box resting on Z=0.

    KiCad interprets VRML coordinates in `0.1 inch = 2.54 mm` units.
    """
    sx = max(0.2, width_mm) / _MM_PER_VRML_UNIT
    sy = max(0.2, height_mm) / _MM_PER_VRML_UNIT
    sz = max(0.2, z_height_mm) / _MM_PER_VRML_UNIT
    r, g, b = rgb
    return (
        "#VRML V2.0 utf8\n"
        "# Procedural placeholder generated by KiCad Toolkit\n"
        "Transform {\n"
        f"  translation 0 0 {sz / 2.0:.5f}\n"
        "  children [\n"
        "    Shape {\n"
        "      appearance Appearance {\n"
        "        material Material {\n"
        f"          diffuseColor {r:.3f} {g:.3f} {b:.3f}\n"
        "          specularColor 0.2 0.2 0.2\n"
        "          shininess 0.25\n"
        "        }\n"
        "      }\n"
        "      geometry Box {\n"
        f"        size {sx:.5f} {sy:.5f} {sz:.5f}\n"
        "      }\n"
        "    }\n"
        "  ]\n"
        "}\n"
    )


def build_kicad_3dmodel_index(lib_dirs: Iterable[Path]) -> dict[str, Path]:
    """Index `.step`/`.stp`/`.wrl` files under `lib_dirs` by lowercased stem."""
    index: dict[str, Path] = {}
    for root in lib_dirs:
        if not root.is_dir():
            continue
        for ext in ("*.step", "*.stp", "*.wrl"):
            for path in root.rglob(ext):
                stem = path.stem.lower()
                # Prefer .step over .wrl when both exist.
                if stem not in index or (
                    path.suffix.lower() in (".step", ".stp")
                    and index[stem].suffix.lower() == ".wrl"
                ):
                    index[stem] = path
    return index


def find_kicad_3dmodel_match(
    footprint_name: str,
    index: dict[str, Path],
) -> Path | None:
    """Find a matching built-in KiCad 3D model path by footprint name."""
    if not footprint_name or not index:
        return None
    # Strip optional library prefix like "Resistor_SMD:R_0603_1608Metric"
    bare = footprint_name.split(":")[-1].strip().lower()
    if bare in index:
        return index[bare]
    # Try normalized variants (drop _HandSolder, etc.)
    cleaned = re.sub(r"_(handsolder|hand_solder|reflow|small)$", "", bare)
    if cleaned in index:
        return index[cleaned]
    return None
