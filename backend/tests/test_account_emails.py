"""Email verification and password reset."""
from datetime import datetime, timedelta, timezone

from app.utils.hash_password import hash_password
from app.utils.session import SESSION_COOKIE
from conftest import PASSWORD, last_token

NEW_PASSWORD = "brand-new-password"


def upload(browser):
    return browser.post(
        "/api/file", data={"alias": "a", "is_confidential": "no"}, files={"file": ("a.txt", b"hello")}
    )


def login(browser, email, password=PASSWORD):
    return browser.post("/api/login", json={"email": email, "password": password})


def forgot(browser, email):
    return browser.post("/api/forgot-password", json={"email": email})


def reset(browser, token, password=NEW_PASSWORD):
    return browser.post("/api/reset-password", json={"token": token, "password": password})


# 🔹 Email verification

def test_new_accounts_must_confirm_their_email_before_uploading(signup, mail):
    browser = signup("a@example.com", verify=False)
    assert browser.get("/api/me").json()["email_verified"] is False
    assert upload(browser).status_code == 403
    message = mail[-1]
    assert message["to"] == "a@example.com" and "/verify-email#token=" in message["text"]

    assert browser.post("/api/verify-email", json={"token": message["token"]}).status_code == 200
    assert browser.get("/api/me").json()["email_verified"] is True
    assert upload(browser).status_code == 202


def test_confirmation_link_works_once(signup, mail, client):
    signup("a@example.com", verify=False)
    token = last_token(mail, "a@example.com", "Confirm")
    assert client.post("/api/verify-email", json={"token": token}).status_code == 200
    assert client.post("/api/verify-email", json={"token": token}).status_code == 400
    assert client.post("/api/verify-email", json={"token": "made-up"}).status_code == 400


def test_resending_replaces_the_old_link_and_is_limited(signup, mail, client):
    browser = signup("a@example.com", verify=False)
    old = last_token(mail, "a@example.com", "Confirm")
    assert browser.post("/api/resend-verification").status_code == 200
    new = last_token(mail, "a@example.com", "Confirm")
    assert new != old
    assert client.post("/api/verify-email", json={"token": old}).status_code == 400
    codes = [browser.post("/api/resend-verification").status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_accounts_from_before_verification_count_as_verified(client, database):
    client.portal.call(database["users"].insert_one, {
        "name": "Old", "email": "old@example.com", "password": hash_password(PASSWORD),
        "created_at": datetime.now(timezone.utc), "documents": [], "total_qna": 0,
    })
    assert login(client, "old@example.com").status_code == 200
    assert client.get("/api/me").json()["email_verified"] is True
    assert upload(client).status_code == 202


# 🔹 Password reset

def test_reset_reply_does_not_reveal_accounts(signup, mail, client):
    signup("a@example.com")
    before = len(mail)
    known, unknown = forgot(client, "a@example.com"), forgot(client, "nobody@example.com")
    assert known.status_code == unknown.status_code == 200 and known.json() == unknown.json()
    assert [m["to"] for m in mail[before:]] == ["a@example.com"]


def test_reset_changes_the_password_and_ends_every_session(signup, mail, client):
    browser = signup("a@example.com")
    copied = {"Cookie": f"{SESSION_COOKIE}={browser.cookies[SESSION_COOKIE]}"}
    forgot(client, "A@Example.com")
    token = last_token(mail, "a@example.com", "Reset")
    assert "/reset-password#token=" in mail[-1]["text"]

    assert reset(client, token).status_code == 200
    assert browser.get("/api/me").status_code == 401
    assert client.get("/api/me", headers=copied).status_code == 401
    assert login(client, "a@example.com").status_code == 400
    assert login(client, "a@example.com", NEW_PASSWORD).status_code == 200
    assert client.get("/api/me").status_code == 200  # a new session works


def test_reset_link_works_once_and_only_the_newest(signup, mail, client):
    signup("a@example.com")
    forgot(client, "a@example.com")
    first = last_token(mail, "a@example.com", "Reset")
    forgot(client, "a@example.com")
    second = last_token(mail, "a@example.com", "Reset")
    assert reset(client, first).status_code == 400
    assert reset(client, second).status_code == 200
    assert reset(client, second, "another-password").status_code == 400


def test_expired_reset_link_fails(signup, mail, client, database):
    signup("a@example.com")
    forgot(client, "a@example.com")
    token = last_token(mail, "a@example.com", "Reset")
    past = datetime.now(timezone.utc) - timedelta(minutes=1)
    client.portal.call(database["account_tokens"].update_many, {}, {"$set": {"expires_at": past}})
    assert reset(client, token).status_code == 400
    assert login(client, "a@example.com").status_code == 200


def test_tokens_are_stored_only_as_hashes(signup, mail, client, database):
    signup("a@example.com")
    forgot(client, "a@example.com")
    token = last_token(mail, "a@example.com", "Reset")
    stored = client.portal.call(database["account_tokens"].find_one, {"purpose": "reset-password"})
    assert token not in str(stored)


def test_reset_requests_are_limited_per_email(signup, client):
    signup("a@example.com")
    codes = [forgot(client, "a@example.com").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_reset_needs_a_valid_new_password(signup, mail, client):
    signup("a@example.com")
    forgot(client, "a@example.com")
    token = last_token(mail, "a@example.com", "Reset")
    assert reset(client, token, "short").status_code == 422
    assert reset(client, token).status_code == 200  # the failed attempt did not use the link


def test_deleting_the_account_removes_its_tokens(signup, mail, client, database):
    browser = signup("a@example.com")
    forgot(client, "a@example.com")
    assert browser.request("DELETE", "/api/me", json={"password": PASSWORD}).status_code == 200
    assert client.portal.call(database["account_tokens"].count_documents, {}) == 0
