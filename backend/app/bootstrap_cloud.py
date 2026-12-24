from pathlib import Path
from tempfile import TemporaryDirectory

from app.database import initialize
from app.migrate_postgres import migrate
from app.postgres import connect_pg, target_from_env


def main():
    target = target_from_env()

    with connect_pg(target) as pg:
        flags = pg.execute(
            "SELECT rolsuper, rolbypassrls "
            "FROM pg_roles WHERE rolname=current_user"
        ).fetchone()

        if flags["rolsuper"] or flags["rolbypassrls"]:
            raise RuntimeError("Restricted database role required.")

        existing = pg.execute(
            "SELECT to_regclass('public.metadata') AS present"
        ).fetchone()

        if existing["present"]:
            marker = pg.execute(
                "SELECT value FROM metadata "
                "WHERE key='day9_postgres'"
            ).fetchone()

            if marker and marker["value"] == "1":
                print("Database already initialized.")
                return

            raise RuntimeError("Unexpected existing database.")

    with TemporaryDirectory() as directory:
        source = Path(directory) / "demo.sqlite3"

        initialize(source)
        _, counts = migrate(source, target)

        print("Cloud demo database initialized.")
        print("Tables verified:", len(counts))


if __name__ == "__main__":
    main()
