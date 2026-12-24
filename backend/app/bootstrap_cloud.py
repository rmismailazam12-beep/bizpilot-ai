import os
import secrets
import sqlite3
from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory

from app.auth import hash_password
from app.database import initialize
from app.migrate_postgres import migrate
from app.postgres import connect_pg, target_from_env

DEMO_EMAIL = "owner@northline.example"


def secure_seed(source):
    password = os.environ.get("BIZPILOT_DEMO_PASSWORD", "")

    if not 20 <= len(password) <= 256:
        raise RuntimeError("A strong demo password is required.")

    disabled_hash = hash_password(secrets.token_urlsafe(48))

    with closing(sqlite3.connect(source)) as con, con:
        con.execute(
            "UPDATE users SET active=0, password_hash=?",
            (disabled_hash,)
        )

        result = con.execute(
            "UPDATE users SET active=1, password_hash=? WHERE email=?",
            (hash_password(password), DEMO_EMAIL)
        )

        if result.rowcount != 1:
            raise RuntimeError("Demo account setup failed.")

        con.execute(
            "INSERT INTO metadata VALUES ('cloud_demo_secured','1')"
        )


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
            markers = pg.execute(
                "SELECT key FROM metadata WHERE value='1'"
            ).fetchall()

            keys = {row["key"] for row in markers}

            if {"day9_postgres", "cloud_demo_secured"} <= keys:
                print("Secure demo already initialized.")
                return

            raise RuntimeError("Unexpected existing database.")

    with TemporaryDirectory() as directory:
        source = Path(directory) / "demo.sqlite3"

        initialize(source)
        secure_seed(source)
        _, counts = migrate(source, target)

        print("Secure cloud demo initialized.")
        print("Tables verified:", len(counts))


if __name__ == "__main__":
    main()
