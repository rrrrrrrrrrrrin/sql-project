-- Find conflicts and display which field is already taken in accounts (username and/or email)
WITH json_data AS (
     SELECT jsonb_array_elements(pg_read_file('/db-data/accounts.json')::jsonb) AS data
),
parsed_data AS (
    SELECT data->>'username' AS username, data->>'email' AS email FROM json_data
)
SELECT 
    p.username, 
    p.email,
    CASE 
        WHEN a.username IS NOT NULL AND a.email IS NOT NULL THEN 'Both username and email are already taken'
        WHEN a.username IS NOT NULL THEN 'Username is already taken'
        ELSE 'Email is already taken'
    END AS error_message
FROM parsed_data p
JOIN accounts a ON a.username = p.username OR a.email = p.email;


-- Read json data from accounts.json and insert into accounts table
CREATE EXTENSION IF NOT EXISTS pgcrypto;

WITH json_data AS (
     SELECT jsonb_array_elements(
        pg_read_file('/db-data/accounts.json')::jsonb
    ) AS data
),
parsed_data AS (
    SELECT 
        data->>'username' AS username,
        data->>'email' AS email,
        -- Encrypts the raw JSON password using Blowfish (bf) salting
        crypt(data->>'password_hash', gen_salt('bf')) AS password_hash,

        -- Use 'user' if role is missing or empty
        COALESCE(
            NULLIF(TRIM(data->>'role'), ''),
            'user'
        ) AS role
        
    FROM json_data
)
INSERT INTO accounts (username, email, password_hash, role)
SELECT p.username, p.email, p.password_hash, p.role
FROM parsed_data p
WHERE NOT EXISTS (
    SELECT 1 FROM accounts a 
    WHERE a.username = p.username OR a.email = p.email
);


-- Automatically connect publisher profiles with publisher accounts
WITH json_data AS (
    SELECT jsonb_array_elements(
        pg_read_file('/db-data/accounts.json')::jsonb
    ) AS data
),
publisher_accounts AS (
    SELECT
        data->>'username' AS username,
        data->>'email' AS email,
        data->>'publisher_name' AS publisher_name
    FROM json_data
    WHERE data->>'role' = 'publisher'
      AND NULLIF(TRIM(data->>'publisher_name'), '') IS NOT NULL
)

UPDATE publishers p
SET account_id = a.account_id
FROM publisher_accounts pa
JOIN accounts a
    ON a.username = pa.username
   AND a.email = pa.email
WHERE p.name = pa.publisher_name
  AND a.role = 'publisher'

  -- Do not overwrite an existing publisher-account link
  AND p.account_id IS NULL

  -- One account can belong to only one publisher profile
  AND NOT EXISTS (
      SELECT 1
      FROM publishers existing
      WHERE existing.account_id = a.account_id
  );
 