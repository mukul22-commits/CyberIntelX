----------------------------------------------------------------------
-- CyberIntelX PostgreSQL bootstrap (Phase 5 §4.6.4)
-- Idempotent — safe to re-run at any time.
--
-- PART 1: roles + default privileges (run BEFORE migrations)
-- PART 2: per-table grants    (run AFTER migrations — no-ops if tables absent)
--
-- Usage:
--   psql -U postgres -d cyberintelx -f db/scripts/bootstrap.sql
--   or via Alembic after migration completes.
----------------------------------------------------------------------

-- =====================================================================
-- PART 1 — roles + default privileges
-- =====================================================================

-- Migrator (owns migrations — runs DDL as this role)
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cix_migrator') THEN
    CREATE ROLE cix_migrator LOGIN PASSWORD 'changeme_migrator';
  END IF;
END $$;

-- App role (normal DML — restrict audit_logs to INSERT only)
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cix_app') THEN
    CREATE ROLE cix_app LOGIN PASSWORD 'changeme_app';
  END IF;
END $$;

-- Read-only role (analytics / reporting / dashboard reads)
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cix_readonly') THEN
    CREATE ROLE cix_readonly LOGIN PASSWORD 'changeme_readonly';
  END IF;
END $$;

-- Migrator: full DDL rights on public schema
GRANT ALL ON SCHEMA public TO cix_migrator;
GRANT ALL ON DATABASE cyberintelx TO cix_migrator;

-- App + readonly: usage on public schema (for SELECT/INSERT on future tables)
GRANT USAGE ON SCHEMA public TO cix_app;
GRANT USAGE ON SCHEMA public TO cix_readonly;

-- Default privileges: any table created by cix_migrator in public gets DML on cix_app
ALTER DEFAULT PRIVILEGES FOR ROLE cix_migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO cix_app;

-- Default privileges: any table created by cix_migrator gets SELECT on readonly
ALTER DEFAULT PRIVILEGES FOR ROLE cix_migrator IN SCHEMA public
  GRANT SELECT ON TABLES TO cix_readonly;

-- Sequences (UUID defaults are client-side, but INTEGER PKs need usage)
ALTER DEFAULT PRIVILEGES FOR ROLE cix_migrator IN SCHEMA public
  GRANT USAGE ON SEQUENCES TO cix_app;

-- =====================================================================
-- PART 2 — per-table grants (idempotent; no-ops if table absent)
-- =====================================================================

-- audit_logs: restrict cix_app to INSERT only (closes log tampering at DB layer)
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'audit_logs') THEN
    REVOKE UPDATE, DELETE ON public.audit_logs FROM cix_app;
    GRANT SELECT ON public.audit_logs TO cix_readonly;
  END IF;
END $$;

-- All other app tables: cix_app has full DML (granted via default privileges above).
-- Revoke UPDATE/DELETE on audit_logs specifically (already handled above).

-- Ensure readonly can SELECT all existing tables
DO $$ DECLARE
  r RECORD;
BEGIN
  FOR r IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename != 'audit_logs' LOOP
    EXECUTE format('GRANT SELECT ON public.%I TO cix_readonly', r.tablename);
  END LOOP;
END $$;

-- =====================================================================
-- Done. Verify:
--   SELECT rolname FROM pg_roles WHERE rolname LIKE 'cix_%';
--   SELECT grantee, table_name, privilege_type FROM information_schema.role_table_grants
--     WHERE grantee IN ('cix_app','cix_readonly') ORDER BY grantee, table_name;
-- =====================================================================
