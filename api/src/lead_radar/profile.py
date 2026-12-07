from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class ProfileError(Exception):
    pass


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class OccupationGroup(_Frozen):
    id: str
    label: str
    monthly_salary_sek: int = Field(gt=0)
    automation_share: float = Field(gt=0, le=1)


class RoiLimits(_Frozen):
    max_vacancies_per_ad: int = Field(gt=0)
    company_cap_usd: int = Field(gt=0)


class ExclusionRule(_Frozen):
    reason: str
    name_patterns: list[str] = Field(min_length=1)


class JobTechProfile(_Frozen):
    lookback_days: int = Field(gt=0)
    max_ads: int = Field(gt=0, le=2000)  # the JobSearch offset cap
    occupation_groups: list[OccupationGroup] = Field(min_length=1)


class Profile(_Frozen):
    agency: str
    pitch: str
    services: list[str] = Field(min_length=1)
    hot_threshold: int = Field(ge=0, le=100)
    top_n: int = Field(gt=0)
    employer_cost_factor: float = Field(ge=1)
    sek_to_usd: float = Field(gt=0)
    roi_limits: RoiLimits
    exclusion_rules: list[ExclusionRule]
    jobtech: JobTechProfile

    def occupation_group(self, group_id: str | None) -> OccupationGroup | None:
        return next((g for g in self.jobtech.occupation_groups if g.id == group_id), None)


def load_profile(path: Path) -> Profile:
    try:
        return Profile.model_validate(yaml.safe_load(path.read_text()))
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise ProfileError(f"{path}: {exc}") from exc
