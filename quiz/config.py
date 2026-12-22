"""Settings from environment variables (README, "Configuration")."""
import os
import re


class ConfigError(Exception):
    pass


def _list(value):
    return [x.strip() for x in (value or "").split(",") if x.strip()]


def load(env=None):
    e = dict(os.environ if env is None else env)
    return {
        "BASE_URL": e.get("QUIZ_BASE_URL", "https://quiz.raoulrondinella.dev").rstrip("/"),
        "ENV_LABEL": e.get("QUIZ_ENV_LABEL", ""),
        "OIDC_ISSUER": e.get("QUIZ_OIDC_ISSUER", "").rstrip("/"),
        "OIDC_CLIENT_ID": e.get("QUIZ_OIDC_CLIENT_ID", ""),
        "OIDC_CLIENT_SECRET": e.get("QUIZ_OIDC_CLIENT_SECRET", ""),
        # who may use the site without being on the e-mail list: whoever has this role in the quiz project of Zitadel
        # (granted to the family organization and to Raoul), or is a member of this organization (the family one).
        # Zitadel also refuses the others itself ("check authorization on authentication" on the project).
        "OIDC_ROLE": e.get("QUIZ_OIDC_ROLE", ""),
        "OIDC_ORG_ID": e.get("QUIZ_OIDC_ORG_ID", ""),
        # optional: the "Entra con Google" button goes straight to this identity provider
        "OIDC_IDP_ID": e.get("QUIZ_OIDC_IDP_ID", ""),
        "OIDC_ALLOW_HTTP": e.get("QUIZ_OIDC_ALLOW_HTTP", "") == "1",
        # API access with Zitadel tokens (api_token.py): the API application of the app (client id, secret, project
        # id), written by ferraglia's deploy from the file of its auth config. Empty = off, a bearer token gets 401.
        "API_CLIENT_ID": e.get("QUIZ_API_CLIENT_ID", ""),
        "API_CLIENT_SECRET": e.get("QUIZ_API_CLIENT_SECRET", ""),
        "API_PROJECT_ID": e.get("QUIZ_API_PROJECT_ID", ""),
        # invite only: who may use the site (verified e-mail of the Zitadel account); admins see the error reports.
        # The list lives in the deployment secrets, never in this public repository.
        "ALLOWED_EMAILS": [x.lower() for x in _list(e.get("QUIZ_ALLOWED_EMAILS", ""))],
        "ADMIN_EMAILS": [x.lower() for x in _list(e.get("QUIZ_ADMIN_EMAILS", "raoul@raoulrondinella.dev"))],
        # topics trained first until there are enough answers of one's own (section.topic, e.g. rv.quantificatori)
        "FOCUS_TOPICS": _list(e.get("QUIZ_FOCUS_TOPICS", "")),
        # rolling session: every visit extends it, so a phone used every few days never asks to sign in again
        "SESSION_DAYS": int(e.get("QUIZ_SESSION_DAYS", "90")),
        "COOKIE_SECURE": e.get("QUIZ_COOKIE_SECURE", "1") == "1",
        "DB": {
            "host": e.get("DB_HOST", "localhost"),
            "port": int(e.get("DB_PORT", "5432")),
            "dbname": e.get("DB_NAME", "quiz"),
            "user": e.get("DB_USER", "quiz"),
            "password": e.get("DB_PASSWORD", ""),
        },
        "DB_POOL_MAX": int(e.get("QUIZ_DB_POOL_MAX", "6")),
        "TESTING": False,
    }


def check(c):
    """Refuse to start with a missing or unsafe setting."""
    if not c["OIDC_ISSUER"] or not c["OIDC_CLIENT_ID"]:
        raise ConfigError("QUIZ_OIDC_ISSUER and QUIZ_OIDC_CLIENT_ID are required")
    if not c["OIDC_ALLOW_HTTP"]:
        for k in ("OIDC_ISSUER", "BASE_URL"):
            if not c[k].startswith("https://"):
                raise ConfigError(f"QUIZ_{k} must be https")
        if not c["COOKIE_SECURE"]:
            raise ConfigError("QUIZ_COOKIE_SECURE=0 only together with QUIZ_OIDC_ALLOW_HTTP=1 (tests)")
    for x in c["ALLOWED_EMAILS"] + c["ADMIN_EMAILS"]:
        if not re.fullmatch(r"[^@\s,]+@[^@\s,]+\.[a-z]{2,}", x):
            raise ConfigError(f"not an e-mail address in QUIZ_ALLOWED_EMAILS or QUIZ_ADMIN_EMAILS: {x[:3]}...")
    for k in ("OIDC_ORG_ID", "OIDC_IDP_ID"):
        if c[k] and not re.fullmatch(r"[0-9]{6,32}", c[k]):
            raise ConfigError(f"QUIZ_{k}: a Zitadel numeric id")
    if not 1 <= c["SESSION_DAYS"] <= 400:
        raise ConfigError("QUIZ_SESSION_DAYS: 1 to 400")
    if not c["DB"]["password"] and not c["TESTING"]:
        raise ConfigError("DB_PASSWORD is required")
