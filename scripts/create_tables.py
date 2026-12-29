"""
Create all database tables on a new, empty database.

The Alembic migrations assume the main tables already exist, so run this once
first, then run: alembic stamp head
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import app.db.models  # noqa: F401  (registers the models)
import app.db.models.admin  # noqa: F401
import app.db.models.password_reset  # noqa: F401
from app.db.session import Base, engine


def remove_duplicate_indexes():
    """Some models define the same index twice, which PostgreSQL rejects."""
    seen = set()
    for table in Base.metadata.sorted_tables:
        for index in sorted(table.indexes, key=lambda i: i.name):
            if index.name in seen:
                table.indexes.remove(index)
            seen.add(index.name)


def create_tables():
    remove_duplicate_indexes()
    Base.metadata.create_all(engine)
    print(f"Tables ready: {', '.join(sorted(Base.metadata.tables))}")


if __name__ == "__main__":
    create_tables()
