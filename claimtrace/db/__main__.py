"""Explicit migrations, fixture seeding, and legacy review import."""

import argparse
import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from .legacy import import_reviews
from .seed import seed
from .session import make_engine, transaction

ROOT = Path(__file__).resolve().parents[2]


def setup(engine: Engine) -> None:
    config = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as connection:
        # A single schema writer even if two setup jobs overlap.
        connection.execute(text("SELECT pg_advisory_xact_lock(78629350001)"))
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        with Session(connection) as db:
            seed(db)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="Apply migrations and seed the synthetic corpus")
    commands.add_parser("seed", help="Seed an already migrated database")
    legacy = commands.add_parser("import-sqlite", help="Import SQLite review history only")
    legacy.add_argument("file", type=Path)
    legacy.add_argument("--source-id", required=True, help="Stable label for this specific SQLite database")
    args = parser.parse_args()
    engine = make_engine()
    try:
        if args.command == "setup":
            setup(engine)
            print("Database migrated and synthetic corpus seeded.")
        elif args.command == "seed":
            with transaction(engine) as db:
                seed(db)
            print("Synthetic corpus seeded.")
        else:
            with transaction(engine) as db:
                count = import_reviews(db, args.file, args.source_id)
            print(f"Imported {count} review(s).")
    except IntegrityError:
        parser.exit(1, "Database integrity check failed. Check that the synthetic corpus is seeded and legacy reviews reference known claims. The transaction was rolled back.\n")
    except OperationalError:
        parser.exit(1, "Database connection failed. Check the PostgreSQL host, port, credentials and readiness.\n")
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(1, f"Command failed: {exc}\n")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
