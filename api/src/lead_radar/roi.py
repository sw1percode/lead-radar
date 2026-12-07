import re
from decimal import Decimal

from lead_radar.aggregate import CompanyLead
from lead_radar.profile import Profile


def monthly_roi_usd(lead: CompanyLead, profile: Profile) -> Decimal | None:
    """Estimated monthly payroll cost of the automatable share of the advertised roles, in USD.

    A role is counted once however many ads repeat it (the largest vacancy count wins). One ad cannot
    claim more than `max_vacancies_per_ad` positions, and the company total stops at `company_cap_usd`:
    bulk-hiring ads (contact centres) otherwise report dozens of positions for a handful of ads.
    None when no advertised role has a salary in the profile.
    """
    limits = profile.roi_limits
    positions: dict[tuple[str, str], int] = {}
    for signal in lead.signals:
        if not signal.is_routine or profile.occupation_group(signal.role_id) is None:
            continue
        key = (signal.role_id or "", _title_key(signal.title))
        positions[key] = max(positions.get(key, 0), min(signal.vacancies, limits.max_vacancies_per_ad))
    salary_sek = 0.0
    for (role_id, _), count in positions.items():
        if group := profile.occupation_group(role_id):
            salary_sek += group.monthly_salary_sek * group.automation_share * count
    if salary_sek == 0:
        return None
    usd = min(salary_sek * profile.employer_cost_factor * profile.sek_to_usd, limits.company_cap_usd)
    return Decimal(str(round(usd, 2)))


def _title_key(title: str) -> str:
    return re.sub(r"\W+", " ", title.lower()).strip()
