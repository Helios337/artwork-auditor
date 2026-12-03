"""Create the schema without Alembic.

Alembic targets PostgreSQL. SQLite (used by the Colab demo) gets the same
tables straight from the SQLAlchemy metadata, which uses portable types.
"""

from pathlib import Path

from app.core.config import settings
from app.core.db import engine
from app.models import Base


def main() -> None:
    if settings.database_url.startswith("sqlite"):
        Path("var").mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)
    print(f"schema ready: {settings.database_url}")


if __name__ == "__main__":
    main()
