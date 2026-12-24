"""Tests for seed data files, Pydantic models, and repositories."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from eazydiner_mock.core.models import (
    Booking,
    BookingStatus,
    ErrorDetail,
    ErrorResponse,
    Restaurant,
)
from eazydiner_mock.core.repository import (
    DataLoadError,
    RestaurantRepository,
    UserRepository,
    load_restaurants,
    load_users,
)


def test_restaurants_seed_data_is_valid() -> None:
    restaurants = load_restaurants()
    assert len(restaurants) == 8

    ids = [r.id for r in restaurants]
    assert len(set(ids)) == 8

    delhi_ncr_cities = {"New Delhi", "Gurugram", "Noida"}
    delhi_ncr_count = sum(1 for r in restaurants if r.city in delhi_ncr_cities)
    assert delhi_ncr_count >= 5

    for restaurant in restaurants:
        assert restaurant.rating <= 5.0
        assert restaurant.price_for_two > 0
        assert restaurant.seats_per_slot >= 1
        assert len(restaurant.cuisine) >= 1
        assert len(restaurant.available_slots) >= 1


def test_users_seed_data_is_valid_and_redacts_secrets_in_repr() -> None:
    users = load_users()
    assert len(users) == 2

    tokens = {u.api_token for u in users}
    assert tokens == {"demo-token-1", "demo-token-2"}
    assert len({u.user_id for u in users}) == 2

    for user in users:
        rendered = repr(user)
        assert user.api_token not in rendered
        assert user.phone not in rendered


def test_restaurant_repository_queries() -> None:
    repo = RestaurantRepository.from_data_dir()
    assert len(repo.list_all()) == 8

    first = repo.get_by_id("REST-001")
    assert first is not None
    assert first.city == "New Delhi"
    assert repo.get_by_id("DOES-NOT-EXIST") is None

    gurugram = repo.search(city="gurugram")
    assert {r.city for r in gurugram} == {"Gurugram"}
    assert len(gurugram) >= 1

    asian = repo.search(cuisine="japanese")
    assert len(asian) == 1
    assert asian[0].name == "Wok & Lantern"

    high_rated = repo.search(min_rating=4.7)
    assert all(r.rating >= 4.7 for r in high_rated)
    assert len(high_rated) >= 1

    budget = repo.search(max_price=1600)
    assert all(r.price_for_two <= 1600 for r in budget)
    assert len(budget) >= 1

    by_query = repo.search(query="biryani")
    assert len(by_query) == 1
    assert by_query[0].id == "REST-001"


def test_user_repository_lookups() -> None:
    repo = UserRepository.from_data_dir()
    assert len(repo.list_all()) == 2

    user1 = repo.get_by_token("demo-token-1")
    assert user1 is not None
    assert user1.user_id == "USR-001"
    assert repo.get_by_id("USR-001") == user1

    assert repo.get_by_token("bad-token") is None
    assert repo.get_by_token("") is None
    assert repo.get_by_id("USR-999") is None


def test_booking_and_error_models() -> None:
    booking = Booking(
        booking_id="ED-MOCK-1001",
        user_id="USR-001",
        restaurant_id="REST-001",
        date=dt.date(2027, 1, 15),
        time="19:00",
        guests=4,
        status=BookingStatus.CONFIRMED,
        created_at=dt.datetime(2026, 12, 24, 13, 0, 0, tzinfo=dt.timezone.utc),
    )
    dumped = booking.model_dump(mode="json")
    assert dumped["booking_id"] == "ED-MOCK-1001"
    assert dumped["date"] == "2027-01-15"
    assert dumped["status"] == "confirmed"

    for invalid_guests in (0, 11):
        with pytest.raises(ValidationError):
            Booking(
                booking_id="ED-MOCK-1002",
                user_id="USR-001",
                restaurant_id="REST-001",
                date=dt.date(2027, 1, 15),
                time="19:00",
                guests=invalid_guests,
                status=BookingStatus.CONFIRMED,
                created_at=dt.datetime(2026, 12, 24, 13, 0, 0, tzinfo=dt.timezone.utc),
            )

    err = ErrorResponse(error=ErrorDetail(code="UNAUTHORIZED", message="Missing token."))
    assert err.model_dump() == {
        "ok": False,
        "error": {"code": "UNAUTHORIZED", "message": "Missing token."},
    }


def test_restaurant_rejects_invalid_and_duplicate_slots() -> None:
    base = {
        "id": "REST-X",
        "name": "Test Spot",
        "city": "New Delhi",
        "locality": "Saket",
        "cuisine": ["Indian"],
        "rating": 4.0,
        "price_for_two": 1000,
        "eazydiner_deal": "10% off",
        "highlights": ["Patio"],
        "menu_highlights": ["Curry"],
        "seats_per_slot": 8,
    }
    with pytest.raises(ValidationError):
        Restaurant.model_validate({**base, "available_slots": ["25:00"]})
    with pytest.raises(ValidationError):
        Restaurant.model_validate({**base, "available_slots": ["19:00", "19:00"]})


def test_repository_rejects_missing_and_invalid_files(tmp_path: Path) -> None:
    with pytest.raises(DataLoadError):
        load_restaurants(tmp_path)

    (tmp_path / "restaurants.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(DataLoadError):
        load_restaurants(tmp_path)

    sample_restaurant = {
        "id": "REST-DUP",
        "name": "Dup Bistro",
        "city": "New Delhi",
        "locality": "CP",
        "cuisine": ["Indian"],
        "rating": 4.2,
        "price_for_two": 1200,
        "eazydiner_deal": "10% off",
        "highlights": [],
        "menu_highlights": [],
        "available_slots": ["19:00"],
        "seats_per_slot": 6,
    }
    (tmp_path / "restaurants.json").write_text(
        json.dumps([sample_restaurant, sample_restaurant]),
        encoding="utf-8",
    )
    with pytest.raises(DataLoadError, match="Duplicate restaurant id"):
        load_restaurants(tmp_path)

    dup_users = [
        {
            "user_id": "USR-1",
            "name": "A",
            "phone": "+91-9000000011",
            "api_token": "secret-tok-1",
        },
        {
            "user_id": "USR-2",
            "name": "B",
            "phone": "+91-9000000012",
            "api_token": "secret-tok-1",
        },
    ]
    (tmp_path / "users.json").write_text(json.dumps(dup_users), encoding="utf-8")
    with pytest.raises(DataLoadError, match="Duplicate api_token") as exc_info:
        load_users(tmp_path)
    assert "secret-tok-1" not in str(exc_info.value)

    bad_users = [{"user_id": "USR-1", "phone": "+91-9000000099", "api_token": "secret-tok-x"}]
    (tmp_path / "users.json").write_text(json.dumps(bad_users), encoding="utf-8")
    with pytest.raises(DataLoadError) as exc_info:
        load_users(tmp_path)
    assert "secret-tok-x" not in str(exc_info.value)
    assert "+91-9000000099" not in str(exc_info.value)
