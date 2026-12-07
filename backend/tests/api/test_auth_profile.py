from tests.api.conftest import PROFILE, make_scheme, register

API = "/api/v1"


def test_register_login_refresh_logout(client):
    h = register(client)
    assert client.get(f"{API}/me", headers=h).json()["data"]["role"] == "CITIZEN"
    r = client.post(f"{API}/auth/login", json={"email": "citizen@example.com", "password": "Passw0rd!x"})
    assert r.status_code == 200 and "ym_refresh" in r.cookies
    r = client.post(f"{API}/auth/refresh")
    assert r.status_code == 200
    token = r.json()["data"]["access_token"]
    assert client.post(f"{API}/auth/logout", headers={"Authorization": f"Bearer {token}"}).status_code == 204
    assert client.post(f"{API}/auth/refresh").status_code == 401


def test_login_does_not_reveal_account_existence(client):
    register(client)
    a = client.post(f"{API}/auth/login", json={"email": "citizen@example.com", "password": "wrong-Pass1"})
    b = client.post(f"{API}/auth/login", json={"email": "nobody@example.com", "password": "wrong-Pass1"})
    assert a.status_code == b.status_code == 401
    assert a.json()["error"]["message"] == b.json()["error"]["message"]


def test_register_validation_error_shape(client):
    r = client.post(f"{API}/auth/register", json={"name": "A", "email": "bad", "password": "short",
                                                  "confirm_password": "x"})
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "VALIDATION_ERROR" and err["details"] and err["request_id"]


def test_private_routes_need_auth(client):
    for path in ("/me", "/me/profile", "/me/assessments", "/me/saved-schemes", "/chat/sessions", "/me/dashboard"):
        assert client.get(API + path).status_code == 401


def test_profile_create_update_versions(client):
    h = register(client)
    r = client.put(f"{API}/me/profile", json=PROFILE, headers=h)
    assert r.status_code == 200 and r.json()["data"]["profile_version"] == 1
    r = client.put(f"{API}/me/profile", json={**PROFILE, "occupation_code": "FARMER"}, headers=h)
    assert r.json()["data"]["profile_version"] == 2
    r = client.put(f"{API}/me/profile", json={**PROFILE, "occupation_code": "FARMER"}, headers=h)
    assert r.json()["data"]["changed"] is False
    got = client.get(f"{API}/me/profile", headers=h).json()["data"]["profile"]
    assert got["occupation_code"] == "FARMER" and got["consent_at"]


def test_profile_rejects_future_dob(client):
    h = register(client)
    r = client.put(f"{API}/me/profile", json={**PROFILE, "date_of_birth": "2999-01-01"}, headers=h)
    assert r.status_code == 422
    assert any(d["field"] == "date_of_birth" for d in r.json()["error"]["details"])


def test_user_cannot_read_other_users_assessment(client):
    make_scheme()
    a = register(client, "a@example.com")
    client.put(f"{API}/me/profile", json=PROFILE, headers=a)
    aid = client.get(f"{API}/me/assessments", headers=a).json()["data"]["items"][0]["id"]
    b = register(client, "b@example.com")
    assert client.get(f"{API}/me/assessments/{aid}", headers=b).status_code == 404
    assert client.get(f"{API}/me/assessments/{aid}", headers=a).status_code == 200


def test_saved_schemes(client):
    sid = make_scheme()
    h = register(client)
    assert client.post(f"{API}/me/saved-schemes/{sid}", headers=h).status_code == 201
    assert client.post(f"{API}/me/saved-schemes/{sid}", headers=h).status_code == 201  # idempotent
    assert len(client.get(f"{API}/me/saved-schemes", headers=h).json()["data"]["items"]) == 1
    assert client.delete(f"{API}/me/saved-schemes/{sid}", headers=h).status_code == 204
    assert client.get(f"{API}/me/saved-schemes", headers=h).json()["data"]["items"] == []


def test_scheme_listing_filters_and_hides_drafts(client):
    make_scheme("A_ONE")
    make_scheme("B_DRAFT", status="DRAFT")
    make_scheme("C_RJ", scope=("RJ",))
    r = client.get(f"{API}/schemes", params={"state": "MP"}).json()["data"]
    codes = {i["scheme_code"] for i in r["items"]}
    assert codes == {"A_ONE"} and r["total"] == 1
    assert client.get(f"{API}/schemes", params={"q": "C_RJ"}).json()["data"]["total"] == 1


def test_preferred_language_and_hindi_responses(client):
    r = client.post(f"{API}/auth/register", json={
        "name": "Hindi User", "email": "hindi@example.com",
        "password": "Passw0rd!x", "confirm_password": "Passw0rd!x", "preferred_language": "hi",
    })
    assert r.status_code == 201
    assert r.json()["data"]["user"]["preferred_language"] == "hi"
    h = {"Authorization": f"Bearer {r.json()['data']['access_token']}"}

    assert client.get(f"{API}/meta/vocab", params={"lang": "hi"}).json()["data"]["states"]["MP"] == "मध्य प्रदेश"

    sid = make_scheme("HI_SCHEME")
    client.put(f"{API}/me/profile", json=PROFILE, headers=h)
    scheme = client.get(f"{API}/schemes/{sid}", headers={**h, "Accept-Language": "hi"}).json()["data"]
    assert "प्रोफ़ाइल" in scheme["assessment"]["summary"]

    upd = client.patch(f"{API}/me", json={"preferred_language": "en"}, headers=h)
    assert upd.status_code == 200 and upd.json()["data"]["preferred_language"] == "en"
