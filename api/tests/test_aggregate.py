from dataclasses import replace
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

    leads = aggregate(signals, profile.exclusion_rules)

    assert [lead.name for lead in leads] == ["Nordfrakt AB", "Small AB"]
    assert leads[0].routine_signal_count == 2
    assert leads[0].domain == "nordfrakt.se"
    assert leads[0].city == "Göteborg"


def test_aggregate_ranks_by_vacancies_on_equal_roles(profile: Profile) -> None:
    leads = aggregate(
        [signal("5560000001", "One AB"), signal("5560000002", "Many AB", vacancies=4)],
        profile.exclusion_rules,
    )

    assert [lead.name for lead in leads] == ["Many AB", "One AB"]


@pytest.mark.parametrize(
    ("org", "name", "reason"),
    [
        ("2120000126", "Danderyds kommun", "Public sector: org number"),
        ("5560000003", "Region Skåne Service AB", "Public sector: region"),
        ("5566747449", "StudentConsulting Sweden AB (publ)", "Staffing or recruitment: consulting"),
        ("5560000004", "Releasy Customer Management AB", "Contact centre or BPO: customer management"),
        ("5560000005", "Transcom Worldwide AB", "Known non-client: transcom"),
        ("5560000006", "Foundever Sweden AB", "Known non-client: foundever"),
        ("5560000007", "Nordic Contact Center AB", "Contact centre or BPO: contact center"),
        ("5560000008", "Kompetens Bemanning i Väst AB", "Staffing or recruitment: bemann"),
    ],
)
def test_aggregate_flags_non_clients_with_a_reason(
    profile: Profile, org: str, name: str, reason: str
) -> None:
    [lead] = aggregate([signal(org, name)], profile.exclusion_rules)

    assert lead.excluded_reason == reason


def test_aggregate_keeps_clients_unflagged(profile: Profile) -> None:
    [lead] = aggregate([signal("5560000002", "Nordfrakt AB")], profile.exclusion_rules)

    assert lead.excluded_reason is None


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
    [lead] = aggregate([signal("5560000002", "Nordfrakt AB", vacancies=2)], profile.exclusion_rules)

    # 34,000 SEK x 0.50 x 2 vacancies x 1.3142 x 0.105 USD/SEK
    assert monthly_roi_usd(lead, profile) == Decimal("4691.69")


def test_roi_is_none_for_roles_without_salary(profile: Profile) -> None:
    [lead] = aggregate([signal("5560000002", "Nordfrakt AB", role_id="unknown")], profile.exclusion_rules)

    assert monthly_roi_usd(lead, profile) is None


def test_roi_counts_one_ad_at_most_max_vacancies_per_ad(profile: Profile) -> None:
    [lead] = aggregate([signal("5560000002", "Nordfrakt AB", vacancies=50)], profile.exclusion_rules)

    # 50 advertised vacancies count as max_vacancies_per_ad (5): 34,000 x 0.50 x 5 x 1.3142 x 0.105
    assert profile.roi_limits.max_vacancies_per_ad == 5
    assert monthly_roi_usd(lead, profile) == Decimal("11729.23")


def test_roi_counts_a_repeated_role_once(profile: Profile) -> None:
    ads = [signal("5560000002", "Nordfrakt AB", vacancies=2) for _ in range(3)]
    [lead] = aggregate(ads, profile.exclusion_rules)

    assert monthly_roi_usd(lead, profile) == Decimal("4691.69")  # as for a single ad of 2 vacancies


def test_roi_counts_distinct_roles_separately(profile: Profile) -> None:
    ads = [
        signal("5560000002", "Nordfrakt AB"),
        replace(signal("5560000002", "Nordfrakt AB"), title="Inköpare"),
    ]
    [lead] = aggregate(ads, profile.exclusion_rules)

    assert monthly_roi_usd(lead, profile) == Decimal("4691.69")  # two roles, one position each


def test_roi_stops_at_the_company_cap(profile: Profile) -> None:
    ads = [
        replace(signal("5560000002", "Nordfrakt AB", vacancies=5), title=f"Orderhandläggare {i}")
        for i in range(10)
    ]
    [lead] = aggregate(ads, profile.exclusion_rules)

    assert monthly_roi_usd(lead, profile) == Decimal(profile.roi_limits.company_cap_usd)


def test_short_exclusion_patterns_match_whole_words_only(profile: Profile) -> None:
    [radio] = aggregate([signal("5560000009", "Radio Nord AB")], profile.exclusion_rules)
    [oio] = aggregate([signal("5560000010", "OIO Sweden AB")], profile.exclusion_rules)

    assert radio.excluded_reason is None
    assert oio.excluded_reason == "Known non-client: oio"
