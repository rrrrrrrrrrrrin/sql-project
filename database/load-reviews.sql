-- Read reviews data from games.json and insert into game_reviews table
WITH json_data AS (
     SELECT jsonb_array_elements(
        pg_read_file('/db-data/reviews.json')::jsonb
    ) AS data
)
INSERT INTO game_reviews (game_id, account_id, rating, review_text)
SELECT 
    (data->>'game_id')::integer AS game_id,
    (data->>'account_id')::integer AS account_id,
    (data->>'rating')::integer AS rating,
    data->>'review_text' AS review_text
FROM json_data
-- User can only leave one review per game, so we ignore duplicates
ON CONFLICT (game_id, account_id) DO NOTHING; 
