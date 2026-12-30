"""Run a serial browser flow inside a disposable outer transaction on local test data."""

from threading import Lock, Thread
from time import sleep
from uuid import UUID

import uvicorn
from sqlalchemy import text

from app.core.config import Settings
from app.database import transaction
from app.main import create_app
from app.modules.auth import Auth
from app.modules.mock_otp import code_for
from app.modules.staff import review


def run():
    app = create_app(Settings(_env_file=".env.test", app_env="test"))
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=8000, log_level="warning", access_log=False)
    )
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        sleep(0.1)
    if not server.started:
        raise RuntimeError("Test API could not start")
    engine = app.state.engine
    with engine.connect() as conn:
        tx = conn.begin()
        try:
            identity = conn.execute(text("SELECT current_database(), current_user")).one()
            if identity != ("medivault_test", "medivault_test_app"):
                raise RuntimeError("Unexpected test database")
            conn.info["fixture_lock"] = Lock()
            app.state.engine = conn
            print("ready", flush=True)
            while True:
                line = input()
                if line == "stop":
                    break
                if line.startswith("operator "):
                    _, member, factor = line.split()
                    app.state.settings = app.state.settings.model_copy(
                        update={
                            "operator_member": UUID(member),
                            "operator_factor": UUID(factor),
                        }
                    )
                    print("configured", flush=True)
                    continue
                if line.startswith("review "):
                    _, member, factor = line.split()
                    with transaction(conn) as db:
                        review(Auth(db, "test"), UUID(member), UUID(factor), True)
                    print("reviewed", flush=True)
                    continue
                print(code_for(UUID(line), "test"), flush=True)
        finally:
            app.state.engine = engine
            tx.rollback()
            server.should_exit = True
            thread.join(5)


if __name__ == "__main__":
    run()
