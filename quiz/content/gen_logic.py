"""Logic: propositional formulas (informatica) and verbal reasoning (TOLC-PSI: quantifiers, necessary and sufficient
conditions, deductions). Every answer is checked by brute force: truth tables, all the Venn models of three sets,
all the orders of five people. A choice is "right" only if it holds in every case, a distractor only if it fails in
at least one case, so no item can have two right answers.
"""
import itertools
import re

from .item import GenerationError, item, pick_choices

# ---------------------------------------------------------------- propositional formulas
# ("v", "P") | ("not", f) | ("and", f, g) | ("or", f, g) | ("imp", f, g) | ("iff", f, g)
SYM = {"and": "∧", "or": "∨", "imp": "→", "iff": "↔"}
P, Q, R = ("v", "P"), ("v", "Q"), ("v", "R")


def neg(f):
    return ("not", f)


def show(f, top=True):
    k = f[0]
    if k == "v":
        return f[1]
    if k == "not":
        return "¬" + show(f[1], top=False)
    s = f"{show(f[1], False)} {SYM[k]} {show(f[2], False)}"
    return s if top else f"({s})"


def ev(f, env):
    k = f[0]
    if k == "v":
        return env[f[1]]
    if k == "not":
        return not ev(f[1], env)
    a, b = ev(f[1], env), ev(f[2], env)
    return {"and": a and b, "or": a or b, "imp": (not a) or b, "iff": a == b}[k]


def variables(*fs):
    out = set()

    def walk(f):
        if f[0] == "v":
            out.add(f[1])
        else:
            for g in f[1:]:
                walk(g)
    for f in fs:
        walk(f)
    return sorted(out)


def rows(names):
    """Truth table rows in the usual order: all true first (VV, VF, FV, FF)."""
    for vals in itertools.product([True, False], repeat=len(names)):
        yield dict(zip(names, vals, strict=False))


def table(f, names):
    return tuple(ev(f, env) for env in rows(names))


def equivalent(f, g):
    names = variables(f, g)
    return table(f, names) == table(g, names)


def vf(b):
    return "V" if b else "F"


def random_formula(rng, names, depth):
    if depth == 0 or rng.random() < 0.2:
        v = ("v", rng.choice(names))
        return neg(v) if rng.random() < 0.3 else v
    k = rng.choice(["and", "or", "imp", "iff", "not"] if depth > 1 else ["and", "or", "imp"])
    if k == "not":
        inner = random_formula(rng, names, depth - 1)
        return neg(inner) if inner[0] != "not" else inner
    a, b = random_formula(rng, names, depth - 1), random_formula(rng, names, depth - 1)
    if a == b:
        return random_formula(rng, names, depth)
    return (k, a, b)


def _formula_for(rng, d):
    names = ["P", "Q"] if d < 3 else ["P", "Q", "R"]
    for _ in range(100):
        f = random_formula(rng, names, {1: 1, 2: 2, 3: 2}[d])
        if variables(f) == names and f[0] != "v":
            return f, names
    raise GenerationError("no formula")


def gen_truth_table(rng, d):
    f, names = _formula_for(rng, d)
    t = table(f, names)
    kind = rng.choice(["column", "count", "falsify", "kind"])
    names + [show(f)]
    if kind == "column":
        right = " ".join(vf(b) for b in t)
        alt = [table(g, names) for g in (neg(f), ("and", P, Q), ("or", P, Q), ("imp", P, Q), ("iff", P, Q))]
        alt += [tuple(b if i != j else not b for i, b in enumerate(t)) for j in range(len(t))]
        distract = [" ".join(vf(b) for b in a) for a in alt]
        choices, ans = pick_choices(rng, right, distract, 4)
        order = ", ".join("".join(vf(env[n]) for n in names) for env in rows(names))
        prompt = (f"Qual e' la colonna della tabella di verita' di `{show(f)}`? Le righe sono nell'ordine "
                  f"{'/'.join(names)} = {order}.")
        expl = _table_expl(f, names)
        return dict(topic="tabelle", prompt=prompt, choices=choices, answer=ans, explanation=expl)
    if kind == "count":
        right = sum(t)
        choices, ans = pick_choices(rng, right, [x for x in range(len(t) + 1) if x != right], 4)
        prompt = f"In quante righe della tabella di verita' la formula `{show(f)}` e' vera?"
        return dict(topic="tabelle", prompt=prompt, choices=[str(c) for c in choices], answer=ans,
                    explanation=_table_expl(f, names))
    if kind == "falsify":
        false_rows = [env for env in rows(names) if not ev(f, env)]
        true_rows = [env for env in rows(names) if ev(f, env)]
        if not false_rows or len(true_rows) < 3:
            return gen_truth_table(rng, d)

        def fmt(env):
            return ", ".join(f"{n} {'vera' if env[n] else 'falsa'}" for n in names)
        right = fmt(rng.choice(false_rows))
        choices, ans = pick_choices(rng, right, [fmt(e) for e in true_rows], 4)
        prompt = f"Per quale assegnazione la formula `{show(f)}` e' FALSA?"
        return dict(topic="tabelle", prompt=prompt, choices=choices, answer=ans, explanation=_table_expl(f, names))
    labels = ["Una tautologia (sempre vera)", "Una contraddizione (sempre falsa)",
              "Ne' tautologia ne' contraddizione (dipende dai valori)"]
    if rng.random() < 0.5:
        # a law that is always true, so tautologies show up as well
        f = rng.choice([("or", P, neg(P)), ("imp", ("and", P, Q), P), ("iff", neg(("and", P, Q)), ("or", neg(P), neg(Q))),
                        ("imp", P, ("or", P, Q)), ("and", P, neg(P)), ("and", ("imp", P, Q), ("and", P, neg(Q))),
                        ("iff", ("imp", P, Q), ("imp", neg(Q), neg(P)))])
        names = variables(f)
        t = table(f, names)
    right = 0 if all(t) else 1 if not any(t) else 2
    choices = labels
    prompt = f"La formula `{show(f)}` e'..."
    return dict(topic="tabelle", prompt=prompt, choices=choices, answer=right, explanation=_table_expl(f, names))


def _table_expl(f, names):
    lines = []
    for env in rows(names):
        lines.append(" ".join(vf(env[n]) for n in names) + " | " + vf(ev(f, env)))
    return ("Regole: ¬ inverte; ∧ e' vera solo se lo sono entrambe; ∨ e' falsa solo se lo sono entrambe; A → B e' falsa "
            "solo quando A e' vera e B falsa; ↔ e' vera quando hanno lo stesso valore.\nTabella ("
            + " ".join(names) + f" | {show(f)}):\n" + "\n".join(f"`{x}`" for x in lines))


LAWS = [
    # (formula, equivalent forms, name of the rule)
    (neg(("and", P, Q)), [("or", neg(P), neg(Q))], "De Morgan: ¬(P ∧ Q) equivale a ¬P ∨ ¬Q"),
    (neg(("or", P, Q)), [("and", neg(P), neg(Q))], "De Morgan: ¬(P ∨ Q) equivale a ¬P ∧ ¬Q"),
    (("imp", P, Q), [("or", neg(P), Q), ("imp", neg(Q), neg(P))],
     "P → Q equivale a ¬P ∨ Q e alla contronominale ¬Q → ¬P"),
    (neg(("imp", P, Q)), [("and", P, neg(Q))], "¬(P → Q) e' vera solo con P vera e Q falsa: equivale a P ∧ ¬Q"),
    (("iff", P, Q), [("and", ("imp", P, Q), ("imp", Q, P)), ("iff", neg(P), neg(Q))],
     "P ↔ Q equivale a (P → Q) ∧ (Q → P)"),
    (neg(neg(P)), [P], "doppia negazione: ¬¬P equivale a P"),
    (("and", P, ("or", Q, R)), [("or", ("and", P, Q), ("and", P, R))], "proprieta' distributiva di ∧ su ∨"),
    (("or", P, ("and", Q, R)), [("and", ("or", P, Q), ("or", P, R))], "proprieta' distributiva di ∨ su ∧"),
    (("imp", P, ("imp", Q, R)), [("imp", ("and", P, Q), R)], "P → (Q → R) equivale a (P ∧ Q) → R"),
    (("imp", ("or", P, Q), R), [("and", ("imp", P, R), ("imp", Q, R))], "(P ∨ Q) → R equivale a (P → R) ∧ (Q → R)"),
]
TRAPS = [("and", neg(P), neg(Q)), ("or", neg(P), neg(Q)), ("imp", Q, P), ("imp", neg(P), neg(Q)), ("and", P, neg(Q)),
         ("or", P, neg(Q)), ("and", neg(P), Q), ("or", P, Q), ("and", P, Q), ("iff", P, neg(Q)), neg(P),
         ("imp", neg(Q), P), ("and", ("or", P, Q), R), ("or", ("and", P, Q), R), ("imp", ("or", P, Q), R),
         ("imp", ("and", P, Q), R), ("and", ("imp", P, Q), ("imp", P, R)), ("imp", Q, ("imp", P, R)), neg(Q),
         ("imp", P, ("and", Q, R))]


def gen_equivalence(rng, d):
    laws = LAWS[:6] if d == 1 else LAWS
    f, eqs, rule = rng.choice(laws)
    g = rng.choice(eqs)
    pool = [t for t in TRAPS + [random_formula(rng, variables(f), 2) for _ in range(10)]
            if not equivalent(t, f) and set(variables(t)) <= set(variables(f)) | {"Q"}]
    if rng.random() < 0.5:
        prompt = f"Quale formula e' equivalente a `{show(f)}`?"
        right = show(g)
    else:
        prompt = f"Quale formula NON e' equivalente a `{show(f)}`?"
        right = show(pool.pop(rng.randrange(len(pool))))
        others = [show(h) for h in eqs] + [show(h) for h in _variants(f) if equivalent(h, f)]
        choices, ans = pick_choices(rng, right, others, 4,
                                    fallback=lambda r: show(r.choice([f, ("and", f, f), ("or", f, f)])),
                                    key=lambda s: s)
        return dict(topic="equivalenze", prompt=prompt, choices=[f"`{c}`" for c in choices], answer=ans,
                    explanation=f"Regola: {rule}. Le altre formule hanno la stessa tabella di verita' di `{show(f)}`; "
                                f"la risposta giusta no (basta trovare una riga in cui differiscono).")
    choices, ans = pick_choices(rng, right, [show(t) for t in pool], 4)
    return dict(topic="equivalenze", prompt=prompt, choices=[f"`{c}`" for c in choices], answer=ans,
                explanation=f"Regola: {rule}. Le altre formule differiscono almeno in una riga della tabella di verita'.")


def _variants(f):
    """Forms with the same truth table, to fill a 'which is NOT equivalent' question."""
    return [neg(neg(f)), ("and", f, f), ("or", f, f), ("or", f, ("and", P, neg(P)))]


SCENES = [
    {"P": ("piove", "non piove"), "Q": ("esco", "non esco"), "R": ("prendo l'ombrello", "non prendo l'ombrello")},
    {"P": ("studio", "non studio"), "Q": ("passo l'esame", "non passo l'esame"), "R": ("festeggio", "non festeggio")},
    {"P": ("Anna canta", "Anna non canta"), "Q": ("Bruno suona", "Bruno non suona"),
     "R": ("il pubblico applaude", "il pubblico non applaude")},
    {"P": ("il treno e' in ritardo", "il treno non e' in ritardo"), "Q": ("arrivo tardi", "non arrivo tardi"),
     "R": ("avviso il capo", "non avviso il capo")},
    {"P": ("fa freddo", "non fa freddo"), "Q": ("accendo il riscaldamento", "non accendo il riscaldamento"),
     "R": ("apro la finestra", "non apro la finestra")},
]
TEMPLATES = [
    (("imp", P, Q), "se {P}, allora {Q}"),
    (("imp", P, neg(Q)), "se {P}, allora {nQ}"),
    (("imp", Q, P), "{Q} solo se {P}"),
    (("and", P, neg(Q)), "{P} ma {nQ}"),
    (("and", neg(P), neg(Q)), "ne' {P} ne' {Q}"),
    (neg(("and", P, Q)), "non e' vero che {P} e {Q}"),
    (("iff", Q, P), "{Q} se e solo se {P}"),
    (("or", P, Q), "{P} oppure {Q} (o entrambe le cose)"),
    (("imp", neg(P), Q), "se {nP}, allora {Q}"),
    (("imp", ("and", P, Q), R), "se {P} e {Q}, allora {R}"),
    (("imp", P, ("or", Q, R)), "se {P}, allora {Q} oppure {R}"),
    (("and", ("or", P, Q), neg(R)), "{P} oppure {Q}, e comunque {nR}"),
]


def _sentence(tpl, scene):
    s = tpl.format(P=scene["P"][0], Q=scene["Q"][0], R=scene["R"][0], nP=scene["P"][1], nQ=scene["Q"][1],
                   nR=scene["R"][1])
    s = re.sub(r" e (?=[eE][^'])", " ed ", s)  # "piove ed esco"
    return s[0].upper() + s[1:]


def gen_translate(rng, d):
    scene = rng.choice(SCENES)
    pool = TEMPLATES[:9] if d == 1 else TEMPLATES
    f, tpl = rng.choice(pool)
    names = variables(f)
    legend = ", ".join(f"{n} = \"{scene[n][0]}\"" for n in names)
    candidates = TRAPS + [g for g, _ in TEMPLATES] + [random_formula(rng, names, 2) for _ in range(8)]
    wrong = [g for g in candidates if set(variables(g)) <= set(names) and not equivalent(g, f)]
    rng.shuffle(wrong)
    # the traps closest to the right one first: same variables, a classic slip
    wrong.sort(key=lambda g: (variables(g) != names,))
    if rng.random() < 0.65:
        right = show(f)
        choices, ans = pick_choices(rng, right, [show(g) for g in wrong], 4)
        prompt = f"Con {legend}, come si scrive in linguaggio logico la frase \"{_sentence(tpl, scene)}\"?"
        choices = [f"`{c}`" for c in choices]
    else:
        right = _sentence(tpl, scene)
        others = [_sentence(t, scene) for g, t in pool if not equivalent(g, f) and set(variables(g)) <= set(names)]
        if len(set(others)) < 3:
            return gen_translate(rng, d)
        choices, ans = pick_choices(rng, right, others, 4)
        prompt = f"Con {legend}, quale frase corrisponde alla formula `{show(f)}`?"
        choices = [f"\"{c}\"" for c in choices]
    expl = (f"\"{_sentence(tpl, scene)}\" si scrive `{show(f)}`. Ricorda: \"se A allora B\" e' A → B; \"A solo se B\" e' "
            f"A → B (B e' la condizione necessaria); \"ma\" e' una ∧; \"ne' A ne' B\" e' ¬A ∧ ¬B; \"non e' vero che A e "
            f"B\" e' ¬(A ∧ B).")
    return dict(topic="traduzione", prompt=prompt, choices=choices, answer=ans, explanation=expl)


# ---------------------------------------------------------------- quantifiers (TOLC-PSI, ragionamento verbale)
NOUNS = [  # singular, plural, plural article; all masculine, none needing "uno"
    ("pittore", "pittori", "i"), ("poeta", "poeti", "i"), ("medico", "medici", "i"), ("cuoco", "cuochi", "i"),
    ("musicista", "musicisti", "i"), ("filosofo", "filosofi", "i"), ("avvocato", "avvocati", "gli"),
    ("ingegnere", "ingegneri", "gli"), ("architetto", "architetti", "gli"), ("giornalista", "giornalisti", "i"),
    ("ciclista", "ciclisti", "i"), ("nuotatore", "nuotatori", "i"), ("alpinista", "alpinisti", "gli"),
    ("cantante", "cantanti", "i"), ("attore", "attori", "gli"), ("ballerino", "ballerini", "i"),
    ("fotografo", "fotografi", "i"), ("pianista", "pianisti", "i"), ("violinista", "violinisti", "i"),
    ("farmacista", "farmacisti", "i"), ("dentista", "dentisti", "i"), ("pilota", "piloti", "i"),
    ("collezionista", "collezionisti", "i"), ("tennista", "tennisti", "i"), ("velista", "velisti", "i"),
    ("maratoneta", "maratoneti", "i"), ("ricercatore", "ricercatori", "i"), ("viaggiatore", "viaggiatori", "i"),
    ("lettore di gialli", "lettori di gialli", "i"), ("giocatore di scacchi", "giocatori di scacchi", "i"),
]
# regions of three sets: bit i set = inside set i. A model is the set of the non-empty regions.
REGIONS = range(1, 8)
MODELS = [frozenset(r for r in REGIONS if m >> (r - 1) & 1) for m in range(1 << 7)]


def holds(stmt, model):
    q, x, y = stmt
    inx = [r for r in model if r >> x & 1]
    if q == "all":
        return all(r >> y & 1 for r in inx)
    if q == "some":
        return any(r >> y & 1 for r in inx)
    if q == "no":
        return not any(r >> y & 1 for r in inx)
    return any(not r >> y & 1 for r in inx)  # somenot


def models(premises, import_=True, sets=(0, 1, 2)):
    """Models where all premises hold; with import_, every category has at least one member."""
    out = []
    for m in MODELS:
        if import_ and not all(any(r >> s & 1 for r in m) for s in sets):
            continue
        if all(holds(p, m) for p in premises):
            out.append(m)
    return out


def phrase(stmt, nouns, form=0):
    q, x, y = stmt
    xs, xp, xa = nouns[x]
    ys, yp, _ = nouns[y]
    forms = {
        "all": [f"Tutti {xa} {xp} sono {yp}", f"Ogni {xs} e' un {ys}"],
        "some": [f"Alcuni {xp} sono {yp}", f"Almeno un {xs} e' un {ys}"],
        "no": [f"Nessun {xs} e' un {ys}", f"Non esiste un {xs} che sia un {ys}"],
        "somenot": [f"Alcuni {xp} non sono {yp}", f"Non tutti {xa} {xp} sono {yp}"],
    }[q]
    return forms[form % len(forms)]


def same_meaning(a, b):
    return all(holds(a, m) == holds(b, m) for m in MODELS)


def gen_syllogism(rng, d):
    nouns = rng.sample(NOUNS, 3)
    qs = ["all", "some", "no", "somenot"]
    for _ in range(200):
        n_prem = 2 if d < 3 else 3
        pairs = [(0, 1), (1, 2)] if n_prem == 2 else [(0, 1), (1, 2), (0, 2)]
        prem = []
        for a, b in pairs[:n_prem]:
            x, y = (a, b) if rng.random() < 0.6 else (b, a)
            prem.append((rng.choice(qs[:3] if d == 1 else qs), x, y))
        strict = models(prem, import_=False)
        loose = models(prem, import_=True)
        if not loose:
            continue
        cands = [(q, x, y) for q in qs for x in range(3) for y in range(3) if x != y]
        cands = [c for c in cands if not any(same_meaning(c, p) for p in prem)]
        ask_false = rng.random() < 0.3
        if ask_false:
            right = [c for c in cands if not any(holds(c, m) for m in strict)]
            if d > 1:
                # from level 2 the answer is never just the negation of a premise: that one is too easy to spot
                right = [c for c in right if not any(same_meaning(c, (NEGATION[p[0]], p[1], p[2])) for p in prem)]
            wrong = [c for c in cands if any(holds(c, m) for m in loose)]
        else:
            right = [c for c in cands if all(holds(c, m) for m in strict)]
            wrong = [c for c in cands if not all(holds(c, m) for m in loose)]
        if right and len(wrong) >= 4:
            break
    else:
        raise GenerationError("no syllogism")
    r = rng.choice(right)
    rng.shuffle(wrong)
    # two choices that say the same thing ("Nessun A e' un B", "Nessun B e' un A") can be ruled out together
    distinct = []
    for w in wrong:
        if not any(same_meaning(w, u) for u in distinct):
            distinct.append(w)
    wrong = distinct
    if len(wrong) < 4:
        raise GenerationError("not enough distinct choices")
    form = rng.randrange(2) if d > 1 else 0
    choices, ans = pick_choices(rng, phrase(r, nouns, form), [phrase(w, nouns, rng.randrange(2) if d > 1 else 0)
                                                              for w in wrong], 5)
    premises = "\n".join(f"- {phrase(p, nouns)}." for p in prem)
    word = "FALSA" if ask_false else "vera"
    prompt = f"Se sono vere le affermazioni seguenti:\n{premises}\nquale delle seguenti e' sicuramente {word}?"
    how = ("Disegna i tre insiemi (diagrammi di Venn) e prova tutti i casi possibili compatibili con le premesse: "
           f"\"{phrase(r, nouns, form)}\" e' {'falsa' if ask_false else 'vera'} in ogni caso. Per ognuna delle altre "
           f"si trova almeno un caso compatibile in cui {'e\' vera' if ask_false else 'e\' falsa'}, quindi non e' "
           f"{'sicuramente falsa' if ask_false else 'sicura'}.")
    return dict(topic="quantificatori", prompt=prompt, choices=choices, answer=ans, explanation=how)


NEGATION = {"all": "somenot", "some": "no", "no": "some", "somenot": "all"}


def gen_negation(rng, d):
    nouns = rng.sample(NOUNS, 2)
    q = rng.choice(["all", "some", "no", "somenot"])
    stmt = (q, 0, 1)
    right_stmt = (NEGATION[q], 0, 1)
    cands = [(qq, x, y) for qq in NEGATION for x in range(2) for y in range(2) if x != y]
    # neither the statement itself (or a rewording of it) nor two choices with the same meaning
    wrong = []
    for c in cands:
        if same_meaning(c, right_stmt) or same_meaning(c, stmt) or any(same_meaning(c, w) for w in wrong):
            continue
        if all(holds(c, m) != holds(stmt, m) for m in models([], True, (0, 1))):
            continue
        wrong.append(c)
    rng.shuffle(wrong)
    choices, ans = pick_choices(rng, phrase(right_stmt, nouns, rng.randrange(2)),
                                [phrase(w, nouns, rng.randrange(2)) for w in wrong], 5,
                                key=lambda s: s)
    rule = {
        "all": "La negazione di \"tutti sono\" non e' \"nessuno e'\": basta UN caso contrario. Quindi \"almeno uno non e'\" "
               "(cioe' \"alcuni non sono\", \"non tutti sono\").",
        "some": "\"Alcuni sono\" vuol dire \"almeno uno e'\"; e' falsa solo se non ce n'e' nemmeno uno: \"nessuno e'\".",
        "no": "\"Nessuno e'\" e' falsa appena ce n'e' uno: la negazione e' \"almeno uno e'\" (\"alcuni sono\").",
        "somenot": "\"Alcuni non sono\" e' falsa solo se non c'e' nessuna eccezione: la negazione e' \"tutti sono\".",
    }[q]
    prompt = f"Qual e' la negazione dell'affermazione \"{phrase(stmt, nouns, rng.randrange(2) if d > 1 else 0)}\"?"
    return dict(topic="quantificatori", prompt=prompt, choices=choices, answer=ans, explanation=rule)


# ---------------------------------------------------------------- necessary and sufficient conditions
COUPLES = [
    (("il motore parte", "il motore non parte"), ("c'e' benzina nel serbatoio", "non c'e' benzina nel serbatoio")),
    (("la pianta fiorisce", "la pianta non fiorisce"), ("la pianta riceve acqua", "la pianta non riceve acqua")),
    (("Marco supera l'esame", "Marco non supera l'esame"), ("Marco ha studiato", "Marco non ha studiato")),
    (("la partita si gioca", "la partita non si gioca"), ("il campo e' asciutto", "il campo non e' asciutto")),
    (("la lampada si accende", "la lampada non si accende"),
     ("la lampada e' collegata alla corrente", "la lampada non e' collegata alla corrente")),
    (("Giulia va al cinema", "Giulia non va al cinema"), ("Giulia ha finito i compiti", "Giulia non ha finito i compiti")),
    (("il negozio e' aperto", "il negozio e' chiuso"), ("e' un giorno feriale", "non e' un giorno feriale")),
    (("Luca vince la gara", "Luca non vince la gara"), ("Luca si e' allenato", "Luca non si e' allenato")),
    (("il latte si conserva", "il latte non si conserva"), ("il latte e' in frigorifero", "il latte non e' in frigorifero")),
    (("Sara prende il treno", "Sara non prende il treno"), ("Sara ha il biglietto", "Sara non ha il biglietto")),
]
A_, B_ = ("v", "P"), ("v", "Q")   # P = the event, Q = the condition


def _cond_text(f, c):
    """Italian sentence for a formula over P (event) and Q (condition), or None if there is no fixed form."""
    (p, np_), (q, nq) = c
    forms = {
        show(("imp", A_, B_)): f"se {p}, allora {q}",
        show(("imp", neg(B_), neg(A_))): f"se {nq}, allora {np_}",
        show(("imp", B_, A_)): f"se {q}, allora {p}",
        show(("imp", neg(A_), neg(B_))): f"se {np_}, allora {nq}",
        show(("iff", A_, B_)): f"{p} se e solo se {q}",
        show(("imp", A_, neg(B_))): f"se {p}, allora {nq}",
        show(("and", A_, neg(B_))): f"{p} e {nq}",
        show(("imp", B_, neg(A_))): f"se {q}, allora {np_}",
    }
    s = forms.get(show(f))
    return s[0].upper() + s[1:] if s else None


def gen_conditions(rng, d):
    c = rng.choice(COUPLES)
    (p, np_), (q, nq) = c
    base = ("imp", A_, B_)
    kind = rng.choice(["equivalent", "modus", "names"] if d > 1 else ["modus", "names"])
    if kind == "names":
        # the vocabulary: necessary and sufficient
        right = f"«{q}» e' condizione necessaria perche' si verifichi «{p}»"
        wrong = [f"«{q}» e' condizione sufficiente perche' si verifichi «{p}»",
                 f"«{p}» e' condizione necessaria perche' si verifichi «{q}»",
                 f"«{q}» e' condizione necessaria e sufficiente perche' si verifichi «{p}»",
                 f"«{p}» si verifica sempre quando «{q}»",
                 f"Se {np_}, allora {nq}"]
        if rng.random() < 0.5:
            right = f"«{p}» e' condizione sufficiente perche' si verifichi «{q}»"
        choices, ans = pick_choices(rng, right, wrong, 5)
        prompt = f"Supponiamo vera l'affermazione: \"Se {p}, allora {q}\". Quale delle seguenti e' corretta?"
        expl = (f"In \"se A allora B\", A e' condizione SUFFICIENTE per B (basta A per avere B) e B e' condizione "
                f"NECESSARIA per A (senza B non puo' esserci A). Qui A = «{p}», B = «{q}». Non vale il contrario: "
                f"«{q}» da sola non garantisce «{p}».")
        return dict(topic="condizioni", prompt=prompt, choices=choices, answer=ans, explanation=expl)
    if kind == "equivalent":
        stated = rng.choice([base, ("imp", neg(B_), neg(A_))])
        right_f = ("imp", neg(B_), neg(A_)) if stated == base else base
        right = _cond_text(right_f, c)
        alts = [("imp", B_, A_), ("imp", neg(A_), neg(B_)), ("iff", A_, B_), ("imp", A_, neg(B_)),
                ("imp", B_, neg(A_)), ("and", A_, neg(B_))]
        wrong = [_cond_text(g, c) for g in alts if not equivalent(g, stated)]
        choices, ans = pick_choices(rng, right, wrong, 5)
        prompt = f"Quale affermazione equivale a \"{_cond_text(stated, c)}\"?"
        expl = ("\"Se A allora B\" equivale alla contronominale \"se non B allora non A\". NON equivale all'inversa "
                "(\"se B allora A\") ne' alla contraria (\"se non A allora non B\").")
        return dict(topic="condizioni", prompt=prompt, choices=choices, answer=ans, explanation=expl)
    # modus ponens / tollens and the two fallacies
    fact = rng.choice([A_, neg(A_), B_, neg(B_)])
    other = B_ if fact in (A_, neg(A_)) else A_
    texts = {show(A_): p, show(neg(A_)): np_, show(B_): q, show(neg(B_)): nq}
    follows = [g for g in (other, neg(other))
               if all(ev(g, env) for env in rows(["P", "Q"]) if ev(base, env) and ev(fact, env))]
    unknown = f"Non si puo' sapere se {texts[show(other)]}"
    right = texts[show(follows[0])].capitalize() if follows else unknown
    wrong = [texts[show(g)].capitalize() for g in (other, neg(other)) if g not in follows]
    wrong += [unknown] if follows else []
    wrong += [f"{texts[show(neg(fact) if fact[0] != 'not' else fact[1])].capitalize()}",
              f"{texts[show(other)].capitalize()} e anche {texts[show(neg(fact) if fact[0] != 'not' else fact[1])]}"]
    choices, ans = pick_choices(rng, right, wrong, 5)
    prompt = (f"E' vero che \"se {p}, allora {q}\". Sappiamo inoltre che {texts[show(fact)]}. "
              f"Che cosa si puo' concludere con certezza?")
    expl = {
        show(A_): "Se vale A e \"se A allora B\", allora vale B (modus ponens).",
        show(neg(B_)): "Se B non vale, A non puo' valere: se valesse A varrebbe anche B (modus tollens).",
        show(B_): "Sapere che vale B non dice nulla su A: B puo' valere anche per altri motivi (errore comune: "
                  "affermare il conseguente).",
        show(neg(A_)): "Sapere che A non vale non dice nulla su B: la regola parla solo di cosa succede quando vale A "
                       "(errore comune: negare l'antecedente).",
    }[show(fact)]
    return dict(topic="condizioni", prompt=prompt, choices=choices, answer=ans,
                explanation=expl + f" Qui A = «{p}», B = «{q}».")


# ---------------------------------------------------------------- deductions: who comes where
PEOPLE = ["Anna", "Bruno", "Carla", "Dario", "Elena", "Franco", "Giada", "Ivo", "Lia", "Marco"]
ORD_F = ["prima", "seconda", "terza", "quarta", "quinta"]
FEMALE = {"Anna", "Carla", "Elena", "Giada", "Lia"}


def _place(k):
    """'in prima posizione': never 'arriva prima', which reads like 'arriva prima di'."""
    return f"in {ORD_F[k]} posizione"


def gen_order(rng, d):
    names = rng.sample(PEOPLE, 5)
    secret = names[:]
    rng.shuffle(secret)
    pos = {n: i for i, n in enumerate(secret)}
    perms = list(itertools.permutations(range(5)))  # perms[k][i] = place of names[i]

    def make():
        t = rng.choice(["before", "before", "next", "notpos", "notadj"] + (["pos"] if d == 1 else []))
        a, b = rng.sample(names, 2)
        if t == "before":
            a, b = (a, b) if pos[a] < pos[b] else (b, a)
            return ("before", a, b), f"{a} arriva prima di {b}"
        if t == "next":
            n = secret[rng.randrange(1, 5)]
            prev = secret[pos[n] - 1]
            return ("next", n, prev), f"{n} arriva subito dopo {prev}"
        if t == "notpos":
            k = rng.choice([i for i in range(5) if i != pos[a]])
            return ("notpos", a, k), f"{a} non arriva {_place(k)}"
        if t == "pos":
            return ("pos", a, pos[a]), f"{a} arriva {_place(pos[a])}"
        if abs(pos[a] - pos[b]) == 1:
            return make()
        both_f = a in FEMALE and b in FEMALE
        return ("notadj", a, b), (f"{a} e {b} non arrivano " +
                                  ("una subito dopo l'altra" if both_f else "uno subito dopo l'altro"))

    def ok(c, place):
        k = c[0]
        if k == "before":
            return place[c[1]] < place[c[2]]
        if k == "next":
            return place[c[1]] == place[c[2]] + 1
        if k == "notpos":
            return place[c[1]] != c[2]
        if k == "pos":
            return place[c[1]] == c[2]
        return abs(place[c[1]] - place[c[2]]) != 1

    def solutions(cs):
        out = []
        for p in perms:
            place = dict(zip(names, p, strict=False))
            if all(ok(c, place) for c in cs):
                out.append(place)
        return out

    ask = rng.randrange(5)
    target = secret[ask]
    cons = []
    for _ in range(40):
        c = make()
        if c in cons or (c[0][0] == "pos" and c[0][2] == ask):
            continue
        cons.append(c)
        sols = solutions([x[0] for x in cons])
        if all(s[target] == ask for s in sols):
            break
    else:
        raise GenerationError("no puzzle")
    # drop the clues that are not needed
    for c in list(cons):
        rest = [x for x in cons if x is not c]
        if all(s[target] == ask for s in solutions([x[0] for x in rest])):
            cons = rest
    if len(cons) < 3:
        raise GenerationError("too easy")
    clues = "\n".join(f"- {t}." for _, t in cons)
    who = f"Chi arriva {_place(ask)}?"
    prompt = f"{', '.join(names[:-1])} e {names[-1]} fanno una gara; non ci sono arrivi a pari merito. Si sa che:\n{clues}\n{who}"
    choices = names[:]
    rng.shuffle(choices)
    expl = ("Metti in fila i cinque posti e parti dagli indizi piu' rigidi (\"subito dopo\", posizioni escluse); poi "
            f"prova le possibilita' rimaste. In ogni ordine compatibile con tutti gli indizi al posto numero {ask + 1} c'e' "
            f"{target}. Un ordine possibile e': {', '.join(secret)}.")
    return dict(topic="deduzioni", prompt=prompt, choices=choices, answer=choices.index(target), explanation=expl)


INFO_GENERATORS = {
    "truth-table": (1, "logica", gen_truth_table),
    "equivalence": (1, "logica", gen_equivalence),
    "translate": (2, "logica", gen_translate),
}
TOLC_GENERATORS = {
    "syllogism": (2, "rv", gen_syllogism),
    "negation": (2, "rv", gen_negation),
    "conditions": (1, "rv", gen_conditions),
    "order": (2, "rv", gen_order),
}


def build(name, version, d, rng):
    if name in INFO_GENERATORS:
        subject, (_, section, fn) = "informatica", INFO_GENERATORS[name]
    else:
        subject, (_, section, fn) = "tolc-psi", TOLC_GENERATORS[name]
    out = fn(rng, d)
    return item(None, subject, section, out["topic"], d, out["prompt"], out["choices"], out["answer"],
                out["explanation"], figure=out.get("figure"))
