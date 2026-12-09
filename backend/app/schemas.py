"""Validated API and AI payload models."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

EmergencyType = Literal[
    "flood",
    "fire",
    "medical_emergency",
    "road_accident",
    "cyclone",
    "food_shortage",
    "drinking_water_shortage",
    "shelter_requirement",
    "infrastructure_failure",
    "other",
    "unknown",
]

ResourceType = Literal[
    "drinking_water",
    "food_packets",
    "medical_kit",
    "ambulance",
    "rescue_boat",
    "blankets",
    "shelter_capacity",
    "generator",
    "general_relief",
]

ResponseLanguage = Literal["en", "te", "hi"]


class StrictInputModel(BaseModel):
    """Base model for client-supplied data; reject fields the API does not define."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ReportedFacts(BaseModel):
    affected_people: int | None = None
    injured_people: int | None = None
    people_trapped: bool = False
    immediate_threat_reported: bool = False


class ExtractedResource(BaseModel):
    resource_type: ResourceType
    quantity: float | None = None
    unit: str = "units"
    basis: str = "explicitly_requested"


class EmergencyAnalysis(BaseModel):
    emergency_type: EmergencyType
    summary: str
    reported_facts: ReportedFacts
    requested_resources: list[ExtractedResource]
    suggested_assistance_categories: list[str]
    missing_information: list[str]
    requires_human_review: bool = True
    analysis_source: str = "hosted_ai"


class RequestedResource(StrictInputModel):
    resource_type: ResourceType
    quantity: float = Field(gt=0, le=10_000_000, allow_inf_nan=False)
    unit: str = Field(default="units", min_length=1, max_length=30)


class IncidentIn(StrictInputModel):
    description: str = Field(min_length=8, max_length=3_000)
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    category: Literal[
        "flood",
        "fire",
        "medical_emergency",
        "road_accident",
        "cyclone",
        "food_shortage",
        "drinking_water_shortage",
        "shelter_requirement",
        "infrastructure_failure",
        "other",
        "unknown",
        "auto",
    ] | None = None
    affected_people: int | None = Field(default=None, ge=0, le=1_000_000)
    injured_people: int | None = Field(default=None, ge=0, le=100_000)
    requested_resources: list[RequestedResource] = Field(default_factory=list, max_length=12)
    response_language: ResponseLanguage = "en"


class RoadEvent(StrictInputModel):
    edge_id: str = Field(
        min_length=3,
        max_length=12,
        pattern=r"^[A-Z][A-Z0-9]{0,2}-[A-Z][A-Z0-9]{0,2}$",
    )


class DeliveryIn(StrictInputModel):
    confirmed_by: str = Field(min_length=2, max_length=80)
    confirmation_reference: str = Field(min_length=3, max_length=100)
    delivered_items: dict[str, float] = Field(default_factory=dict, max_length=12)

    @field_validator("delivered_items")
    @classmethod
    def validate_delivered_quantities(cls, values: dict[str, float]) -> dict[str, float]:
        allowed_resources = set(ResourceType.__args__)
        for resource_type, quantity in values.items():
            if resource_type not in allowed_resources:
                raise ValueError(f"Unsupported resource type: {resource_type}")
            if not math.isfinite(quantity) or quantity < 0 or quantity > 10_000_000:
                raise ValueError("Delivered quantities must be between 0 and 10,000,000.")
        return values


class InventoryPatch(StrictInputModel):
    total_quantity: float = Field(ge=0, le=100_000_000, allow_inf_nan=False)


class VehiclePatch(StrictInputModel):
    operational_status: Literal["AVAILABLE", "BROKEN_DOWN", "UNAVAILABLE", "RETURNING"]
