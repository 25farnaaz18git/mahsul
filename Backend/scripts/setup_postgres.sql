-- ============================================================
-- maḥṣūl (محصول) — Local PostgreSQL Setup Script (pgAdmin 4)
-- Safe for existing databases: does NOT modify or drop anything.
-- Run as PostgreSQL superuser (e.g., postgres) in pgAdmin 4.
-- ============================================================

-- 0. Pre-check: verify whether mahsul_app or mahsul_db already exist
SELECT rolname, rolsuper, rolcreatedb, rolcreaterole
FROM pg_catalog.pg_roles
WHERE rolname = 'mahsul_app';

SELECT datname
FROM pg_catalog.pg_database
WHERE datname = 'mahsul_db';

-- 1. Create dedicated non-superuser application user
-- IMPORTANT: Replace CHANGE_ME_STRONG_PASSWORD before executing!
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'mahsul_app') THEN
        CREATE ROLE mahsul_app WITH LOGIN PASSWORD 'CHANGE_ME_STRONG_PASSWORD' NOSUPERUSER NOCREATEDB NOCREATEROLE;
    END IF;
END
$$;

-- 2. Create dedicated database (run ONLY if Step 0 showed 0 rows for mahsul_db)
-- Note: CREATE DATABASE cannot run inside a DO block or multi-statement transaction.
CREATE DATABASE mahsul_db OWNER mahsul_app;

-- ============================================================
-- 3. STOP! In pgAdmin 4, open a NEW Query Tool connected
--    specifically to `mahsul_db` (NOT `postgres`!), then run:
-- ============================================================
SELECT current_database();  -- Must return: mahsul_db

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS postgis;

GRANT ALL PRIVILEGES ON DATABASE mahsul_db TO mahsul_app;
GRANT ALL ON SCHEMA public TO mahsul_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO mahsul_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO mahsul_app;
