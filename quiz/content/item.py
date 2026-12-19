"""One question: what a generator or the written bank returns, and the helpers to build the choices.

An item is a plain dict:
    id           "g:<generator>:<version>:<difficulty>:<seed>" (generated, rebuilt from the id) or "b:<bank id>"
    subject      "tolc-psi" | "informatica"
    section      section key of the subject (catalog.py)
    topic        topic key of the section (catalog.py)
    difficulty   1 (easy) .. 3 (hard)
    prompt       the question; `text` between backticks is shown in monospace, new lines are kept
    passage      optional: the text to read (comprensione del testo), shared by several items
    figure       optional: {"type": "code", "text": ...} | {"type": "table", "head": [...], "rows": [[...]]}
                 | {"type": "grid", "rows": r, "cols": c, "cells": "..#./.#..", "start": [0, 0]}
    choices      list of {"text": ...} or {"grid": {...}} (a grid like the figure), 2 to 5
    answer       index of the right choice (never sent before the answer)
    explanation  why (never sent before the answer)
"""
import random
import re


class GenerationError(Exception):
    """The generator could not build a sound item from this seed (the caller tries another seed)."""


def pick_choices(rng, correct, distractors, n, fallback=None, key=None):
    """Shuffled choices with the right one at a random place: `correct` plus up to n-1 distinct distractors.

    `key` maps a choice to what makes two choices "the same" (default: the choice itself); distractors equal to the
    right answer or to each other are dropped. `fallback(rng)` makes more distractors if there are not enough.
    Returns (choices, index of the right one)."""
    key = key or (lambda x: x)
    seen = {key(correct)}
    out = []
    for d in distractors:
        k = key(d)
        if k in seen:
            continue
        seen.add(k)
        out.append(d)
        if len(out) == n - 1:
            break
    tries = 0
    while len(out) < n - 1:
        tries += 1
        if fallback is None or tries > 200:
            raise GenerationError("not enough distinct choices")
        d = fallback(rng)
        k = key(d)
        if k in seen:
            continue
        seen.add(k)
        out.append(d)
    rng.shuffle(out)
    pos = rng.randrange(n)
    out.insert(pos, correct)
    return out, pos


_ACUTE = {"ne", "perche", "poiche", "affinche", "benche", "finche", "nonche", "Ne", "Perche"}
_GRAVE = {"a": "à", "e": "è", "i": "ì", "o": "ò", "u": "ù", "A": "À", "E": "È", "I": "Ì", "O": "Ò", "U": "Ù"}
_APOS = re.compile(r"(?<![A-Za-z])([A-Za-z]*)([aeiouAEIOU])'(?![A-Za-z])")


def accents(text):
    """The generators are written with ASCII apostrophes (e', piu', perche'); the app shows real accents.
    Only a vowel + apostrophe at the end of a word changes: l'esame, dell'immagine stay as they are."""
    def fix(m):
        word, v = m.group(1), m.group(2)
        if word + v in _ACUTE:
            return word + ("é" if v == "e" else "É")
        return word + _GRAVE[v]
    return _APOS.sub(fix, text)


def _deep_accents(x):
    if isinstance(x, str):
        return accents(x)
    if isinstance(x, list):
        return [_deep_accents(v) for v in x]
    if isinstance(x, dict):
        return {k: (v if k in ("cells", "type") else _deep_accents(v)) for k, v in x.items()}
    return x


def item(gen_id, subject, section, topic, difficulty, prompt, choices, answer, explanation, figure=None, passage=None):
    it = {
        "id": gen_id, "subject": subject, "section": section, "topic": topic, "difficulty": difficulty,
        "prompt": accents(prompt), "answer": answer, "explanation": accents(explanation),
        "choices": [_deep_accents(c) if isinstance(c, dict) else {"text": accents(str(c))} for c in choices],
    }
    if figure:
        it["figure"] = _deep_accents(figure)
    if passage:
        it["passage"] = passage
    return it


_UNITS = re.compile(r"\s*(cm²|cm|euro|km/h|%)$")
_DURATION = re.compile(r"^(?:(\d+) (?:ore|ora|h))?(?: e)? ?(?:(\d+) (?:minuti|min))?$")


def numeric_value(text):
    """The number a choice stands for, or None when it is not a single number: "x = 3/2", "2^10", "1,5 · 10^3",
    "40 cm", "12,5 euro", "16π cm²", "1 ora e 30 minuti" (in hours). Two choices with the same value are the same
    answer written twice, even when the texts differ ("32^5" and "2^25")."""
    from fractions import Fraction

    s = text.strip().strip("`\"«»")
    if s.startswith("x = "):
        s = s[4:]
    s = _UNITS.sub("", s).strip()
    m = _DURATION.match(s)
    if m and (m.group(1) or m.group(2)):
        return Fraction(int(m.group(1) or 0)) + Fraction(int(m.group(2) or 0), 60)
    pi = s.endswith("π")
    if pi:
        s = s[:-1] or "1"

    def num(t):
        t = t.strip().replace(",", ".")
        if re.fullmatch(r"-?\d+/\d+", t):
            return Fraction(t)
        if re.fullmatch(r"-?\d+(\.\d+)?", t):
            return Fraction(t)
        return None
    v = None
    m = re.fullmatch(r"(.+?) · 10\^(-?\d+)", s)
    if m and num(m.group(1)) is not None:
        v = num(m.group(1)) * Fraction(10) ** int(m.group(2))
    else:
        m = re.fullmatch(r"(-?\d+)\^(-?\d+)", s)
        if m and abs(int(m.group(2))) <= 5000:
            v = Fraction(int(m.group(1))) ** int(m.group(2))
        elif not m:
            v = num(s)
    if v is None:
        return None
    return ("π", v) if pi else v


def value_key(text):
    """Key that makes two choices "the same answer": the number they stand for, else the text itself."""
    v = numeric_value(text)
    return ("v", v) if v is not None else ("t", text)


def rng_for(name, version, difficulty, seed):
    return random.Random(f"{name}:{version}:{difficulty}:{seed}")


def it_num(x):
    """A number the Italian way: decimal comma, no trailing zeros (2.50 -> '2,5'); integers as they are."""
    if isinstance(x, int):
        return str(x)
    if abs(x - round(x)) < 1e-9:
        return str(int(round(x)))
    s = f"{x:.4f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")
