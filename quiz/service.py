"""Quizzes: building them (exam, training on the weak topics, review of the mistakes), answers, scores, progress."""
import random
import secrets
from datetime import datetime, timezone

from . import content, db
from .content import catalog

GRACE_SECONDS = 20      # an exam answer sent a little after the end of the block (slow network) is still taken
TRAIN_COUNT = 10


class QuizError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _rng():
    return random.Random(secrets.randbits(64))


# ---------------------------------------------------------------- what the person knows
def topic_stats(user_id, subject):
    """{(section, topic): {"answered", "right", "recent": [bool...] newest first}}"""
    rows = db.all_rows("""
        SELECT qi.section, qi.topic, qi.correct FROM quiz_items qi JOIN quizzes q ON q.id = qi.quiz_id
        WHERE q.user_id = %s AND q.subject = %s AND qi.correct IS NOT NULL
        ORDER BY qi.answered_at DESC""", (user_id, subject))
    out = {}
    for r in rows:
        s = out.setdefault((r["section"], r["topic"]), {"answered": 0, "right": 0, "recent": []})
        s["answered"] += 1
        s["right"] += r["correct"]
        if len(s["recent"]) < 20:
            s["recent"].append(r["correct"])
    return out


def difficulty_for(stat):
    """Adaptive: start easy, go up when the last answers are mostly right."""
    if not stat or len(stat["recent"]) < 4:
        return 1
    acc = sum(stat["recent"]) / len(stat["recent"])
    return 1 if acc < 0.5 else 2 if acc < 0.8 else 3


def topic_weight(stat, focus):
    """Weak topics first: smoothed error rate, unseen topics and the focus topics get a boost."""
    if not stat:
        w = 2.5
    else:
        recent = stat["recent"]
        err = (len(recent) - sum(recent) + 1) / (len(recent) + 2)
        w = 1 + 5 * err
    if focus and (not stat or stat["answered"] < 40):
        w *= 2
    return w


def seen_bank_items(user_id):
    return {r["item_id"] for r in db.all_rows(
        """SELECT DISTINCT qi.item_id FROM quiz_items qi JOIN quizzes q ON q.id = qi.quiz_id
           WHERE q.user_id = %s AND qi.item_id LIKE 'b:%%'""", (user_id,))}


# ---------------------------------------------------------------- picking questions
def _pick(rng, subject, section, topic, d, used, seen):
    """One item id for this topic: a written question not seen yet when there is one, otherwise a generated one."""
    gens, bank = content.sources(subject, section, topic)
    fresh = [b for b in bank if "b:" + b not in used and "b:" + b not in seen]
    old = [b for b in bank if "b:" + b not in used]
    # with both kinds, written questions about a third of the time (they are fewer)
    if fresh and (not gens or rng.random() < 0.4):
        return "b:" + rng.choice(fresh)
    if gens:
        for _ in range(5):
            iid = content.new_generated(rng.choice(gens), d)
            if iid not in used:
                return iid
    if old:
        return "b:" + rng.choice(old)
    raise QuizError("empty", "Non ci sono ancora domande per questo argomento.")


def _passage_items(rng, count, used, seen):
    """Comprehension: whole passages with all their questions, the unseen passages first."""
    by_passage = {}
    for bid, it in content.BANK.items():
        if it["subject"] == "tolc-psi" and it["section"] == "ct":
            by_passage.setdefault(it.get("passage"), []).append(bid)
    order = list(by_passage)
    rng.shuffle(order)
    order.sort(key=lambda p: all("b:" + b in seen for b in by_passage[p]))
    out = []
    for p in order:
        for b in sorted(by_passage[p]):
            if len(out) < count and "b:" + b not in used:
                out.append("b:" + b)
        if len(out) >= count:
            break
    return out


def _topics(subject, section=None):
    s = catalog.SUBJECTS[subject]
    return [(sec, t) for sec, sv in s["sections"].items() if section in (None, sec) for t in sv["topics"]]


def _train_items(rng, user, subject, section, topic, count, focus_cfg):
    stats = topic_stats(user["id"], subject)
    seen = seen_bank_items(user["id"])
    if topic:
        pool = [(section, topic)]
    else:
        pool = [st for st in _topics(subject, section) if any(content.sources(subject, *st))]
    if not pool:
        raise QuizError("empty", "Non ci sono ancora domande per questo argomento.")
    focus = set(focus_cfg)
    weights = [topic_weight(stats.get(st), f"{st[0]}.{st[1]}" in focus) for st in pool]
    used, out = set(), []
    if pool == [("ct", "comprensione")]:
        return [(iid, "ct", "comprensione", 2) for iid in _passage_items(rng, count, used, seen)]
    for _ in range(count):
        sec, t = rng.choices(pool, weights)[0]
        if sec == "ct":
            ids = _passage_items(rng, 1, used, seen)
            if not ids:
                continue
            iid = ids[0]
        else:
            iid = _pick(rng, subject, sec, t, difficulty_for(stats.get((sec, t))), used, seen)
        used.add(iid)
        out.append((iid, sec, t, None))
    return out


def _exam_items(rng, user, subject):
    exam = catalog.SUBJECTS[subject]["exam"]
    seen = seen_bank_items(user["id"])
    used, out = set(), []
    for bi, block in enumerate(exam["blocks"]):
        n = block["count"]
        diffs = [1] * (n * 3 // 10) + [3] * (n * 3 // 10)
        diffs += [2] * (n - len(diffs))
        rng.shuffle(diffs)
        if block["key"] == "ct":
            ids = _passage_items(rng, n, used, seen)
            out += [(bi, iid) for iid in ids]
            used |= set(ids)
            continue
        topics = _topics(subject, None if block["key"] == "all" else block["key"])
        topics = [st for st in topics if any(content.sources(subject, *st))]
        # every topic at least once when there is room, then at random
        plan = rng.sample(topics, min(len(topics), n))
        plan += [rng.choice(topics) for _ in range(n - len(plan))]
        rng.shuffle(plan)
        for (sec, t), d in zip(plan, diffs, strict=False):
            iid = _pick(rng, subject, sec, t, d, used, seen)
            used.add(iid)
            out.append((bi, iid))
    return out


def create(user, subject, mode, section=None, topic=None, count=None, focus=()):
    if subject not in catalog.SUBJECTS:
        raise QuizError("subject", "Materia sconosciuta.")
    if section and section not in catalog.SUBJECTS[subject]["sections"]:
        raise QuizError("section", "Sezione sconosciuta.")
    if topic and not catalog.topic_exists(subject, section, topic):
        raise QuizError("topic", "Argomento sconosciuto.")
    count = max(1, min(int(count or TRAIN_COUNT), 30))
    rng = _rng()
    s = catalog.SUBJECTS[subject]
    if mode == "exam":
        exam = s["exam"]
        picked = _exam_items(rng, user, subject)
        blocks, scoring, title = exam["blocks"], exam["scoring"], exam["label"]
        rows = [(bi, iid) for bi, iid in picked]
    elif mode == "train":
        picked = _train_items(rng, user, subject, section, topic, count, focus)
        if topic:
            title = s["sections"][section]["topics"][topic]
        elif section:
            title = s["sections"][section]["label"]
        else:
            title = "Allenamento mirato"
        blocks = [{"key": "train", "label": title, "minutes": None, "count": len(picked)}]
        scoring = s["exam"]["scoring"]
        rows = [(0, iid) for iid, *_ in picked]
    elif mode == "saved":
        saved = [b["item_id"] for b in bookmarks(user, subject)]
        if not saved:
            raise QuizError("empty", "Non hai ancora salvato nessuna domanda.")
        rows = [(0, iid) for iid in saved[:count]]
        title = "Domande salvate"
        blocks = [{"key": "saved", "label": title, "minutes": None, "count": len(rows)}]
        scoring = s["exam"]["scoring"]
    elif mode == "review":
        wrong = review_items(user["id"], subject)
        if not wrong:
            raise QuizError("empty", "Nessun errore da ripassare: ottimo!")
        rows = [(0, iid) for iid in wrong[:count]]
        title = "Ripasso degli errori"
        blocks = [{"key": "review", "label": title, "minutes": None, "count": len(rows)}]
        scoring = s["exam"]["scoring"]
    else:
        raise QuizError("mode", "Modalita' sconosciuta.")
    if not rows:
        raise QuizError("empty", "Non ci sono ancora domande per questo argomento.")
    with db.tx() as cur:
        cur.execute("""INSERT INTO quizzes (user_id, subject, mode, title, blocks, scoring)
                       VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
                    (user["id"], subject, mode, title, db.Jsonb(blocks), db.Jsonb(scoring)))
        qid = cur.fetchone()["id"]
        for pos, (bi, iid) in enumerate(rows):
            it = content.render(iid)
            cur.execute("""INSERT INTO quiz_items (quiz_id, position, block, item_id, section, topic, difficulty)
                           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                        (qid, pos, bi, iid, it["section"], it["topic"], it["difficulty"]))
    return get(user, qid)


def bookmarks(user, subject=None):
    rows = db.all_rows("""SELECT item_id, subject, created_at FROM bookmarks
                          WHERE user_id = %s AND (%s::text IS NULL OR subject = %s) ORDER BY created_at DESC""",
                       (user["id"], subject, subject))
    out = []
    for r in rows:
        try:
            it = content.render(r["item_id"])
        except (KeyError, ValueError, content.GenerationError):
            continue
        out.append({"item_id": r["item_id"], "subject": r["subject"], "section": it["section"], "topic": it["topic"],
                    "prompt": it["prompt"], "created_at": r["created_at"].isoformat()})
    return out


def bookmark(user, item_id, on):
    try:
        it = content.render(item_id)
    except (KeyError, ValueError, content.GenerationError):
        raise QuizError("item", "Domanda sconosciuta.") from None
    if on:
        db.run("""INSERT INTO bookmarks (user_id, item_id, subject) VALUES (%s, %s, %s)
                  ON CONFLICT DO NOTHING""", (user["id"], item_id, it["subject"]))
    else:
        db.run("DELETE FROM bookmarks WHERE user_id = %s AND item_id = %s", (user["id"], item_id))
    return {"item_id": item_id, "saved": on}


def review_items(user_id, subject):
    """Items whose last answer was wrong, the most recent mistakes first."""
    rows = db.all_rows("""
        SELECT item_id FROM (
            SELECT DISTINCT ON (qi.item_id) qi.item_id, qi.correct, qi.answered_at
            FROM quiz_items qi JOIN quizzes q ON q.id = qi.quiz_id
            WHERE q.user_id = %s AND q.subject = %s AND qi.correct IS NOT NULL
            ORDER BY qi.item_id, qi.answered_at DESC
        ) last WHERE NOT correct ORDER BY answered_at DESC""", (user_id, subject))
    out = []
    for r in rows:
        try:
            content.render(r["item_id"])
        except (KeyError, content.GenerationError):
            continue  # a question that no longer exists (retired from the bank, generator changed)
        out.append(r["item_id"])
    return out


# ---------------------------------------------------------------- one quiz
def _load(user, qid, lock=False, cur=None):
    sql = "SELECT * FROM quizzes WHERE id = %s AND user_id = %s" + (" FOR UPDATE" if lock else "")
    if cur:
        cur.execute(sql, (qid, user["id"]))
        q = cur.fetchone()
    else:
        q = db.one(sql, (qid, user["id"]))
    if not q:
        raise QuizError("not-found", "Quiz non trovato.", 404)
    return q


def _deadline_passed(q, now=None):
    if q["mode"] != "exam" or q["finished_at"]:
        return False
    block = q["blocks"][q["block_index"]]
    now = now or datetime.now(timezone.utc)
    return (now - q["block_started_at"]).total_seconds() > block["minutes"] * 60 + GRACE_SECONDS


def get(user, qid):
    q = _load(user, qid)
    items = db.all_rows("SELECT * FROM quiz_items WHERE quiz_id = %s ORDER BY position", (qid,))
    saved = {r["item_id"] for r in db.all_rows("SELECT item_id FROM bookmarks WHERE user_id = %s", (user["id"],))}
    finished = q["finished_at"] is not None
    reveal_all = finished
    out_items = []
    for r in items:
        it = content.render(r["item_id"])
        answered = r["choice"] is not None or r["answered_at"] is not None
        # training and review show the solution as soon as the question is answered; the exam only at the end
        reveal = reveal_all or (q["mode"] != "exam" and answered)
        pub = content.public(it, reveal=reveal)
        pub.update(position=r["position"], block=r["block"], choice=r["choice"], answered=answered,
                   saved=r["item_id"] in saved)
        if reveal and answered:
            pub["correct"] = r["correct"]
        out_items.append(pub)
    now = datetime.now(timezone.utc)
    res = {
        "id": q["id"], "subject": q["subject"], "mode": q["mode"], "title": q["title"], "blocks": q["blocks"],
        "scoring": q["scoring"], "block_index": q["block_index"], "finished": finished, "items": out_items,
        "created_at": q["created_at"].isoformat(),
    }
    if q["mode"] == "exam" and not finished:
        block = q["blocks"][q["block_index"]]
        res["seconds_left"] = max(0, int(block["minutes"] * 60 - (now - q["block_started_at"]).total_seconds()))
    if finished:
        res["result"] = result(q, items)
    return res


def answer(user, qid, position, choice):
    with db.tx() as cur:
        q = _load(user, qid, lock=True, cur=cur)
        if q["finished_at"]:
            raise QuizError("finished", "Il quiz e' gia' finito.", 409)
        cur.execute("SELECT * FROM quiz_items WHERE quiz_id = %s AND position = %s", (qid, position))
        r = cur.fetchone()
        if not r:
            raise QuizError("position", "Domanda inesistente.", 404)
        if q["mode"] == "exam":
            if r["block"] != q["block_index"]:
                raise QuizError("block-closed", "Questa sezione e' chiusa.", 409)
            if _deadline_passed(q):
                raise QuizError("time-up", "Tempo scaduto per questa sezione.", 409)
        elif r["answered_at"] is not None:
            raise QuizError("answered", "Hai gia' risposto a questa domanda.", 409)
        it = content.render(r["item_id"])
        if choice is not None and not (isinstance(choice, int) and 0 <= choice < len(it["choices"])):
            raise QuizError("choice", "Risposta non valida.")
        correct = None if choice is None else choice == it["answer"]
        if q["mode"] != "exam" and choice is None:
            raise QuizError("choice", "Scegli una risposta.")
        cur.execute("""UPDATE quiz_items SET choice = %s, correct = %s, answered_at = CASE WHEN %s::int IS NULL THEN NULL
                       ELSE now() END WHERE quiz_id = %s AND position = %s""",
                    (choice, correct, choice, qid, position))
    if q["mode"] == "exam":
        return {"saved": True, "choice": choice}
    return {"saved": True, "choice": choice, "correct": correct, "answer": it["answer"],
            "explanation": it["explanation"]}


def next_block(user, qid):
    with db.tx() as cur:
        q = _load(user, qid, lock=True, cur=cur)
        if q["mode"] != "exam" or q["finished_at"]:
            raise QuizError("not-exam", "Niente sezioni da chiudere.", 409)
        if q["block_index"] + 1 >= len(q["blocks"]):
            cur.execute("UPDATE quizzes SET finished_at = now() WHERE id = %s", (qid,))
        else:
            cur.execute("UPDATE quizzes SET block_index = block_index + 1, block_started_at = now() WHERE id = %s",
                        (qid,))
    if q["block_index"] + 1 >= len(q["blocks"]):
        _store_score(user, qid)
    return get(user, qid)


def finish(user, qid):
    with db.tx() as cur:
        q = _load(user, qid, lock=True, cur=cur)
        if not q["finished_at"]:
            cur.execute("UPDATE quizzes SET finished_at = now() WHERE id = %s", (qid,))
    _store_score(user, qid)
    return get(user, qid)


def _store_score(user, qid):
    q = _load(user, qid)
    items = db.all_rows("SELECT * FROM quiz_items WHERE quiz_id = %s ORDER BY position", (qid,))
    db.run("UPDATE quizzes SET score = %s WHERE id = %s", (result(q, items)["score"], qid))


def result(q, items):
    sc = q["scoring"]
    blocks = []
    for bi, b in enumerate(q["blocks"]):
        mine = [r for r in items if r["block"] == bi]
        right = sum(1 for r in mine if r["correct"] is True)
        wrong = sum(1 for r in mine if r["correct"] is False)
        blank = len(mine) - right - wrong
        score = right * sc["right"] + wrong * sc["wrong"] + blank * sc["blank"]
        blocks.append({"key": b["key"], "label": b["label"], "right": right, "wrong": wrong, "blank": blank,
                       "score": round(score, 2), "max": len(mine) * sc["right"]})
    return {"score": round(sum(b["score"] for b in blocks), 2), "max": sum(b["max"] for b in blocks),
            "blocks": blocks}


def history(user, subject=None, limit=20):
    rows = db.all_rows("""
        SELECT q.id, q.subject, q.mode, q.title, q.created_at, q.finished_at, q.score,
               count(qi.*) AS total, count(qi.answered_at) AS answered
        FROM quizzes q LEFT JOIN quiz_items qi ON qi.quiz_id = q.id
        WHERE q.user_id = %s AND (%s::text IS NULL OR q.subject = %s)
        GROUP BY q.id ORDER BY q.created_at DESC LIMIT %s""", (user["id"], subject, subject, limit))
    return [{"id": r["id"], "subject": r["subject"], "mode": r["mode"], "title": r["title"],
             "created_at": r["created_at"].isoformat(), "finished": r["finished_at"] is not None,
             "score": float(r["score"]) if r["score"] is not None else None,
             "total": r["total"], "answered": r["answered"]} for r in rows]


def stats(user, subject):
    if subject not in catalog.SUBJECTS:
        raise QuizError("subject", "Materia sconosciuta.")
    ts = topic_stats(user["id"], subject)
    s = catalog.SUBJECTS[subject]
    sections = []
    for sk, sv in s["sections"].items():
        topics = []
        for tk, label in sv["topics"].items():
            st = ts.get((sk, tk))
            topics.append({"key": tk, "label": label, "answered": st["answered"] if st else 0,
                           "right": st["right"] if st else 0,
                           "recent_accuracy": round(sum(st["recent"]) / len(st["recent"]), 2) if st else None,
                           "level": difficulty_for(st)})
        answered = sum(t["answered"] for t in topics)
        sections.append({"key": sk, "label": sv["label"], "answered": answered,
                         "right": sum(t["right"] for t in topics), "topics": topics})
    exams = db.all_rows("""SELECT id, created_at, score FROM quizzes WHERE user_id = %s AND subject = %s
                           AND mode = 'exam' AND finished_at IS NOT NULL ORDER BY created_at DESC LIMIT 10""",
                        (user["id"], subject))
    return {"subject": subject, "sections": sections, "review_count": len(review_items(user["id"], subject)),
            "saved_count": len(bookmarks(user, subject)),
            "exams": [{"id": e["id"], "created_at": e["created_at"].isoformat(),
                       "score": float(e["score"]) if e["score"] is not None else None} for e in exams]}


def report(user, item_id, message):
    message = (message or "").strip()
    if not 3 <= len(message) <= 2000:
        raise QuizError("message", "Scrivi cosa non va (da 3 a 2000 caratteri).")
    try:
        content.render(item_id)
    except (KeyError, ValueError, content.GenerationError):
        raise QuizError("item", "Domanda sconosciuta.") from None
    db.run("INSERT INTO reports (user_id, item_id, message) VALUES (%s, %s, %s)", (user["id"], item_id, message))
    return {"saved": True}


def reports(open_only=True):
    rows = db.all_rows("""SELECT r.id, r.item_id, r.message, r.created_at, r.resolved_at, u.name
                          FROM reports r LEFT JOIN users u ON u.id = r.user_id
                          WHERE NOT %s OR r.resolved_at IS NULL ORDER BY r.created_at DESC LIMIT 200""",
                       (open_only,))
    out = []
    for r in rows:
        try:
            it = content.public(content.render(r["item_id"]), reveal=True)
        except (KeyError, ValueError, content.GenerationError):
            it = None
        out.append({"id": r["id"], "item_id": r["item_id"], "message": r["message"], "by": r["name"],
                    "created_at": r["created_at"].isoformat(), "resolved": r["resolved_at"] is not None,
                    "item": it})
    return out


def resolve_report(report_id):
    return {"resolved": db.run("UPDATE reports SET resolved_at = now() WHERE id = %s AND resolved_at IS NULL",
                               (report_id,)) == 1}
