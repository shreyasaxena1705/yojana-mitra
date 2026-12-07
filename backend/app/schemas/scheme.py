from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl, field_validator

from app.core import vocab


def check_category(v):
    if v is not None and v not in vocab.CATEGORIES:
        raise ValueError("Unknown category.")
    return v


def check_state_scope(v):
    if v is None or v == ["ALL"]:
        return v
    bad = [s for s in v if s not in vocab.STATES]
    if bad or "ALL" in v or not v:
        raise ValueError("Use ['ALL'] or a list of valid state codes.")
    return sorted(set(v))


class BenefitItem(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    amount: str | None = Field(default=None, max_length=120)  # only if verified in a current source
    conditions: str | None = Field(default=None, max_length=1000)
    source_ref: str | None = None


class SchemeIn(BaseModel):
    scheme_code: str = Field(min_length=2, max_length=64, pattern=r"^[A-Z0-9_\-]+$")
    name: str = Field(min_length=2, max_length=255)
    department: str = Field(min_length=2, max_length=255)
    government_level: str = Field(pattern="^(CENTRAL|STATE)$")
    state_scope: list[str] = Field(default_factory=lambda: ["ALL"], min_length=1)
    category: str
    summary: str = Field(default="", max_length=2000)
    benefits: list[BenefitItem] = Field(default_factory=list)
    eligibility_summary: str = Field(default="", max_length=4000)
    required_documents: list[str] = Field(default_factory=list)
    application_steps: list[str] = Field(default_factory=list)
    official_url: HttpUrl | None = None
    is_demo: bool = False

    @field_validator("category")
    @classmethod
    def _cat(cls, v):
        return check_category(v)

    @field_validator("state_scope")
    @classmethod
    def _scope(cls, v):
        return check_state_scope(v)


class SchemeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    department: str | None = Field(default=None, min_length=2, max_length=255)
    government_level: str | None = Field(default=None, pattern="^(CENTRAL|STATE)$")
    state_scope: list[str] | None = None
    category: str | None = None
    summary: str | None = Field(default=None, max_length=2000)
    benefits: list[BenefitItem] | None = None
    eligibility_summary: str | None = Field(default=None, max_length=4000)
    required_documents: list[str] | None = None
    application_steps: list[str] | None = None
    official_url: HttpUrl | None = None
    status: str | None = Field(default=None, pattern="^(DRAFT|ACTIVE|ARCHIVED)$")
    mark_verified: bool = False  # sets last_verified_at = now
    is_demo: bool | None = None

    @field_validator("category")
    @classmethod
    def _cat(cls, v):
        return check_category(v)

    @field_validator("state_scope")
    @classmethod
    def _scope(cls, v):
        return check_state_scope(v)


class RuleIn(BaseModel):
    rule_json: dict
    notes: str | None = Field(default=None, max_length=2000)
    source_document_version_id: str | None = None


class RuleTestIn(BaseModel):
    rule_json: dict
    profiles: list[dict] = Field(min_length=1, max_length=20)


class RuleReviewIn(BaseModel):
    decision: str = Field(pattern="^(APPROVE|REJECT)$")
    notes: str | None = Field(default=None, max_length=2000)
    effective_from: datetime | None = None


def _iso(d):
    return d.isoformat() if d else None


def scheme_out(s, assessment: dict | None = None, saved: bool | None = None) -> dict:
    return {
        "id": str(s.id), "scheme_code": s.scheme_code, "name": s.name, "department": s.department,
        "government_level": s.government_level, "state_scope": s.state_scope, "category": s.category,
        "summary": s.summary, "benefits": s.benefits_json, "eligibility_summary": s.eligibility_summary,
        "required_documents": s.required_documents, "application_steps": s.application_steps,
        "official_url": s.official_url, "status": s.status, "is_demo": s.is_demo,
        "last_verified_at": _iso(s.last_verified_at), "content_changed_at": _iso(s.content_changed_at),
        "updated_at": _iso(s.updated_at), "assessment": assessment, "is_saved": saved,
    }


def scheme_card(s, assessment: dict | None = None, saved: bool | None = None) -> dict:
    return {
        "id": str(s.id), "scheme_code": s.scheme_code, "name": s.name, "department": s.department,
        "government_level": s.government_level, "state_scope": s.state_scope, "category": s.category,
        "summary": s.summary, "is_demo": s.is_demo, "status": s.status,
        "last_verified_at": _iso(s.last_verified_at), "content_changed_at": _iso(s.content_changed_at),
        "assessment_status": assessment["status"] if assessment else None,
        "assessment_reason": assessment["summary"] if assessment else None,
        "is_saved": saved,
    }


def rule_out(r) -> dict:
    return {"id": str(r.id), "scheme_id": str(r.scheme_id), "version": r.version, "rule_json": r.rule_json,
            "status": r.status, "effective_from": _iso(r.effective_from), "effective_to": _iso(r.effective_to),
            "source_document_version_id": str(r.source_document_version_id) if r.source_document_version_id else None,
            "notes": r.notes, "created_at": _iso(r.created_at), "approved_at": _iso(r.approved_at),
            "created_by": str(r.created_by) if r.created_by else None,
            "approved_by": str(r.approved_by) if r.approved_by else None}
