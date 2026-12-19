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
