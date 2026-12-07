from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, JsonValue

# Each StrEnum mirrors a CHECK constraint in migrations/0001_initial.sql; tests keep the two in sync.


class Source(StrEnum):
    DOU = "dou"
    JOBTECH = "jobtech"
    WORK_UA = "work_ua"
    ROBOTA_UA = "robota_ua"


class RunKind(StrEnum):
    COLLECT = "collect"
    PROCESS = "process"


class RunStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class LlmPurpose(StrEnum):
    EXTRACTION = "extraction"
    SCORING = "scoring"
    OUTREACH = "outreach"


class Verdict(StrEnum):
    TAKE = "take"
    NOT_OURS = "not_ours"


class FeedbackChannel(StrEnum):
    TELEGRAM = "telegram"
    AIRTABLE = "airtable"
    DASHBOARD = "dashboard"


Country = Annotated[str, Field(pattern=r"^[A-Z]{2}$")]


class DomainModel(BaseModel):
    model_config = ConfigDict(frozen=True)


class Run(DomainModel):
    id: int
    kind: RunKind
    idempotency_key: str
    status: RunStatus
    stats: dict[str, int]
    error: str | None
    started_at: datetime
    finished_at: datetime | None


class Company(DomainModel):
    id: int
    name: str
    name_key: str
    country: Country
    domain: str | None
    org_number: str | None
    city: str | None
    excluded_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class Signal(DomainModel):
    id: int
    source: Source
    external_id: str
    company_name: str
    company_id: int | None
    title: str
    url: str
    country: Country
    location: str | None
    posted_at: datetime | None
    is_routine: bool | None  # None until the stage 4 rules filter has classified the signal
    org_number: str | None
    company_url: str | None
    role_id: str | None
    role: str | None
    vacancies: int = Field(gt=0)
    run_id: int
    collected_at: datetime


class Enrichment(DomainModel):
    company_id: int
    website: str
    facts: dict[str, JsonValue]
    pages_fetched: int = Field(ge=0)
    content_hash: str
    run_id: int
    fetched_at: datetime


class Score(DomainModel):
    id: int
    company_id: int
    input_hash: str
    score: int = Field(ge=0, le=100)
    reasons: list[str]
    service: str
    roi_monthly_usd: Decimal | None = Field(ge=0)
    outreach_draft: str | None
    model: str
    run_id: int
    created_at: datetime


class LlmCall(DomainModel):
    id: int
    purpose: LlmPurpose
    model: str
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    cost_usd: Decimal = Field(ge=0)
    run_id: int
    created_at: datetime


class Feedback(DomainModel):
    id: int
    company_id: int
    verdict: Verdict
    channel: FeedbackChannel
    external_id: str
    created_at: datetime
