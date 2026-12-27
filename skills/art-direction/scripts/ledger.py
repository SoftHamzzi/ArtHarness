"""The taste ledger: what one person said, chose and refused, in their words. Never holds a rule and never a model's opinion.

One line per event in art-profile/taste.jsonl, only ever added to. Craft lives in cards. The two meet only at the
design variables: taste says where they want one, craft says which rule works on it.
"""
import json

from boundary import destination, inside, load_jsonl

# How much one answer of theirs tells: said in own words, confirmed in two pictures, chosen in one pair.
WEIGHT = {"word": 3, "thread": 3, "pair": 2}
# Pictures carry only a model's reading. Any number of them stays a guess and moves nothing.
# Rules somebody inferred ("inferred") move nothing either, and are suspended as soon as the person's own evidence differs.
READ = {"like", "refuse"}
KNOWN = 2


class Ledger:
    def __init__(self, root=None):
        """`root`: the art-profile/ folder that holds the ledger."""
        self.root = root
        self.entries = load_jsonl(inside(root, "taste.jsonl")) if root else []

    def add(self, kind, **data):
        entry = {"n": len(self.entries) + 1, "kind": kind, **{k: v for k, v in data.items() if v is not None}}
        self.entries.append(entry)
        with open(destination(self.root, "taste.jsonl"), "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def _related(self, variable, cls):
        for e in self.entries:
            other = e.get("class", "any")
            if variable in e.get("steps", {}) and ("any" in (cls, other) or cls.startswith(other) or other.startswith(cls)):
                yield e

    def about(self, variable, cls="any"):
        """Their answers that move this variable, for this class or one related to it: [(step, weight, entry)]."""
        return [(e["steps"][variable], WEIGHT[e["kind"]], e) for e in self._related(variable, cls)
                if e["kind"] in WEIGHT and (e["kind"] != "thread" or self.thread(e["name"])["state"] == "confirmed")]

    def position(self, variable, cls="any"):
        """{at, weight, count, split} or None. split = they have gone both ways, so ask again instead of averaging."""
        events = self.about(variable, cls)
        weight = sum(w for _, w, _ in events)
        if weight < KNOWN:
            return None
        up, down = sum(w for s, w, _ in events if s > 0), sum(w for s, w, _ in events if s < 0)
        return {"at": round(sum(s * w for s, w, _ in events) / weight, 1), "weight": weight, "count": len(events),
                "split": min(up, down) >= KNOWN}

    def known(self, variables, cls="any"):
        """{variable: position} for what is known, not contradictory and not neutral; strongest first."""
        found = {v: self.position(v, cls) for v in variables}
        found = {v: p for v, p in found.items() if p and not p["split"] and abs(p["at"]) >= 0.5}
        return dict(sorted(found.items(), key=lambda vp: -abs(vp[1]["at"]) * vp[1]["weight"]))

    def guesses(self, variables, cls="any"):
        """{variable: [entries]}: read from pictures only, not confirmed by any answer."""
        looks = self.pictures()
        found = {v: [e for e in self._related(v, cls) if e["kind"] == "refuse" or (e["kind"] == "like" and e["picture"] in looks)]
                 for v in variables if not self.position(v, cls)}
        return {v: es for v, es in found.items() if es}

    def pictures(self):
        """{picture: entry} of the liked ones, without those kept only because they are useful."""
        useful = {p for e in self.entries if e["kind"] == "saved" and e["why"] == "use" for p in e["pictures"]}
        return {e["picture"]: e for e in self.entries if e["kind"] == "like" and e["picture"] not in useful}

    def threads(self):
        """{name: entry}: competing readings of what the liked pictures have in common."""
        return {e["name"]: e for e in self.entries if e["kind"] == "thread"}

    def thread(self, name):
        """missed: the makers. confirmed: missed most in pictures by two makers. dropped: offered in two pictures and never missed. Else open."""
        liked = self.pictures()
        asked = [e for e in self.entries if e["kind"] == "missed" and name in e["offered"]]
        missed = {liked.get(e["picture"], {}).get("maker") or e["picture"] for e in asked if name in e["chose"]}
        state = "confirmed" if len(missed) >= 2 else "dropped" if len(asked) >= 2 and not missed else "open"
        scope = next((e["where"] for e in reversed(self.entries) if e["kind"] == "scope" and e["name"] == name), None)
        return {"state": state, "missed": missed, "asked": len(asked), "scope": scope}

    def suspended(self):
        """Inferred rules the person's own pictures, words or choices speak against: [(rule, [entries])]."""
        out = []
        for rule in (e for e in self.entries if e["kind"] == "inferred"):
            against = [e for e in self.entries if (e["kind"] in WEIGHT or e["kind"] in READ) and any(s * e.get("steps", {}).get(v, 0) < 0 for v, s in rule["steps"].items())]
            if against:
                out.append((rule, against))
        return out

    def word(self, said):
        """The latest meaning they gave to this word, or None."""
        return next((e for e in reversed(self.entries) if e["kind"] == "word" and e["said"] == said), None)

    def open_words(self):
        """Words they used that nobody has asked them about yet."""
        return [e["said"] for e in self.entries if e["kind"] == "unclear" and not self.word(e["said"])]

    def kept(self, card, cls):
        """Their decision to keep their taste against this card, for this class or a wider one."""
        return next((e for e in self.entries if e["kind"] == "keep" and e["card"] == card
                     and (e["class"] == "any" or cls == e["class"] or cls.startswith(e["class"] + "."))), None)

    def quote(self, variable, cls="any"):
        """Their strongest own words about a variable."""
        events = [(w, e["n"], e.get("means") or e.get("said")) for _, w, e in self.about(variable, cls)]
        return max((q for q in events if q[2]), default=(0, 0, None))[2]

    def score(self):
        """(right, asked) over the choices that were predicted before they chose."""
        told = [e for e in self.entries if e["kind"] == "pair" and "predicted" in e]
        return sum(e["predicted"] == e["chose"] for e in told), len(told)


def place(variable, at, tax):
    """A position in words: "wide round edges"."""
    v = tax["variables"][variable]
    return ("a little " if abs(at) < 1 else "") + (v["high"] if at > 0 else v["low"])
