import pytest

from app.utils.session import SESSION_COOKIE
from conftest import HEADERS, PASSWORD


def login(browser, email, password=PASSWORD):
    return browser.post("/api/login", json={"email": email, "password": password})


def test_session_cookie_is_httponly_and_token_is_not_in_the_body(signup):
    browser = signup("a@example.com")
    response = login(browser, "a@example.com")
    cookie = next(c for c in response.headers.get_list("set-cookie") if c.startswith(SESSION_COOKIE))
    assert "httponly" in cookie.lower() and "samesite=lax" in cookie.lower()
    assert "token" not in response.json()["user"]
    assert browser.get("/api/me").json()["email"] == "a@example.com"


@pytest.mark.parametrize("path", ["/api/me", "/api/documents", "/api/profile", "/api/qnaAll?document_id=x"])
def test_private_routes_need_a_session(client, path):
    assert client.get(path).status_code == 401


def test_forged_and_old_style_tokens_are_rejected(client):
    assert client.get("/api/me", headers={"Cookie": f"{SESSION_COOKIE}=a.b.c"}).status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer a.b.c"}).status_code == 401


def test_logout_revokes_a_copied_cookie(signup, client):
    browser = signup("a@example.com")
    stolen = {"Cookie": f"{SESSION_COOKIE}={browser.cookies[SESSION_COOKIE]}"}
    assert client.get("/api/me", headers=stolen).status_code == 200
    assert browser.post("/api/logout").status_code == 200
    assert client.get("/api/me", headers=stolen).status_code == 401


def test_csrf_header_and_origin_are_required(signup):
    browser = signup("a@example.com")
    assert browser.post("/api/logout", headers={"X-Requested-With": ""}).status_code == 403
    assert browser.post("/api/logout", headers={**HEADERS, "Origin": "https://evil.example"}).status_code == 403


def test_login_errors_do_not_reveal_accounts(client, signup):
    signup("a@example.com")
    wrong = login(client, "a@example.com", "wrong-password")
    missing = login(client, "nobody@example.com", "wrong-password")
    assert wrong.status_code == missing.status_code == 400 and wrong.json() == missing.json()


def test_email_is_case_insensitive(client, signup):
    signup("Mixed@Example.com")
    assert login(client, "mixed@example.COM").status_code == 200


def test_attacker_cannot_lock_out_a_known_device(client, signup):
    owner = signup("a@example.com")
    for _ in range(12):
        last = login(client, "a@example.com", "wrong-password")
    assert last.status_code == 429 and "retry-after" in last.headers
    assert login(owner, "a@example.com").status_code == 200


def test_device_cookie_does_not_help_with_another_account(signup):
    signup("victim@example.com")
    attacker = signup("attacker@example.com")
    codes = [login(attacker, "victim@example.com", "wrong-password").status_code for _ in range(12)]
    assert codes[-1] == 429


def test_oversized_request_is_rejected(client):
    response = client.post("/api/login", content=b"{}", headers={"Content-Length": str(10**9)})
    assert response.status_code == 413


def test_delete_account_removes_everything(signup, run_jobs, database, client, indexes):
    browser = signup("a@example.com")
    browser.post("/api/file", data={"alias": "a", "is_confidential": "no"}, files={"file": ("a.txt", b"hello")})
    run_jobs()
    assert indexes
    assert browser.request("DELETE", "/api/me", json={"password": "wrong"}).status_code == 403
    assert browser.request("DELETE", "/api/me", json={"password": PASSWORD}).status_code == 200
    for name in ("users", "documents", "jobs"):
        assert client.portal.call(database[name].count_documents, {}) == 0
    assert indexes == {}


def test_security_headers_and_health(client):
    response = client.get("/livez")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-request-id"]


@pytest.mark.parametrize("value", [{"$ne": None}, {"$gt": ""}, ["x"]])
def test_query_operators_are_not_accepted(client, value):
    assert client.post("/api/login", json={"email": value, "password": value}).status_code == 422
