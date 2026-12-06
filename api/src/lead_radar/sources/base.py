from datetime import datetime
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from lead_radar.domain import Country, Source
from lead_radar.sources.http import SourceClient


class SourceError(Exception):
    """A source failed in a way retries cannot fix; the run records it and moves on to the next source."""


class RawPosting(BaseModel):
    """The only posting fields that leave a connector. Recruiter names and contacts are never mapped."""

    model_config = ConfigDict(frozen=True)

    source: Source
    external_id: str
    company_name: str
    title: str
    url: str
    country: Country
    location: str | None = None
    posted_at: datetime | None = None
    is_routine: bool | None = None
    org_number: str | None = None
    company_url: str | None = None
    role_id: str | None = None
    role: str | None = None
    vacancies: int = Field(default=1, gt=0)


class Connector(Protocol):
    source: Source

    async def fetch(self, client: SourceClient, since: datetime) -> list[RawPosting]:
        """Postings published after `since`, oldest pages last; never raises for one bad item."""
        ...
