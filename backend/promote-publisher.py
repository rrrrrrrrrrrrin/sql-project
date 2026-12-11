import os
import argparse

from dotenv import load_dotenv

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from models import Account, Publisher


# Load database connection settings
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing. Check backend/.env")


# Create database connection
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)


def promote_publisher(username: str, publisher_name: str):
    """
    Assign publisher role to an existing account
    and create its publisher profile.
    """

    try:
        # Both operations are performed in one transaction
        with SessionLocal.begin() as db:

            # Find account by username
            account = db.scalar(
                select(Account).where(Account.username == username)
            )

            if account is None:
                raise ValueError(
                    f"Account '{username}' was not found."
                )

            # Prevent duplicate publisher profiles
            if account.publisher is not None:
                raise ValueError(
                    f"Account '{username}' already has a publisher profile."
                )

            # Only existing user or publisher accounts are allowed
            if account.role not in ("user", "publisher"):
                raise ValueError("Invalid account role.")

            # Assign publisher role
            account.role = "publisher"

            # Automatically create publisher profile
            publisher = Publisher(
                name=publisher_name,
                account=account
            )

            db.add(publisher)

            # Check database constraints before committing
            db.flush()

            account_id = account.account_id
            publish_id = publisher.publish_id

        print("Publisher account created successfully!")
        print(f"Account ID: {account_id}")
        print(f"Publisher ID: {publish_id}")
        print(f"Username: {username}")
        print(f"Publisher name: {publisher_name}")

        return 0

    except ValueError as exc:
        print(f"Error: {exc}")
        return 1

    except IntegrityError:
        print(
            "Error: Publisher name already exists "
            "or a database constraint was violated."
        )
        return 1

    except SQLAlchemyError as exc:
        print(f"Database error: {exc}")
        return 1

    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(
        description="Promote an existing GameStore account to publisher."
    )

    parser.add_argument(
        "--username",
        required=True,
        help="Username of the existing account"
    )

    parser.add_argument(
        "--publisher-name",
        required=False,
        help="Publisher name. Defaults to the account username."
    )

    args = parser.parse_args()

    username = args.username.strip()
    publisher_name = (
        args.publisher_name.strip()
        if args.publisher_name
        else username
    )

    if not username:
        parser.error("Username cannot be empty.")

    if not 1 <= len(publisher_name) <= 100:
        parser.error("Publisher name must contain 1-100 characters.")

    return promote_publisher(username, publisher_name)


if __name__ == "__main__":
    raise SystemExit(main())
