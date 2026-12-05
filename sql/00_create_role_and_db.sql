-- =====================================================================
-- 00_create_role_and_db.sql  -  one-time setup, run as the postgres admin
-- ---------------------------------------------------------------------
--   & "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h localhost -U postgres -d postgres -f sql/00_create_role_and_db.sql
--
-- Creates a login role with no admin powers and a database it owns.
-- The application (scripts/db_connection.py) always connects as this
-- role, never as postgres (least privilege).
-- =====================================================================

-- 1. Project role: can log in, cannot create databases/roles, not a superuser.
CREATE ROLE ami_analyst WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;

-- 2. Set its password interactively: psql hashes it (SCRAM) before sending,
--    so it never appears in shell history or the server log.
--    Paste the same value into PGPASSWORD in .env.
\password ami_analyst

-- 3. Database owned by the project role. template0 + UTF8 = a clean,
--    empty database with a guaranteed encoding (safe for the Rs symbol and
--    Indian-language text).
CREATE DATABASE ami_consumption_db
    WITH OWNER = ami_analyst ENCODING = 'UTF8' TEMPLATE = template0;

-- 4. By default every role on the server may connect to a new database and
--    create temporary tables in it. Remove that; the owner keeps full rights.
REVOKE ALL ON DATABASE ami_consumption_db FROM PUBLIC;

-- 5. Show TIMESTAMPTZ values (created_at, audit logs) in Indian time.
--    Values are still stored in UTC.
ALTER DATABASE ami_consumption_db SET timezone TO 'Asia/Kolkata';

\l ami_consumption_db
