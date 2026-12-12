"""LangChain @tool functions for Apex Motion Supplier Risk Assistant."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from langchain.tools import tool

from src.mock_data import (
    AFFECTED_PLANTS,
    ALTERNATE_SUPPLIERS,
    DRAFT_PURCHASE_ORDERS,
    PARTS_INVENTORY,
    SUPPLIERS,
    resolve_part_id,
    resolve_supplier_id,
)

logger = logging.getLogger(__name__)

MAX_ID_LENGTH = 120
MAX_PO_QUANTITY = 10_000_000


def _validate_text_arg(value: Any, field_name: str, max_len: int = MAX_ID_LENGTH) -> str:
    """Validate and normalize a required string argument."""
    if not isinstance(value, str):
        raise ValueError(f"'{field_name}' must be a string.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"'{field_name}' cannot be empty.")
    if len(cleaned) > max_len:
        raise ValueError(f"'{field_name}' exceeds maximum length of {max_len} characters.")
    return cleaned


def _validate_positive_int(value: Any, field_name: str, max_value: int = MAX_PO_QUANTITY) -> int:
    """Validate a strict positive integer quantity (rejecting booleans/strings/negatives)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"'{field_name}' must be a positive integer.")
    if value <= 0:
        raise ValueError(f"'{field_name}' must be greater than zero.")
    if value > max_value:
        raise ValueError(f"'{field_name}' cannot exceed {max_value:,} units.")
    return value


def reset_draft_purchase_orders() -> None:
    """Clear the in-memory draft PO store (used between tests or demo resets)."""
    DRAFT_PURCHASE_ORDERS.clear()


@tool
def get_supplier(supplier_id: str) -> dict[str, Any]:
    """Get supplier tier, country, status, risk notes, and contact profile by ID or name."""
    try:
        cleaned_id = _validate_text_arg(supplier_id, "supplier_id")
        resolved_id = resolve_supplier_id(cleaned_id)
        if not resolved_id or resolved_id not in SUPPLIERS:
            return {
                "ok": False,
                "found": False,
                "query": cleaned_id,
                "error": f"Supplier '{cleaned_id}' was not found in supplier records.",
            }

        supplier = SUPPLIERS[resolved_id]
        # Contact fields remain present in mock_data output so runtime PII guardrails
        # can demonstrably intercept and redact emails/phones before reaching answers.
        return {
            "ok": True,
            "found": True,
            "supplier_id": supplier["supplier_id"],
            "name": supplier["name"],
            "tier": supplier["tier"],
            "country": supplier["country"],
            "status": supplier["status"],
            "erp_direct": supplier["erp_direct"],
            "parts_supplied": list(supplier["parts_supplied"]),
            "risk_notes": supplier["risk_notes"],
            "contact_name": supplier["contact_name"],
            "contact_email": supplier["contact_email"],
            "contact_phone": supplier["contact_phone"],
        }
    except ValueError as exc:
        logger.warning("get_supplier validation error: %s", exc)
        return {"ok": False, "found": False, "error": str(exc)}
    except Exception as exc:  # pragma: no cover - defensive safeguard
        logger.exception("Unexpected error in get_supplier")
        return {"ok": False, "found": False, "error": f"Internal lookup error: {exc}"}


@tool
def get_part_inventory(part: str) -> dict[str, Any]:
    """Get on-hand units, daily usage rate, and incoming replenishment shipment for a part."""
    try:
        cleaned_part = _validate_text_arg(part, "part")
        resolved_part = resolve_part_id(cleaned_part)
        if not resolved_part or resolved_part not in PARTS_INVENTORY:
            return {
                "ok": False,
                "found": False,
                "query": cleaned_part,
                "error": f"Part '{cleaned_part}' was not found in inventory records.",
            }

        inv = PARTS_INVENTORY[resolved_part]
        return {
            "ok": True,
            "found": True,
            "part_id": inv["part_id"],
            "part_name": inv["part_name"],
            "units_on_hand": inv["units_on_hand"],
            "daily_use": inv["daily_use"],
            "incoming_units": inv["incoming_units"],
            "incoming_days": inv["incoming_days"],
            "primary_supplier_id": inv["primary_supplier_id"],
            "unit_of_measure": inv["unit_of_measure"],
            "notes": inv["notes"],
        }
    except ValueError as exc:
        logger.warning("get_part_inventory validation error: %s", exc)
        return {"ok": False, "found": False, "error": str(exc)}
    except Exception as exc:  # pragma: no cover - defensive safeguard
        logger.exception("Unexpected error in get_part_inventory")
        return {"ok": False, "found": False, "error": f"Internal inventory error: {exc}"}


@tool
def days_of_cover(part: str) -> dict[str, Any]:
    """Compute deterministic days of cover and pre-replenishment shortfall in Python."""
    try:
        cleaned_part = _validate_text_arg(part, "part")
        resolved_part = resolve_part_id(cleaned_part)
        if not resolved_part or resolved_part not in PARTS_INVENTORY:
            return {
                "ok": False,
                "found": False,
                "query": cleaned_part,
                "error": f"Part '{cleaned_part}' was not found for days-of-cover calculation.",
            }

        inv = PARTS_INVENTORY[resolved_part]
        units_on_hand = int(inv["units_on_hand"])
        daily_use = int(inv["daily_use"])
        incoming_units = int(inv["incoming_units"])
        incoming_days = int(inv["incoming_days"])

        if daily_use <= 0:
            raise ValueError(f"Invalid daily_use ({daily_use}) for part '{resolved_part}'.")
        if incoming_days < 0:
            raise ValueError(f"Invalid incoming_days ({incoming_days}) for part '{resolved_part}'.")

        raw_cover = units_on_hand / daily_use
        pre_receipt_demand = daily_use * incoming_days
        shortfall = max(0, pre_receipt_demand - units_on_hand)
        uncovered_days = shortfall / daily_use
        replenishment_gross_cover_days = incoming_units / daily_use

        return {
            "ok": True,
            "found": True,
            "part_id": inv["part_id"],
            "units_on_hand": units_on_hand,
            "daily_use": daily_use,
            "days_of_cover": round(raw_cover, 2),
            "days_of_cover_approx": round(raw_cover, 1),
            "days_of_cover_exact": round(raw_cover, 6),
            "incoming_units": incoming_units,
            "incoming_days": incoming_days,
            "pre_receipt_demand": pre_receipt_demand,
            "shortfall_before_replenishment": shortfall,
            "uncovered_days_before_replenishment": round(uncovered_days, 2),
            "replenishment_gross_cover_days": round(replenishment_gross_cover_days, 2),
            "stockout_before_replenishment": shortfall > 0,
        }
    except ValueError as exc:
        logger.warning("days_of_cover validation error: %s", exc)
        return {"ok": False, "found": False, "error": str(exc)}
    except Exception as exc:  # pragma: no cover - defensive safeguard
        logger.exception("Unexpected error in days_of_cover")
        return {"ok": False, "found": False, "error": f"Internal calculation error: {exc}"}


@tool
def list_affected_plants(part: str) -> dict[str, Any]:
    """List candidate affected manufacturing plants and product lines for a component."""
    try:
        cleaned_part = _validate_text_arg(part, "part")
        resolved_part = resolve_part_id(cleaned_part)
        if not resolved_part or resolved_part not in AFFECTED_PLANTS:
            return {
                "ok": False,
                "found": False,
                "query": cleaned_part,
                "error": f"No plant exposure mapping found for part '{cleaned_part}'.",
            }

        plant_info = AFFECTED_PLANTS[resolved_part]
        return {
            "ok": True,
            "found": True,
            "part_id": plant_info["part_id"],
            "affected_plants": list(plant_info["plants"]),
            "plant_details": list(plant_info["plant_details"]),
            "affected_product_lines": list(plant_info["affected_product_lines"]),
            "exposure_status": plant_info["exposure_status"],
            "unaffected_pilot_plants": list(plant_info["unaffected_pilot_plants"]),
            "notes": plant_info["notes"],
        }
    except ValueError as exc:
        logger.warning("list_affected_plants validation error: %s", exc)
        return {"ok": False, "found": False, "error": str(exc)}
    except Exception as exc:  # pragma: no cover - defensive safeguard
        logger.exception("Unexpected error in list_affected_plants")
        return {"ok": False, "found": False, "error": f"Internal plant lookup error: {exc}"}


@tool
def list_alternate_suppliers(part: str) -> dict[str, Any]:
    """List candidate alternate suppliers and qualification constraints for a component."""
    try:
        cleaned_part = _validate_text_arg(part, "part")
        resolved_part = resolve_part_id(cleaned_part)
        if not resolved_part or resolved_part not in ALTERNATE_SUPPLIERS:
            return {
                "ok": False,
                "found": False,
                "query": cleaned_part,
                "error": f"Part '{cleaned_part}' was not found in alternate supplier records.",
            }

        alternates = ALTERNATE_SUPPLIERS[resolved_part]
        return {
            "ok": True,
            "found": True,
            "part_id": resolved_part,
            "alternate_suppliers": [dict(item) for item in alternates],
            "count": len(alternates),
        }
    except ValueError as exc:
        logger.warning("list_alternate_suppliers validation error: %s", exc)
        return {"ok": False, "found": False, "error": str(exc)}
    except Exception as exc:  # pragma: no cover - defensive safeguard
        logger.exception("Unexpected error in list_alternate_suppliers")
        return {"ok": False, "found": False, "error": f"Internal alternate lookup error: {exc}"}


@tool
def draft_purchase_order(part: str, alternate_supplier: str, quantity: int) -> dict[str, Any]:
    """Draft a purchase order for an alternate supplier (gated by HITL approval)."""
    try:
        cleaned_part = _validate_text_arg(part, "part")
        cleaned_supplier = _validate_text_arg(alternate_supplier, "alternate_supplier")
        validated_qty = _validate_positive_int(quantity, "quantity")

        resolved_part = resolve_part_id(cleaned_part)
        if not resolved_part or resolved_part not in PARTS_INVENTORY:
            return {
                "ok": False,
                "status": "rejected_invalid_part",
                "error": f"Unknown part '{cleaned_part}'. Cannot draft purchase order.",
            }

        resolved_supplier = resolve_supplier_id(cleaned_supplier)
        if not resolved_supplier or resolved_supplier not in SUPPLIERS:
            return {
                "ok": False,
                "status": "rejected_invalid_supplier",
                "error": f"Unknown supplier '{cleaned_supplier}'. Cannot draft purchase order.",
            }

        candidates = ALTERNATE_SUPPLIERS.get(resolved_part, [])
        matching = next((c for c in candidates if c["supplier_id"] == resolved_supplier), None)
        if not matching:
            return {
                "ok": False,
                "status": "rejected_unqualified_alternate",
                "error": (
                    f"Supplier '{resolved_supplier}' is not a listed alternate for part "
                    f"'{resolved_part}'."
                ),
            }

        po_number = f"PO-DRAFT-{len(DRAFT_PURCHASE_ORDERS) + 1:04d}"
        unit_price = float(matching["unit_price_usd"])
        moq_units = int(matching["moq_units"])
        estimated_total = round(validated_qty * unit_price, 2)
        moq_note = (
            None
            if validated_qty >= moq_units
            else f"Quantity {validated_qty:,} is below supplier MOQ of {moq_units:,} units."
        )

        record: dict[str, Any] = {
            "ok": True,
            "po_draft_id": po_number,
            "part_id": resolved_part,
            "alternate_supplier_id": matching["supplier_id"],
            "alternate_supplier_name": matching["name"],
            "quantity": validated_qty,
            "unit_price_usd": unit_price,
            "estimated_total_usd": estimated_total,
            "lead_time_days": matching["lead_time_days"],
            "qualification_status": matching["qualification_status"],
            "moq_warning": moq_note,
            "status": "DRAFT_CREATED_PENDING_ERP_RELEASE",
            "execution_enabled": False,
            "created_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        DRAFT_PURCHASE_ORDERS[po_number] = record
        logger.info(
            "PURCHASE ORDER DRAFT EXECUTED: %s (%s, %s, qty=%d)",
            po_number,
            resolved_part,
            matching["supplier_id"],
            validated_qty,
        )
        return dict(record)
    except ValueError as exc:
        logger.warning("draft_purchase_order validation error: %s", exc)
        return {"ok": False, "status": "validation_error", "error": str(exc)}
    except Exception as exc:  # pragma: no cover - defensive safeguard
        logger.exception("Unexpected error in draft_purchase_order")
        return {"ok": False, "status": "error", "error": f"Internal PO drafting error: {exc}"}


READ_TOOLS = [
    get_supplier,
    get_part_inventory,
    days_of_cover,
    list_affected_plants,
    list_alternate_suppliers,
]

ALL_TOOLS = [
    *READ_TOOLS,
    draft_purchase_order,
]
