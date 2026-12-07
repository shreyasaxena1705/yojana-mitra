"""Runs the deterministic engine for users and stores immutable snapshots (spec §5.9)."""
from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core import vocab
from app.core.errors import not_found
from app.eligibility.evaluator import assess, localize_explanation
from app.models import Assessment, Scheme, SchemeRule, UserProfile
from app.services.profile_service import current_profile, profile_as_facts_input

LIVE_RULE_STATUSES = ("ACTIVE", "SCHEDULED")


def active_rule(db: Session, scheme_id, now: datetime | None = None) -> SchemeRule | None:
    """Highest published version whose effective date has arrived."""
    now = now or datetime.now(timezone.utc)
    return db.scalar(select(SchemeRule).where(
        SchemeRule.scheme_id == scheme_id, SchemeRule.status.in_(LIVE_RULE_STATUSES),
        or_(SchemeRule.effective_from.is_(None), SchemeRule.effective_from <= now),
    ).order_by(SchemeRule.version.desc()).limit(1))


def promote_due_rules(db: Session) -> list:
    """Mark SCHEDULED rules that are now in effect as ACTIVE and supersede older ones.
    Returns scheme ids whose live rule changed."""
    now = datetime.now(timezone.utc)
    due = db.scalars(select(SchemeRule).where(SchemeRule.status == "SCHEDULED",
                                              SchemeRule.effective_from <= now)).all()
    changed = []
    for rule in due:
        for old in db.scalars(select(SchemeRule).where(SchemeRule.scheme_id == rule.scheme_id,
                                                       SchemeRule.status == "ACTIVE",
                                                       SchemeRule.version < rule.version)):
            old.status, old.effective_to = "SUPERSEDED", now
        rule.status = "ACTIVE"
        changed.append(rule.scheme_id)
    if due:
        db.commit()
    return changed


def effective_rule_json(scheme: Scheme, rule: SchemeRule) -> dict:
    """Add the scheme's verified state scope as an explicit, explained condition."""
    rule_json = dict(rule.rule_json)
    if not scheme.state_scope or scheme.state_scope == ["ALL"]:
        return rule_json
    names = ", ".join(vocab.STATES.get(s, s) for s in scheme.state_scope)
    scope = {"id": "scheme_state_scope", "field": "state_code", "operator": "IN",
             "value": list(scheme.state_scope), "mandatory": True, "label": f"Scheme is available in: {names}"}
    if rule_json.get("logic", "AND") == "AND":
        return {**rule_json, "logic": "AND", "conditions": [scope] + list(rule_json.get("conditions", []))}
    # OR at the top level: wrap so the scope is still required
    inner = {k: v for k, v in rule_json.items() if k in ("logic", "conditions")}
    return {"rule_version": rule_json.get("rule_version"), "logic": "AND",
            "conditions": [scope, {**inner, "id": "scheme_rules"}]}


def _latest_snapshot(db: Session, user_id, scheme_id) -> Assessment | None:
    return db.scalar(select(Assessment).where(Assessment.user_id == user_id, Assessment.scheme_id == scheme_id)
                     .order_by(Assessment.created_at.desc()).limit(1))


def assess_user(db: Session, user_id, scheme_ids: list | None = None, profile: UserProfile | None = None) -> dict:
    """Create new snapshots where profile or rule version changed. Never edits old ones."""
    profile = profile or current_profile(db, user_id)
    if not profile or not profile.consent_for_matching:
        return {"assessed": 0, "skipped_reason": "PROFILE_OR_CONSENT_MISSING"}
    q = select(Scheme).where(Scheme.status == "ACTIVE")
    if scheme_ids:
        q = q.where(Scheme.id.in_(scheme_ids))
    facts_input = profile_as_facts_input(profile)
    created = 0
    for scheme in db.scalars(q):
        rule = active_rule(db, scheme.id)
        if not rule:
            continue
        last = _latest_snapshot(db, user_id, scheme.id)
        if last and last.profile_version == profile.profile_version and last.rule_id == rule.id:
            continue
        result = assess(facts_input, effective_rule_json(scheme, rule), scheme_id=str(scheme.id),
                        profile_version=profile.profile_version, rule_version=rule.version)
        db.add(Assessment(user_id=user_id, scheme_id=scheme.id, profile_version=profile.profile_version,
                          rule_id=rule.id, rule_version=rule.version, result=result["status"],
                          explanation_json=result))
        created += 1
    db.commit()
    return {"assessed": created, "skipped_reason": None}


def latest_by_scheme(db: Session, user_id) -> dict:
    """Latest snapshot per scheme for this user: {scheme_id: Assessment}."""
    rows = db.execute(
        select(Assessment).distinct(Assessment.scheme_id).where(Assessment.user_id == user_id)
        .order_by(Assessment.scheme_id, Assessment.created_at.desc())
    ).scalars().all()
    return {r.scheme_id: r for r in rows}


def localized_explanation(db: Session, a: Assessment, scheme: Scheme | None = None, lang: str = "en") -> dict:
    if lang != "hi":
        return a.explanation_json
    rule = db.get(SchemeRule, a.rule_id)
    scheme = scheme or db.get(Scheme, a.scheme_id)
    return localize_explanation(
        a.explanation_json, lang="hi",
        rule_json=rule.rule_json if rule else None,
        state_scope=scheme.state_scope if scheme else None,
    )


def assessment_out(a: Assessment, scheme: Scheme | None = None, lang: str = "en", db: Session | None = None) -> dict:
    out = dict(localized_explanation(db, a, scheme, lang) if db is not None and lang == "hi" else a.explanation_json)
    out.update({"id": str(a.id), "scheme_id": str(a.scheme_id), "status": a.result,
                "profile_version": a.profile_version, "rule_version": a.rule_version,
                "created_at": a.created_at.isoformat()})
    if scheme is not None:
        out["scheme_name"] = scheme.name
    return out


def get_owned(db: Session, user_id, assessment_id) -> Assessment:
    a = db.get(Assessment, assessment_id)
    if not a or a.user_id != user_id:  # 404, not 403: do not reveal other users' records
        raise not_found("Assessment")
    return a


def users_to_reassess(db: Session, scheme_id) -> list:
    """Users with consented profiles; those who already had a result for the scheme first."""
    had = set(db.scalars(select(Assessment.user_id).where(Assessment.scheme_id == scheme_id).distinct()))
    consented = set(db.scalars(select(UserProfile.user_id).where(UserProfile.consent_for_matching.is_(True))
                               .distinct()))
    return list(had) + [u for u in consented if u not in had]
