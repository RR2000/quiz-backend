"""API access with Zitadel tokens (ferraglia docs/api-access.md): introspection against the fake Zitadel, roles,
acts_for, read-only tokens, the sign-in routes kept for the browser, cache and Zitadel down. All data is synthetic."""
import base64
import logging

import pytest

from tests.conftest import ADMIN, API_PROJECT, STUDENT, post, sign_in

ROLES = f"urn:zitadel:iam:org:project:{API_PROJECT}:roles"
ADMIN_SUB = "sub-" + ADMIN  # the subject sign_in gives the admin


def acts_for(sub):
    return {"acts_for": base64.b64encode(sub.encode()).decode()}


def token(**claims):
    t = {"active": True, "sub": "900", "username": "raoul-claude", "aud": [API_PROJECT, "x"]}
    t.update(claims)
    return t


@pytest.fixture
def tokens(idp):
    """The machine user raoul-claude acting for the admin, read and write; more cases in each test."""
    idp.api_tokens.update({
        "read-token": token(**{ROLES: {"api.read": {}}, "urn:zitadel:iam:user:metadata": acts_for(ADMIN_SUB)}),
        "write-token": token(**{ROLES: {"api.read": {}, "api.write": {}},
                                "urn:zitadel:iam:user:metadata": acts_for(ADMIN_SUB)}),
    })
    return idp.api_tokens


def call(client, method, path, tok, body=None):
    headers = {"Authorization": "Bearer " + tok}
    if method == "GET":
        return client.get(path, headers=headers)
    return client.open(path, method=method, json=body if body is not None else {}, headers=headers)


def admin_signed_in_once(app, idp):
    """The admin's quiz account exists only after a first sign-in (the token finds the account by its subject)."""
    sign_in(app.test_client(), idp, ADMIN)


def test_read_token_reads_the_persons_data(app, idp, tokens):
    c = app.test_client()
    sign_in(c, idp, ADMIN)
    created = post(c, "/api/quizzes", {"subject": "informatica", "mode": "train", "count": 3})
    assert created.status_code == 201
    api = app.test_client()
    me = call(api, "GET", "/api/me", "read-token")
    assert me.status_code == 200 and me.json["admin"] is True and me.json["api"] == "read"
    history = call(api, "GET", "/api/quizzes", "read-token")
    assert history.status_code == 200 and [q["id"] for q in history.json["quizzes"]] == [created.json["id"]]
    assert call(api, "GET", f"/api/quizzes/{created.json['id']}", "read-token").status_code == 200
    assert call(api, "GET", "/api/stats/informatica", "read-token").status_code == 200
    assert call(api, "GET", "/api/admin/reports", "read-token").status_code == 200
    # no cookie is set for a token
    assert "Set-Cookie" not in me.headers


def test_read_token_cannot_write(app, idp, tokens):
    admin_signed_in_once(app, idp)
    r = call(app.test_client(), "POST", "/api/quizzes", "read-token", {"subject": "informatica", "mode": "train"})
    assert r.status_code == 403 and r.json["error"] == "API_READ_ONLY"
    r = call(app.test_client(), "POST", "/api/bookmarks", "read-token", {"item_id": "x", "saved": True})
    assert r.status_code == 403 and r.json["error"] == "API_READ_ONLY"


def test_write_token_plays_a_quiz(app, idp, tokens):
    admin_signed_in_once(app, idp)
    api = app.test_client()
    r = call(api, "POST", "/api/quizzes", "write-token", {"subject": "informatica", "mode": "train", "count": 2})
    assert r.status_code == 201
    qid = r.json["id"]
    r = call(api, "POST", f"/api/quizzes/{qid}/answer", "write-token", {"position": 0, "choice": 0})
    assert r.status_code == 200
    assert call(api, "POST", f"/api/quizzes/{qid}/finish", "write-token").status_code == 200
    # the same account as the session: the browser sees the quiz played with the token
    c = app.test_client()
    sign_in(c, idp, ADMIN)
    assert [q["id"] for q in c.get("/api/quizzes").json["quizzes"]] == [qid]


def test_own_token_without_acts_for(app, idp, tokens):
    """Raoul's own token (the assistant passes the person's token): the identity is the subject."""
    admin_signed_in_once(app, idp)
    idp.api_tokens["own"] = token(sub=ADMIN_SUB, username="raoul", **{ROLES: {"api.read": {}}})
    assert call(app.test_client(), "GET", "/api/me", "own").json["api"] == "read"


def test_bad_tokens_get_the_usual_401(app, idp, tokens):
    admin_signed_in_once(app, idp)
    idp.api_tokens.update({
        "inactive": {"active": False},
        "other-issuer": token(iss="https://evil.example", **{ROLES: {"api.read": {}}}),
        "other-project": token(aud=["999"], **{"urn:zitadel:iam:org:project:roles": {"api.read": {}}}),
    })
    for tok in ("inactive", "unknown-garbage", "other-issuer", "other-project"):
        r = call(app.test_client(), "GET", "/api/me", tok)
        assert r.status_code == 401 and r.json == {"error": "login"}, tok
    r = app.test_client().get("/api/me", headers={"Authorization": "Basic eDp5"})
    assert r.status_code == 401


def test_no_role_and_no_account(app, idp, tokens):
    admin_signed_in_once(app, idp)
    idp.api_tokens.update({
        "norole": token(**{"urn:zitadel:iam:user:metadata": acts_for(ADMIN_SUB)}),
        "nobody": token(**{ROLES: {"api.read": {}}, "urn:zitadel:iam:user:metadata": acts_for("never-signed-in")}),
    })
    r = call(app.test_client(), "GET", "/api/me", "norole")
    assert r.status_code == 403 and r.json["error"] == "API_NO_ROLE"
    r = call(app.test_client(), "GET", "/api/me", "nobody")
    assert r.status_code == 403 and r.json["error"] == "API_NO_ACCOUNT"


def test_account_no_longer_allowed(app, idp, tokens):
    sign_in(app.test_client(), idp, STUDENT)
    idp.api_tokens["student"] = token(**{ROLES: {"api.read": {}},
                                         "urn:zitadel:iam:user:metadata": acts_for("sub-" + STUDENT)})
    assert call(app.test_client(), "GET", "/api/me", "student").status_code == 200
    app.config["QUIZ"]["ALLOWED_EMAILS"] = []
    try:
        r = call(app.test_client(), "GET", "/api/me", "student")
        assert r.status_code == 403 and r.json["error"] == "API_NO_ACCOUNT"
    finally:
        app.config["QUIZ"]["ALLOWED_EMAILS"] = [STUDENT]


def test_sign_in_routes_are_for_the_browser(app, idp, tokens):
    admin_signed_in_once(app, idp)
    r = call(app.test_client(), "POST", "/auth/logout", "write-token")
    assert r.status_code == 403 and r.json["error"] == "API_SESSION_ONLY"


def test_cache_and_zitadel_down(app, idp, tokens):
    admin_signed_in_once(app, idp)
    api = app.test_client()
    before = idp.introspections
    assert call(api, "GET", "/api/me", "read-token").status_code == 200
    assert call(api, "GET", "/api/catalog", "read-token").status_code == 200
    assert idp.introspections == before + 1  # cached by the hash of the token
    # Zitadel unreachable: unauthenticated, and nothing cached
    idp.introspection_down = True
    assert call(api, "GET", "/api/me", "write-token").status_code == 401
    idp.introspection_down = False
    assert call(api, "GET", "/api/me", "write-token").status_code == 200


def test_api_access_off_without_the_client_file(app, idp, tokens):
    admin_signed_in_once(app, idp)
    cfg = app.config["QUIZ"]
    saved = cfg["API_CLIENT_FILE"]
    cfg["API_CLIENT_FILE"] = ""
    try:
        assert call(app.test_client(), "GET", "/api/me", "read-token").status_code == 401
    finally:
        cfg["API_CLIENT_FILE"] = saved


def test_the_session_cookie_still_wins(app, idp, tokens, student):
    # a session and a token together: the session's person
    r = student.get("/api/me", headers={"Authorization": "Bearer write-token"})
    assert r.status_code == 200 and r.json["admin"] is False and "api" not in r.json


def test_token_never_logged(app, idp, tokens, caplog):
    admin_signed_in_once(app, idp)
    idp.api_tokens["nobody-secret-value"] = token(**{ROLES: {"api.read": {}},
                                                     "urn:zitadel:iam:user:metadata": acts_for("x")})
    with caplog.at_level(logging.DEBUG):
        call(app.test_client(), "GET", "/api/me", "nobody-secret-value")
    assert "nobody-secret-value" not in caplog.text
