import logging
import os
from typing import Annotated, Literal

from corporate_ai_sdk import PlatformClient, PlatformError
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

DEFAULT_PLATFORM_BASE_URL = "http://127.0.0.1:8001"

logger = logging.getLogger(__name__)

router = APIRouter(tags=["platform"])


class PlatformHealthResponse(BaseModel):
    status: Literal["ok", "unavailable"]


def get_platform_client() -> PlatformClient:
    return PlatformClient(
        os.environ.get("PLATFORM_BASE_URL", DEFAULT_PLATFORM_BASE_URL)
    )


@router.get(
    "/platform/health",
    response_model=PlatformHealthResponse,
    responses={503: {"model": PlatformHealthResponse}},
)
def get_platform_health(
    response: Response,
    platform: Annotated[PlatformClient, Depends(get_platform_client)],
) -> PlatformHealthResponse:
    try:
        platform.health()
    except PlatformError as error:
        logger.warning("Platform health check failed: %s", error)
        response.status_code = 503
        return PlatformHealthResponse(status="unavailable")
    return PlatformHealthResponse(status="ok")
