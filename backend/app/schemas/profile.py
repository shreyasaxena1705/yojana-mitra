from datetime import date

from pydantic import BaseModel, Field, field_validator

from app.core import vocab


def _in(domain: dict, v, name: str, allow_none: bool = True):
    if v is None and allow_none:
        return None
    if v not in domain:
        raise ValueError(f"Unknown {name} value.")
    return v


class ProfileIn(BaseModel):
    """Backend validation is authoritative (spec §4). Missing values stay missing."""
    full_name: str = Field(min_length=2, max_length=120)
    date_of_birth: date | None = None
    gender: str = "NOT_PROVIDED"
    state_code: str | None = None
    district_code: str | None = Field(default=None, max_length=16, pattern=r"^[A-Z0-9_]+$")
    location_type: str = "UNKNOWN"
    occupation_code: str | None = None
    education_level: str | None = None
    annual_family_income_band: str | None = None
    annual_family_income: int | None = Field(default=None, ge=0, le=10_000_000_000)
    social_category: str = "NOT_PROVIDED"
    disability_status: str = "NOT_PROVIDED"
    landholding_band: str | None = None
    farmer_type: str | None = None
    consent_for_matching: bool

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Please enter your full name.")
        return v

    @field_validator("date_of_birth")
    @classmethod
    def _dob(cls, v: date | None) -> date | None:
        if v is None:
            return v
        if v > date.today():
            raise ValueError("Date cannot be in the future.")
        if v.year < 1900:
            raise ValueError("Please enter a valid date of birth.")
        return v

    @field_validator("gender")
    @classmethod
    def _g(cls, v): return _in(vocab.GENDERS, v, "gender", False)

    @field_validator("state_code")
    @classmethod
    def _s(cls, v): return _in(vocab.STATES, v, "state")

    @field_validator("location_type")
    @classmethod
    def _l(cls, v): return _in(vocab.LOCATION_TYPES, v, "location type", False)

    @field_validator("occupation_code")
    @classmethod
    def _o(cls, v): return _in(vocab.OCCUPATIONS, v, "occupation")

    @field_validator("education_level")
    @classmethod
    def _e(cls, v): return _in(vocab.EDUCATION_LEVELS, v, "education level")

    @field_validator("annual_family_income_band")
    @classmethod
    def _i(cls, v): return _in(vocab.INCOME_BANDS, v, "income band")

    @field_validator("social_category")
    @classmethod
    def _c(cls, v): return _in(vocab.SOCIAL_CATEGORIES, v, "social category", False)

    @field_validator("disability_status")
    @classmethod
    def _d(cls, v): return _in(vocab.DISABILITY, v, "disability status", False)

    @field_validator("landholding_band")
    @classmethod
    def _lh(cls, v): return _in(vocab.LANDHOLDING_BANDS, v, "landholding band")

    @field_validator("farmer_type")
    @classmethod
    def _ft(cls, v): return _in(vocab.FARMER_TYPES, v, "farmer type")


PROFILE_FIELDS = list(ProfileIn.model_fields)


def profile_out(p) -> dict:
    data = {f: getattr(p, f) for f in PROFILE_FIELDS}
    data["date_of_birth"] = p.date_of_birth.isoformat() if p.date_of_birth else None
    data.update({"profile_id": str(p.id), "profile_version": p.profile_version,
                 "consent_at": p.consent_at.isoformat() if p.consent_at else None,
                 "updated_at": p.created_at.isoformat()})
    return data
