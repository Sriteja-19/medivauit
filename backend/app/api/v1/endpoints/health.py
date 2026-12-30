from fastapi import APIRouter, Request, Response

from app.database import available
from app.schemas.health import Health, Readiness

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health(request: Request) -> Health:
    settings = request.app.state.settings
    return Health(version=settings.app_version, environment=settings.app_env)


@router.get("/ready", responses={503: {"model": Readiness}})
def ready(request: Request, response: Response) -> Readiness:
    response.headers["Cache-Control"] = "no-store"
    if available(request.app.state.engine):
        return Readiness(dependencies={"database": "ready"})
    response.status_code = 503
    return Readiness(status="unavailable", dependencies={"database": "unavailable"})
