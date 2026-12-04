import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Response, status
from pydantic import BaseModel

from lead_radar import db
from lead_radar.config import Settings, get_settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    # Reading settings here fails the container at startup instead of on the first request.
    settings = get_settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    yield


app = FastAPI(title="Lead Radar API", lifespan=lifespan)


class Health(BaseModel):
    database: Literal["ok", "unavailable"]


@app.get("/health")
async def health(response: Response, settings: Annotated[Settings, Depends(get_settings)]) -> Health:
    try:
        await db.ping(settings.database_url.get_secret_value())
    except db.DatabaseUnavailableError as exc:
        logger.warning("database unavailable: %s", exc)
        # Docker healthchecks and uptime monitors read only the status code, so the body alone is not enough.
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return Health(database="unavailable")
    return Health(database="ok")
