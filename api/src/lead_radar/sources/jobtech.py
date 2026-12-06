import logging
from collections.abc import Sequence
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from lead_radar.domain import Source
from lead_radar.sources.base import RawPosting, SourceError
from lead_radar.sources.http import SourceClient, SourceHttpError

logger = logging.getLogger(__name__)

SEARCH_URL = "https://jobsearch.api.jobtechdev.se/search"
PAGE_SIZE = 100
# No limit is documented for JobSearch; this is the polite default from docs/sources/jobtech.md.
MIN_INTERVAL_S = 2.0
# Ad timestamps are Swedish local time without an offset.
_TZ = ZoneInfo("Europe/Stockholm")


class JobTechConnector:
    source = Source.JOBTECH

    def __init__(self, occupation_groups: Sequence[str], max_ads: int) -> None:
        self._occupation_groups = occupation_groups
        self._max_ads = max_ads

    async def fetch(self, client: SourceClient, since: datetime) -> list[RawPosting]:
        query: list[tuple[str, str | int]] = [
            ("occupation-group", group) for group in self._occupation_groups
        ]
        query += [
            ("published-after", since.astimezone(_TZ).strftime("%Y-%m-%dT%H:%M:%S")),
            ("sort", "pubdate-desc"),
            ("limit", PAGE_SIZE),
        ]
        postings: list[RawPosting] = []
        for offset in range(0, self._max_ads, PAGE_SIZE):
            hits = await self._search(client, [*query, ("offset", offset)])
            postings += [posting for hit in hits if (posting := parse_hit(hit)) is not None]
            if len(hits) < PAGE_SIZE:
                break
        return postings[: self._max_ads]

    async def _search(self, client: SourceClient, query: list[tuple[str, str | int]]) -> list[dict[str, Any]]:
        try:
            body = (await client.get(SEARCH_URL, query)).json()
        except (SourceHttpError, ValueError) as exc:
            raise SourceError(f"jobtech search failed: {exc}") from exc
        hits = body.get("hits") if isinstance(body, dict) else None
        if not isinstance(hits, list):
            raise SourceError("jobtech search: response has no hits list")
        return hits


def parse_hit(hit: dict[str, Any]) -> RawPosting | None:
    """Map one ad through an allowlist. Contacts (application_contacts, emails, phones) are never read.

    Ads without an org number are sole traders, whose number would be a personal id, so they are skipped.
    """
    try:
        employer = hit["employer"]
        org_number = _digits(employer.get("organization_number"))
        if org_number is None or len(org_number) != 10:
            return None
        address = hit.get("workplace_address") or {}
        group = hit.get("occupation_group") or {}
        published = hit.get("publication_date")
        return RawPosting(
            source=Source.JOBTECH,
            external_id=str(hit["id"]),
            company_name=employer["name"].strip(),
            title=hit["headline"].strip(),
            url=hit["webpage_url"],
            country="SE",
            location=address.get("municipality"),
            posted_at=datetime.fromisoformat(published).replace(tzinfo=_TZ) if published else None,
            is_routine=True,  # the query asks for routine occupation groups only
            org_number=org_number,
            company_url=employer.get("url") or None,
            role_id=group.get("concept_id"),
            role=group.get("label"),
            vacancies=max(hit.get("number_of_vacancies") or 1, 1),
        )
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        logger.warning("jobtech ad %s skipped: %s", hit.get("id"), exc)
        return None


def _digits(value: object) -> str | None:
    return "".join(ch for ch in value if ch.isdigit()) if isinstance(value, str) else None
