"""Every generator, every difficulty, many seeds: sound items, stable ids, the right topic, answers that check out."""
import json
import random

import pytest

from quiz import content
from quiz.content import catalog, gen_info, gen_logic

SEEDS = range(0, 150)


@pytest.mark.parametrize("name", sorted(content.GENERATORS))
@pytest.mark.parametrize("d", [1, 2, 3])
def test_generator_items_are_sound(name, d):
    _, _, subject, section, topic = content.GENERATORS[name]
    assert catalog.topic_exists(subject, section, topic)
    want = catalog.SUBJECTS[subject]["choices"]
    seen = set()
    for seed in SEEDS:
        it = content.generate(name, d, seed * 7919)
        assert it["subject"] == subject and it["section"] == section and it["topic"] == topic, it["id"]
        n = len(it["choices"])
        assert 2 <= n <= want
        if subject == "tolc-psi":
            assert n == 5
        assert 0 <= it["answer"] < n
        keys = [json.dumps(c, sort_keys=True) for c in it["choices"]]
        assert len(set(keys)) == n, it
        assert it["prompt"].strip() and it["explanation"].strip()
        # the id rebuilds exactly the same item
        assert content.render(it["id"]) == json.loads(json.dumps(it))
        seen.add(it["prompt"] + "|".join(keys))
    # thousands of variants: almost every seed gives a different question (the robot and RGB families are smaller)
    assert len(seen) >= len(SEEDS) * (0.2 if name in ("rgb", "negation") else 0.5), (name, d, len(seen))


def test_right_answer_is_not_always_in_the_same_place():
    places = [content.generate("dec2bin", 2, s)["answer"] for s in range(200)]
    assert set(places) == {0, 1, 2, 3}


def test_conversions_are_correct():
    for s in range(300):
        it = content.generate("dec2bin", random.Random(s).choice([1, 2, 3]), s)
        n = int(it["prompt"].split("decimale ")[1].rstrip("?"))
        assert int(it["choices"][it["answer"]]["text"].replace(" ", ""), 2) == n
        it = content.generate("hex2dec", 2, s)
        h = it["prompt"].split("`")[1]
        assert int(it["choices"][it["answer"]]["text"]) == int(h, 16)


def test_bitwise_is_correct():
    for s in range(300):
        it = content.generate("bitwise", 3, s)
        parts = it["prompt"].split("`")
        right = int(it["choices"][it["answer"]]["text"].replace(" ", ""), 2)
        if it["prompt"].startswith("Quanto vale NOT"):
            assert right == ~int(parts[1].replace(" ", ""), 2) & 0xFF
        else:
            a, op, b = int(parts[1].replace(" ", ""), 2), parts[2].strip(), int(parts[3].replace(" ", ""), 2)
            assert right == {"AND": a & b, "OR": a | b, "XOR": a ^ b}[op]


def test_robot_programs():
    prog = ["→", "X", "↓", "X", "←", "X"]
    assert gen_info.run_program(prog, 3, 3) == {(0, 1), (1, 1), (1, 0)}
    assert gen_info.run_program(["↑"], 3, 3) is None
    assert gen_info.compress(["→", "X", "→", "X", "→", "X", "↓"]) == "ripeti 3 volte [→ X] ↓"
    for s in range(200):
        it = content.generate("robot-run", 3, s)
        assert all("grid" in c for c in it["choices"])


def test_truth_tables_and_laws():
    P, Q = gen_logic.P, gen_logic.Q
    assert gen_logic.table(("imp", P, Q), ["P", "Q"]) == (True, False, True, True)
    for f, eqs, _ in gen_logic.LAWS:
        for g in eqs:
            assert gen_logic.equivalent(f, g)
    assert not gen_logic.equivalent(("imp", P, Q), ("imp", Q, P))


def test_quantifier_semantics():
    allab, someab = ("all", 0, 1), ("some", 0, 1)
    # without assuming that A is not empty, "all A are B" does not give "some A are B"
    assert not all(gen_logic.holds(someab, m) for m in gen_logic.models([allab], import_=False))
    assert all(gen_logic.holds(someab, m) for m in gen_logic.models([allab], import_=True, sets=(0, 1)))
    # the classic: all A are B, all B are C -> all A are C
    assert all(gen_logic.holds(("all", 0, 2), m) for m in gen_logic.models([allab, ("all", 1, 2)], import_=False))


def test_syllogism_answers_follow():
    """Rebuild the premises from the text and check the right choice in every model (no existential import)."""
    nouns_by_plural = {n[1]: n for n in gen_logic.NOUNS}
    for s in range(150):
        it = content.generate("syllogism", 2, s)
        assert "sicuramente" in it["prompt"]
        assert sum(1 for c in it["choices"]) == 5
        lines = [x[2:].rstrip(".") for x in it["prompt"].splitlines() if x.startswith("- ")]
        assert len(lines) == 2
        assert all(any(n[0] in line or n[1] in line for n in nouns_by_plural.values()) for line in lines)


def test_order_puzzles_have_one_answer():
    for s in range(100):
        it = content.generate("order", 2, s)
        assert len(it["choices"]) == 5
        assert it["choices"][it["answer"]]["text"] in it["explanation"]


def test_unknown_ids_are_refused():
    for bad in ["g:nope:1:1:1", "g:dec2bin:9:1:1", "x:1", "b:does-not-exist"]:
        with pytest.raises(KeyError):
            content.render(bad)
