"""Turn a stored profile into the facts the rule engine reads.

Rules never see raw profile rows. Missing values stay missing (never 0 / False / a
default category), and an income *band* becomes a numeric range so that a limit inside
the band produces UNKNOWN rather than a guess.
"""
from dataclasses import dataclass
from datetime import date
from typing import Any

from app.core import vocab


@dataclass(frozen=True)
class Range:
    lo: float
    hi: float  # inclusive upper bound; float("inf") for open-ended

    @property
    def exact(self) -> bool:
        return self.lo == self.hi


MISSING = object()  # sentinel: value not provided


def income_band_range(band: str) -> Range | None:
    if band not in vocab.INCOME_BANDS:
        return None
    lo_s, hi_s = band.split("_")
    lo = float(lo_s)
    hi = float("inf") if hi_s == "PLUS" else float(hi_s) - 1  # band upper bound is exclusive
    return Range(lo, hi)


def age_on(dob: date, today: date) -> int:
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


# field -> (kind, label). kind: "number" (may be Range) or "code"
FIELDS: dict[str, tuple[str, str]] = {
    "age_years": ("number", "age"),
    "annual_family_income": ("number", "annual family income"),
    "state_code": ("code", "state"),
    "district_code": ("code", "district"),
    "location_type": ("code", "area type (rural/urban)"),
    "occupation_code": ("code", "occupation"),
    "education_level": ("code", "education level"),
    "social_category": ("code", "social category"),
    "disability_status": ("code", "disability status"),
    "gender": ("code", "gender"),
    "landholding_band": ("code", "landholding"),
    "farmer_type": ("code", "farmer type"),
}

# Which profile input the user should fill to resolve a missing fact.
PROFILE_FIELD_FOR = {"age_years": "date_of_birth", "annual_family_income": "annual_family_income_band"}


def build_facts(profile: dict[str, Any], today: date) -> dict[str, Any]:
    facts: dict[str, Any] = {}
    dob = profile.get("date_of_birth")
    if isinstance(dob, str) and dob:
        dob = date.fromisoformat(dob)
    facts["age_years"] = age_on(dob, today) if isinstance(dob, date) else MISSING

    exact_income = profile.get("annual_family_income")
    if isinstance(exact_income, (int, float)) and not isinstance(exact_income, bool) and exact_income >= 0:
        facts["annual_family_income"] = float(exact_income)
    else:
        rng = income_band_range(profile.get("annual_family_income_band") or "")
        facts["annual_family_income"] = rng if rng else MISSING

    for field, (kind, _) in FIELDS.items():
        if kind == "code":
            value = profile.get(field)
            facts[field] = MISSING if value in vocab.MISSING_VALUES else value
    return facts
