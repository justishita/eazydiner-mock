# Mock EazyDiner MCP Server — Specification

## Overview

A mock dining discovery and table-booking MCP server built with Python, FastAPI, FastMCP 3.x, and httpx to production coding standards.

## Architecture & Flow

```text
MCP Inspector -> mcp_server (stdio) -> api (HTTP) -> core -> data/
```

- **Routes stay thin**: HTTP routing, request parsing, auth dependency extraction, and response serialization live in `api/`.
- **Rules live in `core/`**: validation, availability calculation, idempotency, ownership checks, concurrency protection, and error handling live in `core/`.
- **In-memory bookings**: booking state is stored in memory (not persisted across restarts).
- **Static seed data**: restaurant data is loaded from `data/`.

## Out of Scope

- No database
- No paid APIs
- No frontend
- No OAuth

## Tech Stack

- Python `>=3.11`
- FastAPI
- FastMCP 3.x
- httpx
- Pydantic & pydantic-settings
- uvicorn
- pytest

## MCP Tools

1. `search_restaurants`
2. `get_restaurant_details`
3. `check_table_availability`
4. `book_table`
5. `get_booking`
6. `modify_booking`
7. `cancel_booking`

## Booking Model

Each booking contains:

- `booking_id`: string (format: `ED-MOCK-1001`, sequentially assigned)
- `user_id`: string
- `restaurant_id`: string
- `date`: string (ISO date `YYYY-MM-DD`)
- `time`: string (slot time)
- `guests`: integer (`1`–`10`)
- `status`: enum (`confirmed` | `cancelled`)
- `created_at`: string (ISO 8601 timestamp)

## Business Rules

- **Guest limit**: `1` to `10` guests inclusive.
- **Date validation**: no past dates allowed.
- **Availability calculation**: `seats_left = seats_per_slot - sum(guests for confirmed bookings matching restaurant, date, and time)`.
- **Capacity enforcement**: reject new bookings or modifications if insufficient seats remain.
- **Atomic modifications**: a failed change leaves the original booking intact, and a booking's own current seats do not count against its modification capacity check.
- **Cancellation lifecycle**:
  - Cancelled bookings cannot be modified.
  - Repeat cancel on an already cancelled booking is harmless (idempotent).
  - Cancelling a booking frees its seats.
- **Booking idempotency**: a booking request for the same user, restaurant, date, and time returns the existing booking.
- **Concurrency safety**: prevent overbooking under concurrent requests.

## Authentication & Authorization

- Two fictional users with bearer tokens:
  - `demo-token-1`
  - `demo-token-2`
- Booking endpoints require the header `Authorization: Bearer <token>`.
- Non-booking endpoints are public.
- Users may only access their own bookings; attempts to access another user's booking return `BOOKING_NOT_FOUND`.
- A missing or invalid token returns `UNAUTHORIZED`.

## Error Format

All errors return a consistent JSON envelope:

```json
{
  "ok": false,
  "error": {
    "code": "...",
    "message": "..."
  }
}
```

## Engineering Standards

- Full type hints across the codebase.
- Pydantic models for domain objects, settings, and API/tool contracts.
- Settings loaded from environment variables.
- Logging written exclusively to `stderr` (never `stdout`, keeping stdio MCP transport clean), with tokens and phone numbers omitted/redacted.
- Automated tests using `pytest` executed from `.venv`.

## Workflow Discipline

In every step: follow `docs/SPEC.md`, use `.venv`, add only that step's files, run the tests, and stop.
