-- PostgreSQL 17 Initial Extension Setup for Team Knowledge Hub
-- Run after creating database `team_hub`:
--   psql -h 127.0.0.1 -p 5433 -U postgres -d team_hub -f scripts\setup_postgres.sql

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Optional: uncomment only after installing pgvector DLL for PostgreSQL 17 x64
-- CREATE EXTENSION IF NOT EXISTS "vector";
