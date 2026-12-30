"""Disposable synthetic PostgreSQL rehearsal. Never target an existing cluster."""

import hashlib
import os
import secrets
import socket
import subprocess
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import URL, create_engine, text

from app.modules.storage import envelope

ROOT = Path(__file__).resolve().parent
BIN = Path("C:/Program Files/PostgreSQL/18/bin")
HOST = "127.0.0.1"
SOURCE = "medivault_test"
TARGET = "restored_sample"
EMPTY = "unmigrated_probe"
ROLE = "medivault_test_app"


def check(condition, label):
    if not condition:
        raise RuntimeError(label)


def pg(tool, *args, env=None, data=None):
    command_line = [str(BIN / (tool + ".exe")), *map(str, args)]
    run = subprocess.run(
        command_line,
        env=env,
        input=data,
        # Long-lived Windows postgres children can inherit pg_ctl capture pipes.
        stdin=subprocess.DEVNULL if data is None else None,
        stdout=subprocess.PIPE if tool in ("pg_dump", "initdb") else subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=120,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if run.returncode:
        # Keep private paths, arguments and database output out of the release log.
        raise RuntimeError(f"{tool} exited {run.returncode}")
    return run.stdout


class Cluster:
    def __init__(self, folder):
        self.path = folder / "cluster"
        self.admin = secrets.token_urlsafe(32)
        self.password = secrets.token_urlsafe(32)
        with socket.socket() as sock:
            sock.bind((HOST, 0))
            self.port = sock.getsockname()[1]
        check(self.port != 5432, "Reserved database port")
        self.env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PG")}

    def engine(self, name, *, admin=False):
        check(name in (SOURCE, TARGET, EMPTY), "Invalid rehearsal target")
        return create_engine(
            URL.create(
                "postgresql+psycopg",
                username="postgres" if admin else ROLE,
                password=self.admin if admin else self.password,
                host=HOST,
                port=self.port,
                database=name,
            ),
            hide_parameters=True,
            connect_args={"connect_timeout": 4, "options": "-c statement_timeout=10000"},
        )

    def provision(self):
        with psycopg.connect(
            host=HOST,
            port=self.port,
            dbname="postgres",
            user="postgres",
            password=self.admin,
            connect_timeout=4,
            autocommit=True,
        ) as conn:
            actual = conn.execute("SHOW data_directory").fetchone()[0]
            check(Path(actual).resolve() == self.path.resolve(), "Unexpected server")
            conn.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(ROLE), sql.Literal(self.password)
                )
            )
            for name in (SOURCE, TARGET, EMPTY):
                db = sql.Identifier(name)
                conn.execute(sql.SQL("CREATE DATABASE {}").format(db))
                conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(db))
                conn.execute(
                    sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                        db, sql.Identifier(ROLE)
                    )
                )
        engine = self.engine(SOURCE, admin=True)
        try:
            with engine.begin() as conn:
                conn.exec_driver_sql("REVOKE ALL ON SCHEMA public FROM PUBLIC")
                conn.exec_driver_sql("CREATE SCHEMA medivault")
                conn.exec_driver_sql("GRANT USAGE ON SCHEMA medivault TO medivault_test_app")
                cfg = Config()
                cfg.set_main_option("script_location", str(ROOT / "migrations"))
                cfg.attributes["connection"] = conn
                command.upgrade(cfg, "head")
                conn.exec_driver_sql("""GRANT SELECT,INSERT ON medivault.users,
                    medivault.patients TO medivault_test_app""")
        finally:
            engine.dispose()

    def snapshot(self, name):
        engine = self.engine(name, admin=True)
        try:
            with engine.connect() as conn:
                check(
                    conn.scalar(text("SELECT version_num FROM medivault.alembic_version"))
                    == "0014",
                    "Unexpected migration",
                )
                names = conn.scalars(
                    text("""SELECT tablename FROM pg_tables
                    WHERE schemaname='medivault' ORDER BY tablename""")
                ).all()
                result = {}
                for table in names:
                    # Table identifiers come only from the freshly migrated local schema.
                    check(table.isidentifier(), "Unexpected table identifier")
                    statement = (
                        sql.SQL("""SELECT to_jsonb(t)::text AS row_data
                        FROM medivault.{} t ORDER BY row_data""")
                        .format(sql.Identifier(table))
                        .as_string()
                    )
                    rows = conn.exec_driver_sql(statement).scalars().all()
                    result[table] = (
                        len(rows),
                        hashlib.sha256("\n".join(rows).encode()).digest(),
                    )
                return result
        finally:
            engine.dispose()

    def round_trip(self, folder):
        before = self.snapshot(SOURCE)
        check(before["record_versions"][0] == 1, "Missing fixture")
        env = self.env | {
            "PGHOST": HOST,
            "PGPORT": str(self.port),
            "PGUSER": "postgres",
            "PGPASSWORD": self.admin,
            "PGCONNECT_TIMEOUT": "5",
        }
        start = perf_counter()
        raw = pg("pg_dump", "-w", "-Fc", "-n", "medivault", "-d", SOURCE, env=env)
        check(raw.startswith(b"PGDMP"), "Unexpected archive format")
        checksum = hashlib.sha256(raw).digest()
        archive = folder / "synthetic.dpapi"
        archive.write_bytes(envelope(checksum + raw))
        sealed = archive.read_bytes()
        check(not sealed.startswith(b"PGDMP"), "Unprotected dump")
        try:
            envelope(sealed[: len(sealed) // 2], True)
        except OSError:
            pass
        else:
            raise RuntimeError("Damaged archive accepted")
        del raw
        saved = perf_counter()
        payload = envelope(sealed, True)
        check(
            payload[:32] == checksum and hashlib.sha256(payload[32:]).digest() == checksum,
            "Archive digest mismatch",
        )
        pg(
            "pg_restore",
            "-w",
            "--exit-on-error",
            "--single-transaction",
            "-d",
            TARGET,
            env=env,
            data=payload[32:],
        )
        after = self.snapshot(TARGET)
        check(before == after, "Restored schema data differs")
        print(
            "Protected bytes",
            len(sealed),
            "tables",
            len(after),
            "rows",
            sum(row[0] for row in after.values()),
            "backup seconds",
            round(saved - start, 3),
            "restore and compare seconds",
            round(perf_counter() - saved, 3),
            flush=True,
        )


@contextmanager
def isolated(folder):
    cluster = Cluster(folder)
    check(not cluster.path.exists(), "Existing data directory")
    pw = folder / "bootstrap.key"
    try:
        pw.write_text(cluster.admin + "\n", encoding="ascii")
        pg(
            "initdb",
            "-D",
            cluster.path,
            "-U",
            "postgres",
            "--auth=scram-sha-256",
            "--encoding=UTF8",
            "--locale=C",
            "--pwfile=" + str(pw),
            env=cluster.env,
        )
    finally:
        pw.unlink(missing_ok=True)
    options = f"-h {HOST} -p {cluster.port} -c max_connections=20 -c shared_buffers=32MB"
    try:
        pg(
            "pg_ctl",
            "-D",
            cluster.path,
            "-l",
            folder / "postgres.log",
            "-o",
            options,
            "-w",
            "-t",
            "40",
            "start",
            env=cluster.env,
        )
        cluster.provision()
        print("Separate loopback cluster migrated to 0014", flush=True)
        yield cluster
    finally:
        if (cluster.path / "postmaster.pid").exists():
            pg("pg_ctl", "-D", cluster.path, "-m", "fast", "-w", "stop", env=cluster.env)
