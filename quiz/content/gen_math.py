"""TOLC-PSI: matematica di base and ragionamento numerico. Exact arithmetic (integers and fractions), five choices;
the distractors are the usual slips (sign, order of operations, percentages added instead of multiplied...)."""
import math
from fractions import Fraction as F

from .item import GenerationError, it_num, item, pick_choices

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


def nums(rng, right, spread, n=8, lo=None):
    out = []
    for _ in range(n * 4):
        v = right + rng.choice([-1, 1]) * rng.randint(1, spread)
        if lo is not None and v < lo:
            continue
        out.append(v)
    return out


def ask(rng, topic, prompt, right, distract, expl, fmt=str, fallback=None):
    choices, ans = pick_choices(rng, right, distract, 5, fallback=fallback, key=lambda v: fmt(v))
    return dict(topic=topic, prompt=prompt, choices=[fmt(c) for c in choices], answer=ans, explanation=expl)


# ---------------------------------------------------------------- matematica di base
def gen_linear(rng, d):
    x = rng.randint(-9, 9)
    a = rng.choice([i for i in range(-7, 8) if i not in (0,)])
    c = rng.choice([i for i in range(-7, 8) if i not in (0, a)])
    b = rng.randint(-15, 15)
    dd = (a - c) * x + b
    lhs = f"{term(a, first=True)} {signed(b)}" if b else term(a, first=True)
    rhs = f"{term(c, first=True)} {signed(dd)}" if dd else term(c, first=True)
    wrong = [-x, x + 1, x - 1, F(dd - b, a + c) if a + c else x + 2, F(dd + b, a - c), 2 * x if x else 3]
    expl = (f"Porta le x a sinistra e i numeri a destra: ({a} - ({c}))x = {dd} - ({b}), cioe' {a - c}x = {dd - b}, "
            f"quindi x = {frac(F(dd - b, a - c))}.")
    return ask(rng, "algebra", f"Qual e' la soluzione dell'equazione {lhs} = {rhs}?", F(x), [F(w) for w in wrong],
               expl, fmt=lambda v: f"x = {frac(v)}", fallback=lambda r: F(x + r.randint(2, 9)))


def gen_quadratic(rng, d):
    r1, r2 = rng.sample(range(-8, 9), 2)
    if d == 1:
        r1 = 0 if rng.random() < 0.4 else r1
    s, p = r1 + r2, r1 * r2
    eq = "x² " + (term(-s) + " " if s else "") + (signed(p) + " " if p else "") + "= 0"

    def fmt(pair):
        a, b = sorted(pair)
        return f"x = {a} e x = {b}" if a != b else f"x = {a}"
    wrong = [(-r1, -r2), (r1, -r2), (-r1, r2), (s, p), (r1 + 1, r2 - 1), (p, 1)]
    expl = (f"Cerca due numeri con somma {s} e prodotto {p}: sono {r1} e {r2}. Infatti x² - ({s})x + ({p}) = "
            f"(x - ({r1}))(x - ({r2})). Attenzione ai segni: le soluzioni hanno il segno opposto ai numeri nelle "
            f"parentesi.")
    return ask(rng, "algebra", f"Quali sono le soluzioni dell'equazione {eq}?", (r1, r2), wrong, expl, fmt=fmt,
               fallback=lambda r: (r.randint(-9, 9), r.randint(-9, 9)))


def gen_inequality(rng, d):
    a = rng.choice([-5, -4, -3, -2, 2, 3, 4, 5])
    x0 = rng.randint(-6, 6)
    b = rng.randint(-10, 10)
    c = a * x0 + b
    op = rng.choice([">", "<", "≥", "≤"])
    flip = {">": "<", "<": ">", "≥": "≤", "≤": "≥"}
    res = op if a > 0 else flip[op]
    right = f"x {res} {x0}"
    wrong = [f"x {flip[res]} {x0}", f"x {res} {-x0}", f"x {flip[res]} {-x0}", f"x {res} {x0 + 1}",
             f"x {res} {F(c + b, a)}" if (c + b) % a == 0 else f"x {res} {x0 - 1}"]
    lhs = f"{term(a, first=True)} {signed(b)}" if b else term(a, first=True)
    expl = (f"{a}x {op} {c} - ({b}), cioe' {a}x {op} {c - b}; dividendo per {a} "
            + ("il verso resta lo stesso" if a > 0 else "(numero negativo) il verso si INVERTE")
            + f": {right}.")
    return ask(rng, "algebra", f"Quali valori di x soddisfano la disequazione {lhs} {op} {c}?", right, wrong, expl)


def gen_system(rng, d):
    x, y = rng.randint(-6, 6), rng.randint(-6, 6)
    for _ in range(50):
        a, b, c, e = (rng.choice([i for i in range(-4, 5) if i]) for _ in range(4))
        if a * e - b * c:
            break
    r1, r2 = a * x + b * y, c * x + e * y

    def eq(p, q, r):
        return f"{term(p, 'x', True)} {term(q, 'y')} = {r}"

    def fmt(v):
        return f"x = {v[0]}, y = {v[1]}"
    wrong = [(y, x), (-x, y), (x, -y), (x + 1, y - 1), (-x, -y), (x + 2, y)]
    expl = (f"Ricava una incognita da un'equazione e sostituisci nell'altra (o somma le equazioni moltiplicate): "
            f"x = {x}, y = {y}. Verifica: {a}·({x}) + ({b})·({y}) = {r1} e {c}·({x}) + ({e})·({y}) = {r2}.")
    return ask(rng, "algebra", f"Qual e' la soluzione del sistema: {eq(a, b, r1)} ; {eq(c, e, r2)}?", (x, y), wrong,
               expl, fmt=fmt)


def gen_powers(rng, d):
    kind = rng.choice(["product", "power", "quotient", "negative", "expeq"])
    a = rng.choice([2, 3, 5, 10])
    m, n = rng.randint(2, 6), rng.randint(2, 5)
    if kind == "product":
        prompt = f"A quanto e' uguale {a}^{m} · {a}^{n}?"
        right, wrong = f"{a}^{m + n}", [f"{a}^{m * n}", f"{a * a}^{m + n}", f"{a}^{abs(m - n)}", f"{2 * a}^{m + n}",
                                         f"{a * a}^{m * n}"]
        expl = f"Stessa base: gli esponenti si sommano. {a}^{m} · {a}^{n} = {a}^({m}+{n}) = {a}^{m + n}."
    elif kind == "power":
        prompt = f"A quanto e' uguale ({a}^{m})^{n}?"
        right, wrong = f"{a}^{m * n}", [f"{a}^{m + n}", f"{a}^{m ** n}", f"{a * n}^{m}", f"{a ** n}^{n}", f"{a}^{n}"]
        expl = f"Potenza di potenza: gli esponenti si moltiplicano. ({a}^{m})^{n} = {a}^({m}·{n}) = {a}^{m * n}."
    elif kind == "quotient":
        m = m + n
        prompt = f"A quanto e' uguale {a}^{m} : {a}^{n}?"
        right, wrong = f"{a}^{m - n}", [f"{a}^{m + n}", f"1^{m - n}", f"{a}^{F(m, n)}" if m % n else f"{a}^{m // n}",
                                         f"{a}^{n - m}", f"{a * a}^{m - n}"]
        expl = f"Stessa base: nella divisione gli esponenti si sottraggono. {a}^{m} : {a}^{n} = {a}^{m - n}."
    elif kind == "negative":
        k = rng.randint(1, 3)
        prompt = f"Quanto vale {a}^(-{k})?"
        right, wrong = frac(F(1, a ** k)), [str(-a ** k), frac(F(-1, a ** k)), str(a ** k), frac(F(1, a * k)),
                                             str(-a * k)]
        expl = f"Un esponente negativo vuol dire il reciproco: {a}^(-{k}) = 1/{a}^{k} = {frac(F(1, a ** k))}."
    else:
        k = rng.randint(1, 3)
        e = rng.randint(2, 5)
        target = a ** e
        prompt = f"Qual e' la soluzione dell'equazione {a}^(x + {k}) = {target}?"
        right, wrong = f"x = {e - k}", [f"x = {e + k}", f"x = {e}", f"x = {target - k}", f"x = {F(target, a) - k}",
                                         f"x = {-(e - k) if e != k else 1}"]
        expl = f"{target} = {a}^{e}, quindi x + {k} = {e} e x = {e - k}."
    return ask(rng, "esponenziali", prompt, right, wrong, expl)


def gen_logs(rng, d):
    kind = rng.choice(["value", "value", "sum", "diff", "power"])
    if kind == "value":
        b = rng.choice([2, 3, 5, 10])
        e = rng.randint(-3, 5)
        x = F(b) ** e
        arg = frac(x) if x.denominator == 1 else frac(x)
        if b == 10 and e < 0:
            arg = "0," + "0" * (-e - 1) + "1"
        prompt = f"Quanto vale log in base {b} di {arg}?"
        right = e
        wrong = [-e, e + 1, e - 1, int(x) if x.denominator == 1 and x < 50 else b * e, F(1, e) if e else 1]
        expl = f"log in base {b} di {arg} e' l'esponente da dare a {b} per ottenere {arg}: {b}^{e} = {arg}, quindi {e}."
        return ask(rng, "esponenziali", prompt, F(right), [F(w) for w in wrong], expl, fmt=frac,
                   fallback=lambda r: F(e + r.randint(2, 6)))
    if kind == "sum":
        a = rng.choice([2, 4, 5, 20, 25, 50])
        b = 100 // a if 100 % a == 0 else 10
        n = a * b
        e = round(math.log10(n))
        prompt = f"Quanto vale log({a}) + log({b}), con log in base 10?"
        right = e
        wrong = [a + b, e + 1, round(math.log10(a + b), 1) if a + b != 10 else 3, e * 2, a * b]
        expl = f"La somma di logaritmi e' il logaritmo del prodotto: log({a}) + log({b}) = log({a * b}) = {e}."
        return ask(rng, "esponenziali", prompt, right, wrong, expl, fmt=lambda v: it_num(v))
    if kind == "diff":
        b = rng.choice([2, 3])
        k = rng.randint(2, 4)
        m = rng.randint(1, 3)
        x, y = b ** (k + m), b ** m
        prompt = f"Quanto vale log in base {b} di {x} meno log in base {b} di {y}?"
        right = k
        wrong = [x - y, k + 2 * m, F(x, y), k + 1, -k]
        expl = (f"La differenza di logaritmi e' il logaritmo del quoziente: log({x}/{y}) = log in base {b} di "
                f"{x // y} = {k}.")
        return ask(rng, "esponenziali", prompt, F(right), [F(w) for w in wrong], expl, fmt=frac)
    b = rng.choice([2, 3, 10])
    k = rng.randint(2, 5)
    prompt = f"A quanto e' uguale log in base {b} di ({b}^{k})^2?"
    right = 2 * k
    wrong = [k + 2, k ** 2, k, 2 ** k, 4 * k]
    expl = f"({b}^{k})^2 = {b}^{2 * k}, e il logaritmo in base {b} di {b}^{2 * k} e' {2 * k}."
    return ask(rng, "esponenziali", prompt, right, wrong, expl)


def gen_numbers(rng, d):
    kind = rng.choice(["fractions", "percent", "gcd", "sci", "order"])
    if kind == "fractions":
        a, b = F(rng.randint(1, 7), rng.randint(2, 9)), F(rng.randint(1, 7), rng.randint(2, 9))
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
    if kind == "percent":
        p = rng.choice([5, 10, 12, 15, 20, 25, 30, 40, 60, 75])
        n = rng.choice([40, 60, 80, 120, 150, 200, 240, 360, 400, 500])
        right = F(p * n, 100)
        wrong = [F(n, p) if p else 1, F(p * n, 10), n - right, right + 10, F(p * n, 1000)]
        prompt = f"Quanto e' il {p}% di {n}?"
        expl = f"Il {p}% di {n} = {n} · {p}/100 = {it_num(float(right))}."
        return ask(rng, "numeri", prompt, right, wrong, expl, fmt=lambda v: it_num(float(v)),
                   fallback=lambda r: right + r.randint(1, 20))
    if kind == "gcd":
        g = rng.choice([2, 3, 4, 5, 6, 8, 9, 12])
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
        e = rng.choice([-5, -4, -3, 3, 4, 5, 6])
        value = F(str(mant)) * F(10) ** e
        if e < 0:
            digits = str(mant).replace(".", "")
            written = "0," + "0" * (-e - 1) + digits
        else:
            written = f"{int(value):,}".replace(",", ".")
        right = f"{it_num(mant)} · 10^{e}"
        wrong = [f"{it_num(mant)} · 10^{-e}", f"{it_num(mant)} · 10^{e + 1}", f"{it_num(mant)} · 10^{e - 1}",
                 f"{it_num(mant)} · 10^{e - 2}",
                 f"{it_num(mant / 10)} · 10^{e}"]
        prompt = f"Come si scrive {written} in notazione scientifica?"
        expl = (f"Sposta la virgola fino ad avere una sola cifra diversa da zero prima della virgola: {it_num(mant)}; "
                f"{'a destra' if e < 0 else 'a sinistra'} di {abs(e)} posti, quindi 10^{e}.")
        return ask(rng, "numeri", prompt, right, wrong, expl)
    vals = sorted(rng.sample([F(1, 2), F(2, 3), F(3, 4), F(3, 5), F(5, 8), F(4, 7), F(7, 10), F(5, 6), F(2, 5)], 4))
    right = frac(vals[-1])
    prompt = "Quale di questi numeri e' il piu' grande? " + ", ".join(frac(v) for v in rng.sample(vals, 4))
    wrong = [frac(v) for v in vals[:-1]] + ["Sono tutti uguali"]
    expl = "Confronta le frazioni come numeri decimali: " + ", ".join(f"{frac(v)} = {it_num(float(v))}" for v in vals) + "."
    return ask(rng, "numeri", prompt, right, wrong, expl)


TRIPLES = [(3, 4, 5), (6, 8, 10), (5, 12, 13), (8, 15, 17), (9, 12, 15), (7, 24, 25), (12, 16, 20)]


def gen_geometry(rng, d):
    kind = rng.choice(["pyth", "rect", "circle", "triangle", "scale"])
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
        return ask(rng, "geometria", prompt, right, wrong, expl, fmt=lambda v: f"{v} cm")
    if kind == "rect":
        a, b = rng.randint(2, 15), rng.randint(2, 15)
        if a == b:
            b += 1
        if rng.random() < 0.5:
            prompt = f"Un rettangolo ha i lati di {a} cm e {b} cm. Qual e' il suo perimetro?"
            right, wrong = 2 * (a + b), [a * b, a + b, 4 * (a + b), 2 * a * b, 2 * (a + b) + 2]
            expl = f"Perimetro = 2 · ({a} + {b}) = {2 * (a + b)} cm."
            return ask(rng, "geometria", prompt, right, wrong, expl, fmt=lambda v: f"{v} cm")
        p = 2 * (a + b)
        prompt = f"Un rettangolo ha perimetro {p} cm e un lato di {a} cm. Qual e' la sua area?"
        right, wrong = a * b, [a * (p - a), p * a, a * b * 2, (p // 2) ** 2 // 4 if (p // 2) ** 2 // 4 != a * b else a + b,
                               a * (p // 2)]
        expl = f"L'altro lato e' {p} : 2 - {a} = {b} cm; area = {a} · {b} = {a * b} cm²."
        return ask(rng, "geometria", prompt, right, wrong, expl, fmt=lambda v: f"{v} cm²")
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
    if kind == "triangle":
        b, h = rng.randint(2, 12) * 2, rng.randint(2, 12)
        prompt = f"Un triangolo ha base {b} cm e altezza {h} cm. Qual e' la sua area?"
        right, wrong = b * h // 2, [b * h, b + h, 2 * b * h, (b + h) // 2, b * h // 4 if b * h % 4 == 0 else b * h + 1]
        expl = f"Area del triangolo = base · altezza : 2 = {b} · {h} : 2 = {b * h // 2} cm²."
        return ask(rng, "geometria", prompt, right, wrong, expl, fmt=lambda v: f"{v} cm²")
    k = rng.randint(2, 4)
    area = rng.randint(3, 12)
    prompt = (f"Un quadrato ha area {area} cm². Se si moltiplica la lunghezza del suo lato per {k}, qual e' l'area del "
              f"nuovo quadrato?")
    right, wrong = area * k * k, [area * k, area + k, area * 2 * k, area * k ** 3, area + k * k]
    expl = (f"Se le lunghezze si moltiplicano per {k}, le aree si moltiplicano per {k}² = {k * k}: "
            f"{area} · {k * k} = {area * k * k} cm².")
    return ask(rng, "geometria", prompt, right, wrong, expl, fmt=lambda v: f"{v} cm²")


def gen_sets(rng, d):
    kind = rng.choice(["venn", "venn", "ops"])
    if kind == "venn":
        total = rng.randint(25, 60)
        both = rng.randint(2, 10)
        a_only, b_only = rng.randint(3, 15), rng.randint(3, 15)
        none = total - both - a_only - b_only
        if none < 0:
            raise GenerationError("too many")
        A, B = a_only + both, b_only + both
        subj = rng.choice([("studenti", "giocano a calcio", "giocano a tennis", "nessuno dei due sport"),
                           ("persone", "leggono gialli", "leggono fumetti", "nessuno dei due generi"),
                           ("ragazzi", "studiano inglese", "studiano spagnolo", "nessuna delle due lingue")])
        q = rng.choice(["none", "both"])
        if q == "none":
            prompt = (f"In una classe di {total} {subj[0]}, {A} {subj[1]}, {B} {subj[2]} e {both} fanno entrambe le "
                      f"cose. Quanti {subj[0]} non fanno {subj[3]}?")
            right, wrong = none, [total - A - B, total - A - B + 2 * both, both, total - both, total - A]
            expl = (f"Chi fa almeno una delle due cose: {A} + {B} - {both} = {A + B - both} (chi fa entrambe e' "
                    f"contato due volte). Restano {total} - {A + B - both} = {none}.")
            prompt = prompt.replace(f"non fanno {subj[3]}", f"non praticano {subj[3]}") if "sport" in subj[3] else prompt
        else:
            prompt = (f"Su {total} {subj[0]}, {A} {subj[1]} e {B} {subj[2]}; {none} non fanno nessuna delle due cose. "
                      f"Quanti fanno entrambe le cose?")
            right, wrong = both, [A + B - total, total - none, A + B, both + none, A - B if A != B else both + 1]
            expl = (f"Chi fa almeno una cosa: {total} - {none} = {total - none}. Ma {A} + {B} = {A + B}: la differenza "
                    f"{A + B} - {total - none} = {both} e' chi e' contato due volte, cioe' chi fa entrambe.")
        return ask(rng, "insiemi", prompt, right, [w for w in wrong if w >= 0], expl,
                   fallback=lambda r: right + r.randint(1, 8))
    U = list(range(1, 13))
    A = sorted(rng.sample(U, 5))
    B = sorted(rng.sample(U, 5))
    op = rng.choice(["∩", "∪", "\\"])
    res = {"∩": set(A) & set(B), "∪": set(A) | set(B), "\\": set(A) - set(B)}[op]

    def fmt(s):
        return "{" + ", ".join(str(x) for x in sorted(s)) + "}" if s else "∅ (insieme vuoto)"
    wrong = [set(A) & set(B), set(A) | set(B), set(A) - set(B), set(B) - set(A), set(A) ^ set(B)]
    name = {"∩": "intersezione (elementi comuni)", "∪": "unione (elementi di almeno uno dei due)",
            "\\": "differenza A \\ B (elementi di A che non stanno in B)"}[op]
    prompt = f"Dati A = {fmt(A)} e B = {fmt(B)}, quanto vale A {op} B?"
    return ask(rng, "insiemi", prompt, frozenset(res), [frozenset(w) for w in wrong], f"{name}: {fmt(res)}.", fmt=fmt,
               fallback=lambda r: frozenset(r.sample(U, 3)))


def gen_functions(rng, d):
    kind = rng.choice(["eval", "compose", "domain", "slope", "inverse"])
    a, b = rng.choice([-4, -3, -2, 2, 3, 4, 5]), rng.randint(-6, 6)
    if kind == "eval":
        x = rng.randint(-4, 4)
        c = rng.randint(-3, 3)
        right = a * x * x + c
        prompt = f"Data f(x) = {a}x² {signed(c)}, quanto vale f({x})?"
        wrong = [(a * x) ** 2 + c, a * x * x - c, -a * x * x + c, a * 2 * x + c, right + a]
        expl = f"f({x}) = {a} · ({x})² {signed(c)} = {a} · {x * x} {signed(c)} = {right}. Prima la potenza, poi il prodotto."
        return ask(rng, "funzioni", prompt, right, wrong, expl, fallback=lambda r: right + r.randint(1, 9))
    if kind == "compose":
        c = rng.randint(-5, 5)
        x = rng.randint(-3, 3)
        g = x * x + c
        right = a * g + b
        swapped = (a * x + b) ** 2 + c
        prompt = f"Date f(x) = {a}x {signed(b)} e g(x) = x² {signed(c)}, quanto vale f(g({x}))?"
        wrong = [swapped, a * x + b + g, a * g, g + b, right + 2 * a]
        expl = f"Prima g({x}) = {x * x} {signed(c)} = {g}; poi f({g}) = {a} · {g} {signed(b)} = {right}."
        return ask(rng, "funzioni", prompt, right, wrong, expl, fallback=lambda r: right + r.randint(1, 9))
    if kind == "domain":
        k = rng.randint(-6, 6)
        form = rng.choice(["sqrt", "frac"])
        if form == "sqrt":
            prompt = f"Qual e' il dominio della funzione f(x) = √(x {signed(-k)})?"
            right = f"x ≥ {k}"
            wrong = [f"x > {k}", f"x ≥ {-k}", f"x ≤ {k}", f"x ≠ {k}", "tutti i numeri reali"]
            expl = f"Sotto la radice quadrata serve un numero ≥ 0: x {signed(-k)} ≥ 0, cioe' x ≥ {k}."
        else:
            prompt = f"Qual e' il dominio della funzione f(x) = 1 / (x {signed(-k)})?"
            right = f"x ≠ {k}"
            wrong = [f"x > {k}", f"x ≠ {-k}", f"x ≥ {k}", "tutti i numeri reali", "x ≠ 0"]
            expl = f"Il denominatore non puo' essere zero: x {signed(-k)} ≠ 0, cioe' x ≠ {k}."
        return ask(rng, "funzioni", prompt, right, [w for w in wrong if w != right], expl)
    if kind == "slope":
        x1, x2 = rng.sample(range(-5, 6), 2)
        m = rng.choice([-3, -2, -1, 1, 2, 3, F(1, 2), F(-1, 2)])
        q = rng.randint(-4, 4)
        y1, y2 = m * x1 + q, m * x2 + q
        prompt = f"Qual e' il coefficiente angolare della retta che passa per ({x1}; {frac(y1)}) e ({x2}; {frac(y2)})?"
        wrong = [1 / m, -m, -1 / m, m + 1, F(x2 - x1) / (y2 - y1) * 2 if y2 != y1 else 2]
        expl = (f"m = (y2 - y1) / (x2 - x1) = ({frac(y2)} - ({frac(y1)})) / ({x2} - ({x1})) = {frac(y2 - y1)} / "
                f"{x2 - x1} = {frac(m)}.")
        return ask(rng, "funzioni", prompt, F(m), [F(w) for w in wrong], expl, fmt=frac,
                   fallback=lambda r: F(m) + r.randint(2, 5))
    prompt = f"Qual e' la funzione inversa di f(x) = {a}x {signed(b)}?"

    def lin(p, q):
        pq = f"{frac(p)}x" if p not in (1, -1) else ("x" if p == 1 else "-x")
        if q == 0:
            return f"f⁻¹(x) = {pq}"
        return f"f⁻¹(x) = {pq} {'+' if q > 0 else '-'} {frac(abs(q))}"
    right = lin(F(1, a), F(-b, a))
    wrong = [lin(F(1, a), F(b, a)), lin(F(-a), F(b)), lin(F(1, a), F(-b)), lin(F(a), F(-b)), lin(F(-1, a), F(b, a))]
    expl = f"Scrivi y = {a}x {signed(b)} e ricava x: x = (y {signed(-b)}) / {a}; poi scambia i nomi: {right}."
    return ask(rng, "funzioni", prompt, right, [w for w in wrong if w != right], expl)


# ---------------------------------------------------------------- ragionamento numerico
def gen_sequence(rng, d):
    kind = rng.choice(["arith", "geom", "diffs", "alt", "fib", "squares", "double1"] if d > 1
                      else ["arith", "geom", "diffs", "squares"])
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
        rule = f"sono due successioni alternate: nelle posizioni dispari +{r1}, nelle pari {signed(r2)}"
    elif kind == "fib":
        a, b = rng.randint(1, 5), rng.randint(2, 8)
        seq = [a, b]
        while len(seq) < n + 1:
            seq.append(seq[-1] + seq[-2])
        rule = "ogni numero e' la somma dei due precedenti"
    elif kind == "squares":
        s, k = rng.randint(1, 4), rng.choice([0, 1, -1, 2])
        seq = [(s + i) ** 2 + k for i in range(n + 1)]
        rule = f"quadrati consecutivi {('piu' if k > 0 else 'meno') + ' ' + str(abs(k)) if k else ''}".strip()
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


def gen_percent(rng, d):
    kind = rng.choice(["double", "reverse", "updown", "change"])
    if kind == "double":
        p = rng.choice([100, 200, 80, 150, 250, 50, 400])
        a, b = rng.choice([(20, 10), (10, 10), (30, 20), (25, 20), (50, 20), (20, 25)])
        right = F(p) * (100 - a) / 100 * (100 - b) / 100
        prompt = f"Un oggetto costa {p} euro. Viene scontato del {a}% e poi del {b}% sul nuovo prezzo. Quanto costa ora?"
        wrong = [F(p) * (100 - a - b) / 100, F(p) * (a + b) / 100, F(p) * (100 - a) / 100, right + 5, right - 5]
        expl = (f"Gli sconti si applicano uno dopo l'altro, non si sommano: {p} · {(100 - a) / 100:.2f} · "
                f"{(100 - b) / 100:.2f} = {it_num(float(right))} euro (uno sconto unico del "
                f"{it_num(float(100 - right * 100 / p))}%).").replace(".", ",")
        return ask(rng, "percentuali", prompt, right, wrong, expl, fmt=lambda v: f"{it_num(float(v))} euro")
    if kind == "reverse":
        orig = rng.choice([40, 50, 60, 80, 120, 150, 200, 250])
        s = rng.choice([10, 20, 25, 40, 50])
        now = F(orig) * (100 - s) / 100
        prompt = f"Dopo uno sconto del {s}% un paio di scarpe costa {it_num(float(now))} euro. Quanto costava prima?"
        wrong = [now * (100 + s) / 100, now + s, now / (100 + s) * 100, now * 2, F(orig) + 10]
        expl = (f"Il prezzo scontato e' il {100 - s}% di quello vecchio: prezzo = {it_num(float(now))} : "
                f"{it_num((100 - s) / 100)} = {orig} euro. Aggiungere il {s}% al prezzo scontato e' sbagliato.")
        return ask(rng, "percentuali", prompt, F(orig), wrong, expl, fmt=lambda v: f"{it_num(float(v))} euro")
    if kind == "updown":
        p = rng.choice([10, 20, 25, 50])
        q = F(100 * p, 100 + p)
        prompt = (f"Un prezzo aumenta del {p}%. Di quale percentuale deve diminuire il nuovo prezzo per tornare a "
                  f"quello di partenza?")
        wrong = [F(p), F(p, 2), F(p * 2), F(100 - p), q + 5]
        expl = (f"Dopo l'aumento il prezzo e' {100 + p}/100 di prima. Per tornare indietro serve togliere {p}/{100 + p} "
                f"del nuovo prezzo, cioe' il {it_num(float(q))}%. Non lo stesso {p}%: la base e' cambiata.")
        return ask(rng, "percentuali", prompt, q, wrong, expl, fmt=lambda v: f"{it_num(round(float(v), 2))}%")
    if kind == "change":
        a = rng.choice([40, 50, 80, 120, 200, 250])
        p = rng.choice([10, 20, 25, 40, 50, 75])
        sign = rng.choice([1, -1])
        b = a + sign * a * p // 100
        prompt = f"Gli iscritti a un corso passano da {a} a {b}. Di quanto sono cambiati in percentuale?"
        word = "aumento" if sign > 0 else "diminuzione"
        other = "diminuzione" if sign > 0 else "aumento"
        right = f"{word} del {p}%"
        wrong = [f"{other} del {p}%", f"{word} del {abs(b - a)}%", f"{word} del {it_num(round(abs(b - a) * 100 / b, 1))}%",
                 f"{word} del {p * 2}%", f"{word} del {100 - p}%"]
        expl = f"Variazione percentuale = (nuovo - vecchio) / vecchio · 100 = ({b} - {a}) / {a} · 100 = {sign * p}%."
        return ask(rng, "percentuali", prompt, right, wrong, expl)
    raise GenerationError("kind")


def gen_probability(rng, d):
    kind = rng.choice(["dice", "dice2", "coins", "urn", "urn2"])
    if kind == "dice":
        target = rng.choice(["pari", "maggiore di 4", "multiplo di 3", "primo"])
        good = {"pari": [2, 4, 6], "maggiore di 4": [5, 6], "multiplo di 3": [3, 6], "primo": [2, 3, 5]}[target]
        right = F(len(good), 6)
        prompt = f"Lanciando un dado a sei facce, qual e' la probabilita' di ottenere un numero {target}?"
        wrong = [F(1, 6), F(len(good), 5), F(6 - len(good), 6) if 6 - len(good) != len(good) else F(1, 3) + F(1, 6),
                 F(1, len(good)), F(len(good), 12)]
        expl = f"Casi favorevoli {good}: {len(good)} su 6. Probabilita' = {len(good)}/6 = {frac(right)}."
        return ask(rng, "percentuali", prompt, right, wrong, expl, fmt=frac)
    if kind == "dice2":
        s = rng.choice([2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12])
        ways = sum(1 for a in range(1, 7) for b in range(1, 7) if a + b == s)
        right = F(ways, 36)
        prompt = f"Lanciando due dadi, qual e' la probabilita' che la somma sia {s}?"
        wrong = [F(1, 11), F(1, 12), F(ways, 12) if ways < 12 else F(1, 2), F(1, 6) if right != F(1, 6) else F(1, 9),
                 F(ways + 1, 36), F(ways, 21)]
        expl = f"I casi possibili sono 6 · 6 = 36; le coppie con somma {s} sono {ways}: probabilita' {ways}/36 = {frac(right)}."
        return ask(rng, "percentuali", prompt, right, wrong, expl, fmt=frac)
    if kind == "coins":
        n = rng.choice([2, 3, 4])
        k = rng.randint(0, n)
        right = F(math.comb(n, k), 2 ** n)
        prompt = f"Lanciando {n} monete, qual e' la probabilita' di ottenere esattamente {k} teste?"
        wrong = [F(1, 2 ** n), F(k, n) if k else F(1, n + 1), F(1, n + 1), F(1, 2), F(math.comb(n, k), 2 ** (n + 1))]
        expl = (f"Ci sono 2^{n} = {2 ** n} esiti, tutti ugualmente probabili; quelli con {k} teste sono "
                f"{math.comb(n, k)}. Probabilita' = {math.comb(n, k)}/{2 ** n} = {frac(right)}.")
        return ask(rng, "percentuali", prompt, right, wrong, expl, fmt=frac, fallback=lambda r: F(r.randint(1, 7), 16))
    red, blue = rng.randint(2, 7), rng.randint(2, 7)
    tot = red + blue
    if kind == "urn":
        right = F(red, tot)
        prompt = f"Un'urna contiene {red} palline rosse e {blue} blu. Qual e' la probabilita' di estrarre una rossa?"
        wrong = [F(red, blue), F(blue, tot), F(1, tot), F(1, 2) if red != blue else F(1, 3), F(red, tot + 1)]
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


def gen_problem(rng, d):
    kind = rng.choice(["work", "speed", "ages", "proportion", "average"])
    if kind == "work":
        a, b = rng.choice([(2, 3), (3, 6), (4, 12), (6, 12), (2, 6), (4, 6), (3, 4), (5, 20), (10, 15)])
        right = F(a * b, a + b)
        prompt = (f"Anna da sola dipinge una stanza in {a} ore, Bruno da solo in {b} ore. Lavorando insieme, in quanto "
                  f"tempo dipingono la stanza?")

        def fmt(v):
            h = int(v)
            m = round((v - h) * 60)
            return f"{h} ore" + (f" e {m} minuti" if m else "") if h else f"{m} minuti"
        wrong = [F(a + b, 2), F(a + b), F(abs(b - a)) if b != a else F(1), right + F(1, 2), F(a * b, 2 * (a + b))]
        expl = (f"In un'ora Anna fa 1/{a} della stanza e Bruno 1/{b}: insieme 1/{a} + 1/{b} = {frac(F(1, a) + F(1, b))}. "
                f"Il tempo e' il reciproco: {frac(right)} ore = {fmt(right)}.")
        return ask(rng, "problemi", prompt, right, wrong, expl, fmt=fmt)
    if kind == "speed":
        v = rng.choice([40, 50, 60, 80, 90, 100, 120])
        t = rng.choice([F(1, 2), F(3, 2), F(2), F(5, 2), F(3), F(3, 4)])
        dist = v * t
        if dist.denominator != 1:
            raise GenerationError("distance")
        if rng.random() < 0.5:
            prompt = f"Un'auto percorre {dist} km a {v} km/h costanti. Quanto tempo impiega?"

            def fmt(x):
                h = int(x)
                m = round((x - h) * 60)
                return (f"{h} h " if h else "") + (f"{m} min" if m else "") if x else "0"
            wrong = [t + F(1, 2), F(v, dist), t * 2, t - F(1, 4) if t > F(1, 4) else t + 1, F(dist, 100)]
            expl = f"Tempo = spazio : velocita' = {dist} : {v} = {frac(t)} h = {fmt(t)}."
            return ask(rng, "problemi", prompt, t, wrong, expl, fmt=lambda x: fmt(x).strip())
        a, b = rng.choice([(60, 40), (90, 60), (100, 50), (120, 80), (80, 120)])
        dd = rng.choice([120, 240, 360, 480])
        right = F(2 * a * b, a + b)
        prompt = (f"Un'auto va da A a B ({dd} km) a {a} km/h e torna da B ad A a {b} km/h. "
                  f"Qual e' la velocita' media sull'intero viaggio?")
        wrong = [F(a + b, 2), F(a + b), right + 5, F(abs(a - b)), right - 4]
        expl = (f"Velocita' media = spazio totale : tempo totale = {2 * dd} : ({dd}/{a} + {dd}/{b}) = {frac(right)} km/h. "
                f"Non e' la media delle due velocita' ({(a + b) // 2}): al ritorno si sta piu' tempo in strada.")
        return ask(rng, "problemi", prompt, right, wrong, expl, fmt=lambda x: f"{it_num(float(x))} km/h")
    if kind == "ages":
        child = rng.randint(4, 15)
        k = rng.choice([2, 3, 4])
        parent = child * k
        years = rng.randint(2, 12)
        prompt = (f"Oggi Paola ha {k} volte l'eta' di sua figlia Sofia. Tra {years} anni la somma delle loro eta' sara' "
                  f"{parent + child + 2 * years}. Quanti anni ha oggi Sofia?")
        wrong = [child + years, (parent + child + 2 * years) // (k + 1), child + 1, child * 2, parent]
        expl = (f"Sofia = s, Paola = {k}s. Tra {years} anni: (s + {years}) + ({k}s + {years}) = "
                f"{parent + child + 2 * years}, cioe' {k + 1}s = {parent + child}, s = {child}.")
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


GENERATORS = {
    "linear": (1, "mat", gen_linear),
    "quadratic": (1, "mat", gen_quadratic),
    "inequality": (1, "mat", gen_inequality),
    "system": (1, "mat", gen_system),
    "powers": (1, "mat", gen_powers),
    "logs": (1, "mat", gen_logs),
    "numbers": (1, "mat", gen_numbers),
    "geometry": (1, "mat", gen_geometry),
    "sets": (1, "mat", gen_sets),
    "functions": (1, "mat", gen_functions),
    "sequence": (1, "rn", gen_sequence),
    "percent": (1, "rn", gen_percent),
    "probability": (1, "rn", gen_probability),
    "problem": (1, "rn", gen_problem),
}


def build(name, version, d, rng):
    _, section, fn = GENERATORS[name]
    out = fn(rng, d)
    return item(None, SUBJECT, section, out["topic"], d, out["prompt"], out["choices"], out["answer"],
                out["explanation"], figure=out.get("figure"))
