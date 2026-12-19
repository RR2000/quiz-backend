"""TOLC-PSI: matematica di base and ragionamento numerico. Exact arithmetic (integers and fractions), five choices;
the distractors are the usual slips (sign, order of operations, percentages added instead of multiplied...).

Difficulty d (the app starts a topic at 1 and moves up when the recent answers are mostly right):
    1  one step, small and mostly positive numbers;
    2  the classic exercise of the test, with negative numbers and the usual traps;
    3  one more step or a less friendly number: parentheses to expand, a coefficient to divide by first, fractions,
       two operations in a row, a question that needs an intermediate result.
Each generator says what changes with d. Two choices never have the same value (value_key: "32^5" and "2^25" are the
same answer), so a question cannot have a second right answer written differently; the distractors are exact
numbers too, never long rounded decimals that give themselves away.
"""
import math
from fractions import Fraction as F

from .item import GenerationError, it_num, item, pick_choices, value_key

SUBJECT = "tolc-psi"


def frac(x):
    x = F(x)
    if x.denominator == 1:
        return str(x.numerator)
    sign = "-" if x < 0 else ""
    return f"{sign}{abs(x.numerator)}/{x.denominator}"


def signed(n, first=False):
    if first:
        return str(n)
    return f"+ {n}" if n >= 0 else f"- {-n}"


def term(c, var="x", first=False):
    if c == 0:
        return ""
    s = "" if c > 0 else "-"
    a = abs(c)
    body = var if a == 1 else f"{a}{var}"
    if first:
        return s + body
    return ("+ " if c > 0 else "- ") + body


def poly(*terms):
    """Sum of (coefficient, variable) terms, zero terms left out: poly((2, "x"), (0, "")) -> "2x"."""
    out = []
    for c, var in terms:
        if c == 0:
            continue
        if var:
            out.append(term(c, var, first=not out))
        else:
            out.append(signed(c, first=not out))
    return " ".join(out) if out else "0"


def ask(rng, topic, prompt, right, distract, expl, fmt=str, fallback=None):
    choices, ans = pick_choices(rng, right, distract, 5, fallback=fallback, key=lambda v: value_key(fmt(v)))
    return dict(topic=topic, prompt=prompt, choices=[fmt(c) for c in choices], answer=ans, explanation=expl)


def pct(n, prep="il"):
    """"il 20%", "l'80%", "del 20%", "dell'80%": the article follows the sound of the number."""
    s = it_num(float(n)) if not isinstance(n, int) else str(n)
    vowel = s.startswith("8") or s.split(",")[0] in ("1", "11")
    if prep == "il":
        return (f"l'{s}%" if vowel else f"il {s}%")
    return (f"dell'{s}%" if vowel else f"del {s}%")


def rfrac(rng, top=7, bottom=9):
    """A proper-looking fraction: the denominator stays at least 2 after reducing (no 2/2 = 1)."""
    while True:
        x = F(rng.randint(1, top), rng.randint(2, bottom))
        if x.denominator > 1:
            return x


def nonzero(lo, hi, exclude=()):
    return [i for i in range(lo, hi + 1) if i != 0 and i not in exclude]


# ---------------------------------------------------------------- matematica di base
def gen_linear(rng, d):
    """d1: ax + b = k with positive numbers; d2: x on both sides; d3: a parenthesis to expand first."""
    def fmt(v):
        return f"x = {frac(v)}"
    if d == 1:
        x, a, b = rng.randint(1, 9), rng.randint(2, 6), rng.randint(1, 15)
        k = a * x + b
        wrong = [F(k + b, a), F(k, a) - b, F(k - b), F(x + 1), F(x - 1), F(-x)]
        expl = f"Porta {b} a destra cambiando segno: {a}x = {k} - {b} = {k - b}, quindi x = {k - b} : {a} = {x}."
        return ask(rng, "algebra", f"Qual e' la soluzione dell'equazione {poly((a, 'x'), (b, ''))} = {k}?", F(x), wrong,
                   expl, fmt=fmt, fallback=lambda r: F(x + r.randint(2, 9)))
    if d == 2:
        x = rng.randint(-9, 9)
        a = rng.choice(nonzero(-7, 7))
        c = rng.choice(nonzero(-7, 7, (a,)))
        b = rng.randint(-15, 15)
        dd = (a - c) * x + b
        wrong = [-x, x + 1, x - 1, F(dd - b, a + c) if a + c else x + 2, F(dd + b, a - c), 2 * x if x else 3]
        expl = (f"Porta le x a sinistra e i numeri a destra: ({a} - ({c}))x = {dd} - ({b}), cioe' {a - c}x = {dd - b}, "
                f"quindi x = {frac(F(dd - b, a - c))}.")
        return ask(rng, "algebra", f"Qual e' la soluzione dell'equazione {poly((a, 'x'), (b, ''))} = "
                   f"{poly((c, 'x'), (dd, ''))}?", F(x), [F(w) for w in wrong], expl, fmt=fmt,
                   fallback=lambda r: F(x + r.randint(2, 9)))
    x = rng.randint(-6, 6)
    a = rng.choice(nonzero(-5, 5, (1, -1)))
    p = rng.choice(nonzero(-6, 6))
    c = rng.choice(nonzero(-5, 5, (a,)))
    r = a * (x + p) - c * x
    lhs = f"{a}(x {signed(p)})"
    wrong = [F(r - p, a - c), F(r + a * p, a - c), F(r - a * p, a + c) if a + c else F(x + 2), F(-x), F(x + 1), F(x - 1)]
    expl = (f"Prima togli la parentesi: {a}(x {signed(p)}) = {poly((a, 'x'), (a * p, ''))}. Poi porta le x a sinistra e i "
            f"numeri a destra: ({a} - ({c}))x = {r} - ({a * p}), cioe' {a - c}x = {r - a * p}, quindi x = {x}. "
            f"Attenzione: il {a} moltiplica anche il {p}.")
    return ask(rng, "algebra", f"Qual e' la soluzione dell'equazione {lhs} = {poly((c, 'x'), (r, ''))}?", F(x), wrong,
               expl, fmt=fmt, fallback=lambda q: F(x + q.randint(2, 9)))


def _factor(r):
    return "x" if r == 0 else f"(x - {r})" if r > 0 else f"(x + {-r})"


def gen_quadratic(rng, d):
    """d1: a root is 0 (x² - sx = 0) or the roots are opposite (x² - k² = 0); d2: x² + bx + c with integer roots;
    d3: the same with a leading coefficient 2 or 3 to divide by first."""
    if d == 1:
        if rng.random() < 0.5:
            r1, r2 = 0, rng.choice(nonzero(-9, 9))
        else:
            k = rng.randint(1, 9)
            r1, r2 = -k, k
    else:
        r1, r2 = rng.sample(range(-8, 9), 2)
    m = rng.choice([2, 3]) if d == 3 else 1
    s, p = r1 + r2, r1 * r2
    eq = poly((m, "x²"), (-m * s, "x"), (m * p, "")) + " = 0"

    def fmt(pair):
        a, b = sorted(pair)
        return f"x = {a} e x = {b}" if a != b else f"x = {a}"
    wrong = [(-r1, -r2), (r1, -r2), (-r1, r2), (s, p), (r1 + 1, r2 - 1), (p, 1), (m * r1, m * r2)]
    expl = ""
    if m != 1:
        expl = f"Dividi prima tutto per {m}: {poly((1, 'x²'), (-s, 'x'), (p, ''))} = 0. "
    expl += (f"Cerca due numeri con somma {s} e prodotto {p}: sono {r1} e {r2}, quindi "
             f"{poly((1, 'x²'), (-s, 'x'), (p, ''))} = {_factor(r1)}{_factor(r2)}. Un prodotto e' zero quando lo e' un "
             f"fattore: x = {r1} oppure x = {r2}. Attenzione ai segni: il fattore (x + 3) si annulla per x = -3, il "
             f"fattore (x - 3) per x = 3.")
    return ask(rng, "algebra", f"Quali sono le soluzioni dell'equazione {eq}?", (r1, r2), wrong, expl, fmt=fmt,
               fallback=lambda r: (r.randint(-9, 9), r.randint(-9, 9)))


FLIP = {">": "<", "<": ">", "≥": "≤", "≤": "≥"}


def gen_inequality(rng, d):
    """d1: positive coefficient, the sign never changes; d2: the coefficient can be negative (the sign flips);
    d3: x on both sides."""
    x0 = rng.randint(-6, 6)
    op = rng.choice([">", "<", "≥", "≤"])
    b = rng.randint(-10, 10)
    if d == 3:
        k = rng.choice([-5, -4, -3, -2, 2, 3, 4, 5])
        c = rng.choice(nonzero(-5, 5, (k,)))
        a = k + c
        if a == 0:
            raise GenerationError("no x on the left")
        e = k * x0 + b
        lhs, rhs = poly((a, "x"), (b, "")), poly((c, "x"), (e, ""))
        first = f"Porta le x a sinistra e i numeri a destra: ({a} - ({c}))x {op} {e} - ({b}), cioe' {k}x {op} {e - b}"
    else:
        k = rng.choice([2, 3, 4, 5] if d == 1 else [-5, -4, -3, -2, 2, 3, 4, 5])
        e = k * x0 + b
        lhs, rhs = poly((k, "x"), (b, "")), str(e)
        first = f"{k}x {op} {e} - ({b}), cioe' {k}x {op} {e - b}"
    res = op if k > 0 else FLIP[op]
    right = f"x {res} {x0}"
    wrong = [f"x {FLIP[res]} {x0}", f"x {res} {-x0}", f"x {FLIP[res]} {-x0}", f"x {res} {x0 + 1}",
             f"x {res} {F(e + b, k)}" if (e + b) % k == 0 else f"x {res} {x0 - 1}"]
    expl = (first + f"; dividendo per {k} "
            + ("il verso resta lo stesso" if k > 0 else "(numero negativo) il verso si INVERTE") + f": {right}.")
    return ask(rng, "algebra", f"Quali valori di x soddisfano la disequazione {lhs} {op} {rhs}?", right, wrong, expl)


def gen_system(rng, d):
    """d1: x + y = s and x - y = t (add the two equations); d2: coefficients up to 4; d3: coefficients up to 6."""
    lim, vlim = {1: (1, 6), 2: (4, 6), 3: (6, 9)}[d]
    x, y = rng.randint(-vlim, vlim), rng.randint(-vlim, vlim)
    if d == 1:
        a, b, c, e = 1, 1, 1, -1
    else:
        for _ in range(50):
            a, b, c, e = (rng.choice(nonzero(-lim, lim)) for _ in range(4))
            if a * e - b * c and (d == 2 or max(abs(a), abs(b), abs(c), abs(e)) > 4):
                break
        else:
            raise GenerationError("system")
    r1, r2 = a * x + b * y, c * x + e * y

    def eq(p, q, r):
        return f"{poly((p, 'x'), (q, 'y'))} = {r}"

    def fmt(v):
        return f"x = {v[0]}, y = {v[1]}"
    wrong = [(y, x), (-x, y), (x, -y), (x + 1, y - 1), (-x, -y), (x + 2, y)]
    how = ("Somma le due equazioni: le y si cancellano" if d == 1 else
           "Ricava una incognita da un'equazione e sostituisci nell'altra (o somma le equazioni moltiplicate)")
    expl = (f"{how}: x = {x}, y = {y}. Verifica: {a}·({x}) + ({b})·({y}) = {r1} e {c}·({x}) + ({e})·({y}) = {r2}.")
    return ask(rng, "algebra", f"Qual e' la soluzione del sistema: {eq(a, b, r1)} ; {eq(c, e, r2)}?", (x, y), wrong,
               expl, fmt=fmt)


def gen_powers(rng, d):
    """d1: product, quotient and negative exponent with small numbers; d2: power of a power and an exponential
    equation; d3: two rules in a row, or an equation where the bases must be made equal first (4^x = 32)."""
    kind = rng.choice({1: ["product", "quotient", "negative"], 2: ["power", "expeq", "power", "negative"],
                       3: ["mixed", "basechange", "mixed"]}[d])
    a = rng.choice([2, 3, 10] if d == 1 else [2, 3, 5, 10])
    m, n = (rng.randint(2, 4), rng.randint(2, 3)) if d == 1 else (rng.randint(2, 6), rng.randint(2, 5))
    if kind == "product":
        prompt = f"A quanto e' uguale {a}^{m} · {a}^{n}?"
        right, wrong = f"{a}^{m + n}", [f"{a}^{m * n}", f"{a * a}^{m + n}", f"{a}^{abs(m - n)}", f"{2 * a}^{m + n}",
                                         f"{a * a}^{m * n}"]
        expl = f"Stessa base: gli esponenti si sommano. {a}^{m} · {a}^{n} = {a}^({m}+{n}) = {a}^{m + n}."
    elif kind == "power":
        prompt = f"A quanto e' uguale ({a}^{m})^{n}?"
        right, wrong = f"{a}^{m * n}", [f"{a}^{m + n}", f"{a}^{m ** n}", f"{a * n}^{m}", f"{a ** n}^{n}", f"{a}^{n}",
                                         f"{a}^{m * n + 1}"]
        expl = f"Potenza di potenza: gli esponenti si moltiplicano. ({a}^{m})^{n} = {a}^({m}·{n}) = {a}^{m * n}."
    elif kind == "quotient":
        m = m + n
        prompt = f"A quanto e' uguale {a}^{m} : {a}^{n}?"
        right, wrong = f"{a}^{m - n}", [f"{a}^{m + n}", f"1^{m - n}", f"{a}^{m * n}", f"{a}^{n - m}", f"{a * a}^{m - n}"]
        expl = f"Stessa base: nella divisione gli esponenti si sottraggono. {a}^{m} : {a}^{n} = {a}^{m - n}."
    elif kind == "negative":
        k = rng.randint(1, 2 if d == 1 else 3)
        prompt = f"Quanto vale {a}^(-{k})?"
        right, wrong = frac(F(1, a ** k)), [str(-a ** k), frac(F(-1, a ** k)), str(a ** k), frac(F(1, a * k)),
                                             str(-a * k)]
        expl = f"Un esponente negativo vuol dire il reciproco: {a}^(-{k}) = 1/{a}^{k} = {frac(F(1, a ** k))}."
    elif kind == "expeq":
        k = rng.randint(1, 3)
        e = rng.randint(2, 5)
        target = a ** e
        prompt = f"Qual e' la soluzione dell'equazione {a}^(x + {k}) = {target}?"
        right, wrong = f"x = {e - k}", [f"x = {e + k}", f"x = {e}", f"x = {target - k}", f"x = {F(target, a) - k}",
                                         f"x = {-(e - k) if e != k else 1}"]
        expl = f"{target} = {a}^{e}, quindi x + {k} = {e} e x = {e - k}."
    elif kind == "mixed":
        k = rng.randint(1, m * n - 1)
        prompt = f"A quanto e' uguale ({a}^{m})^{n} : {a}^{k}?"
        right, wrong = f"{a}^{m * n - k}", [f"{a}^{m + n - k}", f"{a}^{m * n + k}", f"{a}^{m ** n - k}",
                                             f"{a}^{F(m * n, k)}" if (m * n) % k == 0 else f"{a}^{m * n}",
                                             f"{a}^{m + n + k}"]
        expl = (f"Prima la potenza di potenza: ({a}^{m})^{n} = {a}^{m * n}; poi la divisione con la stessa base: "
                f"{a}^{m * n} : {a}^{k} = {a}^({m * n} - {k}) = {a}^{m * n - k}.")
    else:
        a = rng.choice([2, 3])
        e = rng.choice([3, 5, 7] if a == 2 else [3, 5])
        b, target = a * a, a ** e
        prompt = f"Qual e' la soluzione dell'equazione {b}^x = {target}?"
        right = f"x = {frac(F(e, 2))}"
        wrong = [f"x = {e}", f"x = {2 * e}", f"x = {frac(F(target, b))}", f"x = {frac(F(e - 1, 2))}",
                 f"x = {frac(F(e + 1, 2))}"]
        expl = (f"Scrivi tutto con la stessa base {a}: {b} = {a}², quindi {b}^x = {a}^(2x); e {target} = {a}^{e}. "
                f"Allora 2x = {e} e x = {frac(F(e, 2))}.")
    return ask(rng, "esponenziali", prompt, right, wrong, expl)


LOG_PAIRS = [(2, 50), (4, 25), (5, 20), (20, 5), (8, 125), (4, 250), (25, 40), (2, 500), (5, 200), (50, 20)]


def gen_logs(rng, d):
    """d1: the value of a logarithm with a positive integer result; d2: negative results, sum and difference of
    logarithms; d3: power and root inside the logarithm, three logarithms combined."""
    kind = rng.choice({1: ["value"], 2: ["negvalue", "sum", "diff"], 3: ["power", "root", "combo"]}[d])
    if kind in ("value", "negvalue"):
        b = rng.choice([2, 3, 5, 10])
        e = rng.randint(0, 4) if kind == "value" else rng.randint(-3, -1)
        if b == 5 and e > 3:
            e = 3
        x = F(b) ** e
        arg = frac(x)
        if b == 10 and e < 0:
            arg = "0," + "0" * (-e - 1) + "1"
        prompt = f"Quanto vale log in base {b} di {arg}?"
        wrong = [-e, e + 1, e - 1, int(x) if x.denominator == 1 and x < 50 else b * e, F(1, e) if e else 1, b * e]
        expl = f"log in base {b} di {arg} e' l'esponente da dare a {b} per ottenere {arg}: {b}^{e} = {arg}, quindi {e}."
        return ask(rng, "esponenziali", prompt, F(e), [F(w) for w in wrong], expl, fmt=frac,
                   fallback=lambda r: F(e + r.randint(2, 6)))
    if kind == "sum":
        a, b = rng.choice(LOG_PAIRS)
        e = round(math.log10(a * b))
        prompt = f"Quanto vale log({a}) + log({b}), con log in base 10?"
        wrong = [a + b, e + 1, e - 1, a * b, 2 * e]
        expl = f"La somma di logaritmi e' il logaritmo del prodotto: log({a}) + log({b}) = log({a * b}) = {e}."
        return ask(rng, "esponenziali", prompt, e, wrong, expl)
    if kind == "diff":
        b = rng.choice([2, 3])
        k = rng.randint(2, 4)
        m = rng.randint(1, 3)
        x, y = b ** (k + m), b ** m
        prompt = f"Quanto vale log in base {b} di {x} meno log in base {b} di {y}?"
        wrong = [x - y, k + 2 * m, F(x, y), k + 1, -k]
        expl = (f"La differenza di logaritmi e' il logaritmo del quoziente: log({x}/{y}) = log in base {b} di "
                f"{x // y} = {k}.")
        return ask(rng, "esponenziali", prompt, F(k), [F(w) for w in wrong], expl, fmt=frac)
    if kind == "power":
        b = rng.choice([2, 3, 10])
        k = rng.randint(2, 5)
        j = rng.choice([2, 3])
        prompt = f"A quanto e' uguale log in base {b} di ({b}^{k})^{j}?"
        wrong = [k + j, k ** j, k, j ** k, 2 * j * k]
        expl = f"({b}^{k})^{j} = {b}^{j * k}, e il logaritmo in base {b} di {b}^{j * k} e' {j * k}."
        return ask(rng, "esponenziali", prompt, j * k, wrong, expl)
    if kind == "root":
        b = rng.choice([2, 3, 10])
        k = rng.choice([1, 3, 5])
        x = b ** k
        prompt = f"Quanto vale log in base {b} di √{x}?"
        wrong = [F(k), F(2 * k), F(x, 2), F(1, 2), F(k, 4)]
        expl = (f"√{x} = {x}^(1/2)" + (f" = {b}^({k}/2)" if k != 1 else "")
                + f": il logaritmo in base {b} e' l'esponente, {frac(F(k, 2))}.")
        return ask(rng, "esponenziali", prompt, F(k, 2), wrong, expl, fmt=frac,
                   fallback=lambda r: F(r.randint(1, 9), 2))
    b = rng.choice([2, 3])
    i, j, k = rng.randint(1, 4), rng.randint(1, 4), rng.randint(1, 4)
    prompt = (f"Quanto vale log in base {b} di {b ** i} + log in base {b} di {b ** j} - log in base {b} di {b ** k}?")
    right = i + j - k
    wrong = [i + j + k, i * j - k, b ** i + b ** j - b ** k, right + 1, right - 1, i - j - k]
    expl = (f"Logaritmo del prodotto e del quoziente: log in base {b} di ({b ** i} · {b ** j} : {b ** k}) = "
            f"{i} + {j} - {k} = {right}.")
    return ask(rng, "esponenziali", prompt, right, wrong, expl, fallback=lambda r: right + r.randint(2, 6))


FRACS = [F(1, 2), F(2, 3), F(3, 4), F(3, 5), F(5, 8), F(4, 7), F(7, 10), F(5, 6), F(2, 5)]


def gen_numbers(rng, d):
    """d1: percentage of a number, the largest of four fractions, scientific notation with small exponents;
    d2: one operation between fractions, GCD and LCM, larger exponents; d3: an expression with two operations between
    fractions (order of operations) and GCD/LCM of larger numbers."""
    kind = rng.choice({1: ["percent", "order", "sci"], 2: ["fractions", "gcd", "sci"], 3: ["expr", "expr", "gcd"]}[d])
    if kind == "fractions":
        a, b = rfrac(rng), rfrac(rng)
        op = rng.choice(["+", "-", "·", ":"])
        right = {"+": a + b, "-": a - b, "·": a * b, ":": a / b}[op]
        naive = F(a.numerator + b.numerator, a.denominator + b.denominator) if op == "+" else a * b
        wrong = [naive, a + b, a - b, a * b, a / b, b / a, -right]
        prompt = f"Quanto vale {frac(a)} {op} {frac(b)}?"
        expl = {"+": "Somma: denominatore comune, poi si sommano i numeratori.",
                "-": "Differenza: denominatore comune, poi si sottraggono i numeratori.",
                "·": "Prodotto: numeratore per numeratore, denominatore per denominatore.",
                ":": "Divisione: si moltiplica per il reciproco della seconda frazione."}[op]
        return ask(rng, "numeri", prompt, right, wrong, expl + f" Risultato ridotto: {frac(right)}.", fmt=frac,
                   fallback=lambda r: right + F(r.randint(1, 5), r.randint(2, 6)))
    if kind == "expr":
        a, b, c = (rfrac(rng, 5, 6) for _ in range(3))
        if rng.random() < 0.5:
            prompt = f"Quanto vale {frac(a)} + {frac(b)} · {frac(c)}?"
            right, naive = a + b * c, (a + b) * c
            expl = (f"Prima la moltiplicazione: {frac(b)} · {frac(c)} = {frac(b * c)}; poi la somma: "
                    f"{frac(a)} + {frac(b * c)} = {frac(right)}. Fare prima la somma e' l'errore classico.")
            wrong = [naive, a + b + c, a * b * c, a * b + c, a + b / c]
        else:
            prompt = f"Quanto vale {frac(a)} - {frac(b)} : {frac(c)}?"
            right, naive = a - b / c, (a - b) / c
            expl = (f"Prima la divisione: {frac(b)} : {frac(c)} = {frac(b)} · {frac(1 / c)} = {frac(b / c)}; poi la "
                    f"sottrazione: {frac(a)} - {frac(b / c)} = {frac(right)}.")
            wrong = [naive, a - b * c, (a - b) * c, b / c - a, a - c / b]
        return ask(rng, "numeri", prompt, right, wrong, expl, fmt=frac,
                   fallback=lambda r: right + F(r.randint(1, 5), r.randint(2, 6)))
    if kind == "percent":
        p = rng.choice([5, 10, 12, 15, 20, 25, 30, 40, 60, 75])
        n = rng.choice([40, 60, 80, 120, 150, 200, 240, 360, 400, 500])
        right = F(p * n, 100)
        wrong = [F(p * n, 10), n - right, right + 10, F(p * n, 1000), 2 * right]
        prompt = f"Quanto e' {pct(p)} di {n}?"
        expl = f"{pct(p).capitalize()} di {n} = {n} · {p}/100 = {it_num(float(right))}."
        return ask(rng, "numeri", prompt, right, wrong, expl, fmt=lambda v: it_num(float(v)),
                   fallback=lambda r: right + r.randint(1, 20))
    if kind == "gcd":
        g = rng.choice([2, 3, 4, 5, 6, 8, 9, 12] if d == 2 else [12, 14, 15, 18, 21, 24])
        a, b = g * rng.choice([2, 3, 5, 7]), g * rng.choice([4, 9, 11, 13])
        if rng.random() < 0.5:
            right = math.gcd(a, b)
            prompt = f"Qual e' il massimo comune divisore di {a} e {b}?"
            wrong = [a * b // right, right * 2, right // 2 if right > 2 else right + 3, min(a, b), 1]
            expl = f"Scomponi in fattori primi e prendi i fattori comuni con l'esponente minore: MCD = {right}."
        else:
            right = a * b // math.gcd(a, b)
            prompt = f"Qual e' il minimo comune multiplo di {a} e {b}?"
            wrong = [a * b, math.gcd(a, b), right // 2, right * 2, a + b]
            expl = (f"Fattori comuni e non comuni con l'esponente maggiore; oppure {a} · {b} : MCD = "
                    f"{a * b} : {math.gcd(a, b)} = {right}.")
        return ask(rng, "numeri", prompt, right, [w for w in wrong if w != right and w > 0], expl,
                   fallback=lambda r: right + r.randint(1, 30))
    if kind == "sci":
        mant = rng.choice([1.2, 2.5, 3.6, 4.5, 7.2, 8.1, 9.3])
        e = rng.choice([-3, 3, 4] if d == 1 else [-5, -4, 5, 6])
        value = F(str(mant)) * F(10) ** e
        if e < 0:
            digits = str(mant).replace(".", "")
            written = "0," + "0" * (-e - 1) + digits
        else:
            written = f"{int(value):,}".replace(",", ".")
        right = f"{it_num(mant)} · 10^{e}"
        wrong = [f"{it_num(mant)} · 10^{-e}", f"{it_num(mant)} · 10^{e + 1}", f"{it_num(mant)} · 10^{e - 1}",
                 f"{it_num(mant)} · 10^{e - 2}", f"{it_num(mant)} · 10^{e + 2}"]
        prompt = f"Come si scrive {written} in notazione scientifica?"
        expl = (f"Sposta la virgola fino ad avere una sola cifra diversa da zero prima della virgola: {it_num(mant)}; "
                f"{'a destra' if e < 0 else 'a sinistra'} di {abs(e)} posti, quindi 10^{e}.")
        return ask(rng, "numeri", prompt, right, wrong, expl)
    vals = sorted(rng.sample(FRACS, 4))
    right = frac(vals[-1])
    prompt = "Quale di questi numeri e' il piu' grande? " + ", ".join(frac(v) for v in rng.sample(vals, 4))
    wrong = [frac(v) for v in vals[:-1]] + ["Sono tutti uguali"]
    expl = "Confronta le frazioni come numeri decimali: " + ", ".join(f"{frac(v)} = {it_num(float(v))}" for v in vals) + "."
    return ask(rng, "numeri", prompt, right, wrong, expl)


TRIPLES = [(3, 4, 5), (6, 8, 10), (5, 12, 13), (8, 15, 17), (9, 12, 15), (7, 24, 25), (12, 16, 20)]


def gen_geometry(rng, d):
    """d1: perimeter of a rectangle, area of a triangle, area and length of a circle; d2: Pythagoras, area from the
    perimeter, scale factor and areas; d3: two steps (Pythagoras then area, circle from its length, scale and
    volumes)."""
    kind = rng.choice({1: ["rect_p", "triangle", "circle"], 2: ["pyth", "rect_a", "scale"],
                       3: ["pyth_area", "circle_from_c", "cube"]}[d])
    cm, cm2 = (lambda v: f"{v} cm"), (lambda v: f"{v} cm²")
    if kind == "pyth":
        a, b, c = rng.choice(TRIPLES)
        if rng.random() < 0.5:
            prompt = f"Un triangolo rettangolo ha i cateti lunghi {a} cm e {b} cm. Quanto e' lunga l'ipotenusa?"
            right, wrong = c, [a + b, c + 1, a * b // 2, abs(b - a) + c, c - 2]
            expl = f"Teorema di Pitagora: ipotenusa = √({a}² + {b}²) = √({a * a} + {b * b}) = √{c * c} = {c} cm."
        else:
            prompt = f"In un triangolo rettangolo l'ipotenusa e' {c} cm e un cateto {a} cm. Quanto e' l'altro cateto?"
            right, wrong = b, [c - a, c + a, b + 1, a * 2, b - 1]
            expl = f"Pitagora: cateto = √({c}² - {a}²) = √({c * c} - {a * a}) = √{b * b} = {b} cm."
        return ask(rng, "geometria", prompt, right, wrong, expl, fmt=cm)
    if kind == "pyth_area":
        a, b, c = rng.choice(TRIPLES)
        prompt = (f"In un triangolo rettangolo l'ipotenusa e' {c} cm e un cateto {a} cm. Qual e' l'area del "
                  f"triangolo?")
        right = F(a * b, 2)
        wrong = [F(a * c, 2), a * b, F(a * (c - a), 2), a * c, F(b * c, 2)]
        expl = (f"Prima l'altro cateto con Pitagora: √({c}² - {a}²) = {b} cm. I due cateti sono base e altezza: "
                f"area = {a} · {b} : 2 = {frac(right)} cm².")
        return ask(rng, "geometria", prompt, right, wrong, expl, fmt=lambda v: f"{it_num(float(v))} cm²")
    if kind in ("rect_p", "rect_a"):
        a, b = rng.randint(2, 15), rng.randint(2, 15)
        if a == b:
            b += 1
        if kind == "rect_p":
            prompt = f"Un rettangolo ha i lati di {a} cm e {b} cm. Qual e' il suo perimetro?"
            right, wrong = 2 * (a + b), [a * b, a + b, 4 * (a + b), 2 * a * b, 2 * (a + b) + 2]
            expl = f"Perimetro = 2 · ({a} + {b}) = {2 * (a + b)} cm."
            return ask(rng, "geometria", prompt, right, wrong, expl, fmt=cm)
        p = 2 * (a + b)
        prompt = f"Un rettangolo ha perimetro {p} cm e un lato di {a} cm. Qual e' la sua area?"
        right, wrong = a * b, [a * (p - a), p * a, a * b * 2, (p // 4) ** 2, a * (p // 2)]
        expl = f"L'altro lato e' {p} : 2 - {a} = {b} cm; area = {a} · {b} = {a * b} cm²."
        return ask(rng, "geometria", prompt, right, wrong, expl, fmt=cm2, fallback=lambda r: right + r.randint(1, 9))
    if kind == "circle":
        r = rng.randint(2, 10)
        if rng.random() < 0.5:
            prompt = f"Qual e' l'area di un cerchio di raggio {r} cm?"
            right, wrong = f"{r * r}π cm²", [f"{2 * r}π cm²", f"{4 * r * r}π cm²", f"{r}π cm²", f"{r * r} cm²",
                                              f"{2 * r * r}π cm²"]
            expl = f"Area = π · r² = π · {r}² = {r * r}π cm²."
        else:
            prompt = f"Qual e' la lunghezza di una circonferenza di diametro {2 * r} cm?"
            right, wrong = f"{2 * r}π cm", [f"{r}π cm", f"{4 * r}π cm", f"{r * r}π cm", f"{4 * r * r}π cm",
                                             f"{2 * r} cm"]
            expl = f"Circonferenza = π · diametro = 2 · π · r = {2 * r}π cm."
        return ask(rng, "geometria", prompt, right, wrong, expl)
    if kind == "circle_from_c":
        r = rng.randint(2, 10)
        prompt = f"Una circonferenza e' lunga {2 * r}π cm. Qual e' l'area del cerchio che racchiude?"
        right, wrong = f"{r * r}π cm²", [f"{4 * r * r}π cm²", f"{2 * r}π cm²", f"{r}π cm²", f"{2 * r * r}π cm²",
                                          f"{r * r} cm²"]
        expl = f"Dalla lunghezza 2πr = {2 * r}π si ricava r = {r} cm; poi area = π · r² = {r * r}π cm²."
        return ask(rng, "geometria", prompt, right, wrong, expl)
    if kind == "triangle":
        b, h = rng.randint(2, 12) * 2, rng.randint(2, 12)
        prompt = f"Un triangolo ha base {b} cm e altezza {h} cm. Qual e' la sua area?"
        right, wrong = b * h // 2, [b * h, b + h, 2 * b * h, (b + h) // 2, b * h // 4 if b * h % 4 == 0 else b * h + 1]
        expl = f"Area del triangolo = base · altezza : 2 = {b} · {h} : 2 = {b * h // 2} cm²."
        return ask(rng, "geometria", prompt, right, wrong, expl, fmt=cm2, fallback=lambda r: right + r.randint(1, 9))
    k = rng.randint(2, 4)
    if kind == "scale":
        area = rng.randint(3, 12)
        prompt = (f"Un quadrato ha area {area} cm². Se si moltiplica la lunghezza del suo lato per {k}, qual e' l'area "
                  f"del nuovo quadrato?")
        right, wrong = area * k * k, [area * k, area + k, area * 2 * k, area * k ** 3, area + k * k]
        expl = (f"Se le lunghezze si moltiplicano per {k}, le aree si moltiplicano per {k}² = {k * k}: "
                f"{area} · {k * k} = {area * k * k} cm².")
        return ask(rng, "geometria", prompt, right, wrong, expl, fmt=cm2)
    vol = rng.randint(2, 9)
    prompt = (f"Un cubo ha volume {vol} cm³. Se si moltiplica la lunghezza del suo spigolo per {k}, quante volte "
              f"diventa piu' grande il volume?")
    right, wrong = k ** 3, [k, k * k, 3 * k, k ** 3 * vol, 2 * k]
    expl = (f"Il volume dipende dal cubo delle lunghezze: se lo spigolo si moltiplica per {k}, il volume si moltiplica "
            f"per {k}³ = {k ** 3} (diventa {vol * k ** 3} cm³). Il volume di partenza non serve.")
    return ask(rng, "geometria", prompt, right, wrong, expl, fmt=lambda v: f"{v} volte")


# (people, "how many", group phrase, A, B, neither, both, only A)
GROUPS = [
    ("studenti", "Quanti", "In una classe di {n} studenti", "giocano a calcio", "giocano a tennis",
     "non praticano nessuno dei due sport", "praticano entrambi gli sport", "giocano solo a calcio"),
    ("persone", "Quante", "In un gruppo di {n} persone", "leggono gialli", "leggono fumetti",
     "non leggono ne' gialli ne' fumetti", "leggono sia gialli sia fumetti", "leggono solo gialli"),
    ("ragazzi", "Quanti", "In una classe di {n} ragazzi", "studiano inglese", "studiano spagnolo",
     "non studiano nessuna delle due lingue", "studiano entrambe le lingue", "studiano solo inglese"),
]


def gen_sets(rng, d):
    """d1: union and intersection of two small sets; d2: Venn problems (neither, both) and the difference A \\ B;
    d3: a Venn problem that needs an intermediate result (only one of the two) and operations among three sets."""
    kind = rng.choice({1: ["ops"], 2: ["venn", "venn", "ops"], 3: ["venn_only", "venn_only", "ops3"]}[d])
    if kind in ("venn", "venn_only"):
        total = rng.randint(25, 60)
        both = rng.randint(2, 10)
        a_only, b_only = rng.randint(3, 15), rng.randint(3, 15)
        none = total - both - a_only - b_only
        if none < 2:
            raise GenerationError("too many")
        A, B = a_only + both, b_only + both
        _, how, group, va, vb, vnone, vboth, vonly = rng.choice(GROUPS)
        group = group.format(n=total)
        q = "only" if kind == "venn_only" else rng.choice(["none", "both"])
        if q == "none":
            prompt = f"{group}, {A} {va}, {B} {vb} e {both} {vboth}. {how} {vnone}?"
            right, wrong = none, [total - A - B, total - A - B + 2 * both, both, total - both, total - A]
            expl = (f"Chi fa almeno una delle due cose: {A} + {B} - {both} = {A + B - both} (chi fa entrambe e' "
                    f"contato due volte). Restano {total} - {A + B - both} = {none}.")
        elif q == "both":
            prompt = f"{group}, {A} {va} e {B} {vb}; {none} {vnone}. {how} {vboth}?"
            right, wrong = both, [A + B - total, total - none, A + B, both + none, A - B if A != B else both + 1]
            expl = (f"Chi fa almeno una cosa: {total} - {none} = {total - none}. Ma {A} + {B} = {A + B}: la differenza "
                    f"{A + B} - {total - none} = {both} e' chi e' contato due volte, cioe' chi fa entrambe.")
        else:
            prompt = f"{group}, {A} {va} e {B} {vb}; {none} {vnone}. {how} {vonly}?"
            right, wrong = a_only, [A, both, total - none - B + 1, A - none, b_only if b_only != a_only else A + 1]
            expl = (f"Prima quanti fanno entrambe: chi fa almeno una cosa e' {total} - {none} = {total - none}, e "
                    f"{A} + {B} - {total - none} = {both}. Poi solo la prima: {A} - {both} = {a_only}.")
        return ask(rng, "insiemi", prompt, right, [w for w in wrong if w >= 0], expl,
                   fallback=lambda r: right + r.randint(1, 8))

    def fmt(s):
        return "{" + ", ".join(str(x) for x in sorted(s)) + "}" if s else "∅ (insieme vuoto)"
    if kind == "ops3":
        U = list(range(1, 11))
        A, B, C = (set(rng.sample(U, 4)) for _ in range(3))
        form = rng.choice(["(A ∪ B) ∩ C", "(A ∩ B) ∪ C", "A ∩ (B ∪ C)", "(A ∪ B) \\ C"])
        calc = {"(A ∪ B) ∩ C": lambda a, b, c: (a | b) & c, "(A ∩ B) ∪ C": lambda a, b, c: (a & b) | c,
                "A ∩ (B ∪ C)": lambda a, b, c: a & (b | c), "(A ∪ B) \\ C": lambda a, b, c: (a | b) - c}
        res = calc[form](A, B, C)
        wrong = [calc[f](A, B, C) for f in calc if f != form] + [A | B | C, A & B & C, (A | B) - (A & B)]
        prompt = f"Dati A = {fmt(A)}, B = {fmt(B)} e C = {fmt(C)}, quanto vale {form}?"
        return ask(rng, "insiemi", prompt, frozenset(res), [frozenset(w) for w in wrong],
                   f"Prima l'operazione tra parentesi, poi l'altra: {form} = {fmt(res)}.", fmt=fmt,
                   fallback=lambda r: frozenset(r.sample(U, 3)))
    U = list(range(1, 11 if d == 1 else 13))
    size = 4 if d == 1 else 5
    A = sorted(rng.sample(U, size))
    B = sorted(rng.sample(U, size))
    op = rng.choice(["∩", "∪"] if d == 1 else ["∩", "∪", "\\"])
    res = {"∩": set(A) & set(B), "∪": set(A) | set(B), "\\": set(A) - set(B)}[op]
    wrong = [set(A) & set(B), set(A) | set(B), set(A) - set(B), set(B) - set(A), set(A) ^ set(B)]
    name = {"∩": "intersezione (elementi comuni)", "∪": "unione (elementi di almeno uno dei due)",
            "\\": "differenza A \\ B (elementi di A che non stanno in B)"}[op]
    prompt = f"Dati A = {fmt(A)} e B = {fmt(B)}, quanto vale A {op} B?"
    return ask(rng, "insiemi", prompt, frozenset(res), [frozenset(w) for w in wrong], f"{name}: {fmt(res)}.", fmt=fmt,
               fallback=lambda r: frozenset(r.sample(U, 3)))


def _lin(p, q, name="f⁻¹(x)"):
    """name = p·x + q, written without ambiguous slashes: x/5 rather than 1/5x."""
    p, q = F(p), F(q)
    if p.denominator == 1:
        px = "x" if p == 1 else "-x" if p == -1 else f"{p.numerator}x"
    else:
        sign = "-" if p < 0 else ""
        num = abs(p.numerator)
        px = f"{sign}{'' if num == 1 else num}x/{p.denominator}"
    if q == 0:
        return f"{name} = {px}"
    return f"{name} = {px} {'+' if q > 0 else '-'} {frac(abs(q))}"


def gen_functions(rng, d):
    """d1: value of a linear function, domain; d2: value of a quadratic function, composition f(g(x)), slope of a
    line; d3: inverse function, composition in the other order g(f(x)), slope with fractions."""
    kind = rng.choice({1: ["eval1", "domain"], 2: ["eval", "compose", "slope"],
                       3: ["inverse", "compose_rev", "slope"]}[d])
    a, b = rng.choice([-4, -3, -2, 2, 3, 4, 5]), rng.randint(-6, 6)
    if kind == "eval1":
        x = rng.randint(-5, 5)
        right = a * x + b
        prompt = f"Data f(x) = {poly((a, 'x'), (b, ''))}, quanto vale f({x})?"
        wrong = [a + x + b, a * x - b, -a * x + b, a * (x + b), right + a]
        expl = f"Sostituisci x = {x}: f({x}) = {a} · ({x}){' ' + signed(b) if b else ''} = {right}."
        return ask(rng, "funzioni", prompt, right, wrong, expl, fallback=lambda r: right + r.randint(1, 9))
    if kind == "eval":
        x = rng.randint(-4, 4)
        c = rng.choice(nonzero(-3, 3))
        right = a * x * x + c
        prompt = f"Data f(x) = {poly((a, 'x²'), (c, ''))}, quanto vale f({x})?"
        wrong = [(a * x) ** 2 + c, a * x * x - c, -a * x * x + c, a * 2 * x + c, right + a]
        expl = f"f({x}) = {a} · ({x})² {signed(c)} = {a} · {x * x} {signed(c)} = {right}. Prima la potenza, poi il prodotto."
        return ask(rng, "funzioni", prompt, right, wrong, expl, fallback=lambda r: right + r.randint(1, 9))
    if kind in ("compose", "compose_rev"):
        c = rng.choice(nonzero(-5, 5))
        x = rng.randint(-3, 3)
        g = x * x + c
        f_of_g = a * g + b
        g_of_f = (a * x + b) ** 2 + c
        fs, gs = poly((a, "x"), (b, "")), poly((1, "x²"), (c, ""))
        if kind == "compose":
            right, swapped, q = f_of_g, g_of_f, "f(g"
            expl = f"Prima g({x}) = {x * x} {signed(c)} = {g}; poi f({g}) = {a} · ({g}){' ' + signed(b) if b else ''} = {right}."
        else:
            right, swapped, q = g_of_f, f_of_g, "g(f"
            fx = a * x + b
            expl = f"Prima f({x}) = {a} · ({x}){' ' + signed(b) if b else ''} = {fx}; poi g({fx}) = ({fx})² {signed(c)} = {right}."
        wrong = [swapped, a * x + b + g, a * g, g + b, right + 2 * a]
        prompt = f"Date f(x) = {fs} e g(x) = {gs}, quanto vale {q}({x}))?"
        return ask(rng, "funzioni", prompt, right, wrong, expl, fallback=lambda r: right + r.randint(1, 9))
    if kind == "domain":
        k = rng.randint(-6, 6)
        inside = poly((1, "x"), (-k, ""))
        if rng.random() < 0.5:
            prompt = f"Qual e' il dominio della funzione f(x) = √({inside})?" if k else "Qual e' il dominio della funzione f(x) = √x?"
            right = f"x ≥ {k}"
            wrong = [f"x > {k}", f"x ≥ {-k}", f"x ≤ {k}", f"x ≠ {k}", "tutti i numeri reali"]
            expl = f"Sotto la radice quadrata serve un numero ≥ 0: {inside} ≥ 0, cioe' x ≥ {k}."
        else:
            prompt = f"Qual e' il dominio della funzione f(x) = 1 / ({inside})?" if k else "Qual e' il dominio della funzione f(x) = 1 / x?"
            right = f"x ≠ {k}"
            wrong = [f"x > {k}", f"x ≠ {-k}", f"x ≥ {k}", "tutti i numeri reali", "x ≠ 0", "x ≠ 1"]
            expl = f"Il denominatore non puo' essere zero: {inside} ≠ 0, cioe' x ≠ {k}."
        return ask(rng, "funzioni", prompt, right, [w for w in wrong if w != right], expl)
    if kind == "slope":
        x1, x2 = rng.sample(range(-5, 6), 2)
        m = rng.choice([-3, -2, -1, 1, 2, 3] if d == 2 else [F(1, 2), F(-1, 2), F(3, 2), F(-3, 2), F(2, 3), F(-2, 3)])
        if d == 3 and (x2 - x1) % F(m).denominator:
            x2 = x1 + F(m).denominator * rng.choice([1, 2, -1])
        q = rng.randint(-4, 4)
        y1, y2 = m * x1 + q, m * x2 + q
        prompt = f"Qual e' il coefficiente angolare della retta che passa per ({x1}; {frac(y1)}) e ({x2}; {frac(y2)})?"
        wrong = [1 / F(m), -F(m), -1 / F(m), F(m) + 1, 2 / F(m)]
        expl = (f"m = (y2 - y1) / (x2 - x1) = ({frac(y2)} - ({frac(y1)})) / ({x2} - ({x1})) = {frac(y2 - y1)} / "
                f"{x2 - x1} = {frac(m)}.")
        return ask(rng, "funzioni", prompt, F(m), [F(w) for w in wrong], expl, fmt=frac,
                   fallback=lambda r: F(m) + r.randint(2, 5))
    if b == 0:
        b = rng.choice(nonzero(-6, 6))
    prompt = f"Qual e' la funzione inversa di f(x) = {poly((a, 'x'), (b, ''))}?"
    right = _lin(F(1, a), F(-b, a))
    wrong = [_lin(F(1, a), F(b, a)), _lin(F(-a), F(b)), _lin(F(1, a), F(-b)), _lin(F(a), F(-b)), _lin(F(-1, a), F(b, a))]
    expl = f"Scrivi y = {poly((a, 'x'), (b, ''))} e ricava x: x = (y {signed(-b)}) / {a}; poi scambia i nomi: {right}."
    return ask(rng, "funzioni", prompt, right, [w for w in wrong if w != right], expl)


# ---------------------------------------------------------------- ragionamento numerico
def gen_sequence(rng, d):
    """d1: arithmetic and geometric sequences; d2: growing differences, squares, two alternating sequences;
    d3: Fibonacci-like, double plus one, alternating and shifted squares."""
    kind = rng.choice({1: ["arith", "geom"], 2: ["diffs", "squares", "alt", "arith"],
                       3: ["fib", "double1", "alt", "squares"]}[d])
    n = 5
    if kind == "arith":
        a, r = rng.randint(-10, 30), rng.choice([-7, -5, -4, -3, 3, 4, 6, 7, 9, 11])
        seq = [a + i * r for i in range(n + 1)]
        rule = f"si aggiunge sempre {r}" if r > 0 else f"si toglie sempre {-r}"
    elif kind == "geom":
        a, r = rng.randint(1, 5), rng.choice([2, 3, -2])
        seq = [a * r ** i for i in range(n + 1)]
        rule = f"si moltiplica sempre per {r}"
    elif kind == "diffs":
        a, s = rng.randint(1, 20), rng.randint(1, 4)
        seq = [a]
        for i in range(n):
            seq.append(seq[-1] + s + i)
        rule = f"le differenze crescono di 1: +{s}, +{s + 1}, +{s + 2}..."
    elif kind == "alt":
        a, b = rng.randint(1, 20), rng.randint(20, 60)
        r1, r2 = rng.choice([2, 3, 5]), rng.choice([-1, -2, -4, 4])
        seq = []
        for i in range(n + 1):
            seq.append(a + (i // 2) * r1 if i % 2 == 0 else b + (i // 2) * r2)
        step2 = f"si aggiunge {r2}" if r2 > 0 else f"si toglie {-r2}"
        rule = f"sono due successioni alternate: nelle posizioni dispari si aggiunge {r1}, nelle pari {step2}"
    elif kind == "fib":
        a, b = rng.randint(1, 5), rng.randint(2, 8)
        seq = [a, b]
        while len(seq) < n + 1:
            seq.append(seq[-1] + seq[-2])
        rule = "ogni numero e' la somma dei due precedenti"
    elif kind == "squares":
        s, k = rng.randint(1, 4), (rng.choice([0, 1, -1]) if d == 2 else rng.choice([2, 3, -2, -3]))
        seq = [(s + i) ** 2 + k for i in range(n + 1)]
        rule = "quadrati consecutivi" + (f" piu' {k}" if k > 0 else f" meno {-k}" if k < 0 else "")
    else:
        a = rng.randint(1, 6)
        seq = [a]
        for _ in range(n):
            seq.append(seq[-1] * 2 + 1)
        rule = "ogni numero e' il doppio del precedente piu' 1"
    shown, right = seq[:n], seq[n]
    diff = seq[n - 1] - seq[n - 2]
    wrong = [seq[n - 1] + diff, right + 1, right - 1, right + diff, seq[n - 1] * 2, right + 2]
    prompt = "Quale numero continua la successione " + ", ".join(str(x) for x in shown) + ", ...?"
    return ask(rng, "successioni", prompt, right, wrong, f"Regola: {rule}. Il numero successivo e' {right}.",
               fallback=lambda r: right + r.randint(3, 12))


def euro(v):
    return f"{it_num(float(v))} euro"


def gen_percent(rng, d):
    """d1: percentage change, price before a discount; d2: two discounts in a row, price before a bigger discount;
    d3: increase then decrease, the decrease that undoes an increase, price before an increase."""
    kind = rng.choice({1: ["change", "reverse"], 2: ["double", "reverse", "change"],
                       3: ["updown", "upthendown", "reverse_up"]}[d])
    if kind == "double":
        p = rng.choice([100, 200, 80, 150, 250, 50, 400])
        a, b = rng.choice([(20, 10), (10, 10), (30, 20), (25, 20), (50, 20), (20, 25)])
        right = F(p) * (100 - a) / 100 * (100 - b) / 100
        prompt = (f"Un oggetto costa {p} euro. Viene scontato {pct(a, 'del')} e poi {pct(b, 'del')} sul nuovo prezzo. "
                  f"Quanto costa ora?")
        wrong = [F(p) * (100 - a - b) / 100, F(p) * (a + b) / 100, F(p) * (100 - a) / 100, right + 5, right - 5]
        expl = (f"Gli sconti si applicano uno dopo l'altro, non si sommano: {p} · {it_num((100 - a) / 100)} · "
                f"{it_num((100 - b) / 100)} = {euro(right)} (uno sconto unico {pct(100 - right * 100 / p, 'del')}).")
        return ask(rng, "percentuali", prompt, right, wrong, expl, fmt=euro)
    if kind == "upthendown":
        p = rng.choice([50, 80, 100, 200, 400])
        a, b = rng.choice([(20, 20), (10, 10), (50, 50), (30, 10), (20, 10), (25, 20)])
        right = F(p) * (100 + a) / 100 * (100 - b) / 100
        prompt = (f"Un prezzo di {p} euro aumenta {pct(a, 'del')} e poi il nuovo prezzo diminuisce {pct(b, 'del')}. "
                  f"Qual e' il prezzo finale?")
        wrong = [F(p) * (100 + a - b) / 100, F(p) * (100 - a) / 100 * (100 + b) / 100, F(p) * (100 + a) / 100,
                 right + 10, F(p) * (100 - b) / 100]
        expl = (f"Le percentuali si applicano una dopo l'altra, ognuna sul prezzo del momento: {p} · "
                f"{it_num((100 + a) / 100)} · {it_num((100 - b) / 100)} = {euro(right)}. Non si possono sommare "
                f"+{a}% e -{b}%.")
        return ask(rng, "percentuali", prompt, right, wrong, expl, fmt=euro, fallback=lambda r: right + r.randint(1, 20))
    if kind in ("reverse", "reverse_up"):
        prices = [40, 50, 60, 80, 120, 150, 200, 250]
        if kind == "reverse":
            s = rng.choice([10, 20, 25, 50] if d == 1 else [15, 30, 40, 60])
            # a whole number of euro now, so that every choice is in euro and cents
            orig = rng.choice([x for x in prices if x * (100 - s) % 100 == 0])
            now = F(orig) * (100 - s) / 100
            prompt = f"Dopo uno sconto {pct(s, 'del')} un paio di scarpe costa {euro(now)}. Quanto costava prima?"
            wrong = [now * (100 + s) / 100, now + s, now * (100 - s) / 100, now * 2, F(orig) + 10]
            expl = (f"Il prezzo scontato e' {pct(100 - s)} di quello vecchio: prezzo = {it_num(float(now))} : "
                    f"{it_num((100 - s) / 100)} = {orig} euro. Aggiungere {pct(s)} al prezzo scontato e' sbagliato.")
        else:
            s = rng.choice([10, 20, 25, 50])
            orig = rng.choice([x for x in prices if x * (100 + s) % 100 == 0])
            now = F(orig) * (100 + s) / 100
            prompt = f"Dopo un aumento {pct(s, 'del')} un abbonamento costa {euro(now)}. Quanto costava prima?"
            wrong = [now * (100 - s) / 100, now - s, now * (100 + s) / 100, F(orig) - 10, now / 2]
            expl = (f"Il prezzo nuovo e' {pct(100 + s)} di quello vecchio: prezzo = {it_num(float(now))} : "
                    f"{it_num((100 + s) / 100)} = {orig} euro. Togliere {pct(s)} al prezzo nuovo e' sbagliato.")
        return ask(rng, "percentuali", prompt, F(orig), wrong, expl, fmt=euro, fallback=lambda r: F(orig) + r.randint(1, 20))
    if kind == "updown":
        p = rng.choice([25, 100, 150, 300, 400])
        q = F(100 * p, 100 + p)
        prompt = (f"Un prezzo aumenta {pct(p, 'del')}. Di quale percentuale deve diminuire il nuovo prezzo per tornare a "
                  f"quello di partenza?")
        wrong = [w for w in [F(p), F(p, 2), q / 2, 100 - q, q + 10] if 0 < w < 100]
        expl = (f"Dopo l'aumento il prezzo e' {100 + p}/100 di prima. Per tornare indietro serve togliere {p}/{100 + p} "
                f"del nuovo prezzo, cioe' {pct(q)}. Non lo stesso {p}%: la base e' cambiata.")
        return ask(rng, "percentuali", prompt, q, wrong, expl, fmt=lambda v: f"{it_num(float(v))}%",
                   fallback=lambda r: F(5 * r.randint(1, 19)))
    a = rng.choice([40, 50, 80, 120, 200, 250])
    # only the changes that give a whole number of people: b is exact, so the key is exact
    p = rng.choice([x for x in (10, 20, 25, 40, 50, 75) if a * x % 100 == 0])
    sign = rng.choice([1, -1])
    b = a + sign * a * p // 100
    prompt = f"Gli iscritti a un corso passano da {a} a {b}. Di quanto sono cambiati in percentuale?"
    word = "aumento" if sign > 0 else "diminuzione"
    other = "diminuzione" if sign > 0 else "aumento"
    right = f"{word} {pct(p, 'del')}"
    wrong = [f"{other} {pct(p, 'del')}", f"{word} {pct(abs(b - a), 'del')}", f"{word} {pct(p * 2, 'del')}",
             f"{word} {pct(100 - p, 'del')}",
             f"{word} {pct(abs(b - a) * 100 // b, 'del')}" if (abs(b - a) * 100) % b == 0 else f"{word} {pct(p + 5, 'del')}"]
    expl = f"Variazione percentuale = (nuovo - vecchio) / vecchio · 100 = ({b} - {a}) / {a} · 100 = {sign * p}%."
    return ask(rng, "percentuali", prompt, right, wrong, expl)


def gen_probability(rng, d):
    """d1: one die, one draw from an urn; d2: sum of two dice, exactly k heads; d3: two draws without replacement,
    at least one head (the complement)."""
    kind = rng.choice({1: ["dice", "urn"], 2: ["dice2", "coins"], 3: ["urn2", "atleast"]}[d])
    if kind == "dice":
        target = rng.choice(["pari", "maggiore di 4", "multiplo di 3", "primo"])
        good = {"pari": [2, 4, 6], "maggiore di 4": [5, 6], "multiplo di 3": [3, 6], "primo": [2, 3, 5]}[target]
        right = F(len(good), 6)
        prompt = f"Lanciando un dado a sei facce, qual e' la probabilita' di ottenere un numero {target}?"
        wrong = [F(1, 6), F(len(good), 5), F(6 - len(good), 6), F(1, len(good)), F(len(good), 12), F(1, 4)]
        expl = (f"Casi favorevoli {', '.join(map(str, good))}: {len(good)} su 6. Probabilita' = {len(good)}/6 = "
                f"{frac(right)}.")
        return ask(rng, "percentuali", prompt, right, wrong, expl, fmt=frac)
    if kind == "dice2":
        s = rng.choice([2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12])
        ways = sum(1 for a in range(1, 7) for b in range(1, 7) if a + b == s)
        right = F(ways, 36)
        prompt = f"Lanciando due dadi, qual e' la probabilita' che la somma sia {s}?"
        wrong = [F(1, 11), F(1, 12), F(ways, 12) if ways < 12 else F(1, 2), F(1, 6), F(1, 9), F(ways + 1, 36), F(ways, 21)]
        expl = (f"I casi possibili sono 6 · 6 = 36; le coppie con somma {s} sono {ways}: probabilita' {ways}/36"
                + (f" = {frac(right)}." if frac(right) != f"{ways}/36" else "."))
        return ask(rng, "percentuali", prompt, right, wrong, expl, fmt=frac)
    if kind == "coins":
        n = rng.choice([2, 3, 4])
        k = rng.randint(0, n)
        right = F(math.comb(n, k), 2 ** n)
        what = "nessuna testa" if k == 0 else "esattamente una testa" if k == 1 else f"esattamente {k} teste"
        prompt = f"Lanciando {n} monete, qual e' la probabilita' di ottenere {what}?"
        wrong = [F(1, 2 ** n), F(k, n) if k else F(1, n + 1), F(1, n + 1), F(1, 2), F(math.comb(n, k), 2 ** (n + 1))]
        expl = (f"Ci sono 2^{n} = {2 ** n} esiti, tutti ugualmente probabili; quelli con {what.replace('esattamente ', '')} "
                f"sono {math.comb(n, k)}. Probabilita' = {math.comb(n, k)}/{2 ** n} = {frac(right)}.")
        return ask(rng, "percentuali", prompt, right, wrong, expl, fmt=frac, fallback=lambda r: F(r.randint(1, 7), 16))
    if kind == "atleast":
        n = rng.choice([2, 3, 4, 5])
        right = 1 - F(1, 2 ** n)
        prompt = f"Lanciando {n} monete, qual e' la probabilita' di ottenere almeno una testa?"
        wrong = [F(1, 2 ** n), F(n, 2 ** n), F(1, 2), F(n, n + 1), 1 - F(n, 2 ** n), F(2 ** n - 1, 2 ** (n + 1))]
        expl = (f"Conviene il contrario: \"nessuna testa\" e' un solo esito su 2^{n} = {2 ** n}, probabilita' 1/{2 ** n}. "
                f"Quindi almeno una testa: 1 - 1/{2 ** n} = {frac(right)}.")
        return ask(rng, "percentuali", prompt, right, wrong, expl, fmt=frac, fallback=lambda r: F(r.randint(1, 30), 32))
    red, blue = rng.randint(2, 7), rng.randint(2, 7)
    tot = red + blue
    if kind == "urn":
        right = F(red, tot)
        prompt = f"Un'urna contiene {red} palline rosse e {blue} blu. Qual e' la probabilita' di estrarre una rossa?"
        wrong = [F(red, blue), F(blue, tot), F(1, tot), F(1, 2), F(red, tot + 1), F(1, red)]
        expl = f"Casi favorevoli {red}, possibili {tot}: {red}/{tot} = {frac(right)}."
        return ask(rng, "percentuali", prompt, right, wrong, expl, fmt=frac, fallback=lambda r: F(r.randint(1, 9), 11))
    right = F(red, tot) * F(red - 1, tot - 1)
    prompt = (f"Un'urna contiene {red} palline rosse e {blue} blu. Se ne estraggono due, senza rimettere la prima "
              f"nell'urna. Qual e' la probabilita' che siano entrambe rosse?")
    wrong = [F(red, tot) ** 2, F(red, tot) * F(red - 1, tot), F(red, tot), F(2 * red, tot),
             F(red, tot) * F(red, tot - 1) if red < tot - 1 else F(1, 3)]
    expl = (f"Prima rossa: {red}/{tot}. Poi nell'urna restano {red - 1} rosse su {tot - 1}: {red - 1}/{tot - 1}. "
            f"Le probabilita' si moltiplicano: {frac(right)}.")
    return ask(rng, "percentuali", prompt, right, wrong, expl, fmt=frac, fallback=lambda r: F(r.randint(1, 9), 23))


def hours(v):
    """A time in hours, the Italian way: 1 ora, 2 ore e 24 minuti, 45 minuti (always whole minutes here)."""
    v = F(v)
    h = int(v)
    m = (v - h) * 60
    if m.denominator != 1:
        raise GenerationError("not a whole number of minutes")
    m = int(m)
    if not h:
        return f"{m} minuti"
    out = f"{h} {'ora' if h == 1 else 'ore'}"
    return out + (f" e {m} minuti" if m else "")


# (mother, daughter, ratio): every pair has at least 18 years between mother and daughter, the mother at most 60
def _ages(rng):
    k = rng.choice([2, 3, 4])
    lo, hi = {2: (20, 30), 3: (9, 15), 4: (6, 10)}[k]
    child = rng.randint(lo, hi)
    return k * child, child, k


def gen_problem(rng, d):
    """d1: time from distance and speed, inverse proportion; d2: working together, ages, the mark for an average;
    d3: average speed of a round trip, ages from a difference and a future ratio, the mark for an average."""
    kind = rng.choice({1: ["speed", "proportion"], 2: ["work", "ages", "average"], 3: ["avgspeed", "ages2", "average"]}[d])
    if kind == "work":
        a, b = rng.choice([(2, 3), (3, 6), (4, 12), (6, 12), (2, 6), (4, 6), (3, 12), (5, 20), (10, 15), (12, 6)])
        right = F(a * b, a + b)
        prompt = (f"Anna da sola dipinge una stanza in {a} ore, Bruno da solo in {b} ore. Lavorando insieme, in quanto "
                  f"tempo dipingono la stanza?")
        wrong = [F(a + b, 2), F(a + b), F(abs(b - a)), right + F(1, 2), F(a * b, 2 * (a + b)), right + 1]
        expl = (f"In un'ora Anna fa 1/{a} della stanza e Bruno 1/{b}: insieme 1/{a} + 1/{b} = {frac(F(1, a) + F(1, b))}. "
                f"Il tempo e' il reciproco: " + (f"{frac(right)} ore = " if right.denominator != 1 else "")
                + f"{hours(right)}.")
        return ask(rng, "problemi", prompt, right, [w for w in wrong if w > 0], expl, fmt=hours,
                   fallback=lambda r: right + F(r.randint(1, 8), 4))
    if kind == "speed":
        v = rng.choice([40, 50, 60, 80, 90, 100, 120])
        t = rng.choice([F(1, 2), F(3, 2), F(2), F(5, 2), F(3), F(3, 4)])
        dist = v * t
        if dist.denominator != 1:
            raise GenerationError("distance")
        prompt = f"Un'auto percorre {dist} km a {v} km/h costanti. Quanto tempo impiega?"
        wrong = [t + F(1, 2), F(v, dist), t * 2, t - F(1, 4) if t > F(1, 4) else t + 1, F(dist, 100)]
        expl = f"Tempo = spazio : velocita' = {dist} : {v} = {frac(t)} h = {hours(t)}."
        return ask(rng, "problemi", prompt, t, wrong, expl, fmt=hours, fallback=lambda r: t + F(r.randint(1, 8), 4))
    if kind == "avgspeed":
        a, b = rng.choice([(60, 40), (90, 60), (120, 60), (120, 80), (80, 120), (60, 30)])
        dd = rng.choice([120, 240, 360, 480])
        right = F(2 * a * b, a + b)
        prompt = (f"Un'auto va da A a B ({dd} km) a {a} km/h e torna da B ad A a {b} km/h. "
                  f"Qual e' la velocita' media sull'intero viaggio?")
        wrong = [F(a + b, 2), F(a + b), right + 5, F(abs(a - b)), right - 4]
        expl = (f"Velocita' media = spazio totale : tempo totale = {2 * dd} : ({dd}/{a} + {dd}/{b}) = {frac(right)} km/h. "
                f"Non e' la media delle due velocita' ({frac(F(a + b, 2))}): al ritorno si sta piu' tempo in strada.")
        return ask(rng, "problemi", prompt, right, wrong, expl, fmt=lambda x: f"{it_num(float(x))} km/h")
    if kind == "ages":
        parent, child, k = _ages(rng)
        years = rng.randint(2, 12)
        total = parent + child + 2 * years
        times = {2: "il doppio", 3: "il triplo", 4: "il quadruplo"}[k]
        prompt = (f"Oggi Paola ha {times} dell'eta' di sua figlia Sofia. Tra {years} anni la somma delle loro eta' sara' "
                  f"{total}. Quanti anni ha oggi Sofia?")
        wrong = [child + years, total // (k + 1), child + 1, child * 2, parent, child - 2]
        expl = (f"Sofia = s, Paola = {k}s. Tra {years} anni: (s + {years}) + ({k}s + {years}) = {total}, cioe' "
                f"{k + 1}s = {parent + child}, s = {child} (e Paola ha {parent} anni).")
        return ask(rng, "problemi", prompt, child, [w for w in wrong if w > 0], expl,
                   fallback=lambda r: child + r.randint(2, 6))
    if kind == "ages2":
        for _ in range(100):
            k = rng.choice([2, 3])
            child, years = rng.randint(3, 25), rng.randint(2, 12)
            gap = (k - 1) * (child + years)
            if 20 <= gap <= 38 and child + gap <= 60:
                break
        else:
            raise GenerationError("ages")
        times = {2: "il doppio", 3: "il triplo"}[k]
        prompt = (f"Paola ha {gap} anni piu' di sua figlia Sofia. Tra {years} anni Paola avra' {times} dell'eta' di "
                  f"Sofia. Quanti anni ha oggi Sofia?")
        wrong = [child + years, gap, child + 1, child - 1, k * child, gap - years]
        expl = (f"Sofia = s, Paola = s + {gap}. Tra {years} anni: s + {gap} + {years} = {k}(s + {years}), cioe' "
                f"{k - 1}s = {gap + years - k * years}, s = {child} (e Paola ha {child + gap} anni).")
        return ask(rng, "problemi", prompt, child, [w for w in wrong if w > 0], expl,
                   fallback=lambda r: child + r.randint(2, 6))
    if kind == "proportion":
        w1 = rng.choice([2, 3, 4, 6])
        days1 = rng.choice([6, 8, 9, 12, 18])
        w2 = rng.choice([x for x in (2, 3, 4, 6, 8, 9, 12) if x != w1 and (w1 * days1) % x == 0])
        right = w1 * days1 // w2
        prompt = (f"{w1} operai costruiscono un muro in {days1} giorni. Quanti giorni servono a {w2} operai che lavorano "
                  f"allo stesso ritmo?")
        wrong = [days1 * w2 // w1 if (days1 * w2) % w1 == 0 else days1 + 1, days1 + w1 - w2, days1, right + 2,
                 right - 1 if right > 2 else right + 3]
        expl = (f"Proporzionalita' inversa: piu' operai, meno giorni. Il lavoro e' {w1} · {days1} = {w1 * days1} "
                f"giorni-operaio; con {w2} operai: {w1 * days1} : {w2} = {right} giorni.")
        return ask(rng, "problemi", prompt, right, [w for w in wrong if w > 0], expl,
                   fallback=lambda r: right + r.randint(2, 6))
    n = rng.randint(3, 5)
    marks = [rng.randint(18, 30) for _ in range(n)]
    target = rng.randint(24, 28)
    need = target * (n + 1) - sum(marks)
    if not 18 <= need <= 30:
        raise GenerationError("mark")
    prompt = (f"Giulia ha dato {n} esami con voti " + ", ".join(map(str, marks)) +
              f". Che voto deve prendere al prossimo esame per avere la media esatta di {target}?")
    wrong = [target, need + 1, need - 1, round(sum(marks) / n), 2 * target - round(sum(marks) / n)]
    expl = (f"Con {n + 1} esami e media {target} la somma deve essere {target} · {n + 1} = {target * (n + 1)}. "
            f"Ora la somma e' {sum(marks)}: serve {target * (n + 1)} - {sum(marks)} = {need}.")
    return ask(rng, "problemi", prompt, need, [w for w in wrong if w != need], expl,
               fallback=lambda r: need + r.randint(2, 5))


# version 2 (12/2026): difficulty levels, no repeated values among the choices, exact percentage changes, realistic
# ages, Italian fixes. Old version-1 ids stop rendering and drop out of the review list.
GENERATORS = {
    "linear": (2, "mat", gen_linear),
    "quadratic": (2, "mat", gen_quadratic),
    "inequality": (2, "mat", gen_inequality),
    "system": (2, "mat", gen_system),
    "powers": (2, "mat", gen_powers),
    "logs": (2, "mat", gen_logs),
    "numbers": (2, "mat", gen_numbers),
    "geometry": (2, "mat", gen_geometry),
    "sets": (2, "mat", gen_sets),
    "functions": (2, "mat", gen_functions),
    "sequence": (2, "rn", gen_sequence),
    "percent": (2, "rn", gen_percent),
    "probability": (2, "rn", gen_probability),
    "problem": (2, "rn", gen_problem),
}


def build(name, version, d, rng):
    _, section, fn = GENERATORS[name]
    out = fn(rng, d)
    return item(None, SUBJECT, section, out["topic"], d, out["prompt"], out["choices"], out["answer"],
                out["explanation"], figure=out.get("figure"))
