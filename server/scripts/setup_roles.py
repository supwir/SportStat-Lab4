"""Create/update the restricted runtime login using migration-owner credentials.

Run only after Alembic has created all project tables. Password comes from .env,
never hardcoded in SQL or logs. If a password changes, role is updated.
"""
import os
from pathlib import Path
import psycopg
from psycopg import sql

ROLE = 'sportstat_runtime'
password=os.environ.get('APP_DB_PASSWORD')
if not password or password in ('changeme','generate_me','devpassword') or len(password)<20:
    raise RuntimeError('APP_DB_PASSWORD: set a random secret of at least 20 characters in .env')
url=os.environ['DATABASE_URL'].replace('postgresql+psycopg://','postgresql://',1)
with psycopg.connect(url, autocommit=True) as conn:
    present=conn.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(ROLE,)).fetchone()
    with conn.cursor() as cur:
        if present:
            cur.execute(sql.SQL('ALTER ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD {}').format(sql.Identifier(ROLE),sql.Literal(password)))
        else:
            cur.execute(sql.SQL('CREATE ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD {}').format(sql.Identifier(ROLE),sql.Literal(password)))
    contents=(Path(__file__).parent.parent/'sql/roles.sql').read_text(encoding='utf-8')
    with conn.cursor() as cur:
        cur.execute(contents)
print('Restricted runtime database role and immutable audit grants have been applied.')
