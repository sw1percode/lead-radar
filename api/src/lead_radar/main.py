import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Response, status
from pydantic import BaseModel

from lead_radar import db
from lead_radar.api import AppState, router
from lead_radar.config import Settings, configure_logging, get_settings
from lead_radar.llm import ClaudeClient
from lead_radar.process import Pipeline
from lead_radar.profile import load_profile
from lead_radar.sources.http import http_client

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    # Reading settings and the profile here fails the container at startup instead of on the first request.
    settings = get_settings()
    configure_logging(settings)
    profile = load_profile(settings.profile_path)
    api_key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else ""
    llm = ClaudeClient(api_key, settings.anthropic_model)
    pool = await db.create_pool(settings.database_url.get_secret_value())
    async with pool, http_client(settings.http_user_agent) as http:
        pipeline = Pipeline(
            pool, http, llm, profile, settings.llm_monthly_budget_usd, settings.http_user_agent
        )
        app.state.lead_radar = AppState(pool=pool, http=http, profile=profile, pipeline=pipeline)
        yield


app = FastAPI(title="Lead Radar API", lifespan=lifespan)
app.include_router(router)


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
