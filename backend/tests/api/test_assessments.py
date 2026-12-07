"""Spec §15.2 E1–E7 through the API and database."""
from tests.api.conftest import PROFILE, make_scheme, make_staff, register, run_jobs

API = "/api/v1"


def latest(client, h):
    return {i["scheme_id"]: i for i in client.get(f"{API}/me/assessments", headers=h).json()["data"]["items"]}


def test_e1_e2_e3_statuses(client):
    ok_id = make_scheme("OK")
    fail_id = make_scheme("FAIL_STATE", scope=("RJ",))
    h = register(client)
    client.put(f"{API}/me/profile", json=PROFILE, headers=h)
    res = latest(client, h)
    assert res[ok_id]["status"] == "POTENTIALLY_ELIGIBLE"
    assert res[fail_id]["status"] == "NOT_ELIGIBLE"


def test_e3_e4_missing_income_unknown(client):
    sid = make_scheme()
    h = register(client)
    client.put(f"{API}/me/profile", json={**PROFILE, "annual_family_income_band": None}, headers=h)
    a = latest(client, h)[sid]
    assert a["status"] == "MORE_INFORMATION_REQUIRED"
    assert {c["id"]: c["outcome"] for c in a["conditions"]}["income_limit"] == "UNKNOWN"


def test_no_consent_no_assessment(client):
    make_scheme()
    h = register(client)
    client.put(f"{API}/me/profile", json={**PROFILE, "consent_for_matching": False}, headers=h)
    assert latest(client, h) == {}


def test_e5_e7_profile_change_creates_new_snapshot_and_keeps_old(client):
    sid = make_scheme()
    h = register(client)
    client.put(f"{API}/me/profile", json=PROFILE, headers=h)
    first = latest(client, h)[sid]
    client.put(f"{API}/me/profile", json={**PROFILE, "annual_family_income_band": "300000_500000"}, headers=h)
    second = latest(client, h)[sid]
    assert second["id"] != first["id"] and second["status"] == "NOT_ELIGIBLE" and second["profile_version"] == 2
    old = client.get(f"{API}/me/assessments/{first['id']}", headers=h).json()["data"]
    assert old["status"] == "POTENTIALLY_ELIGIBLE" and old["profile_version"] == 1
    assert old["profile_snapshot"]["annual_family_income_band"] == "100000_200000"
    hist = client.get(f"{API}/me/assessments", params={"history": True}, headers=h).json()["data"]["items"]
    assert len(hist) == 2


def test_e6_publishing_rule_queues_reassessment(client):
    sid = make_scheme()
    h = register(client)
    client.put(f"{API}/me/profile", json=PROFILE, headers=h)
    admin = make_staff(client)
    rule = {"logic": "AND", "conditions": [{"id": "age_min", "field": "age_years", "operator": "GTE", "value": 30}]}
    rid = client.post(f"{API}/admin/schemes/{sid}/rules", json={"rule_json": rule}, headers=admin).json()["data"]["id"]
    assert client.post(f"{API}/admin/rules/{rid}/publish", headers=admin).status_code == 409  # not approved
    client.post(f"{API}/admin/rules/{rid}/submit", headers=admin)
    client.post(f"{API}/admin/rules/{rid}/review", json={"decision": "APPROVE"}, headers=admin)
    r = client.post(f"{API}/admin/rules/{rid}/publish", headers=admin)
    assert r.json()["data"]["status"] == "ACTIVE" and r.json()["data"]["version"] == 2
    jobs = run_jobs()
    assert any(j.job_type == "REASSESS" and j.status == "COMPLETE" for j in jobs)
    a = latest(client, h)[sid]
    assert a["rule_version"] == 2 and a["status"] == "NOT_ELIGIBLE"


def test_invalid_rule_rejected(client):
    sid = make_scheme()
    admin = make_staff(client)
    r = client.post(f"{API}/admin/schemes/{sid}/rules", headers=admin,
                    json={"rule_json": {"logic": "AND", "conditions": [{"field": "x", "operator": "EQ", "value": 1}]}})
    assert r.status_code == 422
