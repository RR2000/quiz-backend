"""Sign-in with Zitadel and the session cookie.

- /auth/login: starts the authorization code flow (PKCE); the state lives in the database, not in a cookie, so the
  flow survives the iPhone moving between Safari and an app added to the home screen.
- /auth/login?with=google goes straight to Google (the family members); plain /auth/login shows the Zitadel login page
  (Raoul: passkey).
- /auth/callback: checks the person (verified e-mail, and the quiz role in Zitadel, membership of the family
  organization or the e-mail invite list), creates the session, back to the app. Data is keyed on the Zitadel subject.
- The session cookie is HttpOnly, Secure, SameSite=Lax, set by the server (Safari does not cap it at 7 days as it does
  for cookies written by scripts) and rolling: each visit extends it to SESSION_DAYS.
- Without a session cookie, a Zitadel token (`Authorization: Bearer`) is the other way in, for scripts and the
  assistant (api_token.py, ferraglia docs/api-access.md).
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import current_app, g, jsonify, make_response, redirect, request

from . import api_token, db, oidc

COOKIE = "quiz_session"


def _hash(token):
    return hashlib.sha256(token.encode()).digest()


def _now():
    return datetime.now(timezone.utc)


def _safe_next(path):
    # only paths of this site; the app uses hash routes (/#/...), so the fragment stays in the browser anyway
    if not path or not path.startswith("/") or path.startswith("//") or "\\" in path:
        return "/"
    return path[:200]


def _cfg():
    return current_app.config["QUIZ"]


def login():
    cfg = _cfg()
    try:
        url, state, nonce, verifier = oidc.start(cfg, google=request.args.get("with") == "google")
    except oidc.OidcError as e:
        current_app.logger.warning("login: %s", e)
        return redirect("/?login=unavailable")
    with db.tx() as cur:
        cur.execute("DELETE FROM login_states WHERE created_at < now() - interval '10 minutes'")
        cur.execute("INSERT INTO login_states (state, nonce, verifier, next_path) VALUES (%s, %s, %s, %s)",
                    (state, nonce, verifier, _safe_next(request.args.get("next"))))
    resp = redirect(url)
    resp.headers["Cache-Control"] = "no-store"
    return resp


def callback():
    cfg = _cfg()
    state, code = request.args.get("state", ""), request.args.get("code", "")
    with db.tx() as cur:
        cur.execute("DELETE FROM login_states WHERE state = %s AND created_at > now() - interval '10 minutes' "
                    "RETURNING nonce, verifier, next_path", (state,))
        saved = cur.fetchone()
    if not saved or not code:
        return redirect("/?login=expired")
    try:
        person, id_token = oidc.finish(cfg, {"n": saved["nonce"], "v": saved["verifier"]}, code)
    except oidc.OidcError as e:
        current_app.logger.warning("callback: %s", e)
        return redirect("/?login=failed")
    email = (person["email"] or "").lower()
    member = ((bool(cfg["OIDC_ORG_ID"]) and person.get("org") == cfg["OIDC_ORG_ID"])
              or (bool(cfg["OIDC_ROLE"]) and cfg["OIDC_ROLE"] in person.get("roles", [])))
    listed = email in set(cfg["ALLOWED_EMAILS"]) | set(cfg["ADMIN_EMAILS"])
    if not person["email_verified"] or not (listed or member):
        # invite only; never log the address
        current_app.logger.info("callback: account not on the invite list")
        return redirect("/?login=not-invited")
    token = secrets.token_urlsafe(32)
    expires = _now() + timedelta(days=cfg["SESSION_DAYS"])
    with db.tx() as cur:
        cur.execute("""INSERT INTO users (sub, email, name, member) VALUES (%s, %s, %s, %s)
                       ON CONFLICT (sub) DO UPDATE SET email = EXCLUDED.email, member = EXCLUDED.member,
                           name = COALESCE(EXCLUDED.name, users.name), last_seen = now()
                       RETURNING id""", (person["sub"], email, person["name"], member))
        uid = cur.fetchone()["id"]
        cur.execute("DELETE FROM sessions WHERE expires_at < now()")
        cur.execute("INSERT INTO sessions (token_hash, user_id, id_token, expires_at) VALUES (%s, %s, %s, %s)",
                    (_hash(token), uid, id_token, expires))
    resp = redirect(saved["next_path"])
    _set_cookie(resp, token, expires)
    return resp


def _set_cookie(resp, token, expires):
    cfg = _cfg()
    resp.set_cookie(COOKIE, token, expires=expires, max_age=cfg["SESSION_DAYS"] * 86400, path="/",
                    secure=cfg["COOKIE_SECURE"], httponly=True, samesite="Lax")


def logout():
    token = request.cookies.get(COOKIE)
    id_token = None
    if token:
        row = db.one("DELETE FROM sessions WHERE token_hash = %s RETURNING id_token", (_hash(token),))
        id_token = row and row["id_token"]
    url = oidc.logout_url(_cfg(), id_token) if id_token else None
    resp = make_response(jsonify({"redirect": url or "/"}))
    resp.delete_cookie(COOKIE, path="/")
    return resp


def _allowed(cfg, email, member):
    allowed = set(cfg["ALLOWED_EMAILS"]) | set(cfg["ADMIN_EMAILS"])
    return email in allowed or bool(member and (cfg["OIDC_ORG_ID"] or cfg["OIDC_ROLE"]))


def _api_error(status, code):
    return jsonify({"error": code}), status


def load_api_user(cfg, token):
    """A Zitadel token instead of the cookie (api_token.py): the person in g.user, or the error response."""
    if request.path.startswith("/auth/"):
        return _api_error(403, "API_SESSION_ONLY")
    try:
        who = api_token.principal(cfg, token)
    except api_token.ApiTokenError as e:
        if e.status == 401:
            return None  # unauthenticated, the usual 401 of the route
        current_app.logger.info("api token: %s", e.code)
        return _api_error(e.status, e.code)
    row = db.one("SELECT id, email, name, member FROM users WHERE sub = %s", (who["identity"],))
    if not row or not _allowed(cfg, row["email"], row["member"]):
        current_app.logger.info("api token: API_NO_ACCOUNT for Zitadel user %s", who["sub"])
        return _api_error(403, "API_NO_ACCOUNT")
    if not who["write"] and request.method not in api_token.READ_METHODS:
        return _api_error(403, "API_READ_ONLY")
    g.user = {"id": row["id"], "email": row["email"], "name": row["name"],
              "admin": row["email"] in cfg["ADMIN_EMAILS"], "api": "write" if who["write"] else "read"}
    return None


def load_user():
    """Before each request: the person of the session cookie in g.user (or None); extends the session. Without a
    cookie, a Zitadel bearer token (load_api_user). Returns a response only to refuse the request."""
    g.user = None
    token = request.cookies.get(COOKIE)
    cfg = _cfg()
    if not token:
        api = api_token.bearer(request.headers.get("Authorization"))
        return load_api_user(cfg, api) if api else None
    row = db.one("""SELECT s.expires_at, u.id, u.email, u.name, u.member FROM sessions s JOIN users u ON u.id = s.user_id
                    WHERE s.token_hash = %s AND s.expires_at > now()""", (_hash(token),))
    if not row:
        return
    if not _allowed(cfg, row["email"], row["member"]):
        # removed from the invite list: the session ends now
        db.run("DELETE FROM sessions WHERE token_hash = %s", (_hash(token),))
        return
    g.user = {"id": row["id"], "email": row["email"], "name": row["name"],
              "admin": row["email"] in cfg["ADMIN_EMAILS"]}
    full = timedelta(days=cfg["SESSION_DAYS"])
    if row["expires_at"] - _now() < full - timedelta(hours=12):
        expires = _now() + full
        db.run("UPDATE sessions SET expires_at = %s WHERE token_hash = %s", (expires, _hash(token)))
        db.run("UPDATE users SET last_seen = now() WHERE id = %s", (row["id"],))
        g.renew = (token, expires)


def renew_cookie(resp):
    if getattr(g, "renew", None):
        _set_cookie(resp, *g.renew)
    return resp


def required(fn):
    @wraps(fn)
    def wrapper(*a, **k):
        if not g.user:
            return jsonify({"error": "login"}), 401
        return fn(*a, **k)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*a, **k):
        if not g.user:
            return jsonify({"error": "login"}), 401
        if not g.user["admin"]:
            return jsonify({"error": "forbidden"}), 403
        return fn(*a, **k)
    return wrapper
