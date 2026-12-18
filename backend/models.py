# SQLAlchemy ORM models for GameStore

from datetime import date
from decimal import Decimal

from sqlalchemy import (
    Integer,
    String,
    Text,
    Date,
    Numeric,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
    Index,    
    Column,
    Table,
    text
)

from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship
)


# Base class for all ORM models
# Every database model will inherit from this class
class Base(DeclarativeBase):
    pass


# Association table connecting games and developers
game_developers = Table(
    "game_developers",
    Base.metadata,

    Column(
        "game_id",
        Integer,
        ForeignKey("games.game_id", ondelete="CASCADE"),
        primary_key=True
    ),

    Column(
        "dev_id",
        Integer,
        ForeignKey("developers.dev_id", ondelete="CASCADE"),
        primary_key=True
    )
)


# Association table connecting games and publishers
game_publishers = Table(
    "game_publishers",
    Base.metadata,

    Column(
        "game_id",
        Integer,
        ForeignKey("games.game_id", ondelete="CASCADE"),
        primary_key=True
    ),

    Column(
        "publish_id",
        Integer,
        ForeignKey("publishers.publish_id", ondelete="CASCADE"),
        primary_key=True
    )
)


# Account model represents the accounts table in PostgreSQL
class Account(Base):
    __tablename__ = "accounts"

    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'publisher')",
            name="accounts_role_check"
        ),

        CheckConstraint(
            "balance >= 0",
            name="accounts_balance_check"
        ),
    )

    # Mapped[T] is a Python type annotation (left side) 
    # used for static type checking and inferring basic SQL types, 
    # while mapped_column() is a runtime function (right side) 
    # used to configure database column details.
    account_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    username: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(254),
        unique=True,
        nullable=False
    )

    phone_number: Mapped[str | None] = mapped_column(
        String(15),
        unique=True,
        nullable=True,
        server_default=text("NULL::character varying")
    )

    password_hash: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    balance: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        server_default=text("0.00")
    )

    role: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        server_default=text("'user'")
    )

    # One account can have multiple library entries and reviews
    library_entries: Mapped[list["Library"]] = relationship(
        back_populates="account",
        passive_deletes="all"
    )

    reviews: Mapped[list["GameReview"]] = relationship(
        back_populates="account",
        passive_deletes="all"
    )

    # One account can be linked to one publisher profile
    publisher: Mapped["Publisher | None"] = relationship(
        back_populates="account",
        uselist=False,
        passive_deletes="all"
    )


# Game model represents the games table in PostgreSQL
class Game(Base):
    __tablename__ = "games"

    __table_args__ = (
        CheckConstraint(
            "price >= 0",
            name="games_price_check"
        ),
    )

    game_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    title: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False
    )

    release_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    genre: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    price: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True
    )

    # One game can have multiple DLCs
    dlcs: Mapped[list["DLC"]] = relationship(
        back_populates="game",
        passive_deletes="all"
    )

    # One game can appear in multiple libraries and have multiple reviews
    library_entries: Mapped[list["Library"]] = relationship(
        back_populates="game",
        passive_deletes="all"
    )

    reviews: Mapped[list["GameReview"]] = relationship(
        back_populates="game",
        passive_deletes="all"
    )

    # A game can have multiple developers and publishers
    developers: Mapped[list["Developer"]] = relationship(
        secondary=game_developers,
        back_populates="games",
        passive_deletes=True
    )

    publishers: Mapped[list["Publisher"]] = relationship(
        secondary=game_publishers,
        back_populates="games",
        passive_deletes=True
    )


# DLC model represents the dlcs table in PostgreSQL
class DLC(Base):
    __tablename__ = "dlcs"

    __table_args__ = (
        CheckConstraint(
            "price >= 0",
            name="dlcs_price_check"
        ),
    )

    dlc_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    game_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("games.game_id", ondelete="CASCADE"),
        nullable=True
    )

    title: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False
    )

    release_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    price: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True
    )

    # Each DLC can belong to one game
    game: Mapped["Game | None"] = relationship(
        back_populates="dlcs"
    )

    # One DLC can appear in multiple user libraries
    library_entries: Mapped[list["Library"]] = relationship(
        back_populates="dlc",
        passive_deletes="all"
    )


# Library model represents the library table in PostgreSQL
class Library(Base):
    __tablename__ = "library"

    # Database constraints and partial unique indexes
    __table_args__ = (
        CheckConstraint(
            "playtime_hours >= 0",
            name="library_playtime_hours_check"
        ),

        # An account can own a particular game only once
        Index(
            "unique_account_game",
            "account_id",
            "game_id",
            unique=True,
            postgresql_where=text("dlc_id IS NULL")
        ),

        # An account can own a particular DLC only once
        Index(
            "unique_account_dlc",
            "account_id",
            "dlc_id",
            unique=True,
            postgresql_where=text("dlc_id IS NOT NULL")
        ),
    )

    # Primary key
    library_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    # Foreign keys
    account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("accounts.account_id", ondelete="CASCADE"),
        nullable=False
    )

    game_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("games.game_id", ondelete="CASCADE"),
        nullable=False
    )

    dlc_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("dlcs.dlc_id", ondelete="CASCADE"),
        nullable=True
    )

    # Database automatically sets the purchase date
    purchase_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        server_default=text("CURRENT_DATE")
    )

    # Playtime is nullable in the existing database
    playtime_hours: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        server_default=text("0")
    )

    # Relationships with other ORM models
    account: Mapped["Account"] = relationship(
        back_populates="library_entries"
    )

    game: Mapped["Game"] = relationship(
        back_populates="library_entries"
    )

    dlc: Mapped["DLC | None"] = relationship(
        back_populates="library_entries"
    )


# GameReview model represents the game_reviews table in PostgreSQL
class GameReview(Base):
    __tablename__ = "game_reviews"

    # Database constraints
    __table_args__ = (
        CheckConstraint(
            "rating >= 1 AND rating <= 10",
            name="game_reviews_rating_check"
        ),

        # One account can leave only one review for each game
        UniqueConstraint(
            "account_id",
            "game_id",
            name="uq_game_reviews_account_game"
        ),
    )

    # Primary key
    review_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    # Foreign keys (nullable in the existing database)
    game_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("games.game_id", ondelete="CASCADE"),
        nullable=True
    )

    account_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("accounts.account_id", ondelete="CASCADE"),
        nullable=True
    )

    # Review rating must be between 1 and 10 when provided
    rating: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    review_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    review_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        server_default=text("CURRENT_DATE")
    )

    # Relationships with other ORM models
    game: Mapped["Game | None"] = relationship(
        back_populates="reviews"
    )

    account: Mapped["Account | None"] = relationship(
        back_populates="reviews"
    )


# Developer model represents the developers table in PostgreSQL
class Developer(Base):
    __tablename__ = "developers"

    dev_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False
    )

    founded_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    # A developer can work on multiple games
    games: Mapped[list["Game"]] = relationship(
        secondary=game_developers,
        back_populates="developers",
        passive_deletes=True
    )


# Publisher model represents the publishers table in PostgreSQL
class Publisher(Base):
    __tablename__ = "publishers"

    __table_args__ = (
        UniqueConstraint(
            "account_id",
            name="uq_publishers_account_id"
        ),
    )

    publish_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    # Link a publisher profile to an account
    account_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "accounts.account_id",
            ondelete="CASCADE",
            name="fk_publishers_account_id_accounts"
        ),
        nullable=True
    )

    name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False
    )

    founded_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    # Relationship with the account
    account: Mapped["Account | None"] = relationship(
        back_populates="publisher"
    )

    # A publisher can publish multiple games
    games: Mapped[list["Game"]] = relationship(
        secondary=game_publishers,
        back_populates="publishers",
        passive_deletes=True
    )
    