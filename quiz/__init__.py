"""quiz: practice questions for exams, "driving school" style. JSON API for the app (repo quiz-app) and the sign-in."""
from flask import Flask, g, jsonify, request

from . import auth, content, db, service
from . import config as config_mod
from .content import catalog


def create_app(cfg=None):
    cfg = cfg or config_mod.load()
    config_mod.check(cfg)
    app = Flask(__name__)
    app.config["QUIZ"] = cfg
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    app.json.ensure_ascii = False
    db.init(cfg)

    @app.before_request
    def before():
        g.user = None
        if request.method == "POST" and request.path.startswith(("/api/", "/auth/logout")):
            # CSRF: the cookie is SameSite=Lax, and a POST must come from this site's pages as JSON
            origin = request.headers.get("Origin")
            if origin and origin.rstrip("/") != cfg["BASE_URL"]:
                return jsonify({"error": "origin"}), 403
            if not request.is_json:
                return jsonify({"error": "json"}), 415
        if request.path.startswith(("/api/", "/auth/logout")) and request.path != "/api/health":
            return auth.load_user()

    @app.after_request
    def after(resp):
        resp = auth.renew_cookie(resp)
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp

    @app.errorhandler(service.QuizError)
    def quiz_error(e):
        return jsonify({"error": e.code, "message": e.message}), e.status

    @app.get("/api/health")
    def health():
        ok = db.ping()
        return jsonify({"ok": ok}), 200 if ok else 503

    app.get("/auth/login")(auth.login)
    app.get("/auth/callback")(auth.callback)
    app.post("/auth/logout")(auth.logout)

    @app.get("/api/me")
    @auth.required
    def me():
        me = {"name": g.user["name"], "admin": g.user["admin"], "env": cfg["ENV_LABEL"]}
        if g.user.get("api"):
            me["api"] = g.user["api"]  # signed in with a Zitadel token: read or write
        return jsonify(me)

    @app.get("/api/catalog")
    @auth.required
    def get_catalog():
        return jsonify({"subjects": catalog.public()})

    def body():
        b = request.get_json(silent=True)
        if not isinstance(b, dict):
            raise service.QuizError("json", "Richiesta non valida.")
        return b

    @app.post("/api/quizzes")
    @auth.required
    def create_quiz():
        b = body()
        return jsonify(service.create(g.user, b.get("subject"), b.get("mode"), b.get("section") or None,
                                      b.get("topic") or None, b.get("count"), cfg["FOCUS_TOPICS"])), 201

    @app.get("/api/quizzes")
    @auth.required
    def list_quizzes():
        return jsonify({"quizzes": service.history(g.user, request.args.get("subject") or None)})

    @app.get("/api/quizzes/<int:qid>")
    @auth.required
    def get_quiz(qid):
        return jsonify(service.get(g.user, qid))

    @app.post("/api/quizzes/<int:qid>/answer")
    @auth.required
    def answer(qid):
        b = body()
        pos, choice = b.get("position"), b.get("choice")
        if not isinstance(pos, int) or isinstance(pos, bool) or isinstance(choice, bool):
            raise service.QuizError("position", "Richiesta non valida.")
        return jsonify(service.answer(g.user, qid, pos, choice))

    @app.post("/api/quizzes/<int:qid>/next-block")
    @auth.required
    def next_block(qid):
        return jsonify(service.next_block(g.user, qid))

    @app.post("/api/quizzes/<int:qid>/finish")
    @auth.required
    def finish(qid):
        return jsonify(service.finish(g.user, qid))

    @app.get("/api/stats/<subject>")
    @auth.required
    def stats(subject):
        return jsonify(service.stats(g.user, subject))

    @app.get("/api/bookmarks")
    @auth.required
    def list_bookmarks():
        return jsonify({"bookmarks": service.bookmarks(g.user, request.args.get("subject") or None)})

    @app.post("/api/bookmarks")
    @auth.required
    def set_bookmark():
        b = body()
        return jsonify(service.bookmark(g.user, str(b.get("item_id") or ""), b.get("saved") is not False))

    @app.post("/api/reports")
    @auth.required
    def report():
        b = body()
        return jsonify(service.report(g.user, str(b.get("item_id") or ""), b.get("message"))), 201

    @app.get("/api/admin/reports")
    @auth.admin_required
    def admin_reports():
        return jsonify({"reports": service.reports(request.args.get("all") != "1")})

    @app.post("/api/admin/reports/<int:rid>/resolve")
    @auth.admin_required
    def resolve(rid):
        return jsonify(service.resolve_report(rid))

    @app.get("/api/admin/item")
    @auth.admin_required
    def admin_item():
        # look at a question by its id (from a report), with the answer
        try:
            return jsonify(content.public(content.render(request.args.get("id", "")), reveal=True))
        except (KeyError, ValueError, content.GenerationError):
            return jsonify({"error": "not-found"}), 404

    return app
