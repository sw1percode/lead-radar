import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from urllib.parse import urlsplit

from lead_radar.db import Connection
from lead_radar.exclusion import exclusion_reason
from lead_radar.profile import ExclusionRule


@dataclass(frozen=True)
class SignalRow:
    org_number: str
    company_name: str
    title: str
    url: str
    location: str | None
    company_url: str | None
    role_id: str | None
    role: str | None
    vacancies: int
    is_routine: bool


@dataclass(frozen=True)
class CompanyLead:
    org_number: str
    name: str
    city: str | None
    domain: str | None
    signals: tuple[SignalRow, ...]
    excluded_reason: str | None = None

    @property
    def routine_signal_count(self) -> int:
        return sum(s.is_routine for s in self.signals)

    @property
    def vacancies(self) -> int:
        return sum(s.vacancies for s in self.signals if s.is_routine)

    @property
    def roles(self) -> list[str]:
        return [role for role, _ in Counter(s.role or s.title for s in self.signals).most_common()]


def aggregate(signals: Iterable[SignalRow], exclusion_rules: Sequence[ExclusionRule]) -> list[CompanyLead]:
    """Group signals by org number, flag non-clients, and rank by routine roles, then vacancies."""
    by_org: dict[str, list[SignalRow]] = defaultdict(list)
    for signal in signals:
        by_org[signal.org_number].append(signal)
    leads = [_lead(org, rows, exclusion_rules) for org, rows in by_org.items()]
    return sorted(leads, key=lambda c: (-c.routine_signal_count, -c.vacancies, c.name))


# Applicant tracking systems host careers pages for many employers, so their domain names nobody.
_ATS_DOMAINS = frozenset(
    {
        "teamtailor.com",
        "varbi.com",
        "jobylon.com",
        "reachmee.com",
        "visma.com",
        "hr-manager.net",
        "workday.com",
    }
)


def domain_of(url: str | None) -> str | None:
    """The registrable domain of an employer URL, so `ledigajobb.acme.se` becomes `acme.se`."""
    if not url:
        return None
    host = urlsplit(url if "//" in url else f"//{url}").hostname
    if not host or "." not in host:
        return None
    # Two labels are enough for Swedish employers (.se, .com, .nu); co.uk-style suffixes are rare here.
    domain = ".".join(host.split(".")[-2:])
    return None if domain in _ATS_DOMAINS else domain


def name_key(name: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\b(ab|publ)\b|[^\w\s]", " ", name.lower())).strip()


def _lead(org_number: str, rows: list[SignalRow], rules: Sequence[ExclusionRule]) -> CompanyLead:
    return CompanyLead(
        org_number=org_number,
        name=_most_common(r.company_name for r in rows) or org_number,
        city=_most_common(r.location for r in rows),
        domain=_most_common(domain_of(r.company_url) for r in rows),
        signals=tuple(rows),
        excluded_reason=exclusion_reason(org_number, [r.company_name for r in rows], rules),
    )


def _most_common(values: Iterable[str | None]) -> str | None:
    counts = Counter(v for v in values if v)
    return counts.most_common(1)[0][0] if counts else None


_SELECT_SIGNALS = """
SELECT org_number, company_name, title, url, location, company_url, role_id, role, vacancies,
       coalesce(is_routine, false) AS is_routine
FROM signals
WHERE org_number IS NOT NULL AND coalesce(posted_at, collected_at) > now() - make_interval(days => $1)
"""

_UPSERT_COMPANY = """
INSERT INTO companies (name, name_key, country, domain, org_number, city, excluded_reason)
VALUES ($1, $2, 'SE', $3, $4, $5, $6)
ON CONFLICT (org_number) DO UPDATE
SET name = EXCLUDED.name, name_key = EXCLUDED.name_key, city = EXCLUDED.city,
    excluded_reason = EXCLUDED.excluded_reason,
    domain = coalesce(companies.domain, EXCLUDED.domain)
RETURNING id
"""


async def load_signals(conn: Connection, lookback_days: int) -> list[SignalRow]:
    return [SignalRow(**row) for row in await conn.fetch(_SELECT_SIGNALS, lookback_days)]


async def refresh_exclusions(conn: Connection, rules: Sequence[ExclusionRule]) -> None:
    """Re-flag every stored company from all its signals, not only those inside the lookback window."""
    rows = await conn.fetch(
        "SELECT org_number, array_agg(DISTINCT company_name) AS names FROM signals "
        "WHERE org_number IS NOT NULL GROUP BY org_number"
    )
    for row in rows:
        await conn.execute(
            "UPDATE companies SET excluded_reason = $2 "
            "WHERE org_number = $1 AND excluded_reason IS DISTINCT FROM $2",
            row["org_number"],
            exclusion_reason(row["org_number"], row["names"], rules),
        )


async def save_companies(conn: Connection, leads: Sequence[CompanyLead]) -> dict[str, int]:
    """Upsert companies (flagged excluded or not), link their signals and return ids by org number."""
    ids: dict[str, int] = {}
    async with conn.transaction():
        for lead in leads:
            company_id: int = await conn.fetchval(
                _UPSERT_COMPANY,
                lead.name,
                name_key(lead.name),
                lead.domain,
                lead.org_number,
                lead.city,
                lead.excluded_reason,
            )
            await conn.execute(
                "UPDATE signals SET company_id = $1 WHERE org_number = $2 AND company_id IS DISTINCT FROM $1",
                company_id,
                lead.org_number,
            )
            ids[lead.org_number] = company_id
    return ids
