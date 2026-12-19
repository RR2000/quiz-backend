"""Question quality, from an independent review of the TOLC-PSI bank: thousands of generated questions per generator
with exactly one right answer and no choice that is the same answer written differently, keys checked again from the
text, the difficulty levels really different, realistic numbers, the Italian slips that were found, and written
comprehension questions whose right answer is not given away by its length."""
import json
import re
from fractions import Fraction

import pytest

from quiz import content
from quiz.content import gen_logic
from quiz.content.item import numeric_value

PER_LEVEL = 1000  # 3000 questions per generator
TOLC = sorted(n for n, g in content.GENERATORS.items() if g[2] == "tolc-psi")


def items(name, d, n=PER_LEVEL):
    return [content.generate(name, d, seed * 104729 + 17) for seed in range(n)]


@pytest.fixture(scope="module")
def generated():
    return {(name, d): items(name, d) for name in TOLC for d in (1, 2, 3)}


def texts(it):
    return [c["text"] for c in it["choices"]]


def test_one_right_answer_and_no_repeated_value(generated):
    for its in generated.values():
        for it in its:
            ch = texts(it)
            assert len(ch) == 5 and 0 <= it["answer"] < 5, it["id"]
            assert len(set(ch)) == 5, it["id"]
            assert ch.count(ch[it["answer"]]) == 1, it["id"]
            values = [numeric_value(c) for c in ch]
            values = [v for v in values if v is not None]
            assert len(values) == len(set(values)), (it["id"], ch)


def test_numeric_value_sees_the_same_number_written_differently():
    assert numeric_value("32^5") == numeric_value("2^25")
    assert numeric_value("x = 1/2") == numeric_value("0,5")
    assert numeric_value("1 ora e 30 minuti") == Fraction(3, 2)
    assert numeric_value("1,2 · 10^3") == 1200
    assert numeric_value("16π cm²") == ("π", 16)
    assert numeric_value("x ≥ 3") is None and numeric_value("Sono tutti uguali") is None


def test_percentage_changes_are_exact(generated):
    seen = 0
    for d in (1, 2, 3):
        for it in generated[("percent", d)]:
            m = re.search(r"passano da (\d+) a (\d+)", it["prompt"])
            if not m:
                continue
            a, b = int(m.group(1)), int(m.group(2))
            true = Fraction(b - a, a) * 100
            key = texts(it)[it["answer"]]
            k = int(re.search(r"(\d+)%", key).group(1)) * (1 if key.startswith("aumento") else -1)
            assert k == true, (it["id"], key, float(true))
            seen += 1
    assert seen > 100


def _power(expr):
    """Value of "a^m · a^n", "a^m : a^n", "(a^m)^n", "(a^m)^n : a^k", "a^(-k)" as written in the prompts."""
    expr = expr.strip()
    m = re.fullmatch(r"\((\d+)\^(\d+)\)\^(\d+)(?: : (\d+)\^(\d+))?", expr)
    if m:
        a, x, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        v = Fraction(a) ** (x * y)
        return v / Fraction(int(m.group(4))) ** int(m.group(5)) if m.group(4) else v
    m = re.fullmatch(r"(\d+)\^(\d+) ([·:]) (\d+)\^(\d+)", expr)
    if m:
        x, y = Fraction(int(m.group(1))) ** int(m.group(2)), Fraction(int(m.group(4))) ** int(m.group(5))
        return x * y if m.group(3) == "·" else x / y
    m = re.fullmatch(r"(\d+)\^\(-(\d+)\)", expr)
    return Fraction(1, int(m.group(1)) ** int(m.group(2)))


def _solves_exp(v, base, k, t):
    e = Fraction(v) + k  # base^e = t, exactly: base^num = t^den
    return 0 < e.numerator <= 64 and base ** e.numerator == t ** e.denominator


def test_powers_have_one_right_value(generated):
    for d in (1, 2, 3):
        for it in generated[("powers", d)]:
            m = re.match(r"(?:A quanto e' uguale|A quanto è uguale|Quanto vale) (.+)\?$", it["prompt"])
            ch = texts(it)
            if m:
                want = _power(m.group(1))
                hits = [i for i, c in enumerate(ch) if numeric_value(c) == want]
            else:  # an exponential equation: b^(x + k) = t or b^x = t
                e = re.search(r"(\d+)\^\(?x(?: \+ (\d+))?\)? = (\d+)", it["prompt"])
                base, k, t = int(e.group(1)), int(e.group(2) or 0), int(e.group(3))
                hits = [i for i, c in enumerate(ch) if _solves_exp(numeric_value(c), base, k, t)]
            assert hits == [it["answer"]], (it["id"], it["prompt"], ch)


def test_ages_are_realistic(generated):
    seen = 0
    for d in (2, 3):
        for it in generated[("problem", d)]:
            m = re.search(r"s = (\d+) \(e Paola ha (\d+) anni\)", it["explanation"])
            if not m:
                continue
            child, mother = int(m.group(1)), int(m.group(2))
            assert mother - child >= 18 and mother <= 60 and child >= 3, (it["id"], it["prompt"])
            seen += 1
    assert seen > 100


def _shape(prompt):
    return re.sub(r"-?\d+", "#", prompt)


@pytest.mark.parametrize("name", ["linear", "quadratic", "inequality", "system", "powers", "logs", "numbers",
                                  "geometry", "sets", "functions", "percent", "probability", "problem"])
def test_difficulty_levels_differ(generated, name):
    """Level 3 is not level 1 with other numbers: the kinds of question (prompt shapes) barely overlap."""
    one = {_shape(it["prompt"]) for it in generated[(name, 1)]}
    three = [_shape(it["prompt"]) for it in generated[(name, 3)]]
    shared = sum(1 for s in three if s in one)
    assert shared <= len(three) * 0.1, (name, shared)


SLIPS = [
    (r"\b1 ore\b", "1 ora"), (r"\bpiu\b", "più"), (r"\+ 0\b", "zero term"), (r"Quanti persone", "Quante persone"),
    (r"\b1 teste\b|\b0 teste\b", "una testa"), (r"in cui e (vera|falsa)", "è vera"), (r"\[|\]", "Python list"),
    (r"\bil 8|\bdel 8|\bil 11%|\bdel 11%", "l'80%"), (r"non arriva prim[oa]\b", "in prima posizione"),
    (r"classe di \d+ persone", "gruppo di persone"), (r"non fanno nessun", "verb of the subject"),
    (r"\b1 non fanno\b", "singular"), (r"(?<![\w/(])1/\dx", "x/5, not 1/5x"),
    (r"le soluzioni hanno il segno opposto", "misleading sign rule"), (r" e e", "ed"),
]


def test_italian_slips_are_gone(generated):
    for its in generated.values():
        for it in its:
            text = it["prompt"] + " || " + " | ".join(texts(it)) + " || " + it["explanation"]
            for pat, what in SLIPS:
                assert not re.search(pat, text), (it["id"], what, text)
            assert not it["explanation"].rstrip().endswith(","), it["id"]
            # no long rounded decimals among the choices: they give themselves away
            assert not any(re.search(r"\d,\d{3,}", c) for c in texts(it)), (it["id"], texts(it))


def _stmt(text, nouns):
    for q, pats in [("all", [r"^Tutti (?:i|gli) (.+) sono (.+)$", r"^Ogni (.+) è un (.+)$"]),
                    ("somenot", [r"^Alcuni (.+) non sono (.+)$", r"^Non tutti (?:i|gli) (.+) sono (.+)$"]),
                    ("some", [r"^Alcuni (.+) sono (.+)$", r"^Almeno un (.+) è un (.+)$"]),
                    ("no", [r"^Nessun (.+) è un (.+)$", r"^Non esiste un (.+) che sia un (.+)$"])]:
        for pat in pats:
            m = re.match(pat, text)
            if m:
                x, y = nouns[m.group(1)], nouns[m.group(2)]
                return (q, x, y)
    raise AssertionError(text)


def _nouns():
    out = {}
    for sg, pl, _ in gen_logic.NOUNS:
        out[sg] = pl
        out[pl] = pl
    return out


def _meaning(stmt):
    q, x, y = stmt
    return (q, *sorted((x, y))) if q in ("some", "no") else stmt


def test_syllogism_choices_are_not_trivial():
    nouns = _nouns()
    neg = gen_logic.NEGATION
    for d in (1, 2, 3):
        for it in items("syllogism", d, 400):
            prem = [_stmt(x[2:].rstrip("."), nouns) for x in it["prompt"].splitlines() if x.startswith("- ")]
            ch = [_stmt(c.strip(), nouns) for c in texts(it)]
            assert len({_meaning(c) for c in ch}) == 5, (it["id"], texts(it))
            if d > 1 and "FALSA" in it["prompt"]:
                right = _meaning(ch[it["answer"]])
                assert all(right != _meaning((neg[q], x, y)) for q, x, y in prem), it["id"]


def test_negation_choices_differ_from_the_statement():
    nouns = _nouns()
    for d in (1, 2, 3):
        for it in items("negation", d, 400):
            stmt = _stmt(re.search(r'"(.+)"', it["prompt"]).group(1), nouns)
            ch = [_meaning(_stmt(c, nouns)) for c in texts(it)]
            assert len(set(ch)) == 5 and _meaning(stmt) not in ch, it["id"]


def test_comprehension_right_answer_is_not_given_away_by_length():
    ct = [it for it in content.BANK.values() if it["section"] == "ct"]
    longest = 0
    for it in ct:
        lengths = sorted(len(c) for c in it["choices"])
        right = len(it["choices"][it["answer"]])
        longest += right == lengths[-1] and lengths[-1] > lengths[-2]
    # by chance one in five; never more
    assert longest <= len(ct) / 5, longest


def test_rendered_bank_keeps_answers_after_the_rewrite():
    for bid, it in content.BANK.items():
        r = content.render("b:" + bid)
        assert r["choices"][r["answer"]]["text"] == it["choices"][it["answer"]]
        assert json.dumps(r)  # serializable


def _py(expr):
    """Prompt algebra to Python: "-2(x - 4)" -> "-2*(x - 4)", "3x²" -> "3*x**2"."""
    e = expr.replace("²", "**2").replace("−", "-")
    e = re.sub(r"(\d)([xy(])", r"\1*\2", e)
    return e


def _ev(expr, **env):
    return eval(_py(expr), {"__builtins__": {}}, {k: Fraction(v) for k, v in env.items()})


def test_algebra_keys_check_out_by_substitution(generated):
    for d in (1, 2, 3):
        for it in generated[("linear", d)]:
            lhs, rhs = re.search(r"equazione (.+) = (.+)\?$", it["prompt"]).groups()
            sols = [numeric_value(c) for c in texts(it)]
            hits = [i for i, v in enumerate(sols) if _ev(lhs, x=v) == _ev(rhs, x=v)]
            assert hits == [it["answer"]], it["id"]
        for it in generated[("quadratic", d)]:
            lhs = re.search(r"equazione (.+) = 0\?$", it["prompt"]).group(1)
            roots = [int(r) for r in re.findall(r"x = (-?\d+)", texts(it)[it["answer"]])]
            assert roots and all(_ev(lhs, x=r) == 0 for r in roots), it["id"]
            # a quadratic has at most two roots: the right choice lists them all
            assert all(_ev(lhs, x=v) != 0 for v in range(-40, 41) if v not in roots), it["id"]
        for it in generated[("system", d)]:
            e1, e2 = re.search(r"sistema: (.+) ; (.+)\?$", it["prompt"]).groups()
            x, y = map(int, re.findall(r"-?\d+", texts(it)[it["answer"]]))
            for e in (e1, e2):
                left, right = e.split(" = ")
                assert _ev(left, x=x, y=y) == int(right), it["id"]
        for it in generated[("inequality", d)]:
            lhs, op, rhs = re.search(r"disequazione (.+) ([<>≤≥]) (.+)\?$", it["prompt"]).groups()
            rop, x0 = re.fullmatch(r"x ([<>≤≥]) (-?\d+)", texts(it)[it["answer"]]).groups()
            x0 = int(x0)
            holds = {"<": lambda a, b: a < b, ">": lambda a, b: a > b, "≤": lambda a, b: a <= b, "≥": lambda a, b: a >= b}
            for v in (x0 - 2, x0 - 1, x0, x0 + 1, x0 + 2):
                assert holds[op](_ev(lhs, x=v), _ev(rhs, x=v)) == holds[rop](v, x0), (it["id"], v)
