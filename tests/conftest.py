"""Test fixtures: a real Postgres (QUIZ_TEST_DB_*; CI: the service container, already migrated by Flyway; on a PC the
migrations are applied here if the schema is missing), the fake IdP, the Flask app and signed-in clients."""
import glob
import json
import os
import re
import urllib.parse

import psycopg
import pytest

from quiz import api_token
from quiz import config as config_mod
from quiz import create_app
from tests.fake_idp import FakeIdp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = {
    "host": os.environ.get("QUIZ_TEST_DB_HOST", "127.0.0.1"),
    "port": int(os.environ.get("QUIZ_TEST_DB_PORT", "5432")),
    "dbname": os.environ.get("QUIZ_TEST_DB_NAME", "quiz"),
    "user": os.environ.get("QUIZ_TEST_DB_USER", "quiz"),
    "password": os.environ.get("QUIZ_TEST_DB_PASSWORD", "quiz"),
}
TABLES = ["bookmarks", "reports", "quiz_items", "quizzes", "sessions", "login_states", "users"]
BASE = "https://quiz.test"
STUDENT = "student@example.invalid"
ADMIN = "raoul@example.invalid"


def migrate_if_needed():
    """CI: Flyway has migrated already (flyway_schema_history). On a PC: apply the missing files, noted in a table."""
    with psycopg.connect(**DB, autocommit=True) as c:
        if c.execute("SELECT to_regclass('public.flyway_schema_history')").fetchone()[0]:
            return
        c.execute("CREATE TABLE IF NOT EXISTS test_migrations (version int PRIMARY KEY)")
        done = {r[0] for r in c.execute("SELECT version FROM test_migrations")}
        for f in sorted(glob.glob(os.path.join(ROOT, "migrations", "V*__*.sql")),
                        key=lambda p: int(re.match(r"V(\d+)__", os.path.basename(p)).group(1))):
            v = int(re.match(r"V(\d+)__", os.path.basename(f)).group(1))
            if v not in done:
                c.execute(open(f, encoding="utf-8").read())
                c.execute("INSERT INTO test_migrations VALUES (%s)", (v,))


def env(idp, **extra):
    e = {
        "QUIZ_BASE_URL": BASE, "QUIZ_OIDC_ISSUER": idp.issuer, "QUIZ_OIDC_CLIENT_ID": idp.client_id,
        "QUIZ_OIDC_CLIENT_SECRET": idp.client_secret, "QUIZ_OIDC_ALLOW_HTTP": "1",
        "QUIZ_ALLOWED_EMAILS": STUDENT, "QUIZ_ADMIN_EMAILS": ADMIN, "QUIZ_FOCUS_TOPICS": "rv.quantificatori",
        "QUIZ_OIDC_ORG_ID": "424242424242", "QUIZ_OIDC_ROLE": "quiz", "QUIZ_OIDC_IDP_ID": "313131313131",
        "DB_HOST": DB["host"], "DB_PORT": str(DB["port"]), "DB_NAME": DB["dbname"], "DB_USER": DB["user"],
        "DB_PASSWORD": DB["password"],
    }
    e.update(extra)
    return e


@pytest.fixture(scope="session")
def idp():
    i = FakeIdp().start()
    yield i
    i.stop()


API_PROJECT = "300000000000000001"


@pytest.fixture(scope="session")
def app(idp, tmp_path_factory):
    migrate_if_needed()
    # the API application's file, as ferraglia's auth config writes it (docs/api-access.md)
    client_file = tmp_path_factory.mktemp("api") / "client.json"
    client_file.write_text(json.dumps({"client_id": idp.api_client[0], "client_secret": idp.api_client[1],
                                       "project_id": API_PROJECT, "owner_subject": "1"}))
    cfg = config_mod.load(env(idp, QUIZ_API_CLIENT_FILE=str(client_file)))
    cfg["TESTING"] = True
    a = create_app(cfg)
    yield a
    from quiz import db
    db.close()


@pytest.fixture(autouse=True)
def clean(app, idp):
    with psycopg.connect(**DB, autocommit=True) as c:
        c.execute("TRUNCATE " + ", ".join(TABLES) + " RESTART IDENTITY CASCADE")
    api_token.clear_cache()
    idp.api_tokens.clear()
    idp.introspection_down = False
    yield


QUIZ_ORG = "424242424242"


def sign_in(client, idp, email, sub=None, verified=True, next_path=None, org=None, roles=None, google=False):
    idp.next_user = {"sub": sub or "sub-" + email, "email": email, "email_verified": verified, "name": "Test"}
    if org:
        idp.next_user["urn:zitadel:iam:user:resourceowner:id"] = org
    if roles:
        idp.next_user["urn:zitadel:iam:org:project:roles"] = {r: {org or "1": "x"} for r in roles}
    args = {k: v for k, v in (("next", next_path), ("with", "google" if google else None)) if v}
    r = client.get("/auth/login" + ("?" + urllib.parse.urlencode(args) if args else ""))
    assert r.status_code == 302
    loc = idp.authorize(r.headers["Location"])
    u = urllib.parse.urlsplit(loc)
    return client.get(u.path + "?" + u.query)


@pytest.fixture
def student(app, idp):
    c = app.test_client()
    r = sign_in(c, idp, STUDENT)
    assert r.status_code == 302 and r.headers["Location"] == "/"
    return c


@pytest.fixture
def admin(app, idp):
    c = app.test_client()
    sign_in(c, idp, ADMIN)
    return c


def post(client, path, body=None, origin=BASE):
    headers = {"Origin": origin} if origin else {}
    return client.post(path, json=body if body is not None else {}, headers=headers)
