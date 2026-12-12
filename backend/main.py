# Import tools
import os  # reads environment variables, such as database URL
from decimal import Decimal
from datetime import date, datetime, timedelta, timezone  # timedelta represents a time duration

from dotenv import load_dotenv  # reads settings from .env file

# Creates Pydantic models for validating incoming data from the frontend
# EmailStr validates email addresses, 
# Field allows to specify additional validation rules for fields,
# and field_validator allows to create custom validation logic for fields
from pydantic import BaseModel, EmailStr, Field, field_validator  

# FastAPI creates web API, HTTPException returns HTTP errors,
# Body reads JSON data from the request body (an HTTP request),
# Depends lets FastAPI check the token before allowing access to certain endpoints,
# Form reads form data from the request body (an HTTP request))
from fastapi import FastAPI, HTTPException, Body, Depends, Form

# creates a connection to the database and executes SQL queries
# select is used to create SELECT SQL statements
# func is used to call SQL functions, such as pgcrypto's crypt() and gen_salt()
from sqlalchemy import create_engine, text, select , func

from sqlalchemy.exc import IntegrityError, SQLAlchemyError  # handles database errors

# creates a session to interact with the database
# selectinload is used to load related objects in a single query (eager loading)
from sqlalchemy.orm import Session, sessionmaker, selectinload 


from sqlalchemy import (
    Integer,
    String,
    Text,
    Date,
    Numeric,
    ForeignKey,
    CheckConstraint,
    text
)

from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship
)

from models import Account, Game, DLC, Library, GameReview, Developer, Publisher

import jwt  # Creates and verifies JSON Web Tokens (for authentication)
from fastapi.security import OAuth2PasswordBearer  # Extracts a Bearer token from the Authorization header


# Load database connection URL (DATABASE_URL) from .env file
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")  # Database connection URL for PostgreSQL, read from backend/.env

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing. Check backend/.env")

# Create the database engine 
# Engine manages connections to PostgreSQL
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

# Create a session factory for SQLAlchemy ORM
# Each session represents a unit of work with the database
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False
)


# Provide a database session to FastAPI endpoints
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# Authentication configuration
# This is a secret key used to sign and verify JWT tokens
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing from backend/.env")

JWT_ALGORITHM = "HS256"  # specifies the algorithm used to sign the token
ACCESS_TOKEN_EXPIRE_MINUTES = 60  # means a login token is valid for 60 minutes

# This tells FastAPI that our API uses Bearer tokens for authentication
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/login")

# Create FastAPI application
app = FastAPI(title="GameStore API", version="0.1.0")

# Models define what information our API expects
# They also validate incoming data
#
# This describes the data the frontend must send when publishing a game
class GameCreate(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    release_date: date
    genre: str = Field(min_length=1, max_length=50)

    # The developer_name field is optional
    developer_name: str | None = Field(default=None, min_length=1, max_length=100)

    price: Decimal = Field(
        ge=Decimal("0"),
        le=Decimal("99999999.99"),
        max_digits=10,
        decimal_places=2
    )

    # Remove unnecessary spaces before validating title and genre
    @field_validator("title", "genre", mode="before")
    @classmethod
    def strip_game_text(cls, value):
        if isinstance(value, str):
            return value.strip()
        return value

    # Remove unnecessary spaces from developer name
    # An empty developer name is treated as None
    @field_validator("developer_name", mode="before")
    @classmethod
    def strip_developer_name(cls, value):
        if isinstance(value, str):
            return value.strip() or None
        return value

# DLC model
class DLCCreate(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    release_date: date
    price: Decimal = Field(
        ge=0,
        le=99999999.99,
        max_digits=10,
        decimal_places=2
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("DLC title cannot be empty.")

        return value

# Review model
class ReviewRequest(BaseModel):
    rating: int = Field(ge=1, le=10)
    review_text: str | None = Field(default=None, max_length=5000)

    # Remove unnecessary spaces from review text
    @field_validator("review_text", mode="before")
    @classmethod
    def strip_review_text(cls, value):
        if isinstance(value, str):
            value = value.strip()
            return value if value else None
        return value

# Registration model
class RegisterRequest(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="user", max_length=10)

    # Remove spaces at the beginning and end of username and email
    @field_validator("username", "email", mode="before")
    @classmethod
    def strip_registration_text(cls, value):
        if isinstance(value, str):
            return value.strip()
        return value


# Login model
class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("username", mode="before")
    @classmethod
    def strip_username(cls, value):
        if isinstance(value, str):
            return value.strip()
        return value


# Authentication functions
# These functions handle token creation, verification and permissions

# This function creates a JWT token for a logged-in account
# It receives the account_id and role of the account, and returns a signed JWT token
def create_access_token(account_id: int, role: str):
    # This calculates when the token expires (after 60 mins)
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    # The payload of the token contains subject, role, and expiration time
    payload = {
        "sub": str(account_id),  # subject: identifies the account
        "role": role,
        "exp": expire,
    }

    # This creates and signs the token
    # The result is a long string that the frontend receives after successful login
    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )

# This function checks whether a request comes from an authenticated account
# Depends on the oauth2_scheme to extract the token from the Authorization header in frontend requests
# This function is useful because other endpoints can now access the authenticated user's information
# without repeating all the token verification code
def get_current_account(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    try:
        # This verifies the JWT signature and checks its expiration
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
        )

        account_id = int(payload["sub"])  # extract the account ID from the token

    # Error handling:
    #  invalid or expired token,
    #  missing account ID in the token,
    #  invalid account ID (not an integer)
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired login token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        # Retrieve the account using SQLAlchemy ORM
        account = db.get(Account, account_id)

        if account is None:
            raise HTTPException(
                status_code=401,
                detail="Account not found.",
            )

        # Return only public account information
        # Never expose the password hash
        return {
            "account_id": account.account_id,
            "username": account.username,
            "email": account.email,
            "role": account.role
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Could not verify account.",
        )


# This function checks whether the authenticated account is a publisher
# Depends tells FastAPI to run get_current_account() (verifies the token and returns account information)
def require_publisher(account: dict = Depends(get_current_account)):
    if account["role"] != "publisher":
        raise HTTPException(
            status_code=403,
            detail="Only publishers can perform this action.",
        )

    return account

# Convert a GameReview ORM object into a JSON-compatible dictionary
def review_to_dict(review: GameReview, username: str | None):
    return {
        "review_id": review.review_id,
        "game_id": review.game_id,
        "account_id": review.account_id,
        "username": username,
        "rating": review.rating,
        "review_text": review.review_text,
        "review_date": (
            review.review_date.isoformat()
            if review.review_date is not None
            else None
        )
    }


# tags:
# General — root and health check.
# Authentication — register, login and get info about current account.
# Games — get games and publish games.

# API endpoints: home, health check, get games, api/register, api/login, api/games (publish game)
# Open the root URL and returns a message confirming that the backend is running: localhost:8080
@app.get(
        "/",
        summary="Home page",
        description="Returns a message confirming that the Python backend is running.",
        tags=["General"],
        )
def home():
    return {"message": "GameStore Python backend is running!"}


# Return a simple status message. It does not check whether PostgreSQL is reachable:
# localhost:8080/api/health
@app.get(
        "/api/health",
        summary="Health check",
        description="Returns a simple status message. It does not check whether PostgreSQL is reachable.",
        tags=["General"],
        )
def health_check():
    return {"status": "ok"}


# This endpoint is for the frontend to check 
# whether a previously logged-in user 
# still has a valid token when the page is refreshed
#
# Receives the token from the Authorization header
# Calls get_current_account() to verify it
# Returns the account information, including its actual role from PostgreSQL
@app.get(
        "/api/me",
        summary="Get current user's information",
        description="Returns the information of the currently authenticated user, including their role.",
        tags=["Authentication"],
        )
def get_me(account: dict = Depends(get_current_account)):
    return account


# Return a list of all games in the database, including game_id, title, release_date, genre, and price.
# localhost:8080/api/games
@app.get(
        "/api/games",
        summary="Get all games",
        description="Returns all games stored in the GameStore database, games table, ordered by game ID.",
        tags=["Games"],
         )
def get_games(db: Session = Depends(get_db)):
    try:
        # Retrieve games together with their developers and publishers
        # using SQLAlchemy ORM and eager loading (selectinload)
        games = db.scalars(
            select(Game)
            .options(
                selectinload(Game.developers),
                selectinload(Game.publishers),
                selectinload(Game.dlcs),
            )
            .order_by(Game.game_id)
        ).all()

        # Convert ORM objects into dictionaries for JSON response
        games_data = []

        for game in games:
            games_data.append({
                "game_id": game.game_id,
                "title": game.title,

                # Existing games without associations will simply return empty arrays:
                "developers": [
                    developer.name for developer in game.developers
                ],
                "publishers": [
                    publisher.name for publisher in game.publishers
                ],

                "release_date": (
                    game.release_date.isoformat()
                    if game.release_date is not None
                    else None
                ),
                "genre": game.genre,
                "price": (
                    float(game.price)
                    if game.price is not None
                    else None
                ),

                "dlcs": [
                    {
                        "dlc_id": dlc.dlc_id,
                        "title": dlc.title,
                        "release_date": dlc.release_date.isoformat(),
                        "price": float(dlc.price) if dlc.price is not None else None
                    }
                    for dlc in game.dlcs
                ],
            })

        return games_data

    # Handle database errors
    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Could not retrieve games from the database. Check the database connection and games table.",
        )


# Endpoint to retrieve publisher's games from the database
@app.get("/api/publisher/games")
def get_publisher_games(
    account: dict = Depends(require_publisher),
    db: Session = Depends(get_db)
):
    # Find games connected to the logged-in publisher
    publisher_games = db.scalars(
        select(Game)
        .join(Game.publishers)
        .where(Publisher.account_id == account["account_id"])
        .order_by(Game.title)
    ).unique().all()

    return [
        {
            "game_id": game.game_id,
            "title": game.title
        }
        for game in publisher_games
    ]


# Endpoint: get the current user's game library
# Each user can only access their own library
@app.get(
    "/api/library",
    summary="Get current user's library",
    description="Returns all games owned by the authenticated account.",
    tags=["Library"],
)
def get_my_library(
    account: dict = Depends(get_current_account),
    db: Session = Depends(get_db)
):
    try:
        # Retrieve library entries belonging to the authenticated account
        # DLC entries are excluded for now
        library_entries = db.scalars(
            select(Library)
            .options(selectinload(Library.game))
            .where(
                Library.account_id == account["account_id"],
                Library.dlc_id.is_(None)
            )
            .order_by(
                Library.purchase_date.desc(),
                Library.library_id.desc()
            )
        ).all()

        # Convert ORM objects into JSON-compatible dictionaries
        library_data = []

        for entry in library_entries:
            game = entry.game

            library_data.append({
                "library_id": entry.library_id,
                "game_id": game.game_id,
                "title": game.title,
                "genre": game.genre,
                "price": (
                    float(game.price)
                    if game.price is not None
                    else None
                ),
                "purchase_date": entry.purchase_date.isoformat(),
                "playtime_hours": entry.playtime_hours
            })

        return library_data

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Could not retrieve the game library.",
        )


# Endpoint: get the current user's wallet balance
@app.get(
    "/api/wallet",
    summary="Get wallet balance",
    description="Returns the balance of the authenticated account.",
    tags=["Library"],
)
def get_wallet_balance(
    account: dict = Depends(get_current_account),
    db: Session = Depends(get_db)
):
    try:
        # Retrieve the current account
        current_account = db.get(
            Account,
            account["account_id"]
        )

        if current_account is None:
            raise HTTPException(
                status_code=404,
                detail="Account not found."
            )

        # Treat NULL balance as zero
        balance = current_account.balance or Decimal("0.00")

        return {
            "account_id": current_account.account_id,
            "username": current_account.username,
            "balance": f"{balance:.2f}",
            "currency": "USD"
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Could not retrieve wallet balance."
        )


# Endpoint: purchase a game using the account balance
# Only regular users can purchase games
@app.post(
    "/api/library/purchase/{game_id}",
    status_code=201,
    summary="Purchase a game",
    description="Purchases a game using the authenticated user's wallet balance.",
    tags=["Library"],
)
def purchase_game(
    game_id: int,
    account: dict = Depends(get_current_account),
    db: Session = Depends(get_db)
):
    try:
        # Retrieve and lock the account row
        # This prevents simultaneous purchases from spending the same balance
        # All purchases happen sequentially, one after another, for the same account
        buyer = db.scalar(
            select(Account)
            .where(Account.account_id == account["account_id"])
            .with_for_update()
        )

        if buyer is None:
            raise HTTPException(
                status_code=404,
                detail="Account not found."
            )

        # Only regular users can purchase games
        if buyer.role != "user":
            raise HTTPException(
                status_code=403,
                detail="Only regular users can purchase games."
            )

        # Check whether the game exists
        game = db.get(Game, game_id)

        if game is None:
            raise HTTPException(
                status_code=404,
                detail="Game not found."
            )

        # A game must have a price to be purchased
        if game.price is None:
            raise HTTPException(
                status_code=400,
                detail="This game does not have a purchase price."
            )

        price = game.price

        # Check whether the user already owns this game
        existing_entry = db.scalar(
            select(Library).where(
                Library.account_id == buyer.account_id,
                Library.game_id == game_id,
                Library.dlc_id.is_(None)
            )
        )

        if existing_entry is not None:
            raise HTTPException(
                status_code=409,
                detail="You already own this game."
            )

        # Retrieve current balance
        balance = buyer.balance or Decimal("0.00")

        # Check whether the user can afford the game
        if balance < price:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Insufficient balance. "
                    f"Your balance is ${balance:.2f}, "
                    f"this game costs ${price:.2f}."
                )
            )

        # Deduct the purchase price
        buyer.balance = balance - price

        # Add the game to the user's library
        new_entry = Library(
            account_id=buyer.account_id,
            game_id=game_id,
            playtime_hours=0
        )

        db.add(new_entry)

        # Save both changes in one transaction
        db.commit()

        # Retrieve generated database values
        db.refresh(new_entry)
        db.refresh(buyer)

        return {
            "message": "Game purchased successfully!",
            "library_id": new_entry.library_id,
            "game_id": game.game_id,
            "title": game.title,
            "price": f"{price:.2f}",
            "purchase_date": new_entry.purchase_date.isoformat(),
            "playtime_hours": new_entry.playtime_hours,
            "remaining_balance": f"{buyer.balance:.2f}"
        }

    except IntegrityError as exc:
        # Handle duplicate purchases or database constraint violations
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Could not complete purchase. You may already own this game."
        ) from exc

    except SQLAlchemyError as exc:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Purchase service is unavailable."
        ) from exc


# This is where a new user creates an account
# The function receives the registration information in the request body
#   HTTP method: POST (sends data to the server: frontend -> backend)
#   URL: /api/register
@app.post(
        "/api/register", 
        status_code=201,
        summary="Register a new account",
        description="Creates a new user account. New registrations cannot assign themselves the publisher role.",
        tags=["Authentication"],
        )

def register(data: RegisterRequest, db: Session = Depends(get_db)):
    # Checking the role: new accounts can only register as users
    if data.role != "user":
        raise HTTPException(
            status_code=403,
            detail="New accounts can only register as users.",
        )

    try:
        # Create a new account using SQLAlchemy ORM
        # PostgreSQL pgcrypto hashes the password before storing it
        account = Account(
            username=data.username,
            email=str(data.email),
            password_hash=func.crypt(
                data.password,
                func.gen_salt("bf")
            ),
            role="user"
        )

        db.add(account)
        db.commit()

        # Refresh the object to retrieve generated database values
        db.refresh(account)

        # Return account information without the password hash
        return {
            "account_id": account.account_id,
            "username": account.username,
            "email": account.email,
            "role": account.role
        }

    except IntegrityError as exc:
        # Roll back if username or email already exists
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail="Could not register. Username or email already exists.",
        ) from exc

    except SQLAlchemyError as exc:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Registration service is unavailable.",
        ) from exc


# This endpoint allows an existing account to log in
@app.post(
        "/api/login",
        summary="Log in and obtain JWT",
        description="Verifies username and password and returns a signed JWT access token.",
        tags=["Authentication"],
        )
# The endpoint receives username and password
# The Form(...) means that FastAPI expects form-encoded data rather than JSON
# We use this because Swagger's OAuth2 password flow sends form data
def login(
    username: str = Form(..., min_length=1, max_length=32),
    password: str = Form(..., min_length=1, max_length=128),
    db: Session = Depends(get_db)
):
    username = username.strip()

    if not username:
        raise HTTPException(
            status_code=422,
            detail="Username cannot be empty."
        )
    
    try:
        # Find the account and verify its password using PostgreSQL pgcrypto
        account = db.scalar(
            select(Account).where(
                Account.username == username,
                func.crypt(
                    password,
                    Account.password_hash
                ) == Account.password_hash
            )
        )

        if account is None:
            raise HTTPException(
                status_code=401,
                detail="Incorrect username or password.",
            )

        # If the credentials are correct,
        # creates a JWT containing the account ID, role and expiration time for the logged-in account
        token = create_access_token(
            account.account_id,
            account.role,
        )

        # The backend returns a JSON object
        # The frontend receives the token and account information (in JSON)
        return {
            "access_token": token,
            "token_type": "bearer",
            "username": account.username,
            "role": account.role,
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Login service is unavailable.",
        )


# Endpoint: publish a new game
# Only accounts with the role of "publisher" can publish games
# The account_id is sent in the request body along with the game data
# The publisher is automatically linked to the game
@app.post(
        "/api/games", 
        status_code=201,
        summary="Publish a new game",
        description="Adds a game to games table. Requires a valid JWT belonging to an account with the publisher role.",
        tags=["Games"],
        )
def publish_game(
    game: GameCreate,
    account: dict = Depends(require_publisher),
    db: Session = Depends(get_db)
):
    try:
        # Find the publisher profile belonging to the authenticated account in publishers table
        publisher = db.scalar(
            select(Publisher).where(
                Publisher.account_id == account["account_id"]
            )
        )

        # Automatically create a publisher profile in publishers table if it does not exist
        if publisher is None:

            publisher = Publisher(
                name=account["username"],
                account_id=account["account_id"]
            )

        db.add(publisher)
        db.flush()


        # Find or create a developer only when a name is provided
        developer = None

        if game.developer_name:

            developer = db.scalar(
                select(Developer).where(
                    Developer.name == game.developer_name
                )
            )

            # Create developer if they do not already exist
            if developer is None:
                developer = Developer(
                    name=game.developer_name
                )
                db.add(developer)


        # Create a new game using SQLAlchemy ORM
        new_game = Game(
            title=game.title,
            release_date=game.release_date,
            genre=game.genre,
            price=game.price
        )

        # Automatically link the game to its publisher
        new_game.publishers.append(publisher)

        # Link developer to the new game only if the name was provided
        if developer is not None:
            new_game.developers.append(developer)

        # Add the game to the database
        db.add(new_game)
        db.commit()

        # Retrieve the generated game ID and other database values
        db.refresh(new_game)

        # Return the same JSON structure expected by the frontend
        return {
            "game_id": new_game.game_id,
            "title": new_game.title,
            "release_date": (
                new_game.release_date.isoformat()
                if new_game.release_date is not None
                else None
            ),
            "genre": new_game.genre,
            "developer_name": (
                developer.name
                if developer is not None
                else None
            ),
            "price": (
                float(new_game.price)
                if new_game.price is not None
                else None
            )
        }

    except IntegrityError as exc:
        # Roll back if the game title already exists
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail="Could not publish game. Check the title and submitted data.",
        ) from exc

    except SQLAlchemyError as exc:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Game publishing service is unavailable.",
        ) from exc


# Endpoint: let publishers publish DLCs
@app.post("/api/games/{game_id}/dlcs", status_code=201)
def create_dlc(
    game_id: int,
    dlc_data: DLCCreate,
    account: dict = Depends(require_publisher),
    db: Session = Depends(get_db)
):
    # Find the game and load its publishers
    game = db.scalar(
        select(Game)
        .options(selectinload(Game.publishers))
        .where(Game.game_id == game_id)
    )

    if game is None:
        raise HTTPException(
            status_code=404,
            detail="Game not found."
        )

    # Find the publisher profile belonging to the logged-in account
    publisher = db.scalar(
        select(Publisher).where(
            Publisher.account_id == account["account_id"]
        )
    )

    # A publisher can only add DLCs to their own games
    if publisher is None or not any(
        item.publish_id == publisher.publish_id
        for item in game.publishers
    ):
        raise HTTPException(
            status_code=403,
            detail="You can only add DLCs to your own games."
        )

    # Create the DLC
    new_dlc = DLC(
        game_id=game_id,
        title=dlc_data.title,
        release_date=dlc_data.release_date,
        price=dlc_data.price
    )

    db.add(new_dlc)

    try:
        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="A DLC with this title already exists."
        )

    db.refresh(new_dlc)

    return {
        "message": "DLC created successfully.",
        "dlc_id": new_dlc.dlc_id,
        "game_id": new_dlc.game_id,
        "title": new_dlc.title,
        "release_date": new_dlc.release_date.isoformat(),
        "price": float(new_dlc.price) if new_dlc.price is not None else None
    }


# Endpoint: get all reviews for a specific game
# Anyone can view game reviews without authentication
@app.get(
    "/api/games/{game_id}/reviews",
    summary="Get reviews for a game",
    description="Returns all reviews for a game, including the average rating and review count.",
    tags=["Reviews"],
)
def get_game_reviews(
    game_id: int,
    db: Session = Depends(get_db)
):
    try:
        # Check whether the game exists
        game = db.get(Game, game_id)

        if game is None:
            raise HTTPException(
                status_code=404,
                detail="Game not found.",
            )

        # Retrieve all reviews and their authors
        # Outer join also allows displaying older reviews without an account
        review_rows = db.execute(
            select(GameReview, Account.username)
            .outerjoin(
                Account,
                GameReview.account_id == Account.account_id
            )
            .where(GameReview.game_id == game_id)
            .order_by(
                GameReview.review_date.desc(),
                GameReview.review_id.desc()
            )
        ).all()

        # Calculate average rating and total number of reviews
        average_rating, review_count = db.execute(
            select(
                func.avg(GameReview.rating),
                func.count(GameReview.review_id)
            ).where(GameReview.game_id == game_id)
        ).one()

        return {
            "game_id": game_id,
            "average_rating": (
                float(average_rating)
                if average_rating is not None
                else None
            ),
            "review_count": review_count,
            "reviews": [
                review_to_dict(review, username)
                for review, username in review_rows
            ]
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Could not retrieve game reviews.",
        )


# Endpoint: create a review for a game
# Only authenticated users can create reviews
@app.post(
    "/api/games/{game_id}/reviews",
    status_code=201,
    summary="Create a game review",
    description="Creates a review for a game. Each account can review a game only once.",
    tags=["Reviews"],
)
def create_game_review(
    game_id: int,
    data: ReviewRequest,
    account: dict = Depends(get_current_account),
    db: Session = Depends(get_db)
):
    try:
        # Check whether the game exists
        game = db.get(Game, game_id)

        if game is None:
            raise HTTPException(
                status_code=404,
                detail="Game not found.",
            )

        # Only regular users can create reviews
        if account["role"] != "user":
            raise HTTPException(
                status_code=403,
                detail="Publishers cannot leave game reviews.",
            )

        # Check whether the user owns this game
        owned_game = db.scalar(
            select(Library).where(
                Library.account_id == account["account_id"],
                Library.game_id == game_id,
                Library.dlc_id.is_(None)
            )
        )

        # Review form is hidden in frontend for users who don't own the game.
        # If someone bypasses frontend and uses DevTools
        # to send a request directly, server will return HTTP 403
        if owned_game is None:
            raise HTTPException(
                status_code=403,
                detail="You must own this game to leave a review."
            )

        # Check whether this account has already reviewed the game
        existing_review = db.scalar(
            select(GameReview).where(
                GameReview.account_id == account["account_id"],
                GameReview.game_id == game_id
            )
        )

        if existing_review is not None:
            raise HTTPException(
                status_code=409,
                detail="You have already reviewed this game.",
            )

        # Create a new review using SQLAlchemy ORM
        new_review = GameReview(
            game_id=game_id,
            account_id=account["account_id"],
            rating=data.rating,
            review_text=data.review_text
        )

        db.add(new_review)
        db.commit()

        # Retrieve generated database values
        db.refresh(new_review)

        return review_to_dict(
            new_review,
            account["username"]
        )

    except IntegrityError as exc:
        # Handle duplicate reviews, including simultaneous requests
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="You have already reviewed this game.",
        ) from exc

    except SQLAlchemyError as exc:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Could not create game review.",
        ) from exc


# Endpoint: update an existing review
# Only the author of the review can update it
@app.put(
    "/api/reviews/{review_id}",
    summary="Update a game review",
    description="Updates an existing review. Only the author can perform this action.",
    tags=["Reviews"],
)
def update_game_review(
    review_id: int,
    data: ReviewRequest,
    account: dict = Depends(get_current_account),
    db: Session = Depends(get_db)
):
    try:
        # Only regular users can update reviews
        if account["role"] != "user":
            raise HTTPException(
                status_code=403,
                detail="Publishers cannot modify game reviews.",
            )

        # Find the review by its ID
        review = db.get(GameReview, review_id)

        if review is None:
            raise HTTPException(
                status_code=404,
                detail="Review not found.",
            )

        # Only the author can update the review
        if review.account_id != account["account_id"]:
            raise HTTPException(
                status_code=403,
                detail="You can only update your own reviews.",
            )

        # Update the review fields
        review.rating = data.rating
        review.review_text = data.review_text

        db.commit()

        # Retrieve the updated database values
        db.refresh(review)

        return review_to_dict(
            review,
            account["username"]
        )

    except SQLAlchemyError as exc:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Could not update game review.",
        ) from exc


# Endpoint: delete an existing review
# Only the author of the review can delete it
@app.delete(
    "/api/reviews/{review_id}",
    summary="Delete a game review",
    description="Deletes an existing review. Only the author can perform this action.",
    tags=["Reviews"],
)
def delete_game_review(
    review_id: int,
    account: dict = Depends(get_current_account),
    db: Session = Depends(get_db)
):
    try:
        # Only regular users can delete reviews
        if account["role"] != "user":
            raise HTTPException(
                status_code=403,
                detail="Publishers cannot modify game reviews.",
            )

        # Find the review by its ID
        review = db.get(GameReview, review_id)

        if review is None:
            raise HTTPException(
                status_code=404,
                detail="Review not found.",
            )

        # Only the author can delete the review
        if review.account_id != account["account_id"]:
            raise HTTPException(
                status_code=403,
                detail="You can only delete your own reviews.",
            )

        # Delete the review from the database
        db.delete(review)
        db.commit()

        return {
            "message": "Review deleted successfully.",
            "review_id": review_id
        }

    except SQLAlchemyError as exc:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Could not delete game review.",
        ) from exc
    