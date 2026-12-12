-- Enable password hashing functions
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE accounts (
	account_id SERIAL PRIMARY KEY,
	username VARCHAR(32) UNIQUE NOT NULL,
	email VARCHAR(254) UNIQUE NOT NULL,
	phone_number VARCHAR(15) UNIQUE DEFAULT NULL,
	password_hash TEXT NOT NULL,
	balance DECIMAL(10,2) DEFAULT 0.00 CHECK (balance >= 0),
    role VARCHAR(10) DEFAULT 'user' CHECK (role IN ('user', 'publisher')) NOT NULL
);

CREATE TABLE games (
    game_id SERIAL PRIMARY KEY,
    title VARCHAR(100) UNIQUE NOT NULL,
    release_date DATE NOT NULL,
    genre VARCHAR(50) NOT NULL,
    price DECIMAL(10, 2) CHECK (price >= 0)
);

-- What if a game has multiple genres?
/*CREATE TABLE games_genres (
    game_id INT REFERENCES games(game_id) ON DELETE CASCADE,
    genre VARCHAR(50),
    PRIMARY KEY (game_id, genre)
);*/

CREATE TABLE dlcs (
    dlc_id SERIAL PRIMARY KEY,
    game_id INT REFERENCES games(game_id) ON DELETE CASCADE,
    title VARCHAR(100) UNIQUE NOT NULL,
    release_date DATE NOT NULL,
    price DECIMAL(10, 2) CHECK (price >= 0)
);

CREATE TABLE library (
    library_id SERIAL PRIMARY KEY,
    account_id INT REFERENCES accounts(account_id) ON DELETE CASCADE NOT NULL,
    game_id INT REFERENCES games(game_id) ON DELETE CASCADE NOT NULL,
    dlc_id INT REFERENCES dlcs(dlc_id) ON DELETE CASCADE,
    purchase_date DATE DEFAULT CURRENT_DATE NOT NULL,
    playtime_hours INT DEFAULT 0 CHECK (playtime_hours >= 0)
);

-- Один аккаунт может купить конкретную игру только один раз
CREATE UNIQUE INDEX unique_account_game
ON library(account_id, game_id)
WHERE dlc_id IS NULL;

-- Один аккаунт может купить конкретное dlc только один раз
CREATE UNIQUE INDEX unique_account_dlc
ON library(account_id, dlc_id)
WHERE dlc_id IS NOT NULL;

CREATE TABLE game_reviews (
    review_id SERIAL PRIMARY KEY,
    game_id INT REFERENCES games(game_id) ON DELETE CASCADE,
    account_id INT REFERENCES accounts(account_id) ON DELETE CASCADE,
    rating INT CHECK (rating >= 1 AND rating <= 10),
    review_text TEXT,
    review_date DATE DEFAULT CURRENT_DATE NOT NULL,
    
    -- One account can leave only one review for each game
    CONSTRAINT uq_game_reviews_account_game UNIQUE (account_id, game_id)
);

CREATE TABLE developers (
    dev_id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    founded_date DATE
);

CREATE TABLE publishers (
    publish_id SERIAL PRIMARY KEY,
    account_id INT UNIQUE REFERENCES accounts(account_id) ON DELETE CASCADE,
    name VARCHAR(100) UNIQUE NOT NULL,
    founded_date DATE
);

CREATE TABLE game_developers (
    game_id INT REFERENCES games(game_id) ON DELETE CASCADE,
    dev_id INT REFERENCES developers(dev_id) ON DELETE CASCADE,
    PRIMARY KEY (game_id, dev_id)
);

CREATE TABLE game_publishers (
    game_id INT REFERENCES games(game_id) ON DELETE CASCADE,
    publish_id INT REFERENCES publishers(publish_id) ON DELETE CASCADE,
    PRIMARY KEY (game_id, publish_id)
);