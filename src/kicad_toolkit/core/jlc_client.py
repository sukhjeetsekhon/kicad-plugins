"""Lightweight JLCPCB public component lookup client with local JSON cache.

Uses only Python's standard library (`urllib.request`, `json`) so zero extra
packages are needed inside KiCad's plugin virtualenv.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

JLCPCB_SEARCH_API = (
    "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"
)
DEFAULT_CACHE_PATH = Path.home() / ".cache" / "kicad-toolkit" / "jlc_cache.json"
_USER_AGENT = "Mozilla/5.0 KiCad-Toolkit"


@dataclass(frozen=True)
class PriceBreak:
    """Single JLCPCB quantity price tier."""

    start_qty: int
    end_qty: int | None
    unit_price: float


@dataclass(frozen=True)
class JlcPartInfo:
    """Normalized JLCPCB part metadata returned from lookup or cache."""

    lcsc: str
    model: str = ""
    part_type: str = "Unknown"  # "Basic", "Preferred", "Extended", or "Unknown"
    stock: int = 0
    price_breaks: tuple[PriceBreak, ...] = ()
    description: str = ""
    package: str = ""
    category: str = ""
    url: str = ""

    @property
    def has_feeder_fee(self) -> bool:
        """True only for standard Extended parts (Basic & Preferred are $0)."""
        return self.part_type == "Extended"

    def unit_price_for_qty(self, total_qty: int) -> float:
        """Pick the applicable unit price for `total_qty`."""
        if not self.price_breaks:
            return 0.0
        ordered = sorted(self.price_breaks, key=lambda pb: pb.start_qty)
        chosen = ordered[0].unit_price
        for pb in ordered:
            if total_qty >= pb.start_qty:
                chosen = pb.unit_price
            if pb.end_qty is not None and pb.start_qty <= total_qty <= pb.end_qty:
                return pb.unit_price
        return chosen


def _parse_item(item: Mapping[str, Any]) -> JlcPartInfo:
    code = str(item.get("componentCode", "")).strip().upper()
    lib_type = str(item.get("componentLibraryType", "")).strip().lower()
    is_preferred = bool(item.get("preferredComponentFlag"))
    if lib_type == "base":
        part_type = "Basic"
    elif is_preferred:
        part_type = "Preferred"
    else:
        part_type = "Extended"

    breaks: list[PriceBreak] = []
    for entry in item.get("componentPrices") or []:
        try:
            start = int(entry.get("startNumber", 1) or 1)
            end_raw = entry.get("endNumber")
            end = int(end_raw) if end_raw not in (None, -1, 0) else None
            price = float(entry.get("productPrice", 0.0) or 0.0)
            breaks.append(PriceBreak(start_qty=start, end_qty=end, unit_price=price))
        except (TypeError, ValueError):
            continue

    url = str(item.get("lcscGoodsUrl") or "")
    if not url and code and not code.startswith("C99"):
        url = f"https://www.lcsc.com/product-detail/{code}.html"

    return JlcPartInfo(
        lcsc=code,
        model=str(item.get("componentModelEn", "") or ""),
        part_type=part_type,
        stock=int(item.get("stockCount", 0) or 0),
        price_breaks=tuple(breaks),
        description=str(item.get("describe", "") or ""),
        package=str(item.get("componentSpecificationEn", "") or ""),
        category=str(item.get("componentTypeEn", "") or ""),
        url=url,
    )


def parse_jlcpcb_search_results(raw: Mapping[str, Any]) -> list[JlcPartInfo]:
    """Parse all matching components from a JLCPCB `selectSmtComponentList` response."""
    if not isinstance(raw, Mapping) or raw.get("success") is False:
        return []
    if raw.get("code", 200) != 200:
        return []
    page_info = (raw.get("data") or {}).get("componentPageInfo") or {}
    items = page_info.get("list") or []
    return [_parse_item(item) for item in items if isinstance(item, Mapping)]


def parse_jlcpcb_response(lcsc_code: str, raw: Mapping[str, Any]) -> JlcPartInfo | None:
    """Parse a single target part from JLCPCB's `selectSmtComponentList` endpoint."""
    results = parse_jlcpcb_search_results(raw)
    if not results:
        return None
    wanted = lcsc_code.strip().upper()
    for info in results:
        if info.lcsc == wanted:
            return info
    return results[0]


def _info_to_dict(info: JlcPartInfo) -> dict[str, Any]:
    return asdict(info)


def _dict_to_info(data: Mapping[str, Any]) -> JlcPartInfo:
    raw_breaks = data.get("price_breaks") or []
    breaks = tuple(
        PriceBreak(
            start_qty=int(pb.get("start_qty", 1)),
            end_qty=int(pb["end_qty"]) if pb.get("end_qty") is not None else None,
            unit_price=float(pb.get("unit_price", 0.0)),
        )
        for pb in raw_breaks
    )
    return JlcPartInfo(
        lcsc=str(data.get("lcsc", "")).upper(),
        model=str(data.get("model", "")),
        part_type=str(data.get("part_type", "Unknown")),
        stock=int(data.get("stock", 0)),
        price_breaks=breaks,
        description=str(data.get("description", "")),
        package=str(data.get("package", "")),
        category=str(data.get("category", "")),
        url=str(data.get("url", "")),
    )


class JlcClient:
    """Fetches and caches JLCPCB part pricing and Basic/Extended metadata."""

    def __init__(self, cache_path: Path | None = DEFAULT_CACHE_PATH, timeout_s: int = 10) -> None:
        self._cache_path = cache_path
        self._timeout_s = timeout_s
        self._cache: dict[str, JlcPartInfo] = {}
        self._load_cache()

    def _load_cache(self) -> None:
        if self._cache_path is None or not self._cache_path.exists():
            return
        try:
            raw = json.loads(self._cache_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self._cache = {k.upper(): _dict_to_info(v) for k, v in raw.items()}
        except Exception:
            self._cache = {}

    def _save_cache(self) -> None:
        if self._cache_path is None:
            return
        try:
            self._cache_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {k: _info_to_dict(v) for k, v in self._cache.items()}
            self._cache_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            pass

    def get_cached(self, lcsc_code: str) -> JlcPartInfo | None:
        return self._cache.get(lcsc_code.strip().upper())

    def fetch_part(self, lcsc_code: str, *, force_refresh: bool = False) -> JlcPartInfo | None:
        code = lcsc_code.strip().upper()
        if not code:
            return None
        if not force_refresh and code in self._cache:
            return self._cache[code]

        payload = json.dumps({"keyword": code, "currentPage": 1, "pageSize": 5}).encode("utf-8")
        req = urllib.request.Request(
            JLCPCB_SEARCH_API,
            data=payload,
            headers={
                "User-Agent": _USER_AGENT,
                "Content-Type": "application/json",
                "Origin": "https://jlcpcb.com",
                "Referer": "https://jlcpcb.com/parts",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout_s) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return self._cache.get(code)

        info = parse_jlcpcb_response(code, raw)
        if info is not None:
            self._cache[code] = info
            self._save_cache()
        return info

    def search_basic_alternatives(self, keyword: str, page_size: int = 15) -> list[JlcPartInfo]:
        """Search JLCPCB for Basic (and Preferred Extended) alternatives matching `keyword`."""
        query = keyword.strip()
        if not query:
            return []

        results_by_code: dict[str, JlcPartInfo] = {}
        # Query Basic ("base") first, then general search to catch Preferred Extended too.
        queries = [
            {"keyword": query, "currentPage": 1, "pageSize": page_size,
             "componentLibraryType": "base"},
            {"keyword": query, "currentPage": 1, "pageSize": page_size},
        ]
        for body in queries:
            req = urllib.request.Request(
                JLCPCB_SEARCH_API,
                data=json.dumps(body).encode("utf-8"),
                headers={
                    "User-Agent": _USER_AGENT,
                    "Content-Type": "application/json",
                    "Origin": "https://jlcpcb.com",
                    "Referer": "https://jlcpcb.com/parts",
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=self._timeout_s) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError,
                    json.JSONDecodeError):
                continue
            for item in parse_jlcpcb_search_results(raw):
                if item.part_type in ("Basic", "Preferred") and item.lcsc not in results_by_code:
                    results_by_code[item.lcsc] = item
        return list(results_by_code.values())
