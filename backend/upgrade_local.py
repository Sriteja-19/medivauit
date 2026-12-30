"""Forward-only migration on the two previously configured local databases."""

import secrets
from getpass import getpass

from app.modules.mock_otp import KEY
from setup_database import migrate


def upgrade():
    KEY.parent.mkdir(exist_ok=True)
    log = KEY.parent / "phase03.log"
    with log.open("w", encoding="utf8") as out:
        try:
            password = getpass("Local postgres administrator password (not saved): ")
            if not password:
                raise ValueError("Password required")
            for test in (True, False):
                migrate(password, test, False)
                print("Test upgraded" if test else "Development upgraded", file=out, flush=True)
            if not KEY.exists():
                with KEY.open("xb") as key:
                    key.write(secrets.token_bytes(32))
            print("Mock key configured", file=out)
        except Exception as exc:
            print("Stopped:", type(exc).__name__, file=out)
            raise SystemExit(1) from None


if __name__ == "__main__":
    upgrade()
