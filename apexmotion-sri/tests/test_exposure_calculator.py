"""Unit tests for the deterministic AP-01 coverage engine (Check 4)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from apexsri.exposure.calculator import COVERAGE_ENGINE_VERSION, CoverageCalculator


def test_sr_2026_091_nanocore_coverage_and_shortage() -> None:
    calc = CoverageCalculator()
    result = calc.assess(
        component_id="MCU-X91",
        inventory_units=142_000,
        daily_demand_units=18_500,
        incoming_shipment_units=80_000,
        incoming_shipment_usable_day=10,
        horizon_days=14,
        carry_backlog=True,
    )

    assert result.tool_version == COVERAGE_ENGINE_VERSION
    assert result.days_of_cover_approx == Decimal("7.7")
    assert result.days_of_cover_exact == Decimal("7.675676")
    assert result.pre_receipt_window_days == 9
    assert result.demand_days_1_to_pre_receipt == Decimal("166500")
    assert result.shortage_days_1_to_9 == Decimal("24500")
    assert result.uncovered_days_before_shipment == Decimal("1.324324")
    assert result.first_shortage_day == 8

    by_day = {row.day: row for row in result.daily_projections}
    assert by_day[7].closing_balance == Decimal("12500")
    assert by_day[7].status == "OK"

    # Day 8 runs negative by 6,000 units; Day 9 reaches -24,500 before Day 10 receipt
    assert by_day[8].closing_balance == Decimal("-6000")
    assert by_day[8].incremental_shortfall == Decimal("6000")
    assert by_day[8].cumulative_deficit == Decimal("6000")
    assert by_day[8].status == "SHORTFALL"

    assert by_day[9].closing_balance == Decimal("-24500")
    assert by_day[9].incremental_shortfall == Decimal("18500")
    assert by_day[9].cumulative_deficit == Decimal("24500")

    total_incremental_1_to_9 = sum(by_day[d].incremental_shortfall for d in range(1, 10))
    assert total_incremental_1_to_9 == Decimal("24500")

    # Day 10 shipment (80,000) clears the 24,500 backlog and covers Day 10 (18,500) -> +37,000
    assert by_day[10].receipt_units == Decimal("80000")
    assert by_day[10].closing_balance == Decimal("37000")
    assert by_day[10].status == "REPLENISHED"
    assert result.post_receipt_closing_balance == Decimal("37000")

    # Combined 222,000 units cover exactly 12 days; second shortfall starts Day 13
    assert by_day[12].closing_balance == Decimal("0")
    assert by_day[13].closing_balance == Decimal("-18500")


def test_no_shortage_when_inventory_exceeds_pre_receipt_demand() -> None:
    calc = CoverageCalculator()
    result = calc.assess(
        component_id="MCU-X91",
        inventory_units=200_000,
        daily_demand_units=18_500,
        incoming_shipment_units=80_000,
        incoming_shipment_usable_day=10,
        horizon_days=10,
    )
    assert result.shortage_days_1_to_9 == Decimal("0")
    assert result.first_shortage_day is None
    assert result.days_of_cover_approx == Decimal("10.8")


def test_zero_inventory_produces_full_nine_day_shortage() -> None:
    calc = CoverageCalculator()
    result = calc.assess(
        component_id="MCU-X91",
        inventory_units=0,
        daily_demand_units=18_500,
        incoming_shipment_units=80_000,
        incoming_shipment_usable_day=10,
    )
    assert result.days_of_cover_exact == Decimal("0.000000")
    assert result.shortage_days_1_to_9 == Decimal("166500")
    assert result.first_shortage_day == 1


@pytest.mark.parametrize(
    ("inventory", "demand", "shipment", "usable_day"),
    [
        (None, 18_500, 80_000, 10),
        (142_000, None, 80_000, 10),
        (-1, 18_500, 80_000, 10),
        (142_000, 0, 80_000, 10),
        (142_000, -100, 80_000, 10),
        (142_000, 18_500, -50, 10),
        (142_000, 18_500, 80_000, 0),
        (True, 18_500, 80_000, 10),
        (142_000, "NaN", 80_000, 10),
    ],
)
def test_invalid_inputs_are_rejected(
    inventory: object,
    demand: object,
    shipment: object,
    usable_day: int,
) -> None:
    calc = CoverageCalculator()
    with pytest.raises(ValueError):
        calc.assess(
            component_id="MCU-X91",
            inventory_units=inventory,
            daily_demand_units=demand,
            incoming_shipment_units=shipment,
            incoming_shipment_usable_day=usable_day,
        )
