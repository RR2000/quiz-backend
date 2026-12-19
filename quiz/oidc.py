"""Login with Zitadel: OpenID Connect authorization code with PKCE (S256), nonce and state.

The code is exchanged by this server directly with the token endpoint over TLS, so the ID token is checked on its
claims (issuer, audience, expiry, nonce) as OpenID Connect Core 3.1.3.7 allows, without a JOSE library. Who the person
is comes from the userinfo endpoint with the access token (sub must match the ID token).
"""
import base64
import hashlib
import json
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request



def b64e(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


class OidcError(Exception):
    pass


_lock = threading.Lock()
_discovery = {"at": 0, "doc": None, "issuer": None}


def _http(url, data=None, headers=None, timeout=10):
    req = urllib.request.Request(url, data=data, headers=dict(headers or {}, **{"User-Agent": "quiz"}))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read(1_000_000))
    except urllib.error.HTTPError as e:
        raise OidcError(f"HTTP {e.code} from {urllib.parse.urlsplit(url).path}") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise OidcError(f"{type(e).__name__} from {urllib.parse.urlsplit(url).netloc}") from None


def discovery(cfg):
    issuer = cfg["OIDC_ISSUER"]
    with _lock:
        if _discovery["doc"] and _discovery["issuer"] == issuer and time.time() - _discovery["at"] < 3600:
            return _discovery["doc"]
    doc = _http(issuer + "/.well-known/openid-configuration")
    if doc.get("issuer", "").rstrip("/") != issuer:
        raise OidcError("issuer in the discovery document does not match")
    for k in ("authorization_endpoint", "token_endpoint", "userinfo_endpoint"):
        if not str(doc.get(k, "")).startswith(issuer.split("/")[0] + "//"):
            raise OidcError(f"{k} missing")
    with _lock:
        _discovery.update(at=time.time(), doc=doc, issuer=issuer)
    return doc


def forget_discovery():
    with _lock:
        _discovery.update(at=0, doc=None, issuer=None)


def start(cfg, google=False):
    """Returns (authorization URL, state, nonce, PKCE verifier). No organization is forced: the family members (their
    own Zitadel organization, Google only) and Raoul (his organization, passkey) use the same app. google=True jumps
    straight to the Google identity provider (QUIZ_OIDC_IDP_ID) instead of the Zitadel login page."""
    doc = discovery(cfg)
    state, nonce, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    challenge = b64e(hashlib.sha256(verifier.encode()).digest())
    params = {
        "response_type": "code", "client_id": cfg["OIDC_CLIENT_ID"], "redirect_uri": cfg["BASE_URL"] + "/auth/callback",
        "state": state, "nonce": nonce, "code_challenge": challenge, "code_challenge_method": "S256",
        "scope": "openid email profile urn:zitadel:iam:user:resourceowner", "ui_locales": "it",
    }
    if cfg.get("OIDC_ROLE"):
        # the roles of the person in the quiz project (claim urn:zitadel:iam:org:project:roles)
        params["scope"] += " urn:zitadel:iam:org:projects:roles"
    if google and cfg.get("OIDC_IDP_ID"):
        params["scope"] += " urn:zitadel:iam:org:idp:id:" + cfg["OIDC_IDP_ID"]
    return doc["authorization_endpoint"] + "?" + urllib.parse.urlencode(params), state, nonce, verifier


def finish(cfg, saved, code):
    """Exchanges the code; returns the person's claims (sub, email, email_verified, name) and the ID token."""
    doc = discovery(cfg)
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": cfg["BASE_URL"] + "/auth/callback",
            "code_verifier": saved["v"], "client_id": cfg["OIDC_CLIENT_ID"]}
    headers = {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}
    if cfg["OIDC_CLIENT_SECRET"]:
        basic = (urllib.parse.quote(cfg["OIDC_CLIENT_ID"], safe="") + ":"
                 + urllib.parse.quote(cfg["OIDC_CLIENT_SECRET"], safe=""))
        headers["Authorization"] = "Basic " + base64.b64encode(basic.encode()).decode()
    tok = _http(doc["token_endpoint"], urllib.parse.urlencode(form).encode(), headers)
    id_token, access = tok.get("id_token"), tok.get("access_token")
    if not id_token or not access:
        raise OidcError("token response without id_token or access_token")
    claims = _claims(id_token)
    aud = claims.get("aud")
    auds = aud if isinstance(aud, list) else [aud]
    now = time.time()
    if claims.get("iss", "").rstrip("/") != cfg["OIDC_ISSUER"]:
        raise OidcError("wrong issuer")
    if cfg["OIDC_CLIENT_ID"] not in auds:
        raise OidcError("wrong audience")
    if len(auds) > 1 and claims.get("azp") != cfg["OIDC_CLIENT_ID"]:
        raise OidcError("wrong authorized party")
    if not isinstance(claims.get("exp"), (int, float)) or claims["exp"] < now - 60:
        raise OidcError("expired ID token")
    if not secrets.compare_digest(str(claims.get("nonce", "")), saved["n"]):
        raise OidcError("wrong nonce")
    info = _http(doc["userinfo_endpoint"], headers={"Authorization": "Bearer " + access, "Accept": "application/json"})
    if not claims.get("sub") or info.get("sub") != claims["sub"]:
        raise OidcError("userinfo for another subject")
    return {
        "sub": claims["sub"],
        "email": (info.get("email") or "").strip() or None,
        "email_verified": info.get("email_verified") is True,
        "org": str(info.get("urn:zitadel:iam:user:resourceowner:id") or claims.get("urn:zitadel:iam:user:resourceowner:id")
                   or ""),
        "roles": sorted(_roles(info) | _roles(claims)),
        "name": (info.get("name") or info.get("given_name") or info.get("preferred_username") or "").strip()[:80] or None,
    }, id_token


def _roles(claims):
    r = claims.get("urn:zitadel:iam:org:project:roles")
    return set(r) if isinstance(r, dict) else set()


def logout_url(cfg, id_token):
    try:
        doc = discovery(cfg)
    except OidcError:
        return None
    end = doc.get("end_session_endpoint")
    if not end:
        return None
    params = {"post_logout_redirect_uri": cfg["BASE_URL"] + "/", "client_id": cfg["OIDC_CLIENT_ID"]}
    if id_token:
        params["id_token_hint"] = id_token
    return end + "?" + urllib.parse.urlencode(params)


def _claims(jwt):
    try:
        return json.loads(b64d(jwt.split(".")[1]))
    except (IndexError, ValueError) as e:
        raise OidcError("unreadable ID token") from e
