from decimal import Decimal

from lead_radar.aggregate import CompanyLead
from lead_radar.profile import Profile


def monthly_roi_usd(lead: CompanyLead, profile: Profile) -> Decimal | None:
    """Monthly payroll cost of the automatable share of the advertised roles, in USD. An estimate.

    None when no advertised role has a salary in the profile.
    """
    salary_sek = 0.0
    for signal in lead.signals:
        group = profile.occupation_group(signal.role_id)
        if signal.is_routine and group is not None:
            salary_sek += group.monthly_salary_sek * group.automation_share * signal.vacancies
    if salary_sek == 0:
        return None
    usd = salary_sek * profile.employer_cost_factor * profile.sek_to_usd
    return Decimal(str(round(usd, 2)))
