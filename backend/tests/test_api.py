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


# ===========================  First API tests ============================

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


# =========================== Reviews API tests ==========================

# Give a test user ownership of the game
def give_user_game_ownership(db_connection, username, game_id):
    result = db_connection.execute(
        text("""
            INSERT INTO library (
                account_id,
                game_id,
                dlc_id,
                playtime_hours
            )
            SELECT
                account_id,
                :game_id,
                NULL,
                0
            FROM accounts
            WHERE username = :username
            RETURNING library_id
        """),
        {
            "username": username,
            "game_id": game_id
        }
    )

    assert result.scalar_one_or_none() is not None, (
        f"Could not give {username} ownership of game {game_id}"
    )

    db_connection.commit()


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

    give_user_game_ownership(
        db_connection,
        "review_author",
        game_id
    )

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

    give_user_game_ownership(
        db_connection,
        "review_author",
        game_id
    )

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

    give_user_game_ownership(
        db_connection,
        "review_author",
        game_id
    )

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

    give_user_game_ownership(
        db_connection,
        "review_author",
        game_id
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

    give_user_game_ownership(
        db_connection,
        "review_author",
        game_id
    )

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

    give_user_game_ownership(
        db_connection,
        "review_author",
        game_id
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

    give_user_game_ownership(
        db_connection,
        "review_author",
        game_id
    )

    give_user_game_ownership(
        db_connection,
        "review_other",
        game_id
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


# ============================================ Library and Wallet =======================================
# Set the balance of a test account
def set_test_balance(db_connection, username, balance):
    db_connection.execute(
        text("""
            UPDATE accounts
            SET balance = :balance
            WHERE username = :username
        """),
        {
            "balance": balance,
            "username": username
        }
    )

    db_connection.commit()


# =================================== Wallet API tests ==================================

def test_wallet_requires_authentication(client):
    response = client.get("/api/wallet")

    assert response.status_code == 401


def test_get_wallet_balance(client, db_connection):
    username = "wallet_user"

    headers = create_test_user(client, username)

    set_test_balance(db_connection, username, "100.50")

    response = client.get(
        "/api/wallet",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["balance"] == "100.50"
    assert response.json()["currency"] == "USD"


# ========================================== Game purchase tests ===========================================

def test_purchase_game_successfully(client, db_connection):
    game_id = create_test_game(db_connection)
    username = "buyer"

    headers = create_test_user(client, username)

    set_test_balance(db_connection, username, "100.00")

    response = client.post(
        f"/api/library/purchase/{game_id}",
        headers=headers
    )

    assert response.status_code == 201
    assert response.json()["price"] == "19.99"
    assert response.json()["remaining_balance"] == "80.01"

    # Verify the game appears in the user's library
    library_response = client.get(
        "/api/library",
        headers=headers
    )

    assert library_response.status_code == 200
    assert len(library_response.json()) == 1
    assert library_response.json()[0]["game_id"] == game_id


def test_purchase_game_with_insufficient_balance(
    client,
    db_connection
):
    game_id = create_test_game(db_connection)
    username = "poor_buyer"

    headers = create_test_user(client, username)

    set_test_balance(db_connection, username, "10.00")

    response = client.post(
        f"/api/library/purchase/{game_id}",
        headers=headers
    )

    assert response.status_code == 409

    # Verify that the balance was not changed
    wallet_response = client.get(
        "/api/wallet",
        headers=headers
    )

    assert wallet_response.json()["balance"] == "10.00"

    # Verify that no library entry was created
    library_response = client.get(
        "/api/library",
        headers=headers
    )

    assert library_response.json() == []


def test_user_cannot_purchase_same_game_twice(
    client,
    db_connection
):
    game_id = create_test_game(db_connection)
    username = "duplicate_buyer"

    headers = create_test_user(client, username)

    set_test_balance(db_connection, username, "100.00")

    first_purchase = client.post(
        f"/api/library/purchase/{game_id}",
        headers=headers
    )

    second_purchase = client.post(
        f"/api/library/purchase/{game_id}",
        headers=headers
    )

    assert first_purchase.status_code == 201
    assert second_purchase.status_code == 409

    # The game should only be charged once
    wallet_response = client.get(
        "/api/wallet",
        headers=headers
    )

    assert wallet_response.json()["balance"] == "80.01"


def test_purchase_nonexistent_game_returns_404(client):
    headers = create_test_user(client, "unknown_game_buyer")

    response = client.post(
        "/api/library/purchase/999999",
        headers=headers
    )

    assert response.status_code == 404


def test_publisher_cannot_purchase_games(
    client,
    db_connection
):
    game_id = create_test_game(db_connection)
    username = "publisher_buyer"

    headers = create_test_user(client, username)

    # Promote the test account directly in the test database
    db_connection.execute(
        text("""
            UPDATE accounts
            SET role = 'publisher'
            WHERE username = :username
        """),
        {"username": username}
    )

    db_connection.commit()

    response = client.post(
        f"/api/library/purchase/{game_id}",
        headers=headers
    )

    assert response.status_code == 403