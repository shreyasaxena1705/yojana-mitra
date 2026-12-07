"""Load clearly labelled FICTIONAL demo data and generate demo PDFs.

    python -m seed.demo            # schemes + rules (is_demo = true)
    python -m seed.demo --pdfs     # also write seed/demo_docs/*.pdf for the upload demo

Nothing here describes a real government scheme. Every name starts with "[DEMO]", the
department is marked fictional, and the UI shows a "Demo data" badge. Real schemes must
be added through the admin screens after the verification checklist (spec §21).
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Scheme, SchemeRule
from app.services.audit_service import audit

DEPT = "Demo Department (fictional — not a real authority)"
NOW = datetime.now(timezone.utc)

SCHEMES = [
    {
        "scheme_code": "DEMO_STUDENT_SUPPORT", "name": "[DEMO] Student Study Support",
        "government_level": "STATE", "state_scope": ["MP"], "category": "EDUCATION",
        "summary": "Fictional example used to demonstrate matching. Not a real scheme.",
        "benefits_json": [{"title": "Example study grant (fictional)", "amount": None,
                           "conditions": "Demo only", "source_ref": None}],
        "eligibility_summary": "Students aged 17 to 25 from families with income up to the demo limit.",
        "required_documents": ["Example: proof of enrolment (demo)", "Example: income certificate (demo)"],
        "application_steps": ["This is demo data. No real application exists."],
        "rule": {"logic": "AND", "conditions": [
            {"id": "occupation", "field": "occupation_code", "operator": "EQ", "value": "STUDENT"},
            {"id": "age_range", "field": "age_years", "operator": "BETWEEN", "value": [17, 25]},
            {"id": "income_limit", "field": "annual_family_income", "operator": "LTE", "value": 250000},
        ]},
    },
    {
        "scheme_code": "DEMO_FARMER_INPUT", "name": "[DEMO] Farmer Input Assistance",
        "government_level": "STATE", "state_scope": ["MP"], "category": "AGRICULTURE",
        "summary": "Fictional example used to demonstrate OR-conditions. Not a real scheme.",
        "benefits_json": [{"title": "Example input assistance (fictional)", "amount": None,
                           "conditions": "Demo only", "source_ref": None}],
        "eligibility_summary": "Farmers or agricultural workers; landholding must be provided for farmers.",
        "required_documents": ["Example: land record (demo)"],
        "application_steps": ["This is demo data. No real application exists."],
        "rule": {"logic": "AND", "conditions": [
            {"id": "farm_work", "logic": "OR", "conditions": [
                {"id": "farmer", "field": "occupation_code", "operator": "EQ", "value": "FARMER"},
                {"id": "agri_worker", "field": "occupation_code", "operator": "EQ", "value": "AGRICULTURAL_WORKER"}]},
            {"id": "land", "field": "landholding_band", "operator": "EXISTS", "value": True,
             "applies_if": {"field": "occupation_code", "operator": "EQ", "value": "FARMER"}},
        ]},
    },
    {
        "scheme_code": "DEMO_SENIOR_PENSION", "name": "[DEMO] Senior Citizen Support",
        "government_level": "CENTRAL", "state_scope": ["ALL"], "category": "SOCIAL_SECURITY",
        "summary": "Fictional example of a nationwide scheme. Not a real scheme.",
        "benefits_json": [{"title": "Example monthly support (fictional)", "amount": None,
                           "conditions": "Demo only", "source_ref": None}],
        "eligibility_summary": "People aged 60 or above with income below the demo limit.",
        "required_documents": ["Example: age proof (demo)"],
        "application_steps": ["This is demo data. No real application exists."],
        "rule": {"logic": "AND", "conditions": [
            {"id": "age_min", "field": "age_years", "operator": "GTE", "value": 60},
            {"id": "income_limit", "field": "annual_family_income", "operator": "LT", "value": 100000},
        ]},
    },
]


def load_schemes() -> None:
    with SessionLocal() as db:
        for spec in SCHEMES:
            if db.scalar(select(Scheme.id).where(Scheme.scheme_code == spec["scheme_code"])):
                print(f"skip {spec['scheme_code']} (exists)")
                continue
            data = {k: v for k, v in spec.items() if k != "rule"}
            s = Scheme(**data, department=DEPT, status="ACTIVE", is_demo=True, last_verified_at=None)
            db.add(s)
            db.flush()
            db.add(SchemeRule(scheme_id=s.id, version=1, rule_json={**spec["rule"], "rule_version": 1},
                              status="ACTIVE", effective_from=NOW, approved_at=NOW,
                              notes="Fictional demo rule loaded by seed script."))
            audit(db, None, "DEMO_SEED", "scheme", s.id, {"scheme_code": s.scheme_code})
            print(f"added {spec['scheme_code']}")
        db.commit()


DEMO_V1 = ["FICTIONAL DEMO DOCUMENT - NOT ISSUED BY ANY GOVERNMENT",
           "[DEMO] Student Study Support - Guidelines (version 1)", "",
           "ELIGIBILITY", "The applicant must be a student aged 17 to 25 years.",
           "Annual family income must not exceed Rs. 2,50,000.", "",
           "BENEFITS", "A fictional study grant is provided for demonstration.", "",
           "DOCUMENTS REQUIRED", "Proof of enrolment.", "Income certificate.", "",
           "HOW TO APPLY", "This is a demo. There is no real application process."]
DEMO_V2 = [line.replace("2,50,000", "3,00,000").replace("(version 1)", "(version 2)") for line in DEMO_V1]
DEMO_V2.insert(DEMO_V2.index("Income certificate.") + 1, "Residence certificate.")


def write_pdf(path: Path, lines: list[str]) -> None:
    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    ops = ["BT /F1 11 Tf 50 780 Td 14 TL"] + [f"({esc(line)}) Tj T*" for line in lines] + ["ET"]
    stream = "\n".join(ops)
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
            "/Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = "%PDF-1.4\n", []
    for n, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n{body}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    path.write_bytes(out.encode("latin-1"))


def write_demo_pdfs() -> None:
    d = Path(__file__).parent / "demo_docs"
    d.mkdir(exist_ok=True)
    write_pdf(d / "demo_student_support_v1.pdf", DEMO_V1)
    write_pdf(d / "demo_student_support_v2.pdf", DEMO_V2)
    print(f"wrote demo PDFs to {d}")


if __name__ == "__main__":
    if "--pdfs-only" in sys.argv:
        write_demo_pdfs()
    else:
        load_schemes()
        if "--pdfs" in sys.argv:
            write_demo_pdfs()
