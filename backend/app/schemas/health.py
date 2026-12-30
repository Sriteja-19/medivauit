from typing import Literal

from pydantic import BaseModel

from app.core.config import Environment


class Root(BaseModel):
    application: str
    version: str
    status: Literal["running"] = "running"


class Health(BaseModel):
    status: Literal["healthy"] = "healthy"
    service: Literal["medivault-backend"] = "medivault-backend"
    version: str
    environment: Environment


class Readiness(BaseModel):
    status: Literal["ready", "unavailable"] = "ready"
    dependencies: dict[str, str]
