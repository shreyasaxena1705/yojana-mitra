"""Admin permissions, document ingestion, RAG retrieval and the policy-change workflow
(Appendix A demo journey steps 6–9). Uses the fictional demo PDFs."""
import os

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import AuditLog, SchemeRule
from tests.api.conftest import PROFILE, make_scheme, make_staff, register, run_jobs

API = "/api/v1"
DOCS = os.path.join(os.path.dirname(__file__), "..", "..", "seed", "demo_docs")


def ensure_pdfs():
    if not os.path.exists(os.path.join(DOCS, "demo_student_support_v1.pdf")):
        from seed.demo import write_demo_pdfs
        write_demo_pdfs()


def upload(client, h, name, **form):
    with open(os.path.join(DOCS, name), "rb") as f:
        return client.post(f"{API}/admin/documents", headers=h, data=form,
                           files={"file": (name, f, "application/pdf")})


def test_citizen_cannot_use_admin_api(client):
    h = register(client)
    for method, path in (("get", "/admin/overview"), ("get", "/admin/documents"), ("get", "/admin/audit-logs"),
                         ("post", "/admin/schemes"), ("get", "/admin/policy-changes")):
        assert getattr(client, method)(API + path, headers=h).status_code == 403


def test_upload_rejects_non_pdf(client):
    admin = make_staff(client)
    r = client.post(f"{API}/admin/documents", headers=admin, data={"title": "x", "issuer": "y"},
                    files={"file": ("evil.pdf", b"MZ\x90 not a pdf", "application/pdf")})
    assert r.status_code == 422
    r = client.post(f"{API}/admin/documents", headers=admin, data={"title": "x", "issuer": "y"},
                    files={"file": ("evil.exe", b"%PDF-1.4", "application/octet-stream")})
    assert r.status_code == 422


def test_full_ingestion_rag_and_policy_change(client):
    ensure_pdfs()
    rule = {"logic": "AND", "conditions": [
        {"id": "income_limit", "field": "annual_family_income", "operator": "LTE", "value": 250000}]}
    sid = make_scheme("DEMO_DOC", rule=rule)
    admin = make_staff(client)
    citizen = register(client)
    client.put(f"{API}/me/profile", json={**PROFILE, "annual_family_income_band": "250000_300000"}, headers=citizen)

    # v1 upload -> ingest -> review
    r = upload(client, admin, "demo_student_support_v1.pdf", title="Demo guidelines", issuer="Demo Dept",
               scheme_id=sid, version_label="v1")
    assert r.status_code == 202, r.text
    v1 = r.json()["data"]["document_version"]
    assert upload(client, admin, "demo_student_support_v1.pdf", title="Again", issuer="Demo").status_code == 409
    run_jobs()
    ver = client.get(f"{API}/admin/document-versions/{v1['id']}", headers=admin).json()["data"]
    assert ver["extraction_status"] == "NEEDS_REVIEW" and ver["pages"][0]["page"] == 1
    assert "eligibility" in ver["suggested_fields"]["sections"]

    # unapproved documents are never used for citizen answers
    sess = client.post(f"{API}/chat/sessions", json={"scheme_id": sid}, headers=citizen).json()["data"]["id"]
    a = client.post(f"{API}/chat/sessions/{sess}/messages", json={"message": "What is the income limit?"},
                    headers=citizen).json()["data"]
    assert a["message"] == "NO_EVIDENCE" and a["citations"] == []

    client.post(f"{API}/admin/document-versions/{v1['id']}/review", json={"decision": "APPROVE"}, headers=admin)
    a = client.post(f"{API}/chat/sessions/{sess}/messages", json={"message": "What is the income limit?"},
                    headers=citizen).json()["data"]
    assert a["message"] == "LLM_NOT_CONFIGURED" and a["grounded"] is False  # honest without an LLM
    assert a["citations"] and a["citations"][0]["page"] == 1
    sources = client.get(f"{API}/schemes/{sid}/sources").json()["data"]["items"]
    assert sources[0]["version_label"] == "v1"

    # v2 -> change candidates
    doc_id = v1["document_id"]
    v2 = upload(client, admin, "demo_student_support_v2.pdf", document_id=doc_id,
                version_label="v2").json()["data"]["document_version"]
    run_jobs()
    changes = client.get(f"{API}/admin/policy-changes", params={"status": "PENDING_REVIEW"},
                         headers=admin).json()["data"]["items"]
    income = next(c for c in changes if c["change_category"] == "ELIGIBILITY")
    docs_change = next(c for c in changes if c["change_category"] == "DOCUMENTS")
    assert income["impact_level"] == "HIGH"
    assert income["proposed_rule_change"]["edits"][0]["new_value"] == 300000

    # reject one: active rules unchanged
    r = client.post(f"{API}/admin/policy-changes/{docs_change['id']}/review", json={"decision": "REJECT"},
                    headers=admin)
    assert r.status_code == 422  # reason required
    client.post(f"{API}/admin/policy-changes/{docs_change['id']}/review",
                json={"decision": "REJECT", "notes": "Not in final notification"}, headers=admin)

    # content manager cannot approve high impact
    cm = make_staff(client, role="CONTENT_MANAGER", email="cm@example.com")
    assert client.post(f"{API}/admin/policy-changes/{income['id']}/review",
                       json={"decision": "APPROVE", "notes": "ok"}, headers=cm).status_code == 403

    client.post(f"{API}/admin/policy-changes/{income['id']}/review",
                json={"decision": "APPROVE", "notes": "Checked page 1 of v2"}, headers=admin)
    assert client.post(f"{API}/admin/policy-changes/{income['id']}/publish", headers=admin).status_code == 409
    client.post(f"{API}/admin/document-versions/{v2['id']}/review", json={"decision": "APPROVE"}, headers=admin)
    r = client.post(f"{API}/admin/policy-changes/{income['id']}/publish", headers=admin)
    assert r.json()["data"]["review_status"] == "ACTIVE"
    run_jobs()

    with SessionLocal() as db:
        versions = db.scalars(select(SchemeRule).where(SchemeRule.scheme_id == sid)
                              .order_by(SchemeRule.version)).all()
        assert [v.status for v in versions] == ["SUPERSEDED", "ACTIVE"]  # old version kept
        assert versions[1].rule_json["conditions"][0]["value"] == 300000
        actions = set(db.scalars(select(AuditLog.action)))
    assert {"POLICY_CHANGE_APPROVED", "POLICY_CHANGE_REJECTED", "POLICY_CHANGE_PUBLISHED",
            "DOCUMENT_VERSION_APPROVED", "RULE_PUBLISHED"} <= actions

    a = {i["scheme_id"]: i for i in client.get(f"{API}/me/assessments", headers=citizen).json()["data"]["items"]}
    assert a[sid]["rule_version"] == 2 and a[sid]["status"] == "POTENTIALLY_ELIGIBLE"
    detail = client.get(f"{API}/admin/policy-changes/{income['id']}", headers=admin).json()["data"]
    assert detail["reassessment_status"] == "COMPLETE"
