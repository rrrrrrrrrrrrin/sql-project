# API behavior tests

import pytest
from sqlalchemy import text


# Create a test game directly in the dedicated test database
def create_test_game(db_connection):
    result = db_connection.execute(
        text("""
            INSERT INTO games (title, release_date, genre, price)
            VALUES ('Review Test Game', '2026-01-15', 'Adventure', 19.99)
            RETURNING game_id
        """)
    )

    game_id = result.scalar_one()
    db_connection.commit()

    return game_id


# Register a test account and obtain its JWT token
def create_test_user(client, username="review_author"):
    password = "review_password_123"

    registration = client.post(
        "/api/register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "password": password
        }
    )

    assert registration.status_code == 201, registration.text

    login = client.post(
        "/api/login",
        data={
            "username": username,
            "password": password
        }
    )

    assert login.status_code == 200, login.text

    token = login.json()["access_token"]

    return {
        "Authorization": f"Bearer {token}"
    }


# First API tests

def test_health_endpoint(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_current_account_requires_authentication(client):
    response = client.get("/api/me")

    assert response.status_code == 401


def test_publishing_game_requires_authentication(client):
    game_data = {
        "title": "Test Game",
        "release_date": "2026-01-15",
        "genre": "Adventure",
        "price": 19.99
    }

    response = client.post("/api/games", json=game_data)

    assert response.status_code == 401


def test_registration_rejects_publisher_role(client):
    user_data = {
        "username": "test_user",
        "email": "test@example.com",
        "password": "test_password",
        "role": "publisher"
    }

    response = client.post("/api/register", json=user_data)

    assert response.status_code == 403


def test_get_games_returns_list(client):
    response = client.get("/api/games")

    assert response.status_code == 200
    assert isinstance(response.json(), list)


# Reviews API tests

def test_get_game_reviews_returns_empty_list(client, db_connection):
    game_id = create_test_game(db_connection)

    response = client.get(
        f"/api/games/{game_id}/reviews"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["game_id"] == game_id
    assert data["average_rating"] is None
    assert data["review_count"] == 0
    assert data["reviews"] == []


def test_get_reviews_for_nonexistent_game_returns_404(client):
    response = client.get("/api/games/999999/reviews")

    assert response.status_code == 404


def test_create_review_requires_authentication(client, db_connection):
    game_id = create_test_game(db_connection)

    response = client.post(
        f"/api/games/{game_id}/reviews",
        json={
            "rating": 9,
            "review_text": "Great game!"
        }
    )

    assert response.status_code == 401


def test_create_review_successfully(client, db_connection):
    game_id = create_test_game(db_connection)
    headers = create_test_user(client)

    response = client.post(
        f"/api/games/{game_id}/reviews",
        json={
            "rating": 9,
            "review_text": "Great game!"
        },
        headers=headers
    )

    assert response.status_code == 201

    data = response.json()

    assert data["game_id"] == game_id
    assert data["username"] == "review_author"
    assert data["rating"] == 9
    assert data["review_text"] == "Great game!"


def test_account_cannot_review_same_game_twice(client, db_connection):
    game_id = create_test_game(db_connection)
    headers = create_test_user(client)

    review_data = {
        "rating": 9,
        "review_text": "Great game!"
    }

    first_response = client.post(
        f"/api/games/{game_id}/reviews",
        json=review_data,
        headers=headers
    )

    second_response = client.post(
        f"/api/games/{game_id}/reviews",
        json=review_data,
        headers=headers
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


@pytest.mark.parametrize("rating", [0, 11])
def test_create_review_rejects_invalid_rating(
    client,
    db_connection,
    rating
):
    game_id = create_test_game(db_connection)
    headers = create_test_user(client)

    response = client.post(
        f"/api/games/{game_id}/reviews",
        json={
            "rating": rating,
            "review_text": "Test review"
        },
        headers=headers
    )

    assert response.status_code == 422


def test_create_review_for_nonexistent_game_returns_404(
    client
):
    headers = create_test_user(client)

    response = client.post(
        "/api/games/999999/reviews",
        json={"rating": 8},
        headers=headers
    )

    assert response.status_code == 404


def test_update_own_review(client, db_connection):
    game_id = create_test_game(db_connection)
    headers = create_test_user(client)

    create_response = client.post(
        f"/api/games/{game_id}/reviews",
        json={
            "rating": 7,
            "review_text": "Good game"
        },
        headers=headers
    )

    review_id = create_response.json()["review_id"]

    response = client.put(
        f"/api/reviews/{review_id}",
        json={
            "rating": 10,
            "review_text": "Actually, an amazing game!"
        },
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["rating"] == 10
    assert response.json()["review_text"] == "Actually, an amazing game!"


def test_account_cannot_update_another_users_review(
    client,
    db_connection
):
    game_id = create_test_game(db_connection)

    author_headers = create_test_user(
        client,
        "review_author"
    )

    other_headers = create_test_user(
        client,
        "review_other"
    )

    create_response = client.post(
        f"/api/games/{game_id}/reviews",
        json={"rating": 8},
        headers=author_headers
    )

    review_id = create_response.json()["review_id"]

    response = client.put(
        f"/api/reviews/{review_id}",
        json={"rating": 10},
        headers=other_headers
    )

    assert response.status_code == 403


def test_delete_own_review(client, db_connection):
    game_id = create_test_game(db_connection)
    headers = create_test_user(client)

    create_response = client.post(
        f"/api/games/{game_id}/reviews",
        json={"rating": 9},
        headers=headers
    )

    review_id = create_response.json()["review_id"]

    response = client.delete(
        f"/api/reviews/{review_id}",
        headers=headers
    )

    assert response.status_code == 200

    reviews_response = client.get(
        f"/api/games/{game_id}/reviews"
    )

    assert reviews_response.json()["review_count"] == 0


def test_account_cannot_delete_another_users_review(
    client,
    db_connection
):
    game_id = create_test_game(db_connection)

    author_headers = create_test_user(
        client,
        "review_author"
    )

    other_headers = create_test_user(
        client,
        "review_other"
    )

    create_response = client.post(
        f"/api/games/{game_id}/reviews",
        json={"rating": 8},
        headers=author_headers
    )

    review_id = create_response.json()["review_id"]

    response = client.delete(
        f"/api/reviews/{review_id}",
        headers=other_headers
    )

    assert response.status_code == 403


def test_delete_nonexistent_review_returns_404(client):
    headers = create_test_user(client)

    response = client.delete(
        "/api/reviews/999999",
        headers=headers
    )

    assert response.status_code == 404


def test_get_reviews_calculates_average_rating(client, db_connection):
    game_id = create_test_game(db_connection)

    first_headers = create_test_user(
        client,
        "review_author"
    )

    second_headers = create_test_user(
        client,
        "review_other"
    )

    client.post(
        f"/api/games/{game_id}/reviews",
        json={"rating": 8},
        headers=first_headers
    )

    client.post(
        f"/api/games/{game_id}/reviews",
        json={"rating": 10},
        headers=second_headers
    )

    response = client.get(
        f"/api/games/{game_id}/reviews"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["review_count"] == 2
    assert data["average_rating"] == 9.0
    assert len(data["reviews"]) == 2
