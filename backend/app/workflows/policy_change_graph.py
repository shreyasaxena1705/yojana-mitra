"""Policy change detection workflow (spec §9.2 stages A–D).

load versions -> diff -> propose rule edits -> persist as PENDING_REVIEW.
The graph stops at human review on purpose. Approval and publishing (stages E–G) are
separate admin API calls (policy_service), so nothing reaches the live system without a
person deciding.
"""
from typing import Any, TypedDict

from sqlalchemy.orm import Session

from app.models import Document, DocumentVersion, PolicyChange
from app.policy.diff import compare, propose_rule_change


class ChangeState(TypedDict, total=False):
    new_version_id: Any
    old_version_id: Any
    scheme_id: Any
    old_pages: list
    new_pages: list
    changes: list
    active_rule: dict | None


def detect_changes(db: Session, new_version_id) -> int:
    from app.services.assessment_service import active_rule

    def load(state: ChangeState) -> dict:
        new = db.get(DocumentVersion, state["new_version_id"])
        doc = db.get(Document, new.document_id)
        old = db.get(DocumentVersion, doc.current_version_id) if doc.current_version_id else None
        if not old or old.id == new.id:
            return {"changes": [], "old_version_id": None}
        rule = active_rule(db, doc.scheme_id) if doc.scheme_id else None
        return {"old_version_id": old.id, "scheme_id": doc.scheme_id, "old_pages": old.extracted_pages or [],
                "new_pages": new.extracted_pages or [], "active_rule": rule.rule_json if rule else None}

    def diff(state: ChangeState) -> dict:
        if not state.get("old_version_id"):
            return {"changes": []}
        return {"changes": compare(state["old_pages"], state["new_pages"])}

    def propose(state: ChangeState) -> dict:
        out = []
        for c in state.get("changes", []):
            out.append({**c, "proposed_rule_change": propose_rule_change(c, state.get("active_rule"))})
        return {"changes": out}

    def persist(state: ChangeState) -> dict:
        changes = state.get("changes", [])
        if not changes:
            return {}
        # replace earlier candidates for the same pair (e.g. after a reprocess)
        db.query(PolicyChange).filter(PolicyChange.new_version_id == state["new_version_id"],
                                      PolicyChange.status == "PENDING_REVIEW").delete()
        for c in changes:
            db.add(PolicyChange(
                scheme_id=state.get("scheme_id"), old_version_id=state["old_version_id"],
                new_version_id=state["new_version_id"], change_type=c["change_type"], summary=c["summary"],
                old_text=c["old_text"], new_text=c["new_text"], old_source_ref=c["old_source_ref"],
                new_source_ref=c["new_source_ref"], impact_level=c["impact_level"],
                evidence_refs=[{"version_id": str(state["old_version_id"]), "ref": c["old_source_ref"]},
                               {"version_id": str(state["new_version_id"]), "ref": c["new_source_ref"]}],
                proposed_rule_change=c["proposed_rule_change"], status="PENDING_REVIEW"))
        db.commit()
        return {}

    nodes = [("load", load), ("diff", diff), ("propose", propose), ("persist", persist)]
    state: ChangeState = {"new_version_id": new_version_id}
    try:
        from langgraph.graph import END, START, StateGraph
        g = StateGraph(ChangeState)
        for n, fn in nodes:
            g.add_node(n, fn)
        g.add_edge(START, "load")
        g.add_edge("load", "diff")
        g.add_edge("diff", "propose")
        g.add_edge("propose", "persist")
        g.add_edge("persist", END)
        state = g.compile().invoke(state)
    except ImportError:
        for _, fn in nodes:
            state.update(fn(state) or {})
    return len(state.get("changes", []))
