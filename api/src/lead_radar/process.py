import asyncio
import logging
from collections import Counter
from decimal import Decimal

import asyncpg
import httpx2

from lead_radar.aggregate import CompanyLead, aggregate, load_signals, refresh_exclusions, save_companies
from lead_radar.db import Connection
from lead_radar.domain import LlmPurpose
from lead_radar.enrich import EXTRACTION_SYSTEM, SiteFacts, fetch_site, keep_company_contacts
from lead_radar.llm.base import LLMClient, LLMError
from lead_radar.llm.usage import recorded_complete
from lead_radar.profile import Profile
from lead_radar.roi import monthly_roi_usd
from lead_radar.scoring import SCORING_SYSTEM, LeadScore, input_hash, scoring_prompt, validated

logger = logging.getLogger(__name__)

# Leads are enriched and scored in parallel, each on its own pooled connection.
CONCURRENCY = 5


class Pipeline:
    def __init__(
        self,
        pool: asyncpg.Pool,
        http: httpx2.AsyncClient,
        llm: LLMClient,
        model: str,
        profile: Profile,
        budget_usd: Decimal,
        user_agent: str,
    ) -> None:
        self._pool = pool
        self._http = http
        self._llm = llm
        self._model = model
        self._profile = profile
        self._budget_usd = budget_usd
        self._user_agent = user_agent

    async def process(self, run_id: int, *, fetch_sites: bool = True) -> dict[str, int]:
        """Aggregate stored signals, then enrich and score the top clients.

        With `fetch_sites=False` only stored enrichments and cached scores are used, so a re-run costs no site
        fetches or extraction calls; a lead whose scoring input changed is still scored once. A lead without
        stored facts is scored without them, and again once a normal run adds them.
        """
        async with self._pool.acquire() as conn:
            signals = await load_signals(conn, self._profile.jobtech.lookback_days)
            leads = aggregate(signals, self._profile.exclusion_rules)
            company_ids = await save_companies(conn, leads)
            await refresh_exclusions(conn, self._profile.exclusion_rules)
        clients = [lead for lead in leads if lead.excluded_reason is None]
        counts: Counter[str] = Counter()
        semaphore = asyncio.Semaphore(CONCURRENCY)

        async def one(lead: CompanyLead) -> None:
            async with semaphore, self._pool.acquire() as conn:
                try:
                    await self._enrich_and_score(
                        conn, lead, company_ids[lead.org_number], run_id, counts, fetch_sites
                    )
                except LLMError as exc:
                    logger.warning("lead %s skipped: %s", lead.org_number, exc)
                    counts["skipped"] += 1

        await asyncio.gather(*(one(lead) for lead in clients[: self._profile.top_n]))
        async with self._pool.acquire() as conn:
            llm_calls: int = await conn.fetchval("SELECT count(*) FROM llm_calls WHERE run_id = $1", run_id)
        return {
            "routine_signals": len(signals),
            "companies_touched": len(clients),
            "excluded": len(leads) - len(clients),
            "enriched": counts["enriched"],
            "scored": counts["scored"],
            "skipped": counts["skipped"],
            "llm_calls": llm_calls,
        }

    async def _enrich_and_score(
        self,
        conn: Connection,
        lead: CompanyLead,
        company_id: int,
        run_id: int,
        counts: Counter[str],
        fetch_sites: bool,
    ) -> None:
        facts = await self._facts(conn, lead, company_id, run_id, counts, fetch_sites)
        prompt = scoring_prompt(lead, facts, roi := monthly_roi_usd(lead, self._profile), self._profile)
        key = input_hash(self._model, prompt)
        if await conn.fetchval(
            "SELECT 1 FROM scores WHERE company_id = $1 AND input_hash = $2", company_id, key
        ):
            return
        result = await recorded_complete(
            conn,
            self._llm,
            purpose=LlmPurpose.SCORING,
            run_id=run_id,
            budget_usd=self._budget_usd,
            system=SCORING_SYSTEM,
            prompt=prompt,
            schema=LeadScore,
        )
        score = validated(result.output, self._profile)
        await conn.execute(
            "INSERT INTO scores (company_id, input_hash, score, reasons, service, roi_monthly_usd,"
            " outreach_draft, model, run_id) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)",
            company_id,
            key,
            score.score,
            score.reasons,
            score.service,
            roi,
            score.outreach_draft,
            result.model,
            run_id,
        )
        counts["scored"] += 1

    async def _facts(
        self,
        conn: Connection,
        lead: CompanyLead,
        company_id: int,
        run_id: int,
        counts: Counter[str],
        fetch_sites: bool,
    ) -> SiteFacts | None:
        """Stored facts, or a fresh fetch and extraction. A missing or broken site is not an error."""
        stored = await conn.fetchval("SELECT facts FROM enrichments WHERE company_id = $1", company_id)
        if stored is not None:
            return SiteFacts.model_validate(stored)
        if lead.domain is None or not fetch_sites:
            return None
        site = await fetch_site(self._http, lead.domain, self._user_agent)
        if site is None:
            return None
        result = await recorded_complete(
            conn,
            self._llm,
            purpose=LlmPurpose.EXTRACTION,
            run_id=run_id,
            budget_usd=self._budget_usd,
            system=EXTRACTION_SYSTEM,
            prompt=f"Website {site.website}:\n\n{site.text}",
            schema=SiteFacts,
        )
        facts = result.output.model_copy(
            update={"public_contacts": keep_company_contacts(result.output.public_contacts)}
        )
        await conn.execute(
            "INSERT INTO enrichments (company_id, website, facts, pages_fetched, content_hash, run_id)"
            " VALUES ($1, $2, $3, $4, $5, $6)",
            company_id,
            site.website,
            facts.model_dump(),
            site.pages_fetched,
            site.content_hash,
            run_id,
        )
        counts["enriched"] += 1
        return facts
