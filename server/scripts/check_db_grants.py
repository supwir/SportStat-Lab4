"""Verify app runtime cannot mutate append-only security and permission logs.

Run against real PostgreSQL with the runtime DATABASE_URL (not owner credentials).
No actual data is changed; unauthorized commands are rejected before execution.
"""
from sqlalchemy import create_engine, text
import os

engine=create_engine(os.environ['DATABASE_URL'])
with engine.connect() as c:
    role=c.execute(text('SELECT current_user')).scalar()
    assert role=='sportstat_runtime', f'Unsafe DB login role: {role}'
    for table in ('audit_events','coach_permission_events'):
        assert c.execute(text('SELECT count(*) FROM '+table)).scalar()>=0
        for privilege in ('UPDATE','DELETE','TRUNCATE'):
            permitted=c.execute(text("SELECT has_table_privilege(current_user, :table, :privilege)"),
                                {'table':table,'privilege':privilege}).scalar()
            assert permitted is False, f'Runtime must not have {privilege} on {table}'
        statements = (f'DELETE FROM {table} WHERE id=-1',
                      f"UPDATE {table} SET " + ("resource_id=''" if table=='audit_events' else "action='modified'") + ' WHERE id=-1',
                      f'TRUNCATE TABLE {table}')
        for statement in statements:
            try:
                with engine.connect() as attempt:
                    with attempt.begin():
                        attempt.execute(text(statement))
            except Exception as exc:
                assert 'permission denied' in str(exc).lower(),str(exc)
            else:
                raise AssertionError(f'APPEND-ONLY GRANTS FAILED: {statement}')
print('OK: runtime user cannot update, delete, or truncate audit_events or coach_permission_events')
