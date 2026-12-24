"""Repositories for loading static restaurant and user seed data."""

from __future__ import annotations

import hmac
import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from eazydiner_mock.core.models import Restaurant, User

DEFAULT_DATA_DIR: Path = Path(__file__).resolve().parents[3] / "data"
RESTAURANTS_FILENAME = "restaurants.json"
USERS_FILENAME = "users.json"


class DataLoadError(RuntimeError):
    """Raised when seed data files are missing, malformed, or invalid."""


def _resolve_data_dir(data_dir: Path | str | None) -> Path:
    return DEFAULT_DATA_DIR if data_dir is None else Path(data_dir)


def _read_json_list(path: Path) -> list[Any]:
    if not path.is_file():
        raise DataLoadError(f"Seed data file not found: {path}")
    try:
        payload: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DataLoadError(f"Failed to read JSON from {path}: {exc}") from exc
    if not isinstance(payload, list):
        raise DataLoadError(f"Expected a JSON array in {path}.")
    return payload


def load_restaurants(data_dir: Path | str | None = None) -> list[Restaurant]:
    """Load and validate restaurant records from restaurants.json."""
    path = _resolve_data_dir(data_dir) / RESTAURANTS_FILENAME
    raw_items = _read_json_list(path)
    restaurants: list[Restaurant] = []
    seen_ids: set[str] = set()

    for index, item in enumerate(raw_items):
        try:
            restaurant = Restaurant.model_validate(item)
        except ValidationError as exc:
            raise DataLoadError(
                f"Invalid restaurant entry at index {index} in {path}: {exc}"
            ) from exc
        if restaurant.id in seen_ids:
            raise DataLoadError(f"Duplicate restaurant id '{restaurant.id}' in {path}.")
        seen_ids.add(restaurant.id)
        restaurants.append(restaurant)

    return restaurants


def load_users(data_dir: Path | str | None = None) -> list[User]:
    """Load and validate user records from users.json."""
    path = _resolve_data_dir(data_dir) / USERS_FILENAME
    raw_items = _read_json_list(path)
    users: list[User] = []
    seen_ids: set[str] = set()
    seen_tokens: set[str] = set()

    for index, item in enumerate(raw_items):
        try:
            user = User.model_validate(item)
        except ValidationError as exc:
            # Omit raw input values to avoid leaking tokens or phone numbers.
            raise DataLoadError(
                f"Invalid user entry at index {index} in {path} ({exc.error_count()} errors)."
            ) from exc
        if user.user_id in seen_ids:
            raise DataLoadError(f"Duplicate user_id '{user.user_id}' in {path}.")
        if user.api_token in seen_tokens:
            raise DataLoadError(f"Duplicate api_token detected for user '{user.user_id}'.")
        seen_ids.add(user.user_id)
        seen_tokens.add(user.api_token)
        users.append(user)

    return users


class RestaurantRepository:
    """Read-only in-memory repository for restaurants."""

    def __init__(self, restaurants: list[Restaurant]) -> None:
        self._restaurants: tuple[Restaurant, ...] = tuple(restaurants)
        self._by_id: dict[str, Restaurant] = {r.id: r for r in restaurants}

    @classmethod
    def from_data_dir(cls, data_dir: Path | str | None = None) -> RestaurantRepository:
        """Create a repository from a directory containing restaurants.json."""
        return cls(load_restaurants(data_dir))

    def list_all(self) -> list[Restaurant]:
        """Return all restaurants."""
        return list(self._restaurants)

    def get_by_id(self, restaurant_id: str) -> Restaurant | None:
        """Look up a restaurant by its identifier."""
        return self._by_id.get(restaurant_id)

    def search(
        self,
        *,
        query: str | None = None,
        city: str | None = None,
        cuisine: str | None = None,
        min_rating: float | None = None,
        max_price: int | None = None,
    ) -> list[Restaurant]:
        """Filter restaurants using optional case-insensitive criteria."""
        query_norm = query.strip().lower() if query else None
        city_norm = city.strip().lower() if city else None
        cuisine_norm = cuisine.strip().lower() if cuisine else None

        results: list[Restaurant] = []
        for restaurant in self._restaurants:
            if city_norm and restaurant.city.lower() != city_norm:
                continue
            if cuisine_norm and not any(cuisine_norm in c.lower() for c in restaurant.cuisine):
                continue
            if min_rating is not None and restaurant.rating < min_rating:
                continue
            if max_price is not None and restaurant.price_for_two > max_price:
                continue
            if query_norm:
                haystack = " ".join(
                    [
                        restaurant.name,
                        restaurant.locality,
                        restaurant.city,
                        *restaurant.cuisine,
                        *restaurant.highlights,
                        *restaurant.menu_highlights,
                    ]
                ).lower()
                if query_norm not in haystack:
                    continue
            results.append(restaurant)

        return results


class UserRepository:
    """Read-only in-memory repository for fictional demo users."""

    def __init__(self, users: list[User]) -> None:
        self._users: tuple[User, ...] = tuple(users)
        self._by_id: dict[str, User] = {u.user_id: u for u in users}

    @classmethod
    def from_data_dir(cls, data_dir: Path | str | None = None) -> UserRepository:
        """Create a repository from a directory containing users.json."""
        return cls(load_users(data_dir))

    def list_all(self) -> list[User]:
        """Return all users."""
        return list(self._users)

    def get_by_id(self, user_id: str) -> User | None:
        """Look up a user by user_id."""
        return self._by_id.get(user_id)

    def get_by_token(self, token: str) -> User | None:
        """Look up a user by bearer token using constant-time comparison."""
        if not token:
            return None
        matched: User | None = None
        for user in self._users:
            if hmac.compare_digest(user.api_token, token):
                matched = user
        return matched
