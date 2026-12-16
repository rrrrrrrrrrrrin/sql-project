-- Import games, developers and publishers from games.json

BEGIN;

-- Read JSON data once into a temporary table
CREATE TEMP TABLE import_games_json ON COMMIT DROP AS
SELECT jsonb_array_elements(
    pg_read_file('/db-data/games.json')::jsonb
) AS data;


-- 1. Insert games
INSERT INTO games (title, genre, release_date, price)
SELECT
    data->>'title',
    data->>'genre',
    (data->>'release_date')::date,
    (data->>'price')::numeric
FROM import_games_json
ON CONFLICT (title) DO NOTHING;


-- 2. Insert developers
-- If a developer already exists, do not create a duplicate
INSERT INTO developers (name)
SELECT DISTINCT TRIM(dev.name)
FROM import_games_json
CROSS JOIN LATERAL jsonb_array_elements_text(
    CASE
        WHEN jsonb_typeof(data->'developers') = 'array'
        THEN data->'developers'
        ELSE '[]'::jsonb
    END
) AS dev(name)
WHERE TRIM(dev.name) <> ''
ON CONFLICT (name) DO NOTHING;


-- 3. Insert publishers
-- Publisher accounts are not automatically created or linked
INSERT INTO publishers (name)
SELECT DISTINCT TRIM(pub.name)
FROM import_games_json
CROSS JOIN LATERAL jsonb_array_elements_text(
    CASE
        WHEN jsonb_typeof(data->'publishers') = 'array'
        THEN data->'publishers'
        ELSE '[]'::jsonb
    END
) AS pub(name)
WHERE TRIM(pub.name) <> ''
ON CONFLICT (name) DO NOTHING;


-- 4. Connect games with developers
INSERT INTO game_developers (game_id, dev_id)
SELECT
    g.game_id,
    d.dev_id
FROM import_games_json AS source
CROSS JOIN LATERAL jsonb_array_elements_text(
    CASE
        WHEN jsonb_typeof(source.data->'developers') = 'array'
        THEN source.data->'developers'
        ELSE '[]'::jsonb
    END
) AS dev(name)
JOIN games g
    ON g.title = source.data->>'title'
JOIN developers d
    ON d.name = TRIM(dev.name)
ON CONFLICT (game_id, dev_id) DO NOTHING;


-- 5. Connect games with publishers
INSERT INTO game_publishers (game_id, publish_id)
SELECT
    g.game_id,
    p.publish_id
FROM import_games_json AS source
CROSS JOIN LATERAL jsonb_array_elements_text(
    CASE
        WHEN jsonb_typeof(source.data->'publishers') = 'array'
        THEN source.data->'publishers'
        ELSE '[]'::jsonb
    END
) AS pub(name)
JOIN games g
    ON g.title = source.data->>'title'
JOIN publishers p
    ON p.name = TRIM(pub.name)
ON CONFLICT (game_id, publish_id) DO NOTHING;


COMMIT;
