"""The API end to end against a real Postgres: sign-in, invite list, sessions, quizzes, scores, review, reports."""
from datetime import datetime, timedelta, timezone

import psycopg
import pytest

from quiz import config as config_mod
from quiz import content
from tests.conftest import ADMIN, BASE, DB, env, post, sign_in


def test_health_and_login_required(app):
    c = app.test_client()
    assert c.get("/api/health").json == {"ok": True}
    assert c.get("/api/me").status_code == 401
    assert c.get("/api/catalog").status_code == 401


def test_sign_in_sets_a_long_secure_session(app, idp):
    c = app.test_client()
    r = sign_in(c, idp, "student@example.invalid", next_path="/train")
    assert r.status_code == 302 and r.headers["Location"] == "/train"
    cookie = r.headers["Set-Cookie"]
    assert "quiz_session=" in cookie and "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Secure" in cookie
    assert "Max-Age=7776000" in cookie  # 90 days
    me = c.get("/api/me").json
    assert me["admin"] is False and me["name"] == "Test"
    # the PKCE and nonce are checked by the fake IdP; the state is single use
    q = idp.authorize_requests[-1]
    assert q["code_challenge_method"] == "S256" and q["ui_locales"] == "it"


def test_only_invited_and_verified(app, idp):
    c = app.test_client()
    r = sign_in(c, idp, "stranger@example.invalid")
    assert r.headers["Location"] == "/?login=not-invited"
    assert c.get("/api/me").status_code == 401
    r = sign_in(c, idp, "student@example.invalid", verified=False)
    assert r.headers["Location"] == "/?login=not-invited"


def test_unknown_or_reused_state(app, idp):
    c = app.test_client()
    assert c.get("/auth/callback?state=nope&code=x").headers["Location"] == "/?login=expired"
    idp.next_user = {"sub": "s", "email": "student@example.invalid", "email_verified": True, "name": "S"}
    loc = idp.authorize(c.get("/auth/login").headers["Location"])
    path = loc.split("quiz.test", 1)[1]
    assert c.get(path).headers["Location"] == "/"
    assert c.get(path).headers["Location"] == "/?login=expired"


def test_open_redirect_is_refused(app, idp):
    c = app.test_client()
    r = sign_in(c, idp, "student@example.invalid", next_path="//evil.example")
    assert r.headers["Location"] == "/"


def test_session_rolls_forward(app, idp, student):
    with psycopg.connect(**DB, autocommit=True) as c:
        c.execute("UPDATE sessions SET expires_at = now() + interval '10 days'")
    r = student.get("/api/me")
    assert "quiz_session=" in r.headers.get("Set-Cookie", "")
    with psycopg.connect(**DB, autocommit=True) as c:
        left = c.execute("SELECT expires_at FROM sessions").fetchone()[0] - datetime.now(timezone.utc)
    assert left > timedelta(days=89)


def test_removed_from_invite_list_ends_session(app, idp, student):
    app.config["QUIZ"]["ALLOWED_EMAILS"] = []
    try:
        assert student.get("/api/me").status_code == 401
    finally:
        app.config["QUIZ"]["ALLOWED_EMAILS"] = ["student@example.invalid"]


def test_logout(app, student):
    r = post(student, "/auth/logout")
    assert r.status_code == 200 and r.json["redirect"].endswith("post_logout_redirect_uri=https%3A%2F%2Fquiz.test%2F"
                                                                  "&client_id=quiz&id_token_hint=" +
                                                                  r.json["redirect"].split("id_token_hint=")[1])
    assert student.get("/api/me").status_code == 401


def test_csrf_origin_and_json(student):
    assert post(student, "/api/quizzes", {"subject": "informatica", "mode": "train"},
                origin="https://evil.example").status_code == 403
    r = student.post("/api/quizzes", data="subject=informatica", headers={"Origin": BASE,
                     "Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 415


def test_catalog(student):
    subjects = {s["key"]: s for s in student.get("/api/catalog").json["subjects"]}
    tolc = subjects["tolc-psi"]
    assert [b["minutes"] for b in tolc["exam"]["blocks"]] == [20, 20, 25, 20, 15]
    assert sum(b["count"] for b in tolc["exam"]["blocks"]) == 50
    assert tolc["exam"]["scoring"] == {"right": 1.0, "wrong": -0.25, "blank": 0.0}
    assert any("cisiaonline.it" in link["url"] for link in tolc["links"])


def test_training_hides_answer_until_answered(student):
    q = post(student, "/api/quizzes", {"subject": "informatica", "mode": "train", "section": "numeri",
                                       "topic": "conversioni", "count": 5}).json
    assert len(q["items"]) == 5 and q["mode"] == "train"
    it = q["items"][0]
    assert "answer" not in it and "explanation" not in it
    right = content.render(it["id"])["answer"]
    wrong = (right + 1) % len(it["choices"])
    r = post(student, f"/api/quizzes/{q['id']}/answer", {"position": 0, "choice": wrong}).json
    assert r["correct"] is False and r["answer"] == right and r["explanation"]
    # one answer per question in training
    assert post(student, f"/api/quizzes/{q['id']}/answer", {"position": 0, "choice": right}).status_code == 409
    q2 = student.get(f"/api/quizzes/{q['id']}").json
    assert q2["items"][0]["answer"] == right and q2["items"][0]["correct"] is False
    assert "answer" not in q2["items"][1]


def test_bad_answers(student):
    q = post(student, "/api/quizzes", {"subject": "informatica", "mode": "train", "count": 2}).json
    url = f"/api/quizzes/{q['id']}/answer"
    assert post(student, url, {"position": 0, "choice": 9}).status_code == 400
    assert post(student, url, {"position": 0, "choice": True}).status_code == 400
    assert post(student, url, {"position": 7, "choice": 0}).status_code == 404
    assert post(student, url, {"position": 0, "choice": None}).status_code == 400


def test_review_collects_mistakes_and_forgets_them_once_right(student):
    q = post(student, "/api/quizzes", {"subject": "informatica", "mode": "train", "count": 3}).json
    for it in q["items"]:
        right = content.render(it["id"])["answer"]
        post(student, f"/api/quizzes/{q['id']}/answer",
             {"position": it["position"], "choice": (right + 1) % len(it["choices"])})
    assert student.get("/api/stats/informatica").json["review_count"] == 3
    rv = post(student, "/api/quizzes", {"subject": "informatica", "mode": "review"}).json
    assert {i["id"] for i in rv["items"]} == {i["id"] for i in q["items"]}
    for it in rv["items"]:
        post(student, f"/api/quizzes/{rv['id']}/answer",
             {"position": it["position"], "choice": content.render(it["id"])["answer"]})
    assert student.get("/api/stats/informatica").json["review_count"] == 0
    r = post(student, "/api/quizzes", {"subject": "informatica", "mode": "review"})
    assert r.status_code == 400 and r.json["error"] == "empty"


def test_tolc_exam_blocks_scoring_and_no_way_back(student):
    q = post(student, "/api/quizzes", {"subject": "tolc-psi", "mode": "exam"}).json
    assert len(q["items"]) == 50 and q["block_index"] == 0
    assert [sum(1 for i in q["items"] if i["block"] == b) for b in range(5)] == [10] * 5
    sections = [b["key"] for b in q["blocks"]]
    for i in q["items"]:
        assert i["section"] == sections[i["block"]]
        assert "answer" not in i and len(i["choices"]) == 5
    assert 0 < q["seconds_left"] <= 20 * 60
    first = [i for i in q["items"] if i["block"] == 0]
    # 7 right, 2 wrong, 1 blank in the first section: 7 - 0.5 = 6.5
    for n, it in enumerate(first):
        right = content.render(it["id"])["answer"]
        choice = right if n < 7 else (right + 1) % 5 if n < 9 else None
        r = post(student, f"/api/quizzes/{q['id']}/answer", {"position": it["position"], "choice": choice})
        assert r.status_code == 200 and "correct" not in r.json
    q = post(student, f"/api/quizzes/{q['id']}/next-block").json
    assert q["block_index"] == 1
    r = post(student, f"/api/quizzes/{q['id']}/answer", {"position": first[0]["position"], "choice": 0})
    assert r.status_code == 409 and r.json["error"] == "block-closed"
    for _ in range(4):
        q = post(student, f"/api/quizzes/{q['id']}/next-block").json
    assert q["finished"] is True
    res = q["result"]
    assert res["blocks"][0] == {"key": "ct", "label": "Comprensione del testo", "right": 7, "wrong": 2, "blank": 1,
                                "score": 6.5, "max": 10.0}
    assert res["score"] == 6.5 and res["max"] == 50.0
    assert all("answer" in i and "explanation" in i for i in q["items"])
    hist = student.get("/api/quizzes?subject=tolc-psi").json["quizzes"]
    assert hist[0]["score"] == 6.5
    assert student.get("/api/stats/tolc-psi").json["exams"][0]["score"] == 6.5


def test_exam_time_is_enforced_by_the_server(student):
    q = post(student, "/api/quizzes", {"subject": "informatica", "mode": "exam"}).json
    assert len(q["items"]) == 20
    with psycopg.connect(**DB, autocommit=True) as c:
        c.execute("UPDATE quizzes SET block_started_at = now() - interval '41 minutes'")
    r = post(student, f"/api/quizzes/{q['id']}/answer", {"position": 0, "choice": 0})
    assert r.status_code == 409 and r.json["error"] == "time-up"


def test_exam_answer_can_be_changed_or_cleared(student):
    q = post(student, "/api/quizzes", {"subject": "informatica", "mode": "exam"}).json
    url = f"/api/quizzes/{q['id']}/answer"
    assert post(student, url, {"position": 0, "choice": 1}).status_code == 200
    assert post(student, url, {"position": 0, "choice": 2}).status_code == 200
    assert student.get(f"/api/quizzes/{q['id']}").json["items"][0]["choice"] == 2
    assert post(student, url, {"position": 0, "choice": None}).status_code == 200
    it = student.get(f"/api/quizzes/{q['id']}").json["items"][0]
    assert it["choice"] is None and it["answered"] is False


def test_quizzes_are_private(app, idp, student):
    q = post(student, "/api/quizzes", {"subject": "informatica", "mode": "train", "count": 1}).json
    other = app.test_client()
    sign_in(other, idp, ADMIN)
    assert other.get(f"/api/quizzes/{q['id']}").status_code == 404
    assert post(other, f"/api/quizzes/{q['id']}/answer", {"position": 0, "choice": 0}).status_code == 404


def test_training_on_the_weak_topics_and_progress(student):
    # answer only quantifier questions wrong: the next training leans on them
    q = post(student, "/api/quizzes", {"subject": "tolc-psi", "mode": "train", "section": "rv",
                                       "topic": "quantificatori", "count": 10}).json
    for it in q["items"]:
        right = content.render(it["id"])["answer"]
        post(student, f"/api/quizzes/{q['id']}/answer", {"position": it["position"], "choice": (right + 1) % 5})
    st = student.get("/api/stats/tolc-psi").json
    rv = next(s for s in st["sections"] if s["key"] == "rv")
    quant = next(t for t in rv["topics"] if t["key"] == "quantificatori")
    assert quant["answered"] == 10 and quant["right"] == 0 and quant["level"] == 1
    counts = {}
    for _ in range(3):
        mix = post(student, "/api/quizzes", {"subject": "tolc-psi", "mode": "train", "section": "rv",
                                             "count": 20}).json
        for it in mix["items"]:
            counts[it["topic"]] = counts.get(it["topic"], 0) + 1
    assert counts.get("quantificatori", 0) > max(counts.get("condizioni", 0), counts.get("deduzioni", 0))


def test_reports(student, admin):
    q = post(student, "/api/quizzes", {"subject": "informatica", "mode": "train", "count": 1}).json
    iid = q["items"][0]["id"]
    assert post(student, "/api/reports", {"item_id": iid, "message": "x"}).status_code == 400
    assert post(student, "/api/reports", {"item_id": "g:nope:1:1:1", "message": "boh boh"}).status_code == 400
    assert post(student, "/api/reports", {"item_id": iid, "message": "La risposta giusta non torna"}).status_code == 201
    assert student.get("/api/admin/reports").status_code == 403
    reps = admin.get("/api/admin/reports").json["reports"]
    assert len(reps) == 1 and reps[0]["item"]["answer"] is not None
    assert post(admin, f"/api/admin/reports/{reps[0]['id']}/resolve").json == {"resolved": True}
    assert admin.get("/api/admin/reports").json["reports"] == []


def test_config_refuses_unsafe_settings(idp):
    with pytest.raises(config_mod.ConfigError):
        config_mod.check(config_mod.load(env(idp, QUIZ_OIDC_ALLOW_HTTP="")))
    with pytest.raises(config_mod.ConfigError):
        c = config_mod.load(env(idp, QUIZ_ALLOWED_EMAILS="not-an-address"))
        config_mod.check(c)
    with pytest.raises(config_mod.ConfigError):
        config_mod.check(config_mod.load({"QUIZ_OIDC_ISSUER": "https://a.example", "QUIZ_OIDC_CLIENT_ID": "1"}))


def test_members_of_the_quiz_organization_get_in_without_the_list(app, idp):
    from tests.conftest import QUIZ_ORG
    c = app.test_client()
    assert sign_in(c, idp, "friend@example.invalid", org=QUIZ_ORG).headers["Location"] == "/"
    assert c.get("/api/me").status_code == 200
    q = idp.authorize_requests[-1]
    # no organization is forced (Raoul signs in from his own), no identity provider unless asked
    assert "urn:zitadel:iam:org:id:" not in q["scope"] and "urn:zitadel:iam:org:idp:id:" not in q["scope"]
    assert "urn:zitadel:iam:user:resourceowner" in q["scope"] and "urn:zitadel:iam:org:projects:roles" in q["scope"]
    # another organization: not without the list or the role
    c2 = app.test_client()
    assert sign_in(c2, idp, "other@example.invalid", org="777777777").headers["Location"] == "/?login=not-invited"
    c3 = app.test_client()
    assert sign_in(c3, idp, "other@example.invalid", org="777777777", roles=["photos"]).headers["Location"] == \
        "/?login=not-invited"


def test_the_quiz_role_lets_in_from_any_organization(app, idp):
    c = app.test_client()
    assert sign_in(c, idp, "raoul.alt@example.invalid", org="999999999", roles=["quiz"]).headers["Location"] == "/"
    assert c.get("/api/me").status_code == 200


def test_sign_in_with_google_goes_straight_to_the_identity_provider(app, idp):
    c = app.test_client()
    assert sign_in(c, idp, "friend@example.invalid", org="424242424242", google=True).headers["Location"] == "/"
    assert "urn:zitadel:iam:org:idp:id:313131313131" in idp.authorize_requests[-1]["scope"]


def test_two_people_never_see_each_other(app, idp):
    """Everything is per account (Zitadel subject): quizzes, answers, mistakes, progress, exams, saved questions."""
    from tests.conftest import QUIZ_ORG
    a, b = app.test_client(), app.test_client()
    sign_in(a, idp, "anna@example.invalid", sub="sub-anna", org=QUIZ_ORG)
    sign_in(b, idp, "bea@example.invalid", sub="sub-bea", org=QUIZ_ORG)
    q = post(a, "/api/quizzes", {"subject": "informatica", "mode": "train", "count": 3}).json
    for it in q["items"]:
        right = content.render(it["id"])["answer"]
        post(a, f"/api/quizzes/{q['id']}/answer", {"position": it["position"], "choice": (right + 1) % len(it["choices"])})
    assert post(a, "/api/bookmarks", {"item_id": q["items"][0]["id"]}).json["saved"] is True
    ex = post(a, "/api/quizzes", {"subject": "informatica", "mode": "exam"}).json
    post(a, f"/api/quizzes/{ex['id']}/finish")
    # A sees all of it
    sa = a.get("/api/stats/informatica").json
    assert sa["review_count"] == 3 and sa["saved_count"] == 1 and len(sa["exams"]) == 1
    assert len(a.get("/api/quizzes").json["quizzes"]) == 2
    # B sees nothing of A
    sb = b.get("/api/stats/informatica").json
    assert sb["review_count"] == 0 and sb["saved_count"] == 0 and sb["exams"] == []
    assert all(t["answered"] == 0 for s in sb["sections"] for t in s["topics"])
    assert b.get("/api/quizzes").json["quizzes"] == []
    assert b.get("/api/bookmarks").json["bookmarks"] == []
    assert b.get(f"/api/quizzes/{q['id']}").status_code == 404
    assert post(b, f"/api/quizzes/{q['id']}/finish").status_code == 404
    assert post(b, f"/api/quizzes/{ex['id']}/next-block").status_code == 404
    assert post(b, "/api/quizzes", {"subject": "informatica", "mode": "review"}).json["error"] == "empty"
    assert post(b, "/api/quizzes", {"subject": "informatica", "mode": "saved"}).json["error"] == "empty"
    # the same person on another device (new sign-in, same subject) finds everything
    a2 = app.test_client()
    sign_in(a2, idp, "anna@example.invalid", sub="sub-anna", org=QUIZ_ORG)
    assert a2.get("/api/stats/informatica").json["review_count"] == 3


def test_bookmarks_and_saved_quiz(student):
    q = post(student, "/api/quizzes", {"subject": "tolc-psi", "mode": "train", "section": "bio", "count": 3}).json
    ids = [i["id"] for i in q["items"]]
    for iid in ids[:2]:
        assert post(student, "/api/bookmarks", {"item_id": iid}).status_code == 200
    assert post(student, "/api/bookmarks", {"item_id": ids[0]}).status_code == 200  # twice is fine
    assert student.get(f"/api/quizzes/{q['id']}").json["items"][0]["saved"] is True
    saved = student.get("/api/bookmarks?subject=tolc-psi").json["bookmarks"]
    assert {s["item_id"] for s in saved} == set(ids[:2])
    sq = post(student, "/api/quizzes", {"subject": "tolc-psi", "mode": "saved"}).json
    assert {i["id"] for i in sq["items"]} == set(ids[:2]) and sq["mode"] == "saved"
    post(student, "/api/bookmarks", {"item_id": ids[0], "saved": False})
    assert len(student.get("/api/bookmarks").json["bookmarks"]) == 1
    assert post(student, "/api/bookmarks", {"item_id": "b:nope"}).status_code == 400
