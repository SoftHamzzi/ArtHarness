"""Cards: load, check, link, choose, print. Used by art.py, outline.py and library/build.py."""
import json
import math
import os
import re
import sys
from pathlib import Path

from boundary import files, flat, inside, load_jsonl, project_root, typed
from ledger import Ledger

try:
    import tomllib
except ModuleNotFoundError:
    sys.exit("This tool needs Python 3.11 or newer (found %d.%d). Nothing else has to be installed." % sys.version_info[:2])

SKILL = Path(__file__).resolve().parent.parent
INDEX = SKILL / "data" / "index.json"
WHO = {"script": "a script measures", "reader": "a picture-reading model answers", "person": "only the person answers"}
GRADES = {"A": "measured or standard", "B": "first-hand", "C": "taught", "P": "popularity", "L": "own cases"}
PAGE_TOKENS = 700
SAME_RULE = 0.6  # share of words two principles may have in common before they count as one rule written twice


def tokens(text):
    """Estimate only: four characters per token, one token per non-ASCII character."""
    other = sum(1 for ch in text if ord(ch) > 127)
    return math.ceil((len(text) - other) / 4 + other)


def read_toml(path):
    with open(path, "rb") as f:
        return tomllib.load(f)


def load_folder(folder, paths=None):
    """Return ({id: card}, [errors]). A card's id must be its path. `paths`: the card files, if already listed."""
    cards, errors = {}, []
    for path in sorted(Path(folder).rglob("*.toml")) if paths is None else paths:
        want = ".".join(path.relative_to(folder).with_suffix("").parts)
        try:
            card = read_toml(path)
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
            errors.append(f"{want}: not readable as TOML: {e}")
            continue
        if card.get("id") != want:
            errors.append(f"{want}: id is {card.get('id')!r}, but the file path says {want!r}")
            continue
        cards[want] = card
    return cards, errors


def known(kind, tax, cards):
    if kind == "cards":
        return set(cards)
    if kind == "classes":
        return {"any"} | {".".join(c.split(".")[:n]) for c in tax["classes"] for n in range(1, c.count(".") + 2)}
    return set(tax[kind])


def _check_fields(where, data, rules, schema, tax, cards, errors):
    if not isinstance(data, dict):
        errors.append(f"{where}: must be a table")
        return
    for name in data:
        if name not in rules:
            errors.append(f"{where}: unknown field {name!r}")
    for name, rule in rules.items():
        at = f"{where}.{name}"
        if name not in data:
            if rule.get("required"):
                errors.append(f"{at}: missing. {rule['help']}")
            continue
        value, kind = data[name], rule["type"]
        right_type = {
            "text": lambda v: isinstance(v, str) and bool(v.strip()),
            "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
            "texts": lambda v: isinstance(v, list) and v and all(isinstance(x, str) and x.strip() for x in v),
            "ranges": lambda v: isinstance(v, dict) and v and all(
                isinstance(r, list) and len(r) == 2 and all(isinstance(n, (int, float)) for n in r) and -2 <= r[0] <= r[1] <= 2
                for r in v.values()),
            "steps": lambda v: isinstance(v, dict) and v and all(n in (-1, 0, 1) for n in v.values()),
            "record": lambda v: isinstance(v, dict),
            "records": lambda v: isinstance(v, list) and v and all(isinstance(x, dict) for x in v),
        }[kind]
        if not right_type(value):
            errors.append(f"{at}: must be {kind} and not empty. {rule['help']}")
            continue
        if "max" in rule and len(value) > rule["max"]:
            errors.append(f"{at}: {len(value)} long, at most {rule['max']}")
        if "in" in rule and value not in rule["in"]:
            errors.append(f"{at}: {value!r} is not one of {rule['in']}")
        if "from" in rule:
            allowed = known(rule["from"], tax, cards)
            for item in [value] if isinstance(value, str) else value:
                if item not in allowed:
                    errors.append(f"{at}: {item!r} is not a known entry of {rule['from']}")
        if kind == "record":
            _check_fields(at, value, schema["record"][rule["record"]], schema, tax, cards, errors)
        if kind == "records":
            for i, item in enumerate(value, 1):
                _check_fields(f"{at}[{i}]", item, schema["record"][rule["record"]], schema, tax, cards, errors)


def _words(text):
    return {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 3}


def validate(cards, schema, tax, tools, local=()):
    """All faults of all cards as readable lines. `local` = ids of a profile's own cards."""
    errors = []
    for cid, card in cards.items():
        _check_fields(cid, card, schema["card"], schema, tax, cards, errors)
    if errors:
        return errors  # the rules below need well-formed cards
    for cid, card in cards.items():
        area = cid.split(".")[0]
        if cid.count(".") != 1 or not re.fullmatch(r"[a-z]+\.[a-z0-9]+(-[a-z0-9]+)*", cid):
            errors.append(f"{cid}: id must be area.short-name in lower case")
        if area not in tax["areas"]:
            errors.append(f"{cid}: {area!r} is not an area")
        for i, ev in enumerate(card["evidence"], 1):
            if ev["grade"] != "L" and "url" not in ev:
                errors.append(f"{cid}.evidence[{i}]: grade {ev['grade']} needs a url")
            if ev["grade"] == "P" and "sample" not in ev:
                errors.append(f"{cid}.evidence[{i}]: popularity needs sample: how many works, which number, which date")
            if ev["grade"] == "L" and cid not in local:
                errors.append(f"{cid}.evidence[{i}]: grade L belongs in a profile, not in the library")
        if cid not in local and not any(ev["grade"] in "ABC" for ev in card["evidence"]):
            errors.append(f"{cid}: a library card needs one A, B or C; popularity alone does not make a rule")
        check = card["check"]
        if (check["by"] == "script") != ("tool" in check):
            errors.append(f"{cid}.check: `tool` goes with by = script, and only with it")
        if check.get("tool") and check["tool"] not in tools:
            errors.append(f"{cid}.check: no script called {check['tool']}.py")
        if any(card.get("moves", {}).values()) != ("refused" in card):
            errors.append(f"{cid}: a rule that pushes one way (a move of 1 or -1) needs `refused`, and only such a rule")
        for value in card.get("values", []):
            if "min" not in value and "max" not in value:
                errors.append(f"{cid}.values.{value['name']}: needs min, max or both")
            if value.get("min", -math.inf) > value.get("max", math.inf):
                errors.append(f"{cid}.values.{value['name']}: min is above max")
            if value["source"] not in range(1, len(card["evidence"]) + 1):
                errors.append(f"{cid}.values.{value['name']}: there is no evidence number {value['source']}")
        for fault in card["faults"]:
            for word in fault["words"]:
                if not re.fullmatch(r"[a-z]+", word):
                    errors.append(f"{cid}: search word {word!r} must be one lower-case word")
        if "parts" in card and (area != "style" or len(card["parts"]) < 2 or cid in card["parts"]):
            errors.append(f"{cid}: parts are for style cards that join two or more other cards")
        for kind in ("fits", "clashes"):
            for link in card.get(kind, []):
                other = cards[link["id"]]
                if link["id"] == cid:
                    errors.append(f"{cid}: links to itself")
                if kind == "clashes" and "settle" not in link:
                    errors.append(f"{cid}: a clash needs settle: what to do when both are wanted")
                back = [l["id"] for k in ("fits", "clashes") for l in other.get(k, [])]
                if cid in back:
                    errors.append(f"{cid}: link with {link['id']} is written on both cards; keep one")
        ids = [l["id"] for k in ("fits", "clashes") for l in card.get(k, [])]
        if len(ids) != len(set(ids)):
            errors.append(f"{cid}: links to the same card twice")
        size = tokens(page(card, cards))
        if size > PAGE_TOKENS:
            errors.append(f"{cid}: page is about {size} tokens, at most {PAGE_TOKENS}; split it into two rules")
    seen = [(cid, _words(c["principle"])) for cid, c in cards.items()]
    for i, (a, wa) in enumerate(seen):
        for b, wb in seen[i + 1:]:
            if wa and wb and len(wa & wb) / len(wa | wb) > SAME_RULE:
                errors.append(f"{a} and {b}: the same rule twice; keep one home and link to it")
    return errors


def validate_words(words, tax):
    errors, seen = [], {}
    for entry in words:
        name, readings = entry["words"][0], entry["readings"]
        if len({r["kind"] for r in readings}) < 2:
            errors.append(f"word {name}: needs readings of two different kinds, or the obvious one is taken for the truth")
        for r in readings:
            if r["kind"] not in ("look", "made", "feeling") or (r["kind"] == "look") != (r.get("variable") in tax["variables"]):
                errors.append(f"word {name}: {r['plain']!r}: kind is look (with a known variable and a step), made or feeling")
        for w in entry["words"]:
            if seen.setdefault(w, name) != name:
                errors.append(f"word {w!r} is in two entries: {seen[w]} and {name}")
    return errors


def links(cid, cards, kind):
    """Links written on this card and on the others, so each is stored once and seen from both ends."""
    own = [(l["id"], l) for l in cards[cid].get(kind, [])] if cid in cards else []
    return own + [(o, l) for o, c in cards.items() for l in c.get(kind, []) if l["id"] == cid]


def applies(card, cls, tax, style=None, below=False, purpose=None):
    """True if the card holds for the class (or, with below, also for something under it) and for their known taste."""
    if not any(a == "any" or cls == a or cls.startswith(a + ".") or (below and (cls == "any" or a.startswith(cls + ".")))
               for a in card["applies"]):
        return False
    if purpose and purpose not in card.get("serves", [purpose]):
        return False
    return all(lo <= (style or {}).get(name, lo) <= hi for name, (lo, hi) in card.get("when", {}).items())


def rank(card, cls, misses, purpose=None):
    """Sort key: cost first (every craft miss of this project counts as extra weight), then made for this purpose, then
    made for this very kind of thing rather than for its whole family."""
    close = max((a.count(".") + 1 for a in card["applies"] if a != "any" and (cls == a or cls.startswith(a + "."))), default=0)
    return -(card["weight"] + misses.get(card["id"], 0)), not (purpose and purpose in card.get("serves", [])), -close, card["id"]


def for_stop(cards, tax, cls, stage, style, misses, purpose=None):
    """Cards of a stop in the order of `rank`."""
    hits = [c for c in cards.values() if stage in c["stages"] and applies(c, cls, tax, style, purpose=purpose)]
    hits.sort(key=lambda c: rank(c, cls, misses, purpose))
    return hits


def amount(value):
    lo, hi = value.get("min"), value.get("max")
    span = f"{lo} to {hi}" if None not in (lo, hi) else f"at least {lo}" if hi is None else f"at most {hi}"
    return f"{span} {value['unit']}"


def page(card, cards, short=False):
    """The one readable form of a card, for the screen and for pages/card/. Short = without sources and neighbours."""
    check = card["check"]
    out = [f"# {card['title']}", f"CRAFT `{card['id']}`" + ("" if short else f" | stop: {', '.join(card['stages'])} | for: {', '.join(card['applies'])}"), "",
           f"**Do.** {card['principle']}", f"**Why.** {card['why']}",
           f"**Ask** ({WHO[check['by']]}; look at {check['view']}): {check['ask']}"]
    if card.get("serves"):
        out.append("**Only when it is there to** " + ", ".join(card["serves"]))
    if card.get("when"):
        out.append("**Only when their taste is** " + ", ".join(f"{a} {lo} to {hi}" for a, (lo, hi) in card["when"].items()))
    if card.get("parts"):
        out.append("**Made of** " + ", ".join(f"`{p}`" for p in card["parts"]))
    out.append("")
    for fault in card["faults"]:
        out += [f"- Looks like: \"{fault['looks']}\"", f"  - Wrong method: {fault['wrong']}", f"  - Instead: {fault['right']}"]
    if card.get("refused") and not short:
        out += ["", f"**If they want the opposite.** Cost: {card['refused']['cost']} Keep their way like this: {card['refused']['keep']}"]
    if card.get("values"):
        out += ["", "**Starting values**"] + [f"- {v['name']}: {amount(v)} [{v['source']}]" for v in card["values"]]
    if short:
        grades = ", ".join(sorted({f"{ev['grade']} {GRADES[ev['grade']]}" for ev in card["evidence"]}))
        return "\n".join([*out, "", f"Evidence: {grades}. Sources: art.py card {card['id']}"]) + "\n"
    fits, clashes = links(card["id"], cards, "fits"), links(card["id"], cards, "clashes")
    if fits or clashes:
        out.append("")
    out += [f"**Fits with** `{o}`: {l['why']}" for o, l in fits]
    out += [f"**Clashes with** `{o}`: {l['why']} Both wanted: {l.get('settle', '')}" for o, l in clashes]
    out += ["", "**Evidence**"]
    for i, ev in enumerate(card["evidence"], 1):
        tail = "".join(f" {ev[k]}" for k in ("sample", "url") if k in ev)
        out.append(f"{i}. {ev['grade']} ({GRADES[ev['grade']]}): {ev['says']}{tail}")
    return "\n".join(out) + "\n"


def read_index():
    if not INDEX.exists():
        sys.exit(f"Missing {INDEX}. In the full package run: python library/build.py")
    return json.loads(INDEX.read_text("utf-8"))


def tool_names():
    return {p.stem for p in (SKILL / "scripts").glob("*.py")}


def find_profile(start=None, profile=None):
    """The project's art-profile/: from here up to the project root and no further. A link by that name is refused,
    not passed over. `profile`: one the user names, wherever it is."""
    if profile:
        root = typed(profile)
        if root.name != "art-profile" or not inside(root, "profile.toml").is_file():
            sys.exit(f"Not an art-profile/ folder: {profile}")
        return root
    here = Path(os.path.abspath(start or os.getcwd()))
    top = project_root(here)
    for folder in (here, *here.parents):
        root = folder / "art-profile"
        if os.path.lexists(root) and inside(root, "profile.toml").is_file():
            return root
        if folder == top:
            return None


class Library:
    """The shipped cards plus, if there is a profile, its limits, numbers, own cards, craft misses and the taste ledger."""

    def __init__(self, start=None, profile=None):
        index = read_index()
        self.schema, self.tax, self.cards, self.words = index["schema"], index["taxonomy"], index["cards"], index["words"]
        self.root = find_profile(start, profile)
        self.profile, self.misses, self.own = {}, {}, set()
        self.ledger = Ledger(self.root)
        if self.root:
            self._add_profile()

    def _add_profile(self):
        path = inside(self.root, "profile.toml")
        try:
            self.profile = flat(read_toml(path))
        except tomllib.TOMLDecodeError as e:
            sys.exit(f"{path}: {flat(str(e))}")
        own, errors = load_folder(self.root / "cards", [p for p in files(self.root, "cards") if p.suffix == ".toml"])
        own = flat(own)
        for cid in [i for i in own if i in self.cards]:
            errors.append(f"{cid}: the library already has this id")
            del own[cid]
        while own:  # an unfinished own card must not stop the work: say so and leave it out
            faults = validate({**self.cards, **own}, self.schema, self.tax, tool_names(), set(own))
            bad = {i for i in own if any(re.match(re.escape(i) + r"[.: ]", f) or f" {i}:" in f for f in faults)}
            if not bad:
                break
            errors += faults
            own = {i: c for i, c in own.items() if i not in bad}
        if errors:
            print("Own cards not used until repaired:\n  " + "\n  ".join(errors), file=sys.stderr)
        self.cards, self.own = {**self.cards, **own}, set(own)
        names = {f"{c['id']}.{v['name']}" for c in self.cards.values() for v in c.get("values", [])}
        errors = [f"profile.toml [values] {k}: no card has this value" for k in self.profile.get("values", {}) if k not in names]
        errors += [f"profile.toml [measured_by] {k}: no script measures a card of this id" for k in self.profile.get("measured_by", {})
                   if self.cards.get(k, {}).get("check", {}).get("by") != "script"]
        if errors:
            sys.exit("The profile needs repair:\n" + "\n".join(errors))
        for miss in load_jsonl(inside(self.root, "craft-misses.jsonl")):
            self.misses[miss["card"]] = self.misses.get(miss["card"], 0) + 1

    def in_next(self, cid):
        """A card id as it may stand in a NEXT line: the id of a project's own card is a word from the project."""
        return "<id>" if cid in self.own else cid

    @property
    def kept_in(self):
        """Where the project keeps their taste when that is not the ledger here, or None."""
        return self.profile.get("taste", {}).get("kept_in") or None

    def measured_by(self, cid):
        """The project's own tool that stands in for the script of this card, or None."""
        return self.profile.get("measured_by", {}).get(cid) or None

    def taste(self, cls="any"):
        """{variable: where they want it}, only what is known. Nothing when their taste is kept elsewhere."""
        if self.kept_in:
            return {}
        return {v: p["at"] for v, p in self.ledger.known(self.tax["variables"], cls).items()}

    def open_words(self):
        """Words nobody has asked them about yet. None when their taste is kept elsewhere: it could not be asked here."""
        return [] if self.kept_in else self.ledger.open_words()

    def against(self, card, cls):
        """The variables on which this rule pushes against their known taste."""
        taste = self.taste(cls)
        return [v for v, step in card.get("moves", {}).items() if step * taste.get(v, 0) < 0]

    def asked(self, cls, stage, limit=None, purpose=None):
        """Cards asked at a stop: without those they decided against, the ones that cost most first."""
        hits = for_stop(self.cards, self.tax, cls, stage, self.taste(cls), self.misses, purpose)
        return [c for c in hits if not self.ledger.kept(c["id"], cls)][:limit]

    def limit(self, name, default):
        return self.profile.get("limits", {}).get(name, default)

    def value(self, card, name):
        """{min, max, unit}: the card's number, or the profile's own one in its place."""
        base = next(v for v in self.cards[card]["values"] if v["name"] == name)
        return {**base, **self.profile.get("values", {}).get(f"{card}.{name}", {})}
