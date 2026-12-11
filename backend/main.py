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
from sqlalchemy.orm import Session, sessionmaker  # creates a session to interact with the database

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

from models import Account, Game, Publisher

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
        # Retrieve games using SQLAlchemy ORM
        games = db.scalars(
            select(Game).order_by(Game.game_id)
        ).all()

        # Convert ORM objects into dictionaries for JSON response
        games_data = []

        for game in games:
            games_data.append({
                "game_id": game.game_id,
                "title": game.title,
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
                )
            })

        return games_data

    # Handle database errors
    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Could not retrieve games from the database. Check the database connection and games table.",
        )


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
        # Find the publisher profile belonging to the authenticated account
        publisher = db.scalar(
            select(Publisher).where(
                Publisher.account_id == account["account_id"]
            )
        )

        # A publisher account must have a publisher profile
        if publisher is None:
            raise HTTPException(
                status_code=409,
                detail="Publisher profile not found. Contact an administrator."
            )

        # Create a new game using SQLAlchemy ORM
        new_game = Game(
            title=game.title,
            release_date=game.release_date,
            genre=game.genre,
            price=game.price
        )

        # Automatically link the game to its publisher
        new_game.publishers.append(publisher)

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
