"""Deterministic coverage & shortage calculator (HLD Principle AP-01).

All arithmetic uses `decimal.Decimal`. This domain module performs zero I/O,
network calls, database queries, or LLM invocations.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from apexsri.exposure.models import CoverageInput, CoverageResult, DailyProjectionRow

COVERAGE_ENGINE_VERSION = "ap01-coverage-v1.0.0"

_SIX_DECIMALS = Decimal("0.000001")
_ONE_DECIMAL = Decimal("0.1")
_ZERO = Decimal("0")


def _parse_decimal(value: Any, field_name: str) -> Decimal:
    """Convert numeric inputs strictly to finite Decimal values (null never becomes zero)."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"'{field_name}' must be a finite number, not {type(value).__name__}.")
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"'{field_name}' is not a valid decimal number: {value!r}") from exc
    if not dec.is_finite():
        raise ValueError(f"'{field_name}' must be finite, got {value!r}.")
    return dec


class CoverageCalculator:
    """Pure deterministic calculator for component coverage and pre-receipt shortfalls."""

    tool_version = COVERAGE_ENGINE_VERSION

    @staticmethod
    def build_input(
        *,
        component_id: str,
        inventory_units: Any,
        daily_demand_units: Any,
        incoming_shipment_units: Any = 0,
        incoming_shipment_usable_day: int = 10,
        horizon_days: int = 14,
        carry_backlog: bool = True,
    ) -> CoverageInput:
        """Validate and normalize inputs into an immutable CoverageInput."""
        if not isinstance(component_id, str) or not component_id.strip():
            raise ValueError("'component_id' must be a non-empty string.")
        if isinstance(incoming_shipment_usable_day, bool) or not isinstance(
            incoming_shipment_usable_day, int
        ):
            raise ValueError("'incoming_shipment_usable_day' must be an integer >= 1.")
        if incoming_shipment_usable_day < 1:
            raise ValueError("'incoming_shipment_usable_day' must be >= 1.")
        if isinstance(horizon_days, bool) or not isinstance(horizon_days, int) or horizon_days < 1:
            raise ValueError("'horizon_days' must be an integer >= 1.")

        inventory = _parse_decimal(inventory_units, "inventory_units")
        demand = _parse_decimal(daily_demand_units, "daily_demand_units")
        shipment = _parse_decimal(incoming_shipment_units, "incoming_shipment_units")

        if inventory < _ZERO:
            raise ValueError("'inventory_units' cannot be negative.")
        if demand <= _ZERO:
            raise ValueError("'daily_demand_units' must be strictly greater than zero.")
        if shipment < _ZERO:
            raise ValueError("'incoming_shipment_units' cannot be negative.")

        return CoverageInput(
            component_id=component_id.strip(),
            inventory_units=inventory,
            daily_demand_units=demand,
            incoming_shipment_units=shipment,
            incoming_shipment_usable_day=incoming_shipment_usable_day,
            horizon_days=horizon_days,
            carry_backlog=carry_backlog,
        )

    def calculate(self, payload: CoverageInput) -> CoverageResult:
        """Compute deterministic days of cover, Day 1-9 shortage, and daily projection."""
        raw_cover = payload.inventory_units / payload.daily_demand_units
        days_of_cover_exact = raw_cover.quantize(_SIX_DECIMALS, rounding=ROUND_HALF_UP)
        days_of_cover_approx = raw_cover.quantize(_ONE_DECIMAL, rounding=ROUND_HALF_UP)

        pre_receipt_days = max(0, payload.incoming_shipment_usable_day - 1)
        demand_before_shipment = payload.daily_demand_units * Decimal(pre_receipt_days)
        pre_receipt_shortage = max(_ZERO, demand_before_shipment - payload.inventory_units)
        uncovered_days = (pre_receipt_shortage / payload.daily_demand_units).quantize(
            _SIX_DECIMALS, rounding=ROUND_HALF_UP
        )

        projections: list[DailyProjectionRow] = []
        running_balance = payload.inventory_units
        first_shortage_day: int | None = None
        post_receipt_closing = _ZERO

        effective_horizon = max(payload.horizon_days, payload.incoming_shipment_usable_day)
        for day in range(1, effective_horizon + 1):
            opening = running_balance if payload.carry_backlog else max(_ZERO, running_balance)
            receipt = (
                payload.incoming_shipment_units
                if day == payload.incoming_shipment_usable_day
                else _ZERO
            )
            available = opening + receipt
            demand = payload.daily_demand_units
            closing = available - demand

            if available >= demand:
                incremental_shortfall = _ZERO
            elif available > _ZERO:
                incremental_shortfall = demand - available
            else:
                incremental_shortfall = demand

            cumulative_deficit = max(_ZERO, -closing)

            if closing < _ZERO:
                if first_shortage_day is None:
                    first_shortage_day = day
                status = "SHORTFALL"
            elif receipt > _ZERO:
                status = "REPLENISHED"
            else:
                status = "OK"

            if day == payload.incoming_shipment_usable_day:
                post_receipt_closing = closing

            projections.append(
                DailyProjectionRow(
                    day=day,
                    opening_balance=opening,
                    receipt_units=receipt,
                    available_before_demand=available,
                    demand_units=demand,
                    closing_balance=closing,
                    incremental_shortfall=incremental_shortfall,
                    cumulative_deficit=cumulative_deficit,
                    status=status,
                )
            )
            running_balance = closing

        return CoverageResult(
            tool_version=self.tool_version,
            component_id=payload.component_id,
            inventory_units=payload.inventory_units,
            daily_demand_units=payload.daily_demand_units,
            incoming_shipment_units=payload.incoming_shipment_units,
            incoming_shipment_usable_day=payload.incoming_shipment_usable_day,
            carry_backlog=payload.carry_backlog,
            days_of_cover_exact=days_of_cover_exact,
            days_of_cover_approx=days_of_cover_approx,
            pre_receipt_window_days=pre_receipt_days,
            demand_days_1_to_pre_receipt=demand_before_shipment,
            shortage_days_1_to_9=pre_receipt_shortage,
            uncovered_days_before_shipment=uncovered_days,
            first_shortage_day=first_shortage_day,
            post_receipt_closing_balance=post_receipt_closing,
            daily_projections=tuple(projections),
        )

    def assess(
        self,
        *,
        component_id: str,
        inventory_units: Any,
        daily_demand_units: Any,
        incoming_shipment_units: Any = 0,
        incoming_shipment_usable_day: int = 10,
        horizon_days: int = 14,
        carry_backlog: bool = True,
    ) -> CoverageResult:
        """Validate inputs and compute the full deterministic AP-01 CoverageResult."""
        validated = self.build_input(
            component_id=component_id,
            inventory_units=inventory_units,
            daily_demand_units=daily_demand_units,
            incoming_shipment_units=incoming_shipment_units,
            incoming_shipment_usable_day=incoming_shipment_usable_day,
            horizon_days=horizon_days,
            carry_backlog=carry_backlog,
        )
        return self.calculate(validated)
