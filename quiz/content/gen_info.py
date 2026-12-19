"""Informatica: number systems, bit operations, ASCII, RGB images, programming on squared paper.

Every answer is computed; distractors are the typical mistakes (bits read backwards, a wrong power of two, the
wrong operation, a letter off by one...).
"""
from .item import GenerationError, item, pick_choices

SUBJECT = "informatica"
HEX = "0123456789ABCDEF"


def bin_str(n, width=None):
    s = format(n, "b")
    if width is None:
        width = max(4, -(-len(s) // 4) * 4)
    s = s.zfill(width)
    return " ".join(s[i:i + 4] for i in range(0, len(s), 4))


def width_for(n):
    return max(8, -(-n.bit_length() // 4) * 4)


def hex_str(n):
    return format(n, "X")


def _range(d):
    return {1: (5, 31), 2: (32, 255), 3: (256, 1023)}[d]


def _div_steps(n, base):
    lines, x = [], n
    while x > 0:
        q, r = divmod(x, base)
        lines.append(f"{x} : {base} = {q} resto {HEX[r]}")
        x = q
    return lines


def _powers(n):
    parts = [str(1 << i) for i in range(n.bit_length() - 1, -1, -1) if n >> i & 1]
    return " + ".join(parts)


def gen_dec2bin(rng, d):
    lo, hi = _range(d)
    n = rng.randint(lo, hi)
    w = width_for(n)
    right = bin_str(n, w)
    raw = format(n, "b")
    rev = int(raw[::-1], 2)
    distract = [bin_str(rev, w), bin_str(n ^ (1 << rng.randrange(n.bit_length())), w), bin_str(n + 1, w),
                bin_str(n - 1, w), bin_str(n << 1 & ((1 << w) - 1), w)]
    choices, ans = pick_choices(rng, right, distract, 4,
                                fallback=lambda r: bin_str(r.randint(lo, hi), w))
    steps = "\n".join(_div_steps(n, 2))
    expl = (f"Dividi per 2 e scrivi i resti, poi leggili dal basso verso l'alto:\n`{steps}`\n"
            f"Quindi {n} = {right} in binario. Verifica: {_powers(n)} = {n}.")
    return dict(topic="conversioni", prompt=f"Qual e' la rappresentazione binaria del numero decimale {n}?",
                choices=choices, answer=ans, explanation=expl)


def gen_bin2dec(rng, d):
    lo, hi = _range(d)
    n = rng.randint(lo, hi)
    w = width_for(n)
    raw = format(n, "b")
    rev = int(raw[::-1], 2)
    top = 1 << (n.bit_length() - 1)
    distract = [rev, n - top + (top << 1), n + 1, n - 1, n ^ 1, n + 2 ** rng.randrange(1, 4)]
    choices, ans = pick_choices(rng, n, distract, 4, fallback=lambda r: r.randint(lo, hi))
    weights = [f"{1 << i}" for i in range(w - 1, -1, -1)]
    bits = format(n, "b").zfill(w)
    table = {"type": "table", "head": weights, "rows": [list(bits)]}
    expl = (f"Ogni cifra vale una potenza di 2, da destra: 1, 2, 4, 8, 16... Si sommano le posizioni con 1: "
            f"{_powers(n)} = {n}.")
    return dict(topic="conversioni", prompt=f"Quanto vale in decimale il numero binario `{bin_str(n, w)}`?",
                choices=[str(c) for c in choices], answer=ans, explanation=expl, figure=None if d > 1 else table)


def gen_dec2hex(rng, d):
    lo, hi = {1: (16, 99), 2: (100, 255), 3: (256, 4095)}[d]
    n = rng.randint(lo, hi)
    right = hex_str(n)
    distract = [hex_str(int(right[::-1], 16)), str(n), hex_str(n + 1), hex_str(n - 1), hex_str(n + 16),
                hex_str(n - 16)]
    choices, ans = pick_choices(rng, right, distract, 4, fallback=lambda r: hex_str(r.randint(lo, hi)))
    steps = "\n".join(_div_steps(n, 16))
    expl = (f"Dividi per 16 e leggi i resti dal basso (10=A, 11=B, 12=C, 13=D, 14=E, 15=F):\n`{steps}`\n"
            f"Quindi {n} = {right} in esadecimale.")
    return dict(topic="conversioni", prompt=f"Qual e' la rappresentazione esadecimale del numero decimale {n}?",
                choices=choices, answer=ans, explanation=expl)


def gen_hex2dec(rng, d):
    lo, hi = {1: (16, 99), 2: (100, 255), 3: (256, 4095)}[d]
    n = rng.randint(lo, hi)
    h = hex_str(n)
    distract = [int(h[::-1], 16), n + 16, n - 16, n + 1, n - 1, n + 10]
    if h.isdigit():
        distract.insert(0, int(h))
    choices, ans = pick_choices(rng, n, distract, 4, fallback=lambda r: r.randint(lo, hi))
    terms = [f"{HEX.index(c)} x {16 ** i}" for i, c in zip(range(len(h) - 1, -1, -1), h, strict=False)]
    expl = (f"Ogni cifra esadecimale vale una potenza di 16 (A=10, B=11, C=12, D=13, E=14, F=15): "
            f"{' + '.join(terms)} = {n}.")
    return dict(topic="conversioni", prompt=f"Quanto vale in decimale il numero esadecimale `{h}`?",
                choices=[str(c) for c in choices], answer=ans, explanation=expl)


def gen_bin2hex(rng, d):
    lo, hi = {1: (16, 255), 2: (16, 255), 3: (256, 4095)}[d]
    n = rng.randint(lo, hi)
    w = width_for(n)
    h = hex_str(n).zfill(w // 4)
    swapped = h[::-1]
    distract = [swapped, hex_str(n ^ 1).zfill(w // 4), hex_str(n ^ 16).zfill(w // 4), str(n),
                hex_str(n + 1).zfill(w // 4)]
    choices, ans = pick_choices(rng, h, distract, 4, fallback=lambda r: hex_str(r.randint(lo, hi)).zfill(w // 4))
    groups = bin_str(n, w).split()
    expl = ("Dividi i bit in gruppi da 4 partendo da destra: ogni gruppo e' una cifra esadecimale. "
            + ", ".join(f"{g} = {HEX[int(g, 2)]}" for g in groups) + f". Quindi {h}.")
    return dict(topic="conversioni", prompt=f"Qual e' la rappresentazione esadecimale del numero binario "
                                            f"`{bin_str(n, w)}`?",
                choices=choices, answer=ans, explanation=expl)


def gen_hex2bin(rng, d):
    lo, hi = {1: (16, 255), 2: (16, 255), 3: (256, 4095)}[d]
    n = rng.randint(lo, hi)
    w = width_for(n)
    h = hex_str(n).zfill(w // 4)
    right = bin_str(n, w)
    distract = [bin_str(int(h[::-1], 16), w), bin_str(n ^ (1 << rng.randrange(w)), w),
                bin_str(int(format(n, "b").zfill(w)[::-1], 2), w), bin_str(n ^ 0b11, w)]
    choices, ans = pick_choices(rng, right, distract, 4, fallback=lambda r: bin_str(r.randint(lo, hi), w))
    expl = ("Ogni cifra esadecimale diventa un gruppo di 4 bit: "
            + ", ".join(f"{c} = {format(HEX.index(c), '04b')}" for c in h) + f". Quindi {right}.")
    return dict(topic="conversioni", prompt=f"Qual e' la rappresentazione binaria del numero esadecimale `{h}`?",
                choices=choices, answer=ans, explanation=expl)


def gen_bits(rng, d):
    kind = rng.choice(["values", "max", "need", "bytes"] if d > 1 else ["values", "max", "bytes"])
    if kind == "values":
        n = rng.randint(2, 10 if d < 3 else 16)
        right = 2 ** n
        distract = [2 * n, n * n, 2 ** n - 1, 2 ** (n + 1), 2 ** (n - 1), 10 ** n if n < 5 else n * 10]
        prompt = f"Quanti valori diversi si possono rappresentare con {n} bit?"
        expl = f"Ogni bit raddoppia le combinazioni: con {n} bit sono 2^{n} = {right}."
    elif kind == "max":
        n = rng.randint(3, 12)
        right = 2 ** n - 1
        distract = [2 ** n, 2 ** (n - 1), 2 * n, 2 ** (n - 1) - 1, 2 ** n + 1]
        prompt = f"Qual e' il numero intero piu' grande rappresentabile (senza segno) con {n} bit?"
        expl = (f"Con {n} bit i valori sono 2^{n} = {2 ** n}, ma si parte da 0: il piu' grande e' "
                f"2^{n} - 1 = {right} (tutti i bit a 1).")
    elif kind == "need":
        values = rng.randint(5, 2000)
        right = (values - 1).bit_length()
        distract = [right + 1, right - 1, right + 2, values // 2 if values < 40 else right + 3, right - 2]
        prompt = f"Quanti bit servono, almeno, per dare un codice diverso a {values} oggetti?"
        expl = (f"Serve il piu' piccolo n con 2^n >= {values}: 2^{right - 1} = {2 ** (right - 1)} non basta, "
                f"2^{right} = {2 ** right} si'. Quindi {right} bit.")
    else:
        b = rng.choice([8, 16, 24, 32, 40, 64, 80, 128])
        right = b // 8
        distract = [b * 8, b // 4, b // 2, b, b // 16 if b >= 32 else right + 1]
        prompt = f"Quanti byte sono {b} bit?"
        expl = f"Un byte e' fatto da 8 bit: {b} : 8 = {right} byte."
    distract = [x for x in distract if x > 0]
    choices, ans = pick_choices(rng, right, distract, 4, fallback=lambda r: right + r.randint(-5, 9))
    return dict(topic="bit", prompt=prompt, choices=[str(c) for c in choices], answer=ans, explanation=expl)


OPS = {"AND": lambda a, b: a & b, "OR": lambda a, b: a | b, "XOR": lambda a, b: a ^ b}
OP_RULE = {"AND": "1 solo se entrambi i bit sono 1", "OR": "1 se almeno uno dei due bit e' 1",
           "XOR": "1 se i due bit sono diversi"}


def gen_bitwise(rng, d):
    a, b = rng.randrange(1, 255), rng.randrange(1, 255)
    ops = ["AND", "OR"] if d == 1 else ["AND", "OR", "XOR", "NOT"]
    op = rng.choice(ops)
    if op == "NOT":
        right = ~a & 0xFF
        distract = [a, a ^ 0x0F, a ^ 0xF0, int(format(a, "08b")[::-1], 2), right ^ 1]
        prompt = f"Quanto vale NOT `{bin_str(a, 8)}` (8 bit)?"
        figure = None
        expl = (f"NOT inverte ogni bit: gli 0 diventano 1 e gli 1 diventano 0.\n"
                f"`    {bin_str(a, 8)}`\n`  = {bin_str(right, 8)}`")
    else:
        right = OPS[op](a, b)
        others = [OPS[o](a, b) for o in OPS if o != op]
        distract = others + [a, b, ~right & 0xFF, right ^ (1 << rng.randrange(8))]
        prompt = f"Quanto vale `{bin_str(a, 8)}` {op} `{bin_str(b, 8)}`?"
        figure = None
        expl = (f"{op} si fa bit per bit, colonna per colonna: {OP_RULE[op]}.\n"
                f"`    {bin_str(a, 8)}`\n`{op:<3} {bin_str(b, 8)}`\n`  = {bin_str(right, 8)}`")
    choices, ans = pick_choices(rng, bin_str(right, 8), [bin_str(x & 0xFF, 8) for x in distract], 4,
                                fallback=lambda r: bin_str(r.randrange(256), 8))
    return dict(topic="and-or-xor", prompt=prompt, choices=choices, answer=ans, explanation=expl, figure=figure)


WORDS = ["casa", "cane", "gatto", "mare", "sole", "luna", "pane", "vino", "libro", "fiore", "notte", "gioco", "amico",
         "treno", "mela", "pera", "neve", "vento", "tavolo", "porta", "festa", "torta", "scuola", "lago", "monte",
         "nave", "carta", "penna", "verde", "rosa", "bici", "pizza", "latte", "zaino", "isola", "orso", "cielo",
         "dado", "foto", "radio", "video", "bit", "byte", "dati", "file", "web", "rete", "click", "mouse", "chat"]


def _ascii_table():
    letters = [chr(c) for c in range(97, 123)]
    rows = [[ch, str(ord(ch)), format(ord(ch), "X")] for ch in letters]
    return {"type": "table", "head": ["lettera", "decimale", "esadecimale"], "rows": rows}


def _enc(word):
    return " ".join(format(ord(c), "X") for c in word)


def _shift(rng, word):
    i = rng.randrange(len(word))
    c = word[i]
    nc = chr(ord(c) + (1 if c != "z" else -1)) if rng.random() < 0.5 else chr(ord(c) - (1 if c != "a" else -1))
    return word[:i] + nc + word[i + 1:]


def gen_ascii(rng, d):
    kind = rng.choice(["encode", "decode", "char"] if d > 1 else ["char", "encode", "decode"])
    hint = "Ricorda: «a» = 61 in esadecimale (97 in decimale) e le lettere minuscole sono consecutive."
    figure = _ascii_table() if d == 1 else None
    if kind == "char":
        c = chr(rng.randint(97, 122))
        if rng.random() < 0.5:
            right = format(ord(c), "X")
            distract = [str(ord(c)), format(ord(c) + 1, "X"), format(ord(c) - 1, "X"), format(ord(c) - 32, "X"),
                        format(ord(c) + 16, "X")]
            prompt = f"Qual e' il codice ASCII in esadecimale della lettera minuscola «{c}»?"
            expl = (f"«{c}» viene {ord(c) - 97} posizioni dopo la «a» (61): 97 + {ord(c) - 97} = {ord(c)} in decimale, "
                    f"che in esadecimale e' {right}.")
            choices, ans = pick_choices(rng, right, distract, 4, fallback=lambda r: format(r.randint(97, 122), "X"))
        else:
            right = c
            distract = [chr(ord(c) + 1) if c != "z" else "y", chr(ord(c) - 1) if c != "a" else "b",
                        chr(ord(c) + 2) if c < "y" else "w", chr(ord(c) - 2) if c > "b" else "e", c.upper()]
            prompt = f"Quale lettera ha il codice ASCII esadecimale `{format(ord(c), 'X')}`?"
            expl = (f"{format(ord(c), 'X')} esadecimale = {ord(c)} decimale; {ord(c)} - 97 = {ord(c) - 97}: e' la "
                    f"lettera {ord(c) - 96} dell'alfabeto inglese, cioe' «{c}».")
            choices, ans = pick_choices(rng, right, distract, 4, fallback=lambda r: chr(r.randint(97, 122)))
            choices = [f"«{x}»" for x in choices]
    else:
        word = rng.choice([w for w in WORDS if (len(w) <= 4) == (d == 1) or d == 2])
        wrongs = []
        for _ in range(12):
            w2 = _shift(rng, word)
            if w2 != word:
                wrongs.append(w2)
        if kind == "encode":
            right = _enc(word)
            distract = [_enc(w) for w in wrongs] + [" ".join(str(ord(c)) for c in word),
                                                    " ".join(format(ord(c) - 32, "X") for c in word)]
            prompt = f"Come si scrive la parola \"{word}\" in codici ASCII esadecimali?"
            expl = "Una lettera alla volta: " + ", ".join(f"{c} = {format(ord(c), 'X')}" for c in word) + "."
            choices, ans = pick_choices(rng, right, distract, 4, fallback=lambda r: _enc(_shift(r, word)))
        else:
            right = word
            prompt = f"Quale parola corrisponde ai codici ASCII esadecimali `{_enc(word)}`?"
            expl = "Un codice alla volta: " + ", ".join(f"{format(ord(c), 'X')} = {c}" for c in word) + "."
            choices, ans = pick_choices(rng, right, wrongs, 4, fallback=lambda r: _shift(r, word))
            choices = [f"\"{x}\"" for x in choices]
    return dict(topic="ascii", prompt=prompt + ("" if figure else f"\n{hint}"), choices=choices, answer=ans,
                explanation=expl, figure=figure)


COLORS = {
    "rosso": "FF0000", "verde": "00FF00", "blu": "0000FF", "giallo": "FFFF00", "ciano": "00FFFF",
    "magenta": "FF00FF", "bianco": "FFFFFF", "nero": "000000",
}
WHY = {
    "rosso": "solo il rosso acceso al massimo (FF)", "verde": "solo il verde al massimo",
    "blu": "solo il blu al massimo", "giallo": "rosso + verde al massimo, niente blu",
    "ciano": "verde + blu al massimo, niente rosso", "magenta": "rosso + blu al massimo, niente verde",
    "bianco": "tutte e tre le componenti al massimo", "nero": "tutte e tre le componenti spente (00)",
}


def gen_rgb(rng, d):
    kind = rng.choice(["name2hex", "hex2name", "component"] if d > 1 else ["name2hex", "hex2name"])
    rule = "Un colore RGB si scrive con 6 cifre esadecimali: 2 per il rosso, 2 per il verde, 2 per il blu (RRGGBB)."
    if kind == "name2hex":
        name = rng.choice(list(COLORS))
        right = COLORS[name]
        distract = [v for k, v in COLORS.items() if k != name]
        rng.shuffle(distract)
        prompt = f"Qual e' il codice RGB esadecimale del colore {name}?"
        expl = f"{rule} Il {name} e' {right}: {WHY[name]}."
        choices, ans = pick_choices(rng, right, distract, 4)
    elif kind == "hex2name":
        name = rng.choice(list(COLORS))
        right = name
        distract = [k for k in COLORS if k != name]
        rng.shuffle(distract)
        prompt = f"Quale colore ha il codice RGB `{COLORS[name]}`?"
        expl = f"{rule} {COLORS[name]}: {WHY[name]}, quindi {name}."
        choices, ans = pick_choices(rng, right, distract, 4)
    else:
        r, g, b = rng.randrange(256), rng.randrange(256), rng.randrange(256)
        code = f"{r:02X}{g:02X}{b:02X}"
        comp, val = rng.choice([("rosso", r), ("verde", g), ("blu", b)])
        right = val
        distract = [r, g, b, int(f"{val:02X}"[::-1], 16), val + 16, 255 - val]
        prompt = f"Nel colore `{code}`, quanto vale in decimale la componente del {comp}?"
        idx = {"rosso": 0, "verde": 2, "blu": 4}[comp]
        expl = (f"{rule} Il {comp} e' dato dalle cifre {code[idx:idx + 2]}: "
                f"{HEX.index(code[idx])} x 16 + {HEX.index(code[idx + 1])} = {val}.")
        choices, ans = pick_choices(rng, right, [x for x in distract if 0 <= x <= 255], 4,
                                    fallback=lambda q: q.randrange(256))
        choices = [str(c) for c in choices]
    return dict(topic="rgb", prompt=prompt, choices=choices, answer=ans, explanation=expl)


def gen_image_size(rng, d):
    w, h = rng.choice([(8, 8), (10, 10), (16, 16), (4, 6), (5, 5), (12, 8), (20, 10), (32, 32)])
    kind = rng.choice(["digits", "bytes", "bits"] if d > 1 else ["digits", "bytes"])
    px = w * h
    if kind == "digits":
        right, unit = px * 6, "cifre esadecimali"
        many = "Quante"
        expl = f"Ogni pixel e' un colore RRGGBB, cioe' 6 cifre esadecimali: {w} x {h} = {px} pixel, {px} x 6 = {right}."
        distract = [px * 3, px * 24, px, px * 8, px * 2]
    elif kind == "bytes":
        right, unit = px * 3, "byte"
        many = "Quanti"
        expl = f"Ogni pixel usa 3 byte (uno per rosso, verde e blu): {w} x {h} = {px} pixel, {px} x 3 = {right} byte."
        distract = [px * 6, px * 24, px, px * 8, px * 4]
    else:
        right, unit = px * 24, "bit"
        many = "Quanti"
        expl = f"Ogni pixel usa 24 bit (8 per colore): {w} x {h} = {px} pixel, {px} x 24 = {right} bit."
        distract = [px * 6, px * 3, px * 8, px * 16, px * 32]
    prompt = (f"Un'immagine di {w} x {h} pixel e' salvata in RGB, 24 bit per pixel (6 cifre esadecimali). "
              f"{many} {unit} servono, senza compressione?")
    choices, ans = pick_choices(rng, right, distract, 4, fallback=lambda r: right + r.randint(1, 50))
    return dict(topic="dimensioni", prompt=prompt, choices=[str(c) for c in choices], answer=ans, explanation=expl)


# Programming on squared paper: the pen starts in the top-left cell; arrows move it by one cell, X fills the cell.
MOVES = {"→": (0, 1), "←": (0, -1), "↑": (-1, 0), "↓": (1, 0)}


def run_program(program, rows, cols):
    """Returns the set of filled cells, or None if the pen leaves the sheet."""
    r = c = 0
    filled = set()
    for cmd in program:
        if cmd == "X":
            filled.add((r, c))
            continue
        dr, dc = MOVES[cmd]
        r, c = r + dr, c + dc
        if not (0 <= r < rows and 0 <= c < cols):
            return None
    return filled


def grid_of(filled, rows, cols):
    return {"rows": rows, "cols": cols, "start": [0, 0],
            "cells": "/".join("".join("#" if (r, c) in filled else "." for c in range(cols)) for r in range(rows))}


def random_program(rng, rows, cols, steps):
    r = c = 0
    prog = []
    for _ in range(steps):
        options = [m for m, (dr, dc) in MOVES.items() if 0 <= r + dr < rows and 0 <= c + dc < cols]
        m = rng.choice(options)
        dr, dc = MOVES[m]
        r, c = r + dr, c + dc
        prog.append(m)
        if rng.random() < 0.6:
            prog.append("X")
    if prog[-1] != "X":
        prog.append("X")
    return prog


def compress(program):
    """Three or more "arrow X" in a row shown as 'ripeti n volte [arrow X]'."""
    out, i = [], 0
    while i < len(program):
        if program[i] != "X":
            n = 0
            while program[i + 2 * n:i + 2 * n + 2] == [program[i], "X"]:
                n += 1
            if n >= 3:
                out.append(f"ripeti {n} volte [{program[i]} X]")
                i += 2 * n
                continue
        out.append(program[i])
        i += 1
    return " ".join(out)


def gen_robot_run(rng, d):
    rows = cols = {1: 4, 2: 5, 3: 6}[d]
    steps = {1: 5, 2: 8, 3: 12}[d]
    for _ in range(50):
        prog = random_program(rng, rows, cols, steps)
        filled = run_program(prog, rows, cols)
        if filled and len(filled) >= 3:
            break
    else:
        raise GenerationError("no program")
    right = grid_of(filled, rows, cols)
    distract = []
    mirrored = {(r, cols - 1 - c) for r, c in filled}
    transposed = {(c, r) for r, c in filled}
    distract += [grid_of(mirrored, rows, cols), grid_of(transposed, rows, cols)]
    # one arrow read the other way round (a classic slip)
    for _ in range(10):
        p2 = list(prog)
        i = rng.choice([k for k, m in enumerate(p2) if m != "X"])
        p2[i] = {"→": "←", "←": "→", "↑": "↓", "↓": "↑"}[p2[i]]
        f2 = run_program(p2, rows, cols)
        if f2 is not None and f2 != filled:
            distract.append(grid_of(f2, rows, cols))
    # X put before the move instead of after it
    shifted = run_program(_x_first(prog), rows, cols)
    if shifted:
        distract.append(grid_of(shifted, rows, cols))
    choices, ans = pick_choices(rng, right, distract, 4, key=lambda g: g["cells"],
                                fallback=lambda r: grid_of(run_program(random_program(r, rows, cols, steps), rows, cols)
                                                           or {(0, 1)}, rows, cols))
    shown = compress(prog) if d == 3 else " ".join(prog)
    prompt = (f"Su un foglio a quadretti di {rows} x {cols} la penna parte dalla casella in alto a sinistra. "
              f"Le frecce la spostano di una casella, X colora la casella dove si trova. Quale disegno produce "
              f"questo programma?\n`{shown}`")
    expl = ("Segui il programma un comando alla volta, partendo dall'angolo in alto a sinistra: le caselle colorate "
            "sono quelle dove la penna si trova quando incontra X. Attenzione a non scambiare le frecce e a colorare "
            "dopo lo spostamento, non prima.")
    return dict(topic="esegui", prompt=prompt, choices=[{"grid": g} for g in choices], answer=ans, explanation=expl)


def _x_first(prog):
    """The slip of colouring before moving: every "arrow X" becomes "X arrow"."""
    out, i = [], 0
    while i < len(prog):
        if prog[i] != "X" and i + 1 < len(prog) and prog[i + 1] == "X":
            out += ["X", prog[i]]
            i += 2
        else:
            out.append(prog[i])
            i += 1
    return out


def gen_robot_count(rng, d):
    rows = cols = {1: 4, 2: 5, 3: 6}[d]
    prog = random_program(rng, rows, cols, {1: 6, 2: 9, 3: 14}[d])
    # going back over a cell: filling it twice still counts once
    filled = run_program(prog, rows, cols)
    right = len(filled)
    xs = prog.count("X")
    distract = [xs, right + 1, right - 1, len([m for m in prog if m != "X"]), right + 2]
    choices, ans = pick_choices(rng, right, [x for x in distract if x > 0], 4, fallback=lambda r: right + r.randint(2, 6))
    prompt = (f"Foglio a quadretti {rows} x {cols}, penna in alto a sinistra; le frecce spostano di una casella, X "
              f"colora la casella. Quante caselle risultano colorate alla fine?\n`{' '.join(prog)}`")
    expl = (f"Il programma ha {xs} X ma conta le caselle diverse: se la penna torna su una casella gia' colorata, "
            f"non se ne aggiunge una nuova. Le caselle colorate sono {right}.")
    return dict(topic="esegui", prompt=prompt, choices=[str(c) for c in choices], answer=ans, explanation=expl,
                figure={"type": "grid", "rows": rows, "cols": cols, "cells": grid_of(set(), rows, cols)["cells"],
                        "start": [0, 0]})


def gen_robot_write(rng, d):
    rows = cols = {1: 4, 2: 5, 3: 5}[d]
    prog = random_program(rng, rows, cols, {1: 4, 2: 6, 3: 8}[d])
    filled = run_program(prog, rows, cols)
    right = " ".join(prog)
    distract = []
    for _ in range(30):
        p2 = list(prog)
        k = rng.random()
        moves = [i for i, m in enumerate(p2) if m != "X"]
        if k < 0.4:
            i = rng.choice(moves)
            p2[i] = rng.choice([m for m in MOVES if m != p2[i]])
        elif k < 0.7:
            p2 = _x_first(p2)
        else:
            i = rng.randrange(len(p2))
            p2.insert(i, rng.choice(list(MOVES)))
        f2 = run_program(p2, rows, cols)
        if f2 is not None and f2 != filled:
            distract.append(" ".join(p2))
    choices, ans = pick_choices(rng, right, distract, 4)
    prompt = ("Quale programma disegna la figura? La penna parte dalla casella in alto a sinistra (bordo spesso), "
              "le frecce la spostano di una casella, X colora la casella dove si trova.")
    expl = (f"Un programma giusto e' `{right}`. Per controllare un programma eseguilo sul foglio: gli altri colorano "
            f"almeno una casella diversa o ne saltano una.")
    return dict(topic="scrivi", prompt=prompt, choices=choices, answer=ans, explanation=expl,
                figure=dict(type="grid", **grid_of(filled, rows, cols)))


GENERATORS = {
    # name: (version, section, function)
    "dec2bin": (1, "numeri", gen_dec2bin),
    "bin2dec": (1, "numeri", gen_bin2dec),
    "dec2hex": (1, "numeri", gen_dec2hex),
    "hex2dec": (1, "numeri", gen_hex2dec),
    "bin2hex": (1, "numeri", gen_bin2hex),
    "hex2bin": (1, "numeri", gen_hex2bin),
    "bits": (1, "numeri", gen_bits),
    "bitwise": (1, "operazioni", gen_bitwise),
    "ascii": (1, "testo", gen_ascii),
    "rgb": (2, "immagini", gen_rgb),
    "imgsize": (1, "immagini", gen_image_size),
    "robot-run": (1, "robot", gen_robot_run),
    "robot-count": (1, "robot", gen_robot_count),
    "robot-write": (1, "robot", gen_robot_write),
}


def build(name, version, d, rng):
    _, section, fn = GENERATORS[name]
    out = fn(rng, d)
    return item(None, SUBJECT, section, out["topic"], d, out["prompt"], out["choices"], out["answer"],
                out["explanation"], figure=out.get("figure"))
