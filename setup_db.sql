-- MedRAG PostgreSQL 18 setup
-- Creates the medrag role and database.

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'medrag') THEN
    CREATE USER medrag WITH PASSWORD 'medrag';
    RAISE NOTICE 'User medrag created.';
  ELSE
    ALTER USER medrag WITH PASSWORD 'medrag';
    RAISE NOTICE 'User medrag password updated.';
  END IF;
END
$$;

SELECT datname FROM pg_database WHERE datname = 'medrag';
