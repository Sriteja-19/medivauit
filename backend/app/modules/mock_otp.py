"""Synthetic local delivery. Never expose this command through the API."""

import hmac
from pathlib import Path
from uuid import UUID

KEY = Path(__file__).resolve().parents[3] / "private" / "mock-otp.key"


def code_for(challenge: UUID, environment: str) -> str:
    if environment not in {"development", "test"}:
        raise RuntimeError("Development OTP unavailable")
    key = KEY.read_bytes()
    if len(key) != 32:
        raise OSError("Invalid development key")
    value = hmac.digest(key, environment.encode() + challenge.bytes, "sha256")
    return f"{int.from_bytes(value, 'big') % 1_000_000:06d}"


if __name__ == "__main__":
    from app.core.config import Settings

    print("DEVELOPMENT MOCK ONLY")
    print(code_for(UUID(input("Challenge UUID: ")), Settings().app_env))
