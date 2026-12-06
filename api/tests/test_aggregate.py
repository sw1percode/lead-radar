from decimal import Decimal
from pathlib import Path

import pytest

from lead_radar.aggregate import SignalRow, aggregate, domain_of
from lead_radar.profile import Profile, load_profile
from lead_radar.roi import monthly_roi_usd

PROFILE_PATH = Path(__file__).parents[2] / "profiles" / "robomate.yaml"
ORDER_ASSISTANT = "iWcY_mko_rq2"  # 34,000 SEK x 0.50 in the profile


@pytest.fixture
def profile() -> Profile:
    return load_profile(PROFILE_PATH)


def signal(org: str, name: str, *, vacancies: int = 1, role_id: str | None = ORDER_ASSISTANT) -> SignalRow:
    return SignalRow(
        org_number=org,
        company_name=name,
        title="Orderhandläggare",
        url=f"https://arbetsformedlingen.se/platsbanken/annonser/{org}-{vacancies}",
        location="Göteborg",
        company_url="https://www.nordfrakt.se/jobb",
        role_id=role_id,
        role="Purchasing or order assistant",
        vacancies=vacancies,
        is_routine=True,
    )


def test_aggregate_groups_by_org_number_and_ranks_by_routine_roles(profile: Profile) -> None:
    signals = [
        signal("5560000001", "Small AB", vacancies=5),
        signal("5560000002", "Nordfrakt AB"),
        signal("5560000002", "Nordfrakt AB"),
    ]

    leads = aggregate(signals, profile.exclude_name_patterns)

    assert [lead.name for lead in leads] == ["Nordfrakt AB", "Small AB"]
    assert leads[0].routine_signal_count == 2
    assert leads[0].domain == "nordfrakt.se"
    assert leads[0].city == "Göteborg"


def test_aggregate_ranks_by_vacancies_on_equal_roles(profile: Profile) -> None:
    leads = aggregate(
        [signal("5560000001", "One AB"), signal("5560000002", "Many AB", vacancies=4)],
        profile.exclude_name_patterns,
    )

    assert [lead.name for lead in leads] == ["Many AB", "One AB"]


@pytest.mark.parametrize(
    ("org", "name"),
    [
        ("2120000126", "Danderyds kommun"),  # public-sector org number
        ("5560000003", "Region Skåne Service AB"),
        ("5566747449", "StudentConsulting Sweden AB (publ)"),  # staffing agency
    ],
)
def test_aggregate_drops_non_buyers(profile: Profile, org: str, name: str) -> None:
    assert aggregate([signal(org, name)], profile.exclude_name_patterns) == []


@pytest.mark.parametrize(
    ("url", "domain"),
    [
        ("https://www.Acme.se/jobs", "acme.se"),
        ("acme.se", "acme.se"),
        ("https://ledigajobb.acme.se", "acme.se"),
        ("https://acme.teamtailor.com", None),
        ("", None),
        ("localhost", None),
    ],
)
def test_domain_of(url: str, domain: str | None) -> None:
    assert domain_of(url) == domain


def test_roi_is_salary_times_employer_cost_times_automation_share(profile: Profile) -> None:
    [lead] = aggregate([signal("5560000002", "Nordfrakt AB", vacancies=2)], profile.exclude_name_patterns)

    # 34,000 SEK x 0.50 x 2 vacancies x 1.3142 x 0.105 USD/SEK
    assert monthly_roi_usd(lead, profile) == Decimal("4691.69")


def test_roi_is_none_for_roles_without_salary(profile: Profile) -> None:
    [lead] = aggregate(
        [signal("5560000002", "Nordfrakt AB", role_id="unknown")], profile.exclude_name_patterns
    )

    assert monthly_roi_usd(lead, profile) is None
