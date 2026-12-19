"""Test fixtures: a real Postgres (QUIZ_TEST_DB_*; CI: the service container, already migrated by Flyway; on a PC the
migrations are applied here if the schema is missing), the fake IdP, the Flask app and signed-in clients."""
import glob
import os
import re
import urllib.parse

import psycopg
import pytest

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
TABLES = ["reports", "quiz_items", "quizzes", "sessions", "login_states", "users"]
BASE = "https://quiz.test"
STUDENT = "student@example.invalid"
ADMIN = "raoul@example.invalid"


def migrate_if_needed():
    with psycopg.connect(**DB, autocommit=True) as c:
        if c.execute("SELECT to_regclass('public.quizzes')").fetchone()[0]:
            return
        for f in sorted(glob.glob(os.path.join(ROOT, "migrations", "V*__*.sql")),
                        key=lambda p: int(re.match(r"V(\d+)__", os.path.basename(p)).group(1))):
            c.execute(open(f, encoding="utf-8").read())


def env(idp, **extra):
    e = {
        "QUIZ_BASE_URL": BASE, "QUIZ_OIDC_ISSUER": idp.issuer, "QUIZ_OIDC_CLIENT_ID": idp.client_id,
        "QUIZ_OIDC_CLIENT_SECRET": idp.client_secret, "QUIZ_OIDC_ALLOW_HTTP": "1",
        "QUIZ_ALLOWED_EMAILS": STUDENT, "QUIZ_ADMIN_EMAILS": ADMIN, "QUIZ_FOCUS_TOPICS": "rv.quantificatori",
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


@pytest.fixture(scope="session")
def app(idp):
    migrate_if_needed()
    cfg = config_mod.load(env(idp))
    cfg["TESTING"] = True
    a = create_app(cfg)
    yield a
    from quiz import db
    db.close()


@pytest.fixture(autouse=True)
def clean(app):
    with psycopg.connect(**DB, autocommit=True) as c:
        c.execute("TRUNCATE " + ", ".join(TABLES) + " RESTART IDENTITY CASCADE")
    yield


def sign_in(client, idp, email, sub=None, verified=True, next_path=None):
    idp.next_user = {"sub": sub or "sub-" + email, "email": email, "email_verified": verified, "name": "Test"}
    r = client.get("/auth/login" + (f"?next={urllib.parse.quote(next_path)}" if next_path else ""))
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
