"""Integration check: must run with runtime DATABASE_URL (not admin credentials).
Test DELETE/UPDATE/TRUNCATE denial using a transaction that rolls back.
"""
from sqlalchemy import create_engine, text
import os
engine=create_engine(os.environ['DATABASE_URL'])
with engine.connect() as c:
    assert c.execute(text('SELECT count(*) FROM audit_events')).scalar()>=0
    assert c.execute(text('SELECT current_user')).scalar()=='sportstat_runtime'
    for statement in ('DELETE FROM audit_events WHERE id=-1',
                      "UPDATE audit_events SET resource_id='' WHERE id=-1",
                      'TRUNCATE TABLE audit_events'):
        try:
            with engine.connect() as attempt:
                with attempt.begin():
                    attempt.execute(text(statement))
        except Exception as exc:
            assert 'permission denied' in str(exc).lower(),str(exc)
        else:
            raise AssertionError('AUDIT ROLE SECURITY FAILED: '+statement)
print('OK: runtime user cannot update, delete, or truncate audit_events')
