"""Provision and verify the dedicated Windows development database locally."""

import argparse
import os
import secrets
import subprocess
from getpass import getpass
from pathlib import Path

PSQL = Path(r"C:\Program Files\PostgreSQL\18\bin\psql.exe")
APP = "medivault_app"
DB = "medivault_dev"
LOG = Path(__file__).resolve().parents[1] / "private" / "pg-check.log"


def report(message):
    print(message, flush=True)
    with LOG.open("a", encoding="utf-8") as stream:
        print(message, file=stream)


def query(user, password, database, sql, *, denial=None, interactive=False):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PG")}
    env.update(PGPASSWORD=password, PGCONNECT_TIMEOUT="5", LC_MESSAGES="C")
    result = subprocess.run(
        [
            PSQL,
            "-X",
            "-w",
            "-qAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-v",
            "VERBOSITY=verbose",
            "-h",
            "127.0.0.1",
            "-p",
            "5432",
            "-U",
            user,
            "-d",
            database,
            "-c",
            sql,
        ],
        check=False,
        env=env,
        capture_output=not interactive,
        text=True,
        errors="replace",
        timeout=None if interactive else 30,
    )
    if denial:
        return result.returncode != 0 and denial in result.stderr
    if result.returncode:
        raise RuntimeError(f"Connection or query failed for {user} on {database}")
    return (result.stdout or "").strip()


def provision():
    admin = getpass("Local postgres administrator password: ")
    if not admin:
        raise RuntimeError("No administrator password supplied")

    def run(sql, database="postgres", **kwargs):
        return query("postgres", admin, database, sql, **kwargs)

    role = run("SELECT rolcanlogin FROM pg_roles WHERE rolname='medivault_app'")
    owner = run(
        "SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname='medivault_dev'"
    )
    if role == "f":
        raise RuntimeError("Existing role has LOGIN disabled. Left unchanged.")
    if not role:
        run(
            "CREATE ROLE medivault_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            "NOINHERIT NOREPLICATION NOBYPASSRLS"
        )
        report("Created restricted role. Choose a new, unique app password twice.")
        run(r"\password medivault_app", interactive=True)
        if (
            run(
                "SELECT rolpassword LIKE 'SCRAM-SHA-256$%' FROM pg_authid "
                "WHERE rolname='medivault_app'"
            )
            != "t"
        ):
            raise RuntimeError("Password setup incomplete. Role remains disabled.")
        run("ALTER ROLE medivault_app LOGIN")
    if not owner:
        run("CREATE DATABASE medivault_dev OWNER postgres TEMPLATE template0")
        run(
            "BEGIN; REVOKE ALL ON DATABASE medivault_dev FROM PUBLIC; "
            "REVOKE ALL ON SCHEMA public FROM PUBLIC; "
            "CREATE SCHEMA medivault AUTHORIZATION postgres; "
            "GRANT CONNECT ON DATABASE medivault_dev TO medivault_app; "
            "GRANT USAGE ON SCHEMA medivault TO medivault_app; COMMIT;",
            DB,
        )
        report("Created development database and granted CONNECT and schema USAGE.")
    else:
        report("Existing database left unchanged.")


def verify():
    password = getpass("Enter medivault_app password for verification: ")
    if not password:
        raise RuntimeError("No application password supplied")

    def run(sql, **kwargs):
        return query(APP, password, DB, sql, **kwargs)

    if (
        run("SELECT session_user, current_user, current_database()")
        != f"{APP}|{APP}|{DB}"
    ):
        raise RuntimeError("Unexpected session identity")
    report("PASS correct application credentials and session identity")
    rejected = query(
        APP,
        secrets.token_urlsafe(32),
        DB,
        "SELECT 1",
        denial="password authentication failed",
    )
    safe, restricted = run("""
        SELECT NOT rolsuper,
          NOT (rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)
          AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member=r.oid)
          AND NOT EXISTS (SELECT FROM pg_database WHERE datdba=r.oid)
          AND NOT has_database_privilege(current_database(),'CREATE,TEMP')
          AND NOT EXISTS (SELECT FROM pg_namespace WHERE nspowner=r.oid
                          OR has_schema_privilege(oid,'CREATE'))
          AND EXISTS (SELECT FROM pg_namespace WHERE nspname='medivault'
                      AND has_schema_privilege(oid,'USAGE'))
          AND NOT EXISTS (SELECT FROM pg_class WHERE relowner=r.oid)
        FROM pg_roles r WHERE rolname=current_user
    """).split("|")
    denied = run("BEGIN; CREATE SCHEMA mv_denial_probe; ROLLBACK;", denial="42501")
    checks = [
        (rejected, "incorrect application password rejected"),
        (safe == "t", "application role is not a superuser"),
        (
            restricted == "t" and denied,
            "restricted privileges and denied schema creation",
        ),
    ]
    for passed, label in checks:
        report(("PASS " if passed else "UNVERIFIED ") + label)
    if not all(passed for passed, _ in checks):
        raise RuntimeError("One or more checks remain open")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provision", action="store_true", help="Create missing local objects"
    )
    args = parser.parse_args()
    LOG.parent.mkdir(exist_ok=True)
    LOG.write_text("", encoding="utf-8")
    try:
        if args.provision:
            provision()
        verify()
        report("All four checks passed.")
    except (
        RuntimeError,
        OSError,
        subprocess.TimeoutExpired,
        KeyboardInterrupt,
        EOFError,
    ) as error:
        report(
            str(error)
            if isinstance(error, RuntimeError)
            else "Check interrupted or unavailable"
        )
        raise SystemExit(1) from None
