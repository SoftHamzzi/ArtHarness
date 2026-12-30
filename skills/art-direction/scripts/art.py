"""The craft desk. Two doors: `make "a hand lamp"` and `fix "this looks cheap"`. What they like is in taste.py.

Prints the few cards that matter now, keeps one small file per piece of work, and stops a method that failed twice.
Needs Python 3.11, nothing else. No network, writes only inside art-profile/.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__: nothing is written outside art-profile/
import cards as lib
from boundary import destination, inside, load_json, load_jsonl
from ledger import Ledger, place

STOP_WORDS = set("a an the this that these those it its is are was be to of and or but in on at for from with my our i me you we "
                 "looks look looking like so too very really just still bit little some make made making fix why what how "
                 "wrong bad ugly weird strange something somehow anything not no does do here there".split())
REDO = 2  # failed rounds with one method before the method, not the detail, has to change
MAX_QUESTIONS = 6
MAX_LINES = 6  # lines an instruction must fill in before making


def die(text):
    print(text, file=sys.stderr)
    sys.exit(2)


def words(text):
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP_WORDS]


def guess_class(text, tax):
    """The class whose longest known phrase is in the text, or None when nothing or two classes match equally.
    In a compound the last word names the thing: a shop sign is a sign, a monster attack is an attack."""
    text, spans, found = re.findall(r"[a-z]+", text.lower()), [], {}
    for cls, (_, phrases) in tax["classes"].items():
        for phrase in phrases:
            name = phrase.replace("-", " ").split()
            for at in range(len(text) - len(name) + 1):
                here = text[at:at + len(name)]
                if here[:-1] == name[:-1] and here[-1] in (name[-1], name[-1] + "s"):
                    spans.append((at, at + len(name), cls, len(phrase)))
    starts = {start for start, *_ in spans}
    for _, end, cls, size in spans:
        if end not in starts:
            found[cls] = max(found.get(cls, 0), size)
    best = sorted(found, key=found.get, reverse=True)
    if not best or (len(best) > 1 and found[best[0]] == found[best[1]]):
        return None
    return best[0]


def class_list(tax):
    return "\n".join(f"  {cls:24} {title}" for cls, (title, _) in tax["classes"].items())


# ---- one piece of work -------------------------------------------------------------------------------------------

def plain_name(name):
    """Names become file names, so nothing can leave art-profile/ through one."""
    if not re.fullmatch(r"[a-z0-9-]+", name):
        die(f"Not a name: {name!r}. Small letters, numbers and - only")


def job_path(library, name):
    if not library.root:
        die("No art-profile/ folder here.\nNEXT: art.py init")
    plain_name(name)
    return inside(library.root, "jobs", name, "job.json")


def open_job(library, name):
    path = job_path(library, name)
    if not path.is_file():
        die(f"No piece of work called {name!r}.\nNEXT: art.py make \"...\"")
    job = load_json(path)
    # both go into command lines that are printed, so only what this tool writes is taken
    if job["class"] not in lib.known("classes", library.tax, {}) or job["stage"] not in (*library.tax["stages"], "done"):
        die(f"Not a piece of work this tool wrote: {path}")
    return job


def save_job(library, name, job):
    destination(library.root, "jobs", name, "job.json").write_text(json.dumps(job, indent=1, ensure_ascii=False) + "\n", "utf-8")


def questions(library, job):
    limit = MAX_QUESTIONS if job["stage"] != "method" else None
    return library.asked(job["class"], job["stage"], limit, job["brief"].get("for"))


def purposes(tax):
    return "; ".join(f"{name} ({text})" for name, text in tax["purposes"].items())


def open_lines(library, cls, purpose=None):
    """What an instruction leaves open and an AI fills with the average: the most expensive gaps, in order of work."""
    hits = [c for c in library.cards.values() if "generic" in c and lib.applies(c, cls, library.tax, library.taste(cls), purpose=purpose)
            and not library.ledger.kept(c["id"], cls)]
    hits.sort(key=lambda c: lib.rank(c, cls, library.misses, purpose))
    stages = list(library.tax["stages"])
    return sorted(hits[:MAX_LINES], key=lambda c: stages.index(c["stages"][0]))


def taste_lines(library, cls, limit=4):
    """Their known taste for this class. Fixed: craft may strengthen it, not move it."""
    if library.kept_in:
        return f"TASTE: kept in {library.kept_in}"
    known = list(library.ledger.known(library.tax["variables"], cls).items())[:limit]
    if not known:
        return "TASTE (theirs): nothing known yet for this. Show them pairs first: taste.py pair"
    out = ["TASTE (theirs, stays fixed; what strengthens it: taste.py amplify)"]
    for v, p in known:
        said = library.ledger.quote(v, cls)
        out.append(f"- {v}: {place(v, p['at'], library.tax)}" + (f'   "{said}"' if said else ""))
    return "\n".join(out)


def warn_open_words(library):
    for said in library.open_words():
        print(f"OPEN WORD \"{said}\": nobody asked them what it means. Do that first.\nNEXT: taste.py say \"<word>\"")


def next_stage(library, job):
    stages = list(library.tax["stages"])
    at = stages.index(job["stage"]) + 1
    job["stage"] = stages[at] if at < len(stages) else "done"


def show_stop(library, name, job):
    stage = job["stage"]
    if stage == "done":
        print(f"{name}: all stops passed.")
        return
    print(f"STOP {stage}: {library.tax['stages'][stage]}")
    if "for" in job["brief"]:
        print(f"It is there to {job['brief']['for']}: {job['brief'].get('situation', 'situation not written yet')}")
    elif stage in ("brief", "method"):
        print(f"SITUATION first; the best design depends on it. What should it do for the player? {purposes(library.tax)}\n"
              f"NEXT: art.py brief {name} for=<one of these> situation=\"what happens just before and after, how often, seen from how far\"\n")
    sources = "adapt|build" if library.kept_in else "use|adapt|build"  # "use" needs taste.py fit
    if job["state"] == "method-failed":
        print("The same method failed twice here. Do not polish it. Choose another one.\n"
              f"NEXT: art.py method {name} <card or own words> --plan \"...\" --instead-of \"what failed\" --own \"...\" --source {sources}")
        return
    if job["state"] == "person":
        print("Two methods failed here. Show the person the best try, ask, and record the answer.\n"
              f"NEXT: art.py person {name} pass \"their words\"   or   art.py person {name} back <stop> \"their words\"")
        return
    hits = questions(library, job)
    if stage == "method":
        print(taste_lines(library, job["class"]))
        warn_open_words(library)
        for card in hits[:library.limit("cards_per_stop", 3)]:
            print("\n" + lib.page(card, library.cards, short=True), end="")
        lines = [c for c in open_lines(library, job["class"], job["brief"].get("for")) if c["id"] not in job["brief"]]
        fit = job.get("fit")
        print("\nIS THERE A READY THING (own library, shop, pack)? Do not assume that it fits."
              + (f" Compare it with the taste kept in {library.kept_in}.\n  There is one: find out how it is made, then adapt it and say what you changed. None: build your own."
                 if library.kept_in else
                 (f" Checked: {fit['thing']}: {fit['verdict']}." if fit else f" Compare it first.\nNEXT: taste.py fit {name} \"its name\" --reads ...")
                 + "\n  fits: use it. Does not: find out how it is made, then adapt it or build your own."))
        if lines:
            print("\nLeft open, an AI fills these with the average. Write each from the picture and their taste; where neither says, show them two pictures:")
            print("\n".join(f"- {c['id']}: {c['generic']['say']}" for c in lines))
            print(f"NEXT: art.py brief {name} " + f"{library.in_next(lines[0]['id'])}=\"...\" ...")
        print(f"\nThen choose and record, before making anything.\nNEXT: art.py method {name} <card id or own words> --plan \"parts and order of work\""
              f" --instead-of \"the other way, and why not\" --own \"what in it nobody else would have chosen\" --source {sources}")
        return
    if not hits:
        print(f"No card asks anything here yet. Ask the person.\nNEXT: art.py person {name} pass \"their words\"")
        return
    for card in hits:
        check = card["check"]
        print(f"- {card['id']} [{check['by']}] {check['ask']}\n  Look at: {check['view']}")
        if card["id"] in job["brief"]:
            print(f"  You wrote: {job['brief'][card['id']]}")
        for v in library.against(card, job["class"]):
            print(f"  Against their taste ({v}: {place(v, library.taste(job['class'])[v], library.tax)}). Do not decide it.\nNEXT: taste.py amplify {name}")
        if library.measured_by(card["id"]):
            print(f"  Measured by this project's own tool: {library.measured_by(card['id'])}")
        elif check["by"] == "script":
            if not job["frozen"]:
                print(f"  First lock the chosen picture.\nNEXT: {check['tool']}.py freeze {name} --view front --ref <picture> --height <cm>")
            print(f"NEXT: {check['tool']}.py measure {name} --view front=<picture of the model>:<its real height in cm>")
        elif card.get("values"):
            print("  Values: " + "; ".join(f"{v['name']} {lib.amount(library.value(card['id'], v['name']))}" for v in card["values"]))
    typed = [library.in_next(c["id"]) + ("=yes:\"<result>\"" if library.measured_by(c["id"]) else "=yes")
             for c in hits if c["check"]["by"] != "script" or library.measured_by(c["id"])]
    print(f"NEXT: art.py answer {name} " + " ".join(typed) + "\n  (a no needs the place: id=no:\"left handle, lower end\"; "
          "a person's answer needs their words: id=yes:\"...\")")


# ---- commands ----------------------------------------------------------------------------------------------------

def cmd_make(library, args):
    text, tax = " ".join(args.words), library.tax
    cls = args.cls or guess_class(text, tax)
    if cls not in lib.known("classes", tax, {}):
        die(f"Which class is \"{text}\"? Run again with --class <one of these>:\n{class_list(tax)}")
    name = args.name or "-".join(words(text)) or "work"
    plain_name(name)
    active = [c for c in library.cards.values() if lib.applies(c, cls, tax, library.taste(cls))]
    close = sum("any" not in c["applies"] for c in active)
    title = tax["classes"].get(cls, [cls])[0]
    print(f"{name} | {cls} ({title}) | {len(active)} cards, {close} made for this kind of thing")
    if close < 3:
        print("Thin coverage: the library knows little about this class yet. Expect general advice only.")
    if library.root and not args.quick:
        path = job_path(library, name)
        if path.is_file():
            job = open_job(library, name)
            print(f"Continuing {name} at stop {job['stage']}. For another one like it, add --name <new-name>.")
        else:
            job = {"thing": text, "class": cls, "stage": "brief", "state": "open", "brief": {}, "methods": [], "frozen": {}, "measured": {}, "rounds": []}
            save_job(library, name, job)
        if job["stage"] != "method":
            print(taste_lines(library, cls))
            warn_open_words(library)
        print()
        show_stop(library, name, job)
        return
    if library.root:
        print(f"Quick: nothing is recorded and no stop is checked.\n{taste_lines(library, cls)}\n")
    else:
        print("No art-profile/ folder, so nothing is recorded and their taste is unknown. `art.py init` creates one.\n")
    print(f"SITUATION: what should it do for the player? {purposes(tax)}")
    job = {"class": cls, "stage": "brief", "brief": {}}
    for card in questions(library, job):
        print(f"FIRST [{card['check']['by']}] {card['check']['ask']}")
    job["stage"] = "method"
    for card in questions(library, job)[:3]:
        print("\n" + lib.page(card, library.cards, short=True), end="")
    print("\nLeft open, an AI fills these with the average. Decide them first:")
    print("\n".join(f"- {c['generic']['say']}  ({c['id']})" for c in open_lines(library, cls)))
    later = {s: len(questions(library, {"class": cls, "stage": s, "brief": {}})) for s in list(tax["stages"])[2:]}
    print("\nLater stops: " + ", ".join(f"{s} {n}" for s, n in later.items()) + " questions, shown one stop at a time once the work is recorded.")


def cmd_fix(library, args):
    text, tax = " ".join(args.words), library.tax
    cls = args.cls or guess_class(text, tax) or "any"
    if cls not in lib.known("classes", tax, {}):
        die(f"Unknown class {cls!r}. Known:\n{class_list(tax)}")
    asked, stages, found = set(words(text)), list(tax["stages"]), []
    asked |= {w[:-1] for w in asked if w.endswith("s")}
    for card in library.cards.values():
        if not lib.applies(card, cls, tax, library.taste(cls), below=True) or library.ledger.kept(card["id"], cls):
            continue
        for fault in card["faults"]:
            score = 2 * len(asked & set(fault["words"])) + len(asked & set(words(fault["looks"])) - set(fault["words"]))
            if score:
                found.append((score, card["weight"] + library.misses.get(card["id"], 0), card, fault))
    for said, entry in {e["said"]: e for e in library.ledger.entries if e["kind"] == "word"}.items():
        if said.lower() in text.lower():
            print(f"TASTE: when they say \"{said}\" they mean: {entry['means']}")
    meant = next((e for e in library.words if asked & set(e["words"])), None)
    if meant:
        word = next(w for w in meant["words"] if w in asked)
        print(f"If these are their words: \"{word}\" can mean different things. Ask them."
              + ("" if library.kept_in else "\nNEXT: taste.py say \"<word>\""))
    if not found:
        print(f"No card knows these words. Go from big to small instead ({cls}):")
        for stage in stages[2:]:
            for card in library.asked(cls, stage, 1):
                print(f"- {stage}: {card['check']['ask']}  ({card['id']})")
        return
    found.sort(key=lambda f: (-f[0], -f[1], f[2]["id"]))
    best = {}
    for _, _, card, fault in found:
        best.setdefault(card["id"], (card, fault))
    limit = len(best) if args.more else library.limit("cards_per_stop", 3)
    shown = sorted(list(best.values())[:limit], key=lambda cf: stages.index(cf[0]["stages"][0]))
    print(f"\"{text}\" | {cls} | {len(shown)} of {len(best)} possible causes, biggest first\n"
          "Look at the picture and answer in this order. Stop at the first no and open only that card.\n")
    for n, (card, fault) in enumerate(shown, 1):
        print(f"{n}. {card['check']['ask']}\n   Look at: {card['check']['view']}\n   Often said as: \"{fault['looks']}\". If no, open {card['id']}:\n"
              f"NEXT: art.py card {library.in_next(card['id'])}")
    if len(best) > len(shown):
        print(f"\nAll yes? Add --more for {len(best) - len(shown)} other cause(s).")
    print("\nFix that one thing, take the same picture again, then ask again.")


def cmd_card(library, args):
    for cid in args.ids:
        if cid not in library.cards:
            near = [i for i in library.cards if set(re.split(r"[.-]", cid)) & set(re.split(r"[.-]", i))]
            die(f"No card {cid!r}." + (f" Close: {', '.join(near)}" if near else ""))
        print(lib.page(library.cards[cid], library.cards))


def cmd_stop(library, args):
    show_stop(library, args.name, open_job(library, args.name))


def cmd_generic(library, args):
    cls = args.cls or "any"
    print(f"The generic look, by cause ({cls}). It is what fills a gap in the instruction.")
    for c in library.cards.values():
        if "generic" in c and lib.applies(c, cls, library.tax, library.taste(cls), below=True):
            g = c["generic"]
            print(f"- Not said: {g['missing']}\n  You get: {g['gives']}\n  Say: {g['say']}  ({c['id']})")


def cmd_brief(library, args):
    job = open_job(library, args.name)
    allowed = {c["id"] for c in library.cards.values() if "generic" in c} | {"for", "situation"}
    for item in args.lines:
        cid, _, text = item.partition("=")
        if cid not in allowed or not text.strip():
            die(f"Not understood: {item!r}. Write <card id>=\"your line\"")
        if cid == "for" and text not in library.tax["purposes"]:
            die(f"for= needs one of: {purposes(library.tax)}")
        job["brief"][cid] = text.strip()
    save_job(library, args.name, job)
    show_stop(library, args.name, job)


def cmd_method(library, args):
    job = open_job(library, args.name)
    if job["stage"] == "brief":
        die("The brief stop is still open: agree on the picture and the size first.")
    if job["stage"] == "done" or job["state"] == "person":
        die("This is the person's decision now.\nNEXT: art.py person ...")
    if library.open_words():
        warn_open_words(library)
        sys.exit(2)
    needed = ["for", "situation"] + [c["id"] for c in open_lines(library, job["class"], job["brief"].get("for"))]
    missing = [i for i in needed if i not in job["brief"]]
    if missing:
        die(f"Still open, and an AI would fill them with the average: {', '.join(missing)}\nNEXT: art.py brief {args.name} {library.in_next(missing[0])}=\"...\"")
    if args.source == "use" and library.kept_in:
        die(f"--source use needs taste.py fit, and their taste is kept in {library.kept_in}. Record it with --source adapt and say what you changed.")
    if args.source == "use" and job.get("fit", {}).get("verdict") != "fits":
        die(f"A ready thing is used only after it was compared with their taste.\nNEXT: taste.py fit {args.name} \"its name\" --reads ...")
    job["methods"].append({"method": args.method, "source": args.source, "plan": args.plan, "instead_of": args.instead_of, "own": args.own, "from": job["stage"]})
    job.update(state="open", measured={})
    if job["stage"] == "method":
        next_stage(library, job)
    else:
        job["stage"] = "blockout"
    save_job(library, args.name, job)
    print(f"Recorded method {len(job['methods'])}: {args.method}. Make only what the next stop needs.\n")
    show_stop(library, args.name, job)


def cmd_answer(library, args):
    job = open_job(library, args.name)
    stage = job["stage"]
    if stage in ("method", "done") or job["state"] != "open":
        show_stop(library, args.name, job)
        sys.exit(2)
    asked, given = {c["id"]: c for c in questions(library, job)}, {}
    for item in args.answers:
        m = re.fullmatch(r"([a-z.0-9-]+)=(yes|no)(?::(.*))?", item, re.S)
        if not m:
            die(f"Not understood: {item!r}. Write id=yes, id=no:\"where\"")
        cid, answer, note = m[1], m[2], (m[3] or "").strip()
        if cid not in asked:
            die(f"{cid} is not asked at this stop ({', '.join(asked)})")
        by, tool = asked[cid]["check"]["by"], library.measured_by(cid)
        if by == "script" and not tool:
            die(f"{cid} is measured, not answered. Run {asked[cid]['check']['tool']}.py")
        if tool and not note:
            die(f"{cid} is the result of this project's own tool. Add what it said: {cid}={answer}:\"...\"")
        if by == "person" and not note:
            die(f"{cid} is the person's answer. Add their words: {cid}={answer}:\"...\"")
        if answer == "no" and not note:
            die(f"A no needs the place in the picture: {cid}=no:\"...\"")
        given[cid] = {"ok": answer == "yes", "note": note}
    for cid, card in asked.items():
        if card["check"]["by"] == "script" and cid in job["measured"] and not library.measured_by(cid):
            given[cid] = job["measured"][cid]
    missing = [c for c in asked if c not in given]
    if missing:
        die("Still open: " + ", ".join(missing))
    job["rounds"].append({"stage": stage, "method": len(job["methods"]), "answers": given})
    job["measured"] = {}
    failed = [c for c in asked if not given[c]["ok"]]
    if not failed:
        next_stage(library, job)
        save_job(library, args.name, job)
        print(f"{stage}: passed.\n")
        show_stop(library, args.name, job)
        return
    # Going back to the brief or the method forgets the methods, so their numbers start again: count only from there on.
    since = max((i for i, r in enumerate(job["rounds"]) if r.get("back_to") in ("brief", "method")), default=-1) + 1
    now = [r for r in job["rounds"][since:] if "answers" in r and r["stage"] == stage and r["method"] == len(job["methods"])]
    stuck = [c for c in failed if sum(not r["answers"].get(c, {"ok": True})["ok"] for r in now) >= library.limit("rounds_per_method", REDO)]
    if stuck and stage != "brief":
        job["state"] = "method-failed" if len(job["methods"]) < 2 else "person"
    save_job(library, args.name, job)
    print(f"{stage}: not passed ({len(failed)} of {len(asked)}). Biggest first; change one thing per round.")
    for cid in (stuck or failed)[:1]:
        print(f"\n{cid}: {given[cid]['note']}")
        for fault in asked[cid]["faults"]:
            print(f"- If \"{fault['looks']}\"\n  Wrong method: {fault['wrong']}\n  Instead: {fault['right']}")
    if job["state"] != "open":
        print()
        show_stop(library, args.name, job)
    sys.exit(1)


def cmd_person(library, args):
    job = open_job(library, args.name)
    if args.verdict == "pass":
        if job["stage"] in ("method", "done"):
            die("Nothing to pass here.")
        if not library.kept_in:
            library.ledger.add("verdict", work=args.name, stage=job["stage"], verdict="pass", said=args.said, **{"class": job["class"]})
        job["rounds"].append({"stage": job["stage"], "method": len(job["methods"]), "person": args.said})
        job.update(state="open", measured={})
        next_stage(library, job)
        save_job(library, args.name, job)
        show_stop(library, args.name, job)
        return
    stages = list(library.tax["stages"])
    done = len(stages) if job["stage"] == "done" else stages.index(job["stage"])
    if args.to not in stages[:done + 1]:
        die(f"back needs a stop already reached: {', '.join(stages[:done + 1])}")
    if args.card and args.card not in library.cards:
        die(f"No card {args.card!r}")
    entry = None if library.kept_in else library.ledger.add(
        "verdict", work=args.name, stage=job["stage"], verdict="back", said=args.said, **{"class": job["class"]})
    if args.card:
        miss = {"card": args.card, "work": args.name, "class": job["class"], "stage": job["stage"],
                "method": job["methods"][-1]["method"] if job["methods"] else None}
        if entry:
            miss["taste_entry"] = entry["n"]
        with open(destination(library.root, "craft-misses.jsonl"), "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(miss, ensure_ascii=False) + "\n")
    job["rounds"].append({"stage": job["stage"], "method": len(job["methods"]), "person": args.said, "back_to": args.to})
    job.update(stage=args.to, state="open", measured={})
    if args.to in ("brief", "method"):
        job["methods"] = []
    save_job(library, args.name, job)
    print((f"Their words are in the taste ledger (entry {entry['n']})" if entry else "Their words are in this job's record") + f"; back to {args.to}.")
    if args.card:
        print(f"Craft miss: {args.card} is asked earlier in this project from now on.")
    else:
        print("Do not turn their words into a rule yet. Ask what they mean. Then art.py fix; no card for it: art.py new <area>.<short-name>"
              + ("" if library.kept_in else "\nNEXT: taste.py say \"<word>\""))
    show_stop(library, args.name, job)


def draft(schema, cid, path):
    """An empty card with every field explained, made from the schema."""
    if path.exists():
        die(f"{path} exists")
    lines = []

    def field(key, rule, value=None):
        need = "" if rule.get("required") else " (optional: delete if not used)"
        lines.append(f"# {rule['help']}{need}")
        empty = {"text": '""', "number": "1", "texts": '[""]'}[rule["type"]]
        lines.append(f"{key} = {json.dumps(value) if value else empty}")

    tables = [(k, r) for k, r in schema["card"].items() if r["type"] in ("record", "records", "ranges", "steps")]
    for key, rule in schema["card"].items():
        if rule["type"] in ("text", "number", "texts"):
            field(key, rule, cid if key == "id" else None)
    for key, rule in tables:
        lines += ["", f"# {rule['help']}" + ("" if rule.get("required") else " (optional: delete if not used)")]
        if rule["type"] in ("ranges", "steps"):
            lines += [f"[{key}]", "# detail = [-2, 0]" if rule["type"] == "ranges" else "# detail = 0"]
            continue
        lines.append(f"[[{key}]]" if rule["type"] == "records" else f"[{key}]")
        for sub, subrule in schema["record"][rule["record"]].items():
            field(sub, subrule)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", "utf-8")
    return path


def cmd_new(library, args):
    if not library.root:
        die("No art-profile/ folder here.\nNEXT: art.py init")
    if args.id.split(".")[0] not in library.tax["areas"] or args.id.count(".") != 1:
        die("Write <area>.<short-name>. Areas: " + ", ".join(library.tax["areas"]))
    area, name = args.id.split(".")
    plain_name(name)
    print(draft(library.schema, args.id, destination(library.root, "cards", area, f"{name}.toml")))


def cmd_reaction(library, args):
    """How the public reacted. Kept apart from taste and from craft: it answers a third question."""
    if not library.root:
        die("No art-profile/ folder here.\nNEXT: art.py init")
    if args.picture:
        if not args.post or not args.seen:
            die("Say what kind of post it is and when you looked: --post tutorial --seen 2026-01-31")
        entry = {k: v for k, v in vars(args).items() if k in ("picture", "post", "bait", "seen", "likes", "saves", "shares", "reposts") and v is not None}
        with open(destination(library.root, "reactions.jsonl"), "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    rows = load_jsonl(inside(library.root, "reactions.jsonl"))
    print("REACTION of the public. Not the person's taste and not proof of good design. Per 100 likes:")
    for r in sorted(rows, key=lambda r: ("bait" in r, r["post"])):
        rate = "  ".join(f"{k} {100 * r[k] / r['likes']:.0f}" if r.get("likes") and k in r else f"{k} -" for k in ("saves", "shares", "reposts"))
        print(f"  {r['picture'][-34:]:34}  {r['post']:12} {rate}" + (f"   ASKED FOR: {r['bait']}" if "bait" in r else ""))
    print("Compare only posts of the same kind without a request. Saves often mean \"useful to me\", not \"beautiful\"."
          + (f" {len(rows)} posts are far too few for a rule." if len(rows) < 100 else ""))


def cmd_init(library, args):
    if library.root:
        die(f"There is already a profile: {library.root}")
    root = Path.cwd() / "art-profile"
    template = (lib.SKILL / "references" / "profile-template.toml").read_text("utf-8")
    for folder in ("cards", "jobs", "pairs", "pictures"):
        destination(root, folder).mkdir(exist_ok=True)
    destination(root, "profile.toml").write_text(template, "utf-8")
    if args.source:
        old = Ledger(Path(args.source))
        general = {n for n in old.threads() if old.thread(n)["scope"] == "everywhere" and old.thread(n)["state"] == "confirmed"}
        makers = {p: e.get("maker") for p, e in old.pictures().items()}
        new = Ledger(root)
        for e in old.entries:  # confirmed general readings with their answers; no pictures, no other readings, no project name
            if e["kind"] == "missed" and general & set(e["offered"]):
                kept = {k: [n for n in e[k] if n in general] for k in ("offered", "chose")}
                new.add("missed", picture=makers.get(e["picture"]) or f"earlier picture {e['n']}", **kept)  # the maker stands for the picture
            elif e.get("name") in general:
                new.add(**{k: [] if k == "pictures" else v for k, v in e.items() if k != "n"})
        print(f"Took along {len(new.entries)} entries of general taste. Everything else stays with the old project.")
    print(f"Created {root}\nNEXT: read {lib.SKILL / 'references' / 'first-15-minutes.md'} and do it together with the person.")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="art.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--profile", help="use the art-profile/ folder named here, not this project's")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="command")

    def add(name, func, help):
        s = sub.add_parser(name, help=help)
        s.set_defaults(func=func)
        return s

    for name, func, help in (("make", cmd_make, "start or continue a piece of work"), ("fix", cmd_fix, "find why something looks wrong")):
        s = add(name, func, help)
        s.add_argument("words", nargs="+")
        s.add_argument("--class", dest="cls")
        if name == "make":
            s.add_argument("--name", help="when there is already one with this name")
            s.add_argument("--quick", action="store_true", help="small or throw-away work: advice only, nothing recorded")
        if name == "fix":
            s.add_argument("--more", action="store_true", help="show every matching cause")
    add("card", cmd_card, "print one or more cards").add_argument("ids", nargs="+")
    add("stop", cmd_stop, "show what is asked now").add_argument("name")
    s = add("method", cmd_method, "record how it will be built")
    s.add_argument("name")
    s.add_argument("method")
    s.add_argument("--plan", required=True)
    s.add_argument("--instead-of", required=True)
    s.add_argument("--own", required=True, help="the choice in it that comes from them and not from the average")
    s.add_argument("--source", required=True, choices=["use", "adapt", "build"], help="a ready thing as it is, a ready thing changed, or made new")
    s = add("brief", cmd_brief, "write the lines an instruction must not leave open")
    s.add_argument("name")
    s.add_argument("lines", nargs="+", metavar="card=\"line\"")
    add("generic", cmd_generic, "the generic AI look, by cause").add_argument("--class", dest="cls")
    s = add("answer", cmd_answer, "answer the questions of the present stop")
    s.add_argument("name")
    s.add_argument("answers", nargs="*")
    s = add("person", cmd_person, "record the person's decision in their words")
    s.add_argument("name")
    s.add_argument("verdict", choices=["pass", "back"])
    s.add_argument("rest", nargs="+", help="pass \"words\"  |  back <stop> \"words\"")
    s.add_argument("--card", help="the card that would have caught it")
    add("new", cmd_new, "draft an own card in the profile").add_argument("id")
    add("init", cmd_init, "create art-profile/ in this folder").add_argument("--from", dest="source", help="another art-profile/: take the person's general taste along")
    s = add("reaction", cmd_reaction, "how the public reacted to a post; without a picture it lists all")
    s.add_argument("picture", nargs="?")
    s.add_argument("--post", help="tutorial, story, trend, still, offer ...")
    s.add_argument("--bait", help="what the post asked people to do or promised for it")
    s.add_argument("--seen", help="date")
    for number in ("likes", "saves", "shares", "reposts"):
        s.add_argument(f"--{number}", type=int)
    args = p.parse_args()
    if args.cmd == "person":
        need = 1 if args.verdict == "pass" else 2
        if len(args.rest) != need:
            p.error("person <name> pass \"their words\"  or  person <name> back <stop> \"their words\"")
        args.to, args.said = (None, args.rest[0]) if need == 1 else args.rest
    args.func(lib.Library(profile=args.profile), args)


if __name__ == "__main__":
    main()
