"""Typed data models for the AP-01 deterministic coverage engine."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class CoverageInput:
    """Validated inputs for deterministic coverage and shortage calculation."""

    component_id: str
    inventory_units: Decimal
    daily_demand_units: Decimal
    incoming_shipment_units: Decimal
    incoming_shipment_usable_day: int
    horizon_days: int = 14
    carry_backlog: bool = True


@dataclass(frozen=True)
class DailyProjectionRow:
    """Single day in the deterministic inventory & shortfall schedule."""

    day: int
    opening_balance: Decimal
    receipt_units: Decimal
    available_before_demand: Decimal
    demand_units: Decimal
    closing_balance: Decimal
    incremental_shortfall: Decimal
    cumulative_deficit: Decimal
    status: str


@dataclass(frozen=True)
class CoverageResult:
    """Full deterministic output produced under HLD principle AP-01."""

    tool_version: str
    component_id: str
    inventory_units: Decimal
    daily_demand_units: Decimal
    incoming_shipment_units: Decimal
    incoming_shipment_usable_day: int
    carry_backlog: bool
    days_of_cover_exact: Decimal
    days_of_cover_approx: Decimal
    pre_receipt_window_days: int
    demand_days_1_to_pre_receipt: Decimal
    shortage_days_1_to_9: Decimal
    uncovered_days_before_shipment: Decimal
    first_shortage_day: int | None
    post_receipt_closing_balance: Decimal
    daily_projections: tuple[DailyProjectionRow, ...]

    def to_dict(self) -> dict[str, object]:
        """Serialize Decimal outputs cleanly as strings/floats for JSON & tool contracts."""
        return {
            "tool_version": self.tool_version,
            "component_id": self.component_id,
            "inventory_units": int(self.inventory_units)
            if self.inventory_units == self.inventory_units.to_integral_value()
            else str(self.inventory_units),
            "daily_demand_units": int(self.daily_demand_units)
            if self.daily_demand_units == self.daily_demand_units.to_integral_value()
            else str(self.daily_demand_units),
            "incoming_shipment_units": int(self.incoming_shipment_units)
            if self.incoming_shipment_units == self.incoming_shipment_units.to_integral_value()
            else str(self.incoming_shipment_units),
            "incoming_shipment_usable_day": self.incoming_shipment_usable_day,
            "carry_backlog": self.carry_backlog,
            "days_of_cover_exact": float(self.days_of_cover_exact),
            "days_of_cover_approx": float(self.days_of_cover_approx),
            "pre_receipt_window_days": self.pre_receipt_window_days,
            "demand_days_1_to_9": float(self.demand_days_1_to_pre_receipt),
            "shortage_days_1_to_9": float(self.shortage_days_1_to_9),
            "uncovered_days_before_shipment": float(self.uncovered_days_before_shipment),
            "first_shortage_day": self.first_shortage_day,
            "post_receipt_closing_balance": float(self.post_receipt_closing_balance),
            "daily_projections": [
                {
                    "day": row.day,
                    "opening_balance": float(row.opening_balance),
                    "receipt_units": float(row.receipt_units),
                    "available_before_demand": float(row.available_before_demand),
                    "demand_units": float(row.demand_units),
                    "closing_balance": float(row.closing_balance),
                    "incremental_shortfall": float(row.incremental_shortfall),
                    "cumulative_deficit": float(row.cumulative_deficit),
                    "status": row.status,
                }
                for row in self.daily_projections
            ],
        }
