from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.health import router as health_router
from api.platform import get_platform_client
from api.platform import router as platform_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    # Fails startup on an invalid PLATFORM_BASE_URL instead of the first request.
    get_platform_client()
    yield


app = FastAPI(title="Banking API", version="0.1.0", lifespan=lifespan)
app.include_router(health_router)
app.include_router(platform_router)
