"""Initialize or migrate the configured database.

    python -m app.init_db

Safe to run repeatedly and against an existing database: it only adds missing
tables/columns and never drops or rewrites data.
"""
import logging
import sys

from app.database import init_database


def main() -> int:
    try:
        init_database()
    except Exception as exc:
        print(f"Database initialization FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print("Database tables and lightweight migrations are initialized.")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(main())
