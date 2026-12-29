"""Unit tests for Tool 4: JLCPCB BOM Cost Estimator and client parser."""

from __future__ import annotations

import json

import pytest

from kicad_toolkit.core.jlc_client import (
    JlcClient,
    JlcPartInfo,
    PriceBreak,
    parse_jlcpcb_response,
    parse_jlcpcb_search_results,
)
from kicad_toolkit.core.models import BomFootprint
from kicad_toolkit.tools.jlc_cost import (
    AssemblyTier,
    ManualOverride,
    compute_bom_cost_estimate,
    estimate_pcba_fees,
    export_estimate_csv,
    group_bom_footprints,
    rank_swap_candidates,
)


def test_parse_jlcpcb_response_basic_preferred_extended() -> None:
    basic_raw = {
        "success": True,
        "code": 200,
        "data": {
            "componentPageInfo": {
                "list": [
                    {
                        "componentCode": "C25804",
                        "componentModelEn": "0603WAF1002T5E",
                        "componentLibraryType": "base",
                        "preferredComponentFlag": False,
                        "stockCount": 500000,
                        "componentPrices": [
                            {"startNumber": 1, "endNumber": 99, "productPrice": 0.002},
                            {"startNumber": 100, "endNumber": -1, "productPrice": 0.001},
                        ],
                    }
                ]
            }
        },
    }
    info = parse_jlcpcb_response("C25804", basic_raw)
    assert info is not None
    assert info.part_type == "Basic"
    assert info.has_feeder_fee is False
    assert info.unit_price_for_qty(50) == pytest.approx(0.002)
    assert info.unit_price_for_qty(200) == pytest.approx(0.001)

    pref_raw = json.loads(json.dumps(basic_raw))
    pref_item = pref_raw["data"]["componentPageInfo"]["list"][0]
    pref_item["componentLibraryType"] = "expand"
    pref_item["preferredComponentFlag"] = True
    pref = parse_jlcpcb_response("C25804", pref_raw)
    assert pref is not None
    assert pref.part_type == "Preferred"
    assert pref.has_feeder_fee is False

    ext_raw = json.loads(json.dumps(basic_raw))
    ext_raw["data"]["componentPageInfo"]["list"][0]["componentLibraryType"] = "expand"
    ext = parse_jlcpcb_response("C25804", ext_raw)
    assert ext is not None
    assert ext.part_type == "Extended"
    assert ext.has_feeder_fee is True


def test_group_and_compute_bom_cost_estimate() -> None:
    footprints = [
        BomFootprint("1", "R1", "10k", "c25804", pad_count=2),
        BomFootprint("2", "R2", "10k", "C25804", pad_count=2),
        BomFootprint("3", "U1", "MCU", "C99999", pad_count=16),
        BomFootprint("4", "J1", "HDR", "", pad_count=4),
        BomFootprint("5", "TP1", "TP", "", pad_count=1, exclude_from_bom=True),
    ]
    groups, missing = group_bom_footprints(footprints)
    assert [g.lcsc for g in groups] == ["C25804", "C99999"]
    assert missing == ["J1"]

    part_map = {
        "C25804": JlcPartInfo(
            lcsc="C25804",
            part_type="Basic",
            stock=1000,
            price_breaks=(PriceBreak(1, None, 0.01),),
        ),
        "C99999": JlcPartInfo(
            lcsc="C99999",
            part_type="Extended",
            stock=3,
            price_breaks=(PriceBreak(1, None, 1.50),),
        ),
    }
    est = compute_bom_cost_estimate(
        groups,
        missing,
        part_map,
        boards=5,
        extended_fee=3.00,
        include_joint_fee=True,
        joint_rate=0.002,
    )
    # Extended sorted first!
    assert est.lines[0].group.lcsc == "C99999"
    assert est.lines[0].low_stock is True
    assert est.extended_part_count == 1
    assert est.feeder_fee_total == pytest.approx(3.00)
    # Parts: R (2*5*0.01 = 0.10) + U (1*5*1.50 = 7.50) = 7.60
    assert est.parts_subtotal == pytest.approx(7.60)
    # Joints: (4 + 16) * 5 * 0.002 = 0.20
    assert est.joint_fee_total == pytest.approx(0.20)
    assert est.grand_total == pytest.approx(10.80)


def test_manual_override_and_csv_export(tmp_path) -> None:
    groups, missing = group_bom_footprints(
        [BomFootprint("1", "D1", "LED", "C12345", pad_count=2)]
    )
    est = compute_bom_cost_estimate(
        groups,
        missing,
        {},
        boards=10,
        extended_fee=3.00,
        overrides={"C12345": ManualOverride(unit_price=0.25, part_type="Extended")},
    )
    assert est.lines[0].part_type == "Extended"
    assert est.grand_total == pytest.approx(5.50)

    csv_path = tmp_path / "estimate.csv"
    export_estimate_csv(est, csv_path)
    text = csv_path.read_text(encoding="utf-8")
    assert "C12345" in text
    assert "Extended Feeder Fees ($)" in text


def test_jlc_client_cache_roundtrip(tmp_path) -> None:
    cache_file = tmp_path / "jlc_cache.json"
    client = JlcClient(cache_path=cache_file)
    info = JlcPartInfo(
        lcsc="C11111",
        model="TEST",
        part_type="Basic",
        stock=500,
        price_breaks=(PriceBreak(1, 10, 0.05),),
    )
    client._cache["C11111"] = info
    client._save_cache()

    reloaded = JlcClient(cache_path=cache_file)
    got = reloaded.get_cached("c11111")
    assert got == info


def test_dnp_excludes_extended_feeder_fee_and_basic_cost(tmp_path) -> None:
    groups, missing = group_bom_footprints(
        [
            BomFootprint("1", "R1", "10k", "C25804", pad_count=2),
            BomFootprint("2", "U1", "MCU", "C99999", pad_count=16),
        ]
    )
    part_map = {
        "C25804": JlcPartInfo("C25804", part_type="Basic", stock=100, price_breaks=(
            PriceBreak(1, None, 0.05),
        )),
        "C99999": JlcPartInfo("C99999", part_type="Extended", stock=100, price_breaks=(
            PriceBreak(1, None, 2.00),
        )),
    }

    # Mark Extended U1 as DNP -> $3.00 feeder fee and $10.00 part cost removed!
    est_no_ext = compute_bom_cost_estimate(
        groups,
        missing,
        part_map,
        boards=5,
        extended_fee=3.00,
        include_joint_fee=True,
        joint_rate=0.002,
        dnp_codes={"c99999"},
    )
    assert est_no_ext.dnp_count == 1
    assert est_no_ext.extended_part_count == 0
    assert est_no_ext.feeder_fee_total == pytest.approx(0.0)
    # Only R1 remains: 5 * 0.05 = 0.25 parts + 5 * 2 * 0.002 = 0.02 joints
    assert est_no_ext.parts_subtotal == pytest.approx(0.25)
    assert est_no_ext.joint_fee_total == pytest.approx(0.02)
    assert est_no_ext.grand_total == pytest.approx(0.27)
    # Placed Basic part comes before DNP Extended part.
    assert est_no_ext.lines[0].group.lcsc == "C25804"
    assert est_no_ext.lines[1].dnp is True

    # Mark Basic R1 as DNP -> Extended U1 feeder fee stays $3.00.
    est_no_basic = compute_bom_cost_estimate(
        groups,
        missing,
        part_map,
        boards=5,
        extended_fee=3.00,
        dnp_codes={"C25804"},
    )
    assert est_no_basic.dnp_count == 1
    assert est_no_basic.extended_part_count == 1
    assert est_no_basic.feeder_fee_total == pytest.approx(3.00)
    assert est_no_basic.parts_subtotal == pytest.approx(10.00)
    assert est_no_basic.grand_total == pytest.approx(13.00)

    csv_path = tmp_path / "dnp_estimate.csv"
    export_estimate_csv(est_no_ext, csv_path)
    text = csv_path.read_text(encoding="utf-8")
    assert "DNP" in text
    assert "DNP Parts,1" in text


def test_economic_pcba_fees_and_all_dnp_zeroes_fixed_fees(tmp_path) -> None:
    groups, missing = group_bom_footprints(
        [BomFootprint("1", "R1", "10k", "C25804", pad_count=48)]
    )
    part_map = {
        "C25804": JlcPartInfo(
            "C25804",
            part_type="Basic",
            stock=1000,
            price_breaks=(PriceBreak(1, None, 0.20),),
        ),
    }
    est = compute_bom_cost_estimate(
        groups,
        missing,
        part_map,
        boards=5,
        include_joint_fee=True,
        joint_rate=0.0017,
        include_pcba_fees=True,
        setup_fee=8.24,
        stencil_fee=1.55,
        include_nitrogen_fee=True,
        nitrogen_fee=0.91,
    )
    assert est.parts_subtotal == pytest.approx(1.00)
    assert est.joint_fee_total == pytest.approx(0.408)
    assert est.setup_fee == pytest.approx(8.24)
    assert est.stencil_fee == pytest.approx(1.55)
    assert est.nitrogen_fee == pytest.approx(0.91)
    assert est.grand_total == pytest.approx(12.108)

    csv_path = tmp_path / "pcba.csv"
    export_estimate_csv(est, csv_path)
    csv_text = csv_path.read_text(encoding="utf-8")
    assert "Setup Fee ($),8.24" in csv_text
    assert "Stencil Fee ($),1.55" in csv_text
    assert "Nitrogen Reflow Fee ($),0.91" in csv_text

    # When every part is marked DNP, fixed PCBA fees drop to $0.00.
    empty_est = compute_bom_cost_estimate(
        groups,
        missing,
        part_map,
        boards=5,
        include_joint_fee=True,
        include_pcba_fees=True,
        include_nitrogen_fee=True,
        dnp_codes={"C25804"},
    )
    assert empty_est.grand_total == pytest.approx(0.0)


def test_estimate_pcba_fees_auto_1_and_2_sided() -> None:
    assert estimate_pcba_fees(AssemblyTier.AUTO, 0) == ("None", 0.0, 0.0, 0.0)
    assert estimate_pcba_fees(AssemblyTier.AUTO, 1) == ("Economic", 8.24, 1.55, 0.91)
    assert estimate_pcba_fees(AssemblyTier.AUTO, 2) == ("Standard", 25.00, 3.10, 1.82)
    assert estimate_pcba_fees(AssemblyTier.STANDARD, 1) == ("Standard", 25.00, 1.55, 0.91)
    assert estimate_pcba_fees(AssemblyTier.ECONOMIC, 2) == ("Economic", 8.24, 3.10, 1.82)

    groups, missing = group_bom_footprints(
        [
            BomFootprint("1", "R1", "10k", "C25804", pad_count=2, side="F"),
            BomFootprint("2", "U1", "MCU", "C99999", pad_count=16, side="B"),
        ]
    )
    est_two = compute_bom_cost_estimate(groups, missing, {}, include_pcba_fees=True)
    assert est_two.active_sides == 2
    assert est_two.effective_tier == "Standard"

    # Marking the only bottom-side part DNP drops back to 1-sided Economic.
    est_one = compute_bom_cost_estimate(
        groups, missing, {}, include_pcba_fees=True, dnp_codes={"C99999"}
    )
    assert est_one.active_sides == 1
    assert est_one.effective_tier == "Economic"


def test_parse_search_results_and_rank_swap_candidates() -> None:
    raw = {
        "success": True,
        "code": 200,
        "data": {
            "componentPageInfo": {
                "list": [
                    {
                        "componentCode": "C100",
                        "componentModelEn": "BASIC-10K",
                        "componentSpecificationEn": "0603",
                        "componentLibraryType": "base",
                        "stockCount": 10000,
                        "componentPrices": [{"startNumber": 1, "endNumber": -1,
                                             "productPrice": 0.01}],
                    },
                    {
                        "componentCode": "C200",
                        "componentModelEn": "OOS-BASIC",
                        "componentSpecificationEn": "0603",
                        "componentLibraryType": "base",
                        "stockCount": 0,
                        "componentPrices": [{"startNumber": 1, "endNumber": -1,
                                             "productPrice": 0.001}],
                    },
                    {
                        "componentCode": "C300",
                        "componentModelEn": "PREF-10K",
                        "componentSpecificationEn": "0603",
                        "componentLibraryType": "expand",
                        "preferredComponentFlag": True,
                        "stockCount": 500,
                        "componentPrices": [{"startNumber": 1, "endNumber": -1,
                                             "productPrice": 0.02}],
                    },
                    {
                        "componentCode": "C400",
                        "componentModelEn": "EXT-10K",
                        "componentSpecificationEn": "0603",
                        "componentLibraryType": "expand",
                        "preferredComponentFlag": False,
                        "stockCount": 500,
                        "componentPrices": [{"startNumber": 1, "endNumber": -1,
                                             "productPrice": 0.01}],
                    },
                ]
            }
        },
    }
    parsed = parse_jlcpcb_search_results(raw)
    assert len(parsed) == 4
    assert parsed[0].package == "0603"
    assert parsed[0].url.endswith("/C100.html")

    groups, missing = group_bom_footprints(
        [BomFootprint("1", "R1", "10k", "C999", pad_count=2)]
    )
    current = compute_bom_cost_estimate(
        groups,
        missing,
        {"C999": JlcPartInfo("C999", part_type="Extended", stock=100, price_breaks=(
            PriceBreak(1, None, 0.05),
        ))},
        boards=10,
        extended_fee=3.00,
    ).lines[0]

    ranked = rank_swap_candidates(current, parsed)
    # Excludes OOS (C200) and Extended (C400); Basic (C100) saves more than Preferred (C300).
    assert [r.info.lcsc for r in ranked] == ["C100", "C300"]
    # Current = 10 * 0.05 + 3.00 = 3.50; C100 = 10 * 0.01 = 0.10 -> savings = 3.40.
    assert ranked[0].savings == pytest.approx(3.40)
