"""Pydantic domain models for the mock EazyDiner service."""

from __future__ import annotations

import datetime as dt
import re
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SLOT_TIME_PATTERN = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


def _validate_slot_time(value: str) -> str:
    """Validate that a slot string uses 24-hour HH:MM format."""
    if not SLOT_TIME_PATTERN.match(value):
        raise ValueError(f"Invalid slot time '{value}'; expected HH:MM (24-hour format).")
    return value


class BookingStatus(str, Enum):
    """Lifecycle status for a table booking."""

    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class Restaurant(BaseModel):
    """Static restaurant record loaded from seed data."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    city: str = Field(min_length=1)
    locality: str = Field(min_length=1)
    cuisine: list[str] = Field(min_length=1)
    rating: float = Field(ge=0.0, le=5.0)
    price_for_two: int = Field(gt=0)
    eazydiner_deal: str = Field(min_length=1)
    highlights: list[str]
    menu_highlights: list[str]
    available_slots: list[str] = Field(min_length=1)
    seats_per_slot: int = Field(ge=1)

    @field_validator("cuisine", "highlights", "menu_highlights")
    @classmethod
    def _validate_non_empty_strings(cls, values: list[str]) -> list[str]:
        cleaned = [item.strip() for item in values]
        if any(not item for item in cleaned):
            raise ValueError("List entries must not be empty.")
        return cleaned

    @field_validator("available_slots")
    @classmethod
    def _validate_available_slots(cls, values: list[str]) -> list[str]:
        validated = [_validate_slot_time(slot) for slot in values]
        if len(set(validated)) != len(validated):
            raise ValueError("available_slots must not contain duplicate times.")
        return validated


class User(BaseModel):
    """Fictional authenticated user loaded from seed data."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    user_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    phone: str = Field(min_length=1, repr=False)
    api_token: str = Field(min_length=1, repr=False)


class Booking(BaseModel):
    """In-memory table booking record."""

    model_config = ConfigDict(extra="forbid")

    booking_id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    restaurant_id: str = Field(min_length=1)
    date: dt.date
    time: str
    guests: int = Field(ge=1, le=10)
    status: BookingStatus
    created_at: dt.datetime

    @field_validator("time")
    @classmethod
    def _validate_booking_time(cls, value: str) -> str:
        return _validate_slot_time(value)


class ErrorDetail(BaseModel):
    """Structured error detail payload."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str = Field(min_length=1)
    message: str = Field(min_length=1)


class ErrorResponse(BaseModel):
    """Standard error envelope returned across API and MCP layers."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ok: Literal[False] = False
    error: ErrorDetail
