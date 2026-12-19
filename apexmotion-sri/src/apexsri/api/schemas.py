"""Pydantic API request and response models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class InvestigateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)
    actor: str = Field(default="planner:ananya", min_length=1, max_length=120)
    thread_id: str | None = Field(default=None, max_length=120)


class CreateDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_type: Literal["switch_supplier", "expedite_shipment"]
    title: str = Field(min_length=3, max_length=300)
    target_component: str = Field(default="MCU-X91", min_length=1, max_length=80)
    target_supplier: str | None = Field(default=None, max_length=120)
    quantity: int | None = Field(default=None, gt=0)
    rationale: str = Field(min_length=3, max_length=1000)
    proposed_by: str = Field(default="planner:ananya", min_length=1, max_length=120)


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]
    actor: str = Field(min_length=1, max_length=120)
    reason: str = Field(default="", max_length=1000)
    expected_version: int | None = Field(default=None, ge=1)
