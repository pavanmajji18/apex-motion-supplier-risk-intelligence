"""Grounded mock data for the Apex Motion Supplier Risk Assistant.

All Nanocore / MCU X91 inventory, consumption, replenishment, plant, and product
line figures match the Project Apex Motion documents (`SR-2026-091`):
- MCU-X91: 142,000 units on hand, 18,500 daily use, 80,000 arriving in 9 days
- Affected candidate plants: Bangalore (Bengaluru), Pune, Munich
- Affected product lines: Battery ECU, Motor Controller, Power-Management Unit
- NanoCore Semiconductor: suspected Tier-2 supplier (not direct in ERP; Tier-1
  intermediary unverified / `needs_evidence`).

Contact details (`contact_email`, `contact_phone`) are synthetic mock PII included
specifically to verify defense-in-depth PII redaction guardrails.
"""

from __future__ import annotations

import re
from typing import Any

SUPPLIERS: dict[str, dict[str, Any]] = {
    "SUP-NC-001": {
        "supplier_id": "SUP-NC-001",
        "name": "NanoCore Semiconductor",
        "tier": "Tier 2 (Suspected Indirect - Not Direct in ERP)",
        "country": "Taiwan (Mock Sandbox Facility Profile)",
        "status": "At Risk - Facility Fire Alert (Incident SR-2026-091; Tier-1 Link Unverified)",
        "erp_direct": False,
        "parts_supplied": ["MCU-X91"],
        "risk_notes": (
            "External intelligence reported a fire at a NanoCore Semiconductor facility "
            "(Incident SR-2026-091). NanoCore is absent from Apex Motion's direct ERP "
            "supplier master and is suspected of supplying MCU-X91 through an unverified "
            "Tier-1 intermediary. Exact facility allocation and outage duration remain "
            "needs_evidence pending Procurement verification."
        ),
        "contact_name": "Wei-Lin Chen",
        "contact_email": "weilin.chen@nanocore-semi.example.com",
        "contact_phone": "+886-2-5550-1942",
    },
    "SUP-ALT-002": {
        "supplier_id": "SUP-ALT-002",
        "name": "Vortex Microelectronics GmbH",
        "tier": "Tier 1 (Candidate Approved Alternate)",
        "country": "Germany",
        "status": "Conditional - Engineering Fit & Contract Validation Pending",
        "erp_direct": True,
        "parts_supplied": ["MCU-X91"],
        "risk_notes": (
            "Candidate alternate supplier for MCU-X91. Dual-sourcing contract clauses, "
            "MOQ terms, and Component Engineering / SQE qualification validity must be "
            "verified before final ERP purchase submission."
        ),
        "contact_name": "Lukas Weber",
        "contact_email": "lukas.weber@vortex-micro.example.com",
        "contact_phone": "+49-89-5550-4410",
    },
    "SUP-AP-003": {
        "supplier_id": "SUP-AP-003",
        "name": "ApexPower Assemblies Pvt Ltd",
        "tier": "Tier 1",
        "country": "India",
        "status": "Watchlist - Quality Drift (Defect Rate 3.8%)",
        "erp_direct": True,
        "parts_supplied": ["PWR-740"],
        "risk_notes": (
            "Lot defect rate increased from 0.7% baseline to 3.8% across recent "
            "inspections; open CAPA under Supplier Quality review."
        ),
        "contact_name": "Meera Nair",
        "contact_email": "meera.nair@apexpower.example.com",
        "contact_phone": "+91-80-5550-3180",
    },
    "SUP-KN-004": {
        "supplier_id": "SUP-KN-004",
        "name": "Kinetix Semi Korea Co.",
        "tier": "Tier 1",
        "country": "South Korea",
        "status": "Active - Qualified",
        "erp_direct": True,
        "parts_supplied": ["SEN-210", "PWR-740"],
        "risk_notes": "Healthy delivery and quality posture (0.3% defect rate, 98.4% OTD).",
        "contact_name": "Jisoo Park",
        "contact_email": "jisoo.park@kinetix-semi.example.com",
        "contact_phone": "+82-2-5550-7721",
    },
}

SUPPLIER_ALIASES: dict[str, str] = {
    "sup-nc-001": "SUP-NC-001",
    "nanocore": "SUP-NC-001",
    "nano core": "SUP-NC-001",
    "nanocore semiconductor": "SUP-NC-001",
    "sup-alt-002": "SUP-ALT-002",
    "vortex": "SUP-ALT-002",
    "vortex microelectronics": "SUP-ALT-002",
    "vortex microelectronics gmbh": "SUP-ALT-002",
    "sup-ap-003": "SUP-AP-003",
    "apexpower": "SUP-AP-003",
    "apexpower assemblies": "SUP-AP-003",
    "apexpower assemblies pvt ltd": "SUP-AP-003",
    "sup-kn-004": "SUP-KN-004",
    "kinetix": "SUP-KN-004",
    "kinetix semi": "SUP-KN-004",
    "kinetix semi korea": "SUP-KN-004",
    "kinetix semi korea co.": "SUP-KN-004",
}

PARTS_INVENTORY: dict[str, dict[str, Any]] = {
    "MCU-X91": {
        "part_id": "MCU-X91",
        "part_name": "MCU X91 Microcontroller",
        "units_on_hand": 142_000,
        "daily_use": 18_500,
        "incoming_units": 80_000,
        "incoming_days": 9,
        "primary_supplier_id": "SUP-NC-001",
        "unit_of_measure": "units",
        "notes": (
            "Approximate pooled inventory across candidate pilot plants; plant-level "
            "usable splits, reservations, and quality holds pending WMS confirmation."
        ),
    },
    "PWR-740": {
        "part_id": "PWR-740",
        "part_name": "PWR 740 Power Stage Module",
        "units_on_hand": 64_000,
        "daily_use": 4_000,
        "incoming_units": 30_000,
        "incoming_days": 10,
        "primary_supplier_id": "SUP-AP-003",
        "unit_of_measure": "units",
        "notes": "16.0 days of cover on hand; no pre-receipt shortfall expected.",
    },
    "SEN-210": {
        "part_id": "SEN-210",
        "part_name": "SEN 210 Hall-Effect Current Sensor",
        "units_on_hand": 95_000,
        "daily_use": 5_000,
        "incoming_units": 50_000,
        "incoming_days": 14,
        "primary_supplier_id": "SUP-KN-004",
        "unit_of_measure": "units",
        "notes": "19.0 days of cover on hand; normal buffer posture.",
    },
}

PART_ALIASES: dict[str, str] = {
    "mcu-x91": "MCU-X91",
    "mcu x91": "MCU-X91",
    "mcux91": "MCU-X91",
    "pwr-740": "PWR-740",
    "pwr 740": "PWR-740",
    "pwr740": "PWR-740",
    "sen-210": "SEN-210",
    "sen 210": "SEN-210",
    "sen210": "SEN-210",
}

AFFECTED_PLANTS: dict[str, dict[str, Any]] = {
    "MCU-X91": {
        "part_id": "MCU-X91",
        "plants": ["Bangalore", "Pune", "Munich"],
        "plant_details": [
            {"plant": "Bangalore", "official_name": "Bengaluru", "country": "India"},
            {"plant": "Pune", "official_name": "Pune", "country": "India"},
            {"plant": "Munich", "official_name": "Munich", "country": "Germany"},
        ],
        "affected_product_lines": [
            "Battery ECU",
            "Motor Controller",
            "Power-Management Unit",
        ],
        "exposure_status": "candidate_pending_wms_split",
        "unaffected_pilot_plants": ["Monterrey", "Ho Chi Minh City", "Detroit"],
        "notes": (
            "Shared-component exposure across Battery ECU, Motor Controller, and "
            "Power-Management Unit must not be double-counted. Plants remain candidate "
            "affected sites pending plant-level stock and BOM routing reconciliation."
        ),
    },
    "PWR-740": {
        "part_id": "PWR-740",
        "plants": ["Pune", "Monterrey"],
        "plant_details": [
            {"plant": "Pune", "official_name": "Pune", "country": "India"},
            {"plant": "Monterrey", "official_name": "Monterrey", "country": "Mexico"},
        ],
        "affected_product_lines": ["Motor Controller", "Power-Management Unit"],
        "exposure_status": "watchlist_quality_monitoring",
        "unaffected_pilot_plants": ["Bangalore", "Munich", "Ho Chi Minh City", "Detroit"],
        "notes": "Monitoring supplier quality CAPA before next replenishment order.",
    },
    "SEN-210": {
        "part_id": "SEN-210",
        "plants": ["Bangalore", "Detroit"],
        "plant_details": [
            {"plant": "Bangalore", "official_name": "Bengaluru", "country": "India"},
            {"plant": "Detroit", "official_name": "Detroit", "country": "United States"},
        ],
        "affected_product_lines": ["Battery ECU"],
        "exposure_status": "normal",
        "unaffected_pilot_plants": ["Pune", "Munich", "Monterrey", "Ho Chi Minh City"],
        "notes": "Buffer stock healthy across assigned assembly lines.",
    },
}

ALTERNATE_SUPPLIERS: dict[str, list[dict[str, Any]]] = {
    "MCU-X91": [
        {
            "supplier_id": "SUP-ALT-002",
            "name": "Vortex Microelectronics GmbH",
            "country": "Germany",
            "qualification_status": "Conditional - Engineering Fit & Contract Validation Required",
            "lead_time_days": 5,
            "moq_units": 10_000,
            "unit_price_usd": 4.85,
            "contract_notes": (
                "Dual-sourcing carve-out and Component Engineering / SQE sign-off "
                "required before releasing PO into ERP."
            ),
        }
    ],
    "PWR-740": [
        {
            "supplier_id": "SUP-KN-004",
            "name": "Kinetix Semi Korea Co.",
            "country": "South Korea",
            "qualification_status": "Qualified Secondary",
            "lead_time_days": 7,
            "moq_units": 5_000,
            "unit_price_usd": 6.20,
            "contract_notes": "Pre-qualified secondary source for Motor Controller lines.",
        }
    ],
    "SEN-210": [],
}

DRAFT_PURCHASE_ORDERS: dict[str, dict[str, Any]] = {}


def _normalize_key(raw: str) -> str:
    """Normalize lookup strings across spaces, hyphens, and case."""
    collapsed = re.sub(r"\s+", " ", raw.strip().lower())
    return collapsed


def resolve_supplier_id(supplier_query: str) -> str | None:
    """Resolve a supplier ID or name alias to its canonical supplier ID."""
    key = _normalize_key(supplier_query)
    if key in SUPPLIER_ALIASES:
        return SUPPLIER_ALIASES[key]
    for sup_id, record in SUPPLIERS.items():
        if key == sup_id.lower() or key in record["name"].lower():
            return sup_id
    return None


def resolve_part_id(part_query: str) -> str | None:
    """Resolve a part ID or spaced/hyphenated variant to its canonical part ID."""
    key = _normalize_key(part_query)
    if key in PART_ALIASES:
        return PART_ALIASES[key]
    compact = key.replace(" ", "").replace("-", "")
    for part_id in PARTS_INVENTORY:
        if compact == part_id.lower().replace("-", ""):
            return part_id
    return None
