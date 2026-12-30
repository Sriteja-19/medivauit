from http import HTTPStatus

from fastapi import Request
from fastapi.responses import JSONResponse


def error_response(request: Request, status: int, headers: dict | None = None) -> JSONResponse:
    known = HTTPStatus(status) if status in HTTPStatus else HTTPStatus.INTERNAL_SERVER_ERROR
    return JSONResponse(
        {
            "error": {
                "code": known.name.lower(),
                "message": known.phrase,
                "request_id": request.state.request_id,
            }
        },
        status_code=status,
        headers=headers,
    )
