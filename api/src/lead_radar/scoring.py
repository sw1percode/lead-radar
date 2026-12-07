import hashlib
from decimal import Decimal

from pydantic import BaseModel, Field

from lead_radar.aggregate import CompanyLead
from lead_radar.enrich import SiteFacts
from lead_radar.llm.base import LLMOutputError
from lead_radar.profile import Profile

SCORING_SYSTEM = (
    "You qualify B2B leads for an automation agency. A company hiring for routine office roles pays people "
    "for work software could take over. Use only the facts given; never invent numbers, names or claims "
    "about the company. Write the email to the company, not to a named person. Companies whose own business "
    "is staffing, recruiting, contact centres or BPO hire for their clients' work, not their own: they are "
    "not buyers, so score them 10 or lower and say so in the reasons."
)


class LeadScore(BaseModel):
    score: int = Field(description="0-100: how likely the company buys automation from the agency soon")
    reasons: list[str] = Field(description="Two or three short reasons, each grounded in the facts given")
    service: str = Field(description="Exactly one of the agency services listed in the prompt")
    outreach_draft: str = Field(
        description="First email in English, three or four sentences, mentions the open roles, "
        "no invented facts"
    )


def scoring_prompt(
    lead: CompanyLead, facts: SiteFacts | None, roi_usd: Decimal | None, profile: Profile
) -> str:
    roles = ", ".join(lead.roles)
    lines = [
        f"Agency: {profile.agency}. {profile.pitch}",
        f"Agency services (pick one): {'; '.join(profile.services)}",
        "",
        f"Company: {lead.name} (Sweden{', ' + lead.city if lead.city else ''})",
        f"Website: {lead.domain or 'unknown'}",
        f"Routine job ads in the last {profile.jobtech.lookback_days} days: "
        f"{lead.routine_signal_count}, vacancies: {lead.vacancies}",
        f"Roles: {roles}",
        f"Ad titles: {'; '.join(sorted({s.title for s in lead.signals})[:8])}",
    ]
    if roi_usd is not None:
        lines.append(f"Estimated automatable payroll (our estimate, not a quote): ${roi_usd}/month")
    if facts is not None:
        lines += [f"Industry: {facts.industry or 'unknown'}", f"About: {facts.summary or 'unknown'}"]
    return "\n".join(lines)


def input_hash(model: str, prompt: str) -> str:
    return hashlib.sha256(f"{model}\n{prompt}".encode()).hexdigest()


def validated(score: LeadScore, profile: Profile) -> LeadScore:
    """Structured output fixes the shape, not the values, so ranges and the service are checked here."""
    service = next((s for s in profile.services if s.lower() == score.service.strip().lower()), None)
    if service is None:
        raise LLMOutputError(f"unknown service {score.service!r}")
    reasons = [r.strip() for r in score.reasons if r.strip()][:3]
    if not reasons or not score.outreach_draft.strip():
        raise LLMOutputError("empty reasons or outreach draft")
    return LeadScore(
        score=min(max(score.score, 0), 100),
        reasons=reasons,
        service=service,
        outreach_draft=score.outreach_draft.strip(),
    )
