"""Local Phase 02 setup. Run from backend in an interactive console."""

import argparse
import secrets
from getpass import getpass
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import URL, create_engine, text

from app.core.config import Settings
from app.database import build_engine, transaction
from app.repositories import seed

ROOT = Path(__file__).resolve().parent
LOG = ROOT.parent / "private" / "phase02.log"


def report(message):
    print(message, flush=True)
    with LOG.open("a", encoding="utf8") as log:
        print(message, file=log)


def migrate(password, test, fresh, round_trip=False):
    name, role = (
        ("medivault_test", "medivault_test_app") if test else ("medivault_dev", "medivault_app")
    )
    engine = create_engine(
        URL.create(
            "postgresql+psycopg",
            username="postgres",
            password=password,
            host="127.0.0.1",
            port=5432,
            database=name,
        ),
        hide_parameters=True,
    )
    cfg = Config()
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    with engine.begin() as conn:
        if conn.scalar(text("SELECT current_database()")) != name:
            raise RuntimeError("Wrong target")
        if fresh:
            if not test:
                raise RuntimeError("Unsafe target")
            conn.exec_driver_sql("REVOKE ALL ON DATABASE medivault_test FROM PUBLIC")
            conn.exec_driver_sql("REVOKE ALL ON SCHEMA public FROM PUBLIC")
            conn.exec_driver_sql("CREATE SCHEMA medivault")
            conn.exec_driver_sql(
                "GRANT CONNECT ON DATABASE medivault_test TO medivault_test_app"
            )
            conn.exec_driver_sql("GRANT USAGE ON SCHEMA medivault TO medivault_test_app")
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0001" if fresh and round_trip else "head")
        if fresh and round_trip:
            conn.info["fresh_disposable"] = True
            command.downgrade(cfg, "base")
            for table in ("users", "patients"):
                if conn.scalar(
                    text("SELECT to_regclass(:name)"), {"name": "medivault." + table}
                ):
                    raise RuntimeError("Rollback check failed")
            conn.info.pop("fresh_disposable")
            command.upgrade(cfg, "0001")
            report("Fresh test upgrade, downgrade and re-upgrade verified")
            command.upgrade(cfg, "head")
        conn.exec_driver_sql(
            "GRANT SELECT, INSERT ON medivault.users, medivault.patients TO " + role
        )
    engine.dispose()
    report(name + " migrated")


def save_secret(path, key, password):
    if not password or "\n" in password or "\r" in password or "\x00" in password:
        raise ValueError("Invalid local secret")
    value = password.replace("\\", "\\\\").replace("'", "\\'")
    with path.open("x", encoding="utf8") as out:
        out.write(f"{key}='{value}'\n")


def setup(round_trip):
    dev = ROOT / ".env"
    test = ROOT / ".env.test"
    existing = Settings(_env_file=dev).db_password
    if dev.exists() and not existing:
        raise RuntimeError("Existing .env requires manual configuration")
    password = existing.get_secret_value() if existing else getpass("medivault_app password: ")
    with psycopg.connect(
        host="127.0.0.1",
        port=5432,
        user="medivault_app",
        dbname="medivault_dev",
        password=password,
        connect_timeout=4,
    ) as conn:
        if conn.execute("SELECT current_user").fetchone()[0] != "medivault_app":
            raise RuntimeError("Wrong identity")
    report("Development login verified")
    if not dev.exists():
        save_secret(dev, "DB_PASSWORD", password)
    admin = getpass("Local postgres administrator password (never stored): ")
    with psycopg.connect(
        host="127.0.0.1",
        port=5432,
        user="postgres",
        dbname="postgres",
        password=admin,
        connect_timeout=4,
        autocommit=True,
    ) as conn:
        fresh = (
            conn.execute("SELECT 1 FROM pg_database WHERE datname='medivault_test'").fetchone()
            is None
        )
        if fresh:
            if (
                test.exists()
                or conn.execute(
                    "SELECT 1 FROM pg_roles WHERE rolname='medivault_test_app'"
                ).fetchone()
            ):
                raise RuntimeError("Test setup conflict")
            secret = secrets.token_urlsafe(36)
            conn.execute("CREATE ROLE medivault_test_app NOLOGIN NOINHERIT")
            conn.execute(
                sql.SQL("ALTER ROLE medivault_test_app LOGIN PASSWORD {}").format(
                    sql.Literal(
                        conn.pgconn.encrypt_password(
                            secret.encode(), b"medivault_test_app", b"scram-sha-256"
                        ).decode()
                    )
                )
            )
            save_secret(test, "TEST_DB_PASSWORD", secret)
            conn.execute("CREATE DATABASE medivault_test TEMPLATE template0")
        elif not test.exists() or round_trip:
            raise RuntimeError("Existing test database protected")
    migrate(admin, True, fresh, round_trip)
    migrate(admin, False, False)
    for testing in (True, False):
        settings = Settings(
            _env_file=test if testing else dev, app_env="test" if testing else "development"
        )
        engine = build_engine(settings)
        with transaction(engine) as session:
            seed(session)
        engine.dispose()
    report("Synthetic seed committed in both databases")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fresh-round-trip", action="store_true")
    args = parser.parse_args()
    LOG.parent.mkdir(exist_ok=True)
    LOG.write_text("", encoding="utf8")
    try:
        setup(args.fresh_round_trip)
    except Exception as exc:
        import traceback

        frame = next(
            f
            for f in reversed(traceback.extract_tb(exc.__traceback__))
            if f.filename == __file__
        )
        report(f"Stopped at line {frame.lineno}: {type(exc).__name__}")
        raise SystemExit(1) from None
