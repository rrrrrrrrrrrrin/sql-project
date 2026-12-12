from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from main import RegisterRequest, GameCreate


# Valid data used as a starting point for registration tests
VALID_REGISTER_DATA = {
    "username": "player1",
    "email": "player1@example.com",
    "password": "Password123"
}


# Test that registration rejects invalid input
@pytest.mark.parametrize(
    "invalid_data",
    [
        {"username": "   "},
        {"username": "u" * 33},
        {"email": "not-an-email"},
        {"password": "short"},
    ],
    ids=[
        "username-only-spaces",
        "username-too-long",
        "invalid-email",
        "password-too-short",
    ]
)
def test_registration_rejects_invalid_data(invalid_data):
    data = VALID_REGISTER_DATA.copy()
    data.update(invalid_data)

    with pytest.raises(ValidationError):
        RegisterRequest(**data)


# Valid data used as a starting point for game tests
VALID_GAME_DATA = {
    "title": "Example Game",
    "release_date": date(2025, 1, 1),
    "genre": "RPG",
    "developer_name": "Example Studio",
    "price": "19.99"
}


# Test that game creation rejects invalid input
@pytest.mark.parametrize(
    "invalid_data",
    [
        {"title": "   "},
        {"title": "G" * 101},
        {"genre": "   "},
        {"genre": "G" * 51},
        {"price": "-0.01"},
        {"price": "10.999"},
        {"price": "100000000.00"},
    ],
    ids=[
        "empty-title",
        "title-too-long",
        "empty-genre",
        "genre-too-long",
        "negative-price",
        "price-too-many-decimals",
        "price-too-large",
    ]
)
def test_game_creation_rejects_invalid_data(invalid_data):
    data = VALID_GAME_DATA.copy()
    data.update(invalid_data)

    with pytest.raises(ValidationError):
        GameCreate(**data)


# Test that valid registration data is accepted
def test_registration_accepts_valid_data():
    account = RegisterRequest(
        username="player1",
        email="player1@example.com",
        password="Password123"
    )

    assert account.username == "player1"


# Test that valid game data is accepted
def test_game_creation_accepts_valid_data():
    game = GameCreate(**VALID_GAME_DATA)

    assert game.title == "Example Game"
    assert game.price == Decimal("19.99")
