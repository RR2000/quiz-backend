"""The written bank: well-formed items, one right answer each, answers spread over the positions."""
import collections
import json

from quiz import content
from quiz.content import catalog


def test_bank_items_are_well_formed():
    assert content.BANK, "empty bank"
    for bid, it in content.BANK.items():
        assert catalog.topic_exists(it["subject"], it["section"], it["topic"]), bid
        want = catalog.SUBJECTS[it["subject"]]["choices"]
        assert len(it["choices"]) == want, bid
        assert len(set(it["choices"])) == want, bid
        assert 0 <= it["answer"] < want, bid
        assert it["difficulty"] in (1, 2, 3), bid
        assert it["prompt"].strip() and it["explanation"].strip(), bid
        if it["section"] == "ct":
            assert it["passage"] in content.PASSAGES, bid


def test_rendered_bank_items_keep_the_right_answer():
    for bid, it in content.BANK.items():
        r = content.render("b:" + bid)
        assert r["choices"][r["answer"]]["text"] == it["choices"][it["answer"]]
        assert r == content.render("b:" + bid)
        if it["section"] == "ct":
            assert r["passage"] == content.PASSAGES[it["passage"]]["text"]


def test_answer_positions_are_spread():
    places = collections.Counter(content.render("b:" + b)["answer"] for b in content.BANK)
    n = len(content.BANK)
    assert all(places[i] >= n / 5 * 0.4 for i in range(5)), places


def test_enough_for_exams():
    sections = collections.Counter(it["section"] for it in content.BANK.values())
    assert sections["bio"] >= 50 and sections["ct"] >= 20
    passages = collections.Counter(it["passage"] for it in content.BANK.values() if it["section"] == "ct")
    assert all(4 <= c <= 6 for c in passages.values())


def test_bank_json_is_valid_utf8():
    for path in __import__("glob").glob(content.BANK_DIR + "/*.json"):
        with open(path, encoding="utf-8") as f:
            json.load(f)
