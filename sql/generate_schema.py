"""Generate PostgreSQL DDL from the same SQLAlchemy metadata as the app.
Run from project root: python sql/generate_schema.py
"""
import sys
import os
from pathlib import Path
from sqlalchemy.schema import CreateIndex, CreateTable
from sqlalchemy.dialects import postgresql
root=Path(__file__).resolve().parents[1]
os.environ.setdefault('DATABASE_URL','sqlite:///:memory:')
sys.path.insert(0,str(root/'server'))
from app.database import Base
from app import models  # noqa: F401

dialect=postgresql.dialect()
lines=['-- SportStat / PostgreSQL 16 -- generated from SQLAlchemy metadata','-- For documentation only. Apply migrations with Alembic, not this script.','']
for table in Base.metadata.sorted_tables:
    lines.append(str(CreateTable(table).compile(dialect=dialect)).strip()+';')
    for index in table.indexes:
        lines.append(str(CreateIndex(index).compile(dialect=dialect)).strip()+';')
    lines.append('')
(root/'sql/schema.sql').write_text('\n'.join(lines),encoding='utf-8')
print('Wrote sql/schema.sql with',len(Base.metadata.tables),'tables')
