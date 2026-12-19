"""The question engine: generators (computed answers, rebuilt from the item id) and the written bank (JSON).

    render(item_id)                       -> the item (dict, see item.py), with answer and explanation
    sources(subject, section, topic)      -> what can produce questions there
    new_item(subject, section, topic, d)  -> a fresh item id
"""
import functools
import glob
import json
import os
import random
import secrets

from . import catalog, gen_info, gen_logic, gen_math
from .item import GenerationError, numeric_value, rng_for

# generator name -> (module, version, subject, section, topic)
GENERATORS = {}
for _name, (_v, _section, _fn) in gen_info.GENERATORS.items():
    GENERATORS[_name] = (gen_info, _v, "informatica", _section, None)
for _name, (_v, _section, _fn) in gen_logic.INFO_GENERATORS.items():
    GENERATORS[_name] = (gen_logic, _v, "informatica", _section, None)
for _name, (_v, _section, _fn) in gen_logic.TOLC_GENERATORS.items():
    GENERATORS[_name] = (gen_logic, _v, "tolc-psi", _section, None)
for _name, (_v, _section, _fn) in gen_math.GENERATORS.items():
    GENERATORS[_name] = (gen_math, _v, "tolc-psi", _section, None)

# the topic each generator writes (checked by the tests against what the generators really return)
TOPICS = {
    "dec2bin": "conversioni", "bin2dec": "conversioni", "dec2hex": "conversioni", "hex2dec": "conversioni",
    "bin2hex": "conversioni", "hex2bin": "conversioni", "bits": "bit", "bitwise": "and-or-xor", "ascii": "ascii",
    "rgb": "rgb", "imgsize": "dimensioni", "robot-run": "esegui", "robot-count": "esegui", "robot-write": "scrivi",
    "truth-table": "tabelle", "equivalence": "equivalenze", "translate": "traduzione",
    "syllogism": "quantificatori", "negation": "quantificatori", "conditions": "condizioni", "order": "deduzioni",
    "linear": "algebra", "quadratic": "algebra", "inequality": "algebra", "system": "algebra",
    "powers": "esponenziali", "logs": "esponenziali", "numbers": "numeri", "geometry": "geometria", "sets": "insiemi",
    "functions": "funzioni", "sequence": "successioni", "percent": "percentuali", "probability": "percentuali",
    "problem": "problemi",
}
for _name, _t in TOPICS.items():
    _m, _v, _s, _sec, _ = GENERATORS[_name]
    GENERATORS[_name] = (_m, _v, _s, _sec, _t)

BANK_DIR = os.path.join(os.path.dirname(__file__), "bank")


def _load_bank():
    items, passages = {}, {}
    for path in sorted(glob.glob(os.path.join(BANK_DIR, "*.json"))):
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        for p in doc.get("passages", []):
            passages[p["id"]] = p
        for it in doc["items"]:
            if it.get("retired"):
                continue
            it = dict(it)
            it.setdefault("subject", doc["subject"])
            it.setdefault("section", doc["section"])
            items[it["id"]] = it
    return items, passages


BANK, PASSAGES = _load_bank()


def sources(subject, section, topic=None):
    gens = [n for n, (_, _, s, sec, t) in GENERATORS.items()
            if s == subject and sec == section and (topic is None or t == topic)]
    bank = [i for i, it in BANK.items()
            if it["subject"] == subject and it["section"] == section and (topic is None or it["topic"] == topic)]
    return gens, bank


def generate(name, d, seed):
    """The item of generator `name` at difficulty d from `seed`; if that seed cannot make a sound item, the next ones
    are tried. The id records the seed that worked, so the same id always gives the same item."""
    mod, version, subject, _, _ = GENERATORS[name]
    want = catalog.SUBJECTS[subject]["choices"]
    for s in range(seed, seed + 30):
        try:
            it = mod.build(name, version, d, rng_for(name, version, d, s))
        except GenerationError:
            continue
        n = len(it["choices"])
        keys = [json.dumps(c, sort_keys=True) for c in it["choices"]]
        if len(set(keys)) != n or not 0 <= it["answer"] < n or n > want or n < 2:
            continue
        if subject == "tolc-psi" and n != 5:
            continue
        # the same number written twice ("32^5" and "2^25", "0,5" and "1/2") would be two right answers or a give-away
        if subject == "tolc-psi":
            values = [numeric_value(c["text"]) for c in it["choices"] if "text" in c]
            values = [v for v in values if v is not None]
            if len(set(values)) != len(values):
                continue
        it["id"] = f"g:{name}:{version}:{d}:{s}"
        return it
    raise GenerationError(f"{name}: no item from seed {seed}")


@functools.lru_cache(maxsize=8192)
def _render(item_id):
    kind, _, rest = item_id.partition(":")
    if kind == "g":
        name, version, d, seed = rest.split(":")
        if name not in GENERATORS or int(version) != GENERATORS[name][1]:
            raise KeyError(item_id)
        it = generate(name, int(d), int(seed))
        if it["id"] != item_id:
            # the seed of the id is the one that worked: it gives the same item again
            raise KeyError(item_id)
        return json.dumps(it)
    if kind == "b":
        it = dict(BANK[rest])
        it["id"] = item_id
        # the written answers are often in the same place: shuffle them, always the same way for the same item
        order = list(range(len(it["choices"])))
        random.Random("bank:" + rest).shuffle(order)
        it["choices"] = [{"text": it["choices"][i]} if isinstance(it["choices"][i], str) else it["choices"][i]
                         for i in order]
        it["answer"] = order.index(it["answer"])
        if it.get("passage"):
            it["passage"] = PASSAGES[it["passage"]]["text"]
            it["passage_title"] = PASSAGES[BANK[rest]["passage"]].get("title")
        return json.dumps(it)
    raise KeyError(item_id)


def render(item_id):
    return json.loads(_render(item_id))


def new_generated(name, d):
    return generate(name, d, secrets.randbelow(2 ** 31))["id"]


def public(it, reveal=False):
    """What the app may see. Answer and explanation only after the answer."""
    keys = ["id", "subject", "section", "topic", "difficulty", "prompt", "figure", "choices", "passage",
            "passage_title"]
    out = {k: it[k] for k in keys if it.get(k) is not None}
    if reveal:
        out["answer"] = it["answer"]
        out["explanation"] = it["explanation"]
    return out
