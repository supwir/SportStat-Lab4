-- SportStat: PostgreSQL runtime grants after schema migration.
-- Execute AS database owner (migration service), never as runtime user.
-- Login role sportstat_runtime is created with a unique secret by setup_roles.py.
-- Runtime role cannot DROP/TRUNCATE/UPDATE/DELETE the audit log.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO sportstat_runtime;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM sportstat_runtime;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM sportstat_runtime;
-- User-owned data can be removed using the application's checked API endpoints.
GRANT SELECT, INSERT, UPDATE, DELETE ON
  users, athletes, athlete_measurements, activity_records,
  training_exercises, exercise_sets, training_metrics,
  competition_results, imports, user_consents,
  coach_links, coach_recommendations
TO sportstat_runtime;
-- Read-only reference data, except catalog seeding at app boot on first start.
GRANT SELECT, INSERT ON sport_types, exercise_catalog TO sportstat_runtime;
-- The logger can add records; no UPDATE/DELETE/TRUNCATE for runtime role.
REVOKE ALL ON audit_events FROM PUBLIC;
GRANT SELECT, INSERT ON audit_events, coach_permission_events TO sportstat_runtime;
REVOKE UPDATE, DELETE, TRUNCATE ON audit_events, coach_permission_events FROM sportstat_runtime;
-- Sequence use for auto-generated IDs; does not grant schema/table DDL rights.
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO sportstat_runtime;
