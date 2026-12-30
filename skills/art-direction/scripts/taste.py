"""The taste desk. Learns what one person likes from their words and choices, and makes that stronger with craft.

No command here says that something is beautiful, and none gives a score for quality. Writes only inside art-profile/.
"""
import argparse
import json
import random
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__: nothing is written outside art-profile/
import cards as lib
import pairs
from art import die, open_job, plain_name, save_job
from boundary import destination, files, inside, load_json
from ledger import place

LEVEL = 1.5  # how far apart the two pictures of a pair are, from the middle
GAP = 1.5  # difference on one variable from which a ready thing counts as another style


def need_profile(library):
    if not library.root:
        die("No art-profile/ folder here.\nNEXT: art.py init")


def steps(library, items):
    out = {}
    for item in items or []:
        m = re.fullmatch(r"([a-z]+)=([+-]?[0-9.]+)", item)
        if not m or m[1] not in library.tax["variables"] or not -2 <= float(m[2]) <= 2:
            die(f"Not understood: {item!r}. Write variable=number from -2 to 2. Variables:\n" + variables(library))
        out[m[1]] = float(m[2])
    return out or None


def variables(library):
    return "\n".join(f"  {n:12} -2 {v['low']} ... 2 {v['high']}" for n, v in library.tax["variables"].items())


def cmd_picture(library, args):
    need_profile(library)
    if not Path(args.picture).exists():
        die(f"No file {args.picture}. Keep their pictures in art-profile/pictures/")
    seen = steps(library, args.reads)
    if seen and args.cmd == "refuse":
        seen = {v: -s for v, s in seen.items()}
    before = len(library.ledger.suspended())
    e = library.ledger.add(args.cmd, picture=args.picture, said=args.said or None, maker=args.maker, steps=seen, **{"class": args.cls})
    print(f"Entry {e['n']}. " + ("Your reading of the picture is a guess; only their answers make it known." if seen else
                                 "Add what you see with --reads edge=1 detail=-1 (a guess, confirmed later by their answers)."))
    for rule, _ in library.ledger.suspended()[before:]:
        print(f"This speaks against a rule that somebody inferred: \"{rule['rule']}\". The rule is suspended; ask about it.")


def cmd_saved(library, args):
    need_profile(library)
    liked = {e["picture"]: e for e in library.ledger.entries if e["kind"] == "like"}
    unknown = set(args.pictures) - set(liked)
    if unknown:
        die(f"Not among the liked pictures: {', '.join(sorted(unknown))}. Write them as recorded: {', '.join(liked)}")
    library.ledger.add("saved", why=args.why, pictures=args.pictures, said=args.said)
    print("Recorded. " + ("These no longer count as liked looks; they show what the person wants to learn or use." if args.why == "use" else "These count as liked looks."))


def cmd_infer(library, args):
    need_profile(library)
    e = library.ledger.add("inferred", rule=args.rule, source=args.source, steps=steps(library, args.steps), **{"class": args.cls})
    print(f"Entry {e['n']}: kept as a guess of ours. It moves nothing, and the person's own words, choices and pictures win over it.")
    for rule, against in library.ledger.suspended():
        if rule is e:
            print(f"Already suspended: {len(against)} of their entries speak against it.")


def cmd_thread(library, args):
    need_profile(library)
    liked = library.ledger.pictures()
    unknown = [p for p in args.seen_in if p not in liked]
    if unknown:
        die(f"Not among the liked pictures: {', '.join(unknown)}. Write them as recorded: {', '.join(liked)}")
    if args.name in library.ledger.threads():
        die("There is already a thread with this name")
    library.ledger.add("thread", name=args.name, without=args.without, pictures=args.seen_in, steps=steps(library, args.steps), **{"class": args.cls})
    makers = {liked[p].get("maker") or p for p in args.seen_in}
    print(f"Kept as an unconfirmed reading, seen in {len(args.seen_in)} picture(s) by {len(makers)} maker(s).")


def cmd_ask(library, args):
    """The next question that separates most: one picture, up to four readings that are all in it, which would be missed?"""
    need_profile(library)
    led = library.ledger
    liked, all_ = led.pictures(), led.threads()
    states = {n: led.thread(n) for n in all_}
    open_ = [n for n in all_ if states[n]["state"] == "open"]
    sorted_ = {p for e in led.entries if e["kind"] == "saved" for p in e["pictures"]}
    unsorted = [p for p in liked if p not in sorted_]
    if unsorted:
        print("First, one question about all of them. Lay the pictures side by side and ask:\n"
              "  \"Which of these did you keep for how they look, and which because you want to know how they are made or use them?\"\n"
              f"Not sorted yet: {', '.join(unsorted)}\nNEXT: taste.py saved look <pictures>   and   taste.py saved use <pictures>")
        return
    done = {(e["picture"], n) for e in led.entries if e["kind"] == "missed" for n in e["offered"]}
    waiting = {load_json(p).get("picture") for p in pending(library)}
    best = None
    for picture in liked:
        maker = liked[picture].get("maker") or picture
        here = [n for n, e in all_.items() if picture in e["pictures"] and (picture, n) not in done]
        useful = {n for n in here if n in open_ and maker not in states[n]["missed"]}
        here = sorted(here, key=lambda n: (n not in useful, states[n]["asked"], -len(all_[n]["pictures"])))[:4]  # settled ones only fill up
        value = (sum(states[n]["asked"] == 0 for n in here), len(useful & set(here)))
        if useful and len(here) >= 2 and picture not in waiting and (best is None or value > best[0]):
            best = value, picture, here
    if not best:
        rest = ", ".join(open_) or "none"
        print(f"No question left that separates readings in one picture. Still open: {rest}. Ask for one more picture, or test one with a pair.\n"
              "NEXT: taste.py pair")
        return
    _, picture, offered = best
    number = next_number(library)
    note = destination(library.root, "pairs", f"{number:04}.json")
    note.write_text(json.dumps({"picture": picture, "offered": offered}, ensure_ascii=False), "utf-8")
    print(f"Question {number}. Show: {picture}\nAsk, in their language: \"Imagine one thing in this picture changes. Which change would spoil it most for you?\"")
    for letter, n in zip("ABCD", offered):
        print(f"  {letter}  {all_[n]['without']}")
    print(f"Two answers are fine, none too (AC for two, none).\nNEXT: taste.py choose {number} A \"their words, if any\"")


def cmd_scope(library, args):
    need_profile(library)
    if args.name not in library.ledger.threads():
        die("No such reading. Known:\n  " + "\n  ".join(library.ledger.threads()))
    library.ledger.add("scope", name=args.name, where=args.where, said=args.said)
    print("Recorded: " + ("general taste. It goes along with: art.py init --from <this art-profile>" if args.where == "everywhere" else "for this project only."))


def cmd_say(library, args):
    need_profile(library)
    known = library.ledger.word(args.word)
    if known:
        print(f"TASTE: they have told us. \"{args.word}\" means: {known['means']}")
        return
    if args.word not in library.ledger.open_words():
        library.ledger.add("unclear", said=args.word)
    asked = set(re.findall(r"[a-z]+", f"{args.word} {args.like or ''}".lower()))
    entry = next((e for e in library.words if asked & set(e["words"])), None)
    print(f"\"{args.word}\" is open. Do not translate it yourself; the obvious meaning is often the wrong one.\n"
          "1. Ask them: \"What do you mean by it? Show me one thing that has it and one that does not.\"\n"
          "2. If they find it hard to say, offer these, different in kind, and let them refuse all of them:")
    readings = entry["readings"] if entry else [
        {"kind": "look", "plain": "something about its shape, colour or surface"}, {"kind": "feeling", "plain": "a mood, or something it reminds them of"},
        {"kind": "made", "plain": "how it was made: nobody seems to have decided anything"}]
    for r in readings:
        show = ""
        if r.get("variable") in pairs.DRAWN:
            show = f"\n     show it: taste.py pair {r['variable']} --said \"{args.word}\"" + " [--unwanted]"
        elif r["kind"] == "made":
            show = "\n     causes: art.py generic"
        print(f"   - {r['plain']}{show}")
    print("3. Record their answer in their words. Until then no method can be recorded.\n"
          f"NEXT: taste.py mean \"<word>\" \"their explanation\" [--steps {next(iter(library.tax['variables']))}=1] [--unwanted]")


def cmd_mean(library, args):
    need_profile(library)
    meaning = steps(library, args.steps)
    wanted = meaning and {v: -s if args.unwanted else s for v, s in meaning.items()}
    e = library.ledger.add("word", said=args.word, means=args.means, steps=wanted, unwanted=args.unwanted or None, **{"class": args.cls})
    print(f"Entry {e['n']}: \"{args.word}\" now means what they said, in this project only.")
    if not meaning:
        print("It moves no design variable, so it changes no picture by itself. Look for its causes.\nNEXT: art.py generic   or   art.py fix \"...\"")


def pending(library):
    """The notes of the questions that are still open."""
    return [p for p in files(library.root, "pairs") if p.suffix == ".json"]


def next_number(library):
    return 1 + max([int(p.stem) for p in pending(library)] + [e.get("pair", 0) for e in library.ledger.entries], default=0)


def cmd_pair(library, args):
    need_profile(library)
    tax, led = library.tax["variables"], library.ledger
    v = args.variable
    if not v:  # what they contradict first, then what was asked least
        times = {n: sum(1 for e in led.entries if e["kind"] == "pair" and e["variable"] == n) for n in pairs.DRAWN}
        waiting = {load_json(p).get("variable") for p in pending(library)}
        v = min(pairs.DRAWN, key=lambda n: (n in waiting, not (led.position(n, args.cls) or {}).get("split"), times[n], pairs.DRAWN.index(n)))
    if v not in tax:
        die("Variables:\n" + variables(library))
    if bool(args.low) != bool(args.high):
        die("Give both --low and --high: two pictures of the same thing that differ in this one variable only.")
    if not args.low and v not in pairs.DRAWN:
        die(f"No built-in drawing for {v}. Make two pictures of the present work that differ only there: --low <{tax[v]['low']}> --high <{tax[v]['high']}>")
    number = next_number(library)
    sides = [-LEVEL, LEVEL]
    random.shuffle(sides)
    if args.low:
        shown = [args.low if s < 0 else args.high for s in sides]
    else:
        shown = [str(destination(library.root, "pairs", f"{number:04}.png"))]
        pairs.draw_pair(shown[0], {v: sides[0]}, {v: sides[1]})
    at = (led.position(v, args.cls) or {"at": 0, "split": True}) if not args.said else {"at": 0, "split": True}
    guess = None if at["split"] or abs(at["at"]) < 0.5 else "A" if sides[0] * at["at"] > 0 else "B"
    note = {"variable": v, "sides": sides, "class": args.cls, "word": args.said, "unwanted": args.unwanted, "predicted": guess}
    destination(library.root, "pairs", f"{number:04}.json").write_text(json.dumps(note, ensure_ascii=False), "utf-8")
    question = f"Which one is closer to \"{args.said}\"?" if args.said else tax[v]["ask"]
    print(f"Pair {number}. Show them: " + "   ".join(f"{n} = {p}" for n, p in zip("AB", shown)) if args.low else f"Pair {number}. Show them: {shown[0]}")
    print(f"Ask, in their language: {question}\nSay nothing else before they have chosen: not what differs, not what you expect.\n"
          f"NEXT: taste.py choose {number} A|B|both|neither \"their words, if any\"")


def cmd_choose(library, args):
    need_profile(library)
    path = inside(library.root, "pairs", f"{args.number:04}.json")  # deleted below: a link is refused before recording
    if not path.is_file():
        die(f"No open pair {args.number}")
    note, tax = load_json(path), library.tax["variables"]
    if "offered" in note:
        chosen = [] if args.choice == "none" else list(args.choice)
        if any(c not in "ABCD"[:len(note["offered"])] for c in chosen):
            die("Answer with the letters shown, or none")
        names = [note["offered"]["ABCD".index(c)] for c in chosen]
        library.ledger.add("missed", pair=args.number, picture=note["picture"], offered=note["offered"], chose=names, said=args.said)
        path.unlink()
        for n in names:
            state = library.ledger.thread(n)
            print(f"\"{n}\": " + ("confirmed, missed in pictures by two makers. Ask: \"Would you want this in everything you make, or only in this project?\"\n"
                                   "NEXT: taste.py scope \"<that reading>\" everywhere|here" if state["state"] == "confirmed" else "missed; a picture by another maker decides."))
        print("NEXT: taste.py ask")
        return
    if args.choice not in ("A", "B", "both", "neither"):
        die("Answer with A, B, both or neither")
    v, level = note["variable"], None
    if args.choice in ("A", "B"):
        level = note["sides"]["AB".index(args.choice)]
    if note["word"]:
        if level is None:
            print(f"So \"{note['word']}\" is not this. Try another reading, or ask again.\nNEXT: taste.py say \"<word>\"")
        else:
            plain = tax[v]["high"] if level > 0 else tax[v]["low"]
            library.ledger.add("word", said=note["word"], means=args.said or plain, steps={v: -level if note["unwanted"] else level},
                               unwanted=note["unwanted"] or None, pair=args.number, **{"class": note["class"]})
            print(f"Recorded: by \"{note['word']}\" they mean {plain}.")
    else:
        library.ledger.add("pair", pair=args.number, variable=v, chose=args.choice, said=args.said, steps={v: level} if level else None,
                           predicted=note["predicted"], **{"class": note["class"]})
        print("Recorded.")
    path.unlink()
    print(f"What differed: {tax[v]['low']} against {tax[v]['high']}.\nTell them one small thing: {tax[v]['idea']}")


def cmd_show(library, args):
    need_profile(library)
    led, tax = library.ledger, library.tax["variables"]
    if library.kept_in:
        print(f"TASTE: kept in {library.kept_in}")
        for e in led.entries:
            if e["kind"] == "keep":
                print(f"Their choice against craft ({e['card']}, {e['class']}): \"{e['said']}\"")
        return
    print(f"What we know about their taste ({args.cls}). Read it to them; their correction wins.\nNEXT: taste.py mean \"...\" \"...\" --steps ...\n")
    known, open_ = led.known(tax, args.cls), []
    for v, p in known.items():
        said = led.quote(v, args.cls)
        print(f"- {v}: {place(v, p['at'], library.tax)} ({p['count']} time(s))" + (f'   "{said}"' if said else ""))
    for v in tax:
        p = led.position(v, args.cls)
        if p and p["split"]:
            print(f"- {v}: they went both ways. It depends on something; ask what, do not average.")
        elif v not in known:
            open_.append(v)
    guesses = led.guesses(tax, args.cls)
    print("\nNot known: " + ", ".join(v for v in open_ if v not in guesses))
    if guesses:
        print("Only guessed from pictures, not known: " + ", ".join(
            f"{v} ({len(es)} picture(s)" + (", both ways)" if len({e['steps'][v] > 0 for e in es}) > 1 else ")") for v, es in guesses.items()))
    states = {n: led.thread(n) for n in led.threads()}
    for title, state in (("Confirmed", "confirmed"), ("Unconfirmed readings (taste.py ask)", "open"), ("Dropped", "dropped")):
        names = [f"{n}" + (f" [{s['scope'] or 'ask where it holds: taste.py scope'}]" if state == "confirmed" else "") for n, s in states.items() if s["state"] == state]
        if names:
            print(f"{title}: " + "; ".join(names))
    for rule, against in led.suspended():
        print(f"SUSPENDED rule we inferred: \"{rule['rule']}\". {len(against)} of their entries speak against it. Ask, do not apply it.")
    for e in led.entries:
        if e["kind"] == "word":
            print(f"Their word \"{e['said']}\": {e['means']}")
        if e["kind"] == "keep":
            print(f"Their choice against craft ({e['card']}, {e['class']}): \"{e['said']}\"")
    for said in led.open_words():
        print(f"OPEN WORD \"{said}\"\nNEXT: taste.py say \"<word>\"")
    right, told = led.score()
    if told:
        print(f"\nPredicted before they chose: {right} of {told} right. Guessing gives about half." + (" Too few to mean anything yet." if told < 20 else ""))
    made = [e["chose"] for e in led.entries if e["kind"] == "version"]
    if made:
        print(f"Same idea, two versions: better built {made.count('built')}, as said {made.count('as-said')}, neither {made.count('neither')}.")


def cmd_amplify(library, args):
    need_profile(library)
    tax, cls = library.tax, args.cls
    plain_name(args.work)  # both can end up in a NEXT line
    if not cls:
        job = open_job(library, args.work)
        cls = job["class"]
    if cls not in lib.known("classes", tax, {}):
        die(f"Unknown class {cls!r}")
    known = library.ledger.known(tax["variables"], cls)
    if not known:
        die("Nothing known about their taste here, so there is nothing to strengthen.\nNEXT: taste.py pair")
    held = [c for c in library.cards.values() if c.get("moves") and lib.applies(c, cls, tax, library.taste(cls)) and not library.ledger.kept(c["id"], cls)]
    print(f"{args.work} | {cls}\n\nTASTE (theirs). Do not soften any of these.")
    against = {}
    for v, p in list(known.items())[:4]:
        said = library.ledger.quote(v, cls)
        print(f"- {v}: {place(v, p['at'], tax)}" + (f'   "{said}"' if said else ""))
        helps = []
        for c in held:
            if v in c["moves"]:
                if c["moves"][v] * p["at"] < 0:
                    against[c["id"]] = c
                else:
                    helps.append(c)
        for c in helps[:2]:
            print(f"    CRAFT that makes it stronger: {c['title']}. Why it works: {c['why']}  ({c['id']})")
        if not helps:
            print("    CRAFT: no card works on this yet.")
    for c in list(against.values())[:2]:
        print(f"\nTHEY DISAGREE on {', '.join(library.against(c, cls))}. Show both; they decide.\n  CRAFT says: {c['principle']}  ({c['id']})\n"
              f"  What their way costs: {c['refused']['cost']}\n  Offer first: {c['refused']['keep']}\n  If they keep their way:\n"
              f"NEXT: taste.py keep {library.in_next(c['id'])} \"their words\" --class {cls}")
    free = [v for v in tax["variables"] if v not in known]
    print(f"\nFREE to repair, they have not spoken about them: {', '.join(free)}\n\n"
          "Now make two versions from the same start: one exactly as they said it, one with the same taste and ONE craft change from above.\n"
          "Show both without saying which is which. After they chose, tell them in one plain sentence what changed.\n"
          f"NEXT: taste.py version {args.work} as-said|built|neither \"their words\" --card <id> --changed \"the sentence\"")


def cmd_fit(library, args):
    """A ready thing against their taste, one variable at a time. A gap is named, never averaged away."""
    need_profile(library)
    job = open_job(library, args.work)
    known, seen = library.ledger.known(library.tax["variables"], job["class"]), steps(library, args.reads)
    off, same = [], []
    for v, p in known.items():
        if v in seen:
            (off if abs(seen[v] - p["at"]) >= GAP else same).append(v)
    verdict = "does not fit" if off else "fits" if len(same) >= 2 else "not known"
    job["fit"] = {"thing": args.thing, "verdict": verdict, "off": off}
    save_job(library, args.work, job)
    print(f"{args.thing}: {verdict}.")
    for v in off:
        print(f"  {v}: theirs is {place(v, known[v]['at'], library.tax)}, this one is {place(v, seen[v], library.tax) if seen[v] else 'in between'}")
    if off:
        print("Do not use it as it is. Take it apart: how is the good part made (steps, timing, layers)? If the gap can be changed without breaking that part, adapt; if not, build.")
    elif verdict == "not known":
        print("Fewer than two known variables were compared. Ask a pair on what matters here, or show the thing between two pictures they like: does it belong?")
    else:
        print("Your reading is a guess: put it in the real scene beside approved work before you count on it.")
    skipped = [v for v in known if v not in seen]
    if skipped:
        print("Known, but not looked at: " + ", ".join(skipped))


def cmd_version(library, args):
    need_profile(library)
    if args.card not in library.cards:
        die(f"No card {args.card!r}")
    library.ledger.add("version", work=args.work, chose=args.choice, said=args.said, card=args.card, changed=args.changed)
    print({"built": "Recorded: their taste, better built. Use this version.",
           "as-said": f"Recorded: they prefer it as they said it. Use theirs. If they would always choose so:\nNEXT: taste.py keep {library.in_next(args.card)} \"their words\"",
           "neither": "Recorded: neither. The taste itself was read wrong. Ask what is missing in both, and show a pair on that."}[args.choice])


def cmd_keep(library, args):
    need_profile(library)
    if args.card not in library.cards:
        die(f"No card {args.card!r}")
    if args.cls not in lib.known("classes", library.tax, {}):
        die(f"Unknown class {args.cls!r}")
    library.ledger.add("keep", card=args.card, said=args.said, **{"class": args.cls})
    print(f"Recorded as their choice, not as a rule: {args.card} is no longer asked for {args.cls} in this project. The card itself stays as it is.")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="taste.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--profile", help="use the art-profile/ folder named here, not this project's")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="command")

    def add(name, func, help, *positional, cls="any"):
        s = sub.add_parser(name, help=help)
        s.set_defaults(func=func)
        for a in positional:
            s.add_argument(a)
        if cls is not False:
            s.add_argument("--class", dest="cls", default=cls)
        return s

    for name in ("like", "refuse"):
        add(name, cmd_picture, f"a picture they {'like' if name == 'like' else 'do not want'}, and their words (\"\" if none)", "picture", "said").add_argument(
            "--reads", nargs="+", metavar="variable=step")
        sub.choices[name].add_argument("--maker", help="who made it; two pictures by one maker count as one voice")
    s = add("saved", cmd_saved, "why they kept pictures: for the look, or to learn from or use", cls=False)
    s.add_argument("why", choices=["look", "use"])
    s.add_argument("pictures", nargs="+")
    s.add_argument("--said")
    s = add("thread", cmd_thread, "an unconfirmed reading of what several liked pictures share", "name")
    s.add_argument("--without", required=True, help="what the picture would be if this were gone, in everyday words")
    s.add_argument("--seen-in", nargs="+", required=True, metavar="picture")
    s.add_argument("--steps", nargs="+", metavar="variable=step", help="what it means for the design variables, used only once confirmed")
    add("ask", cmd_ask, "the next question that separates the unconfirmed readings", cls=False)
    s = add("scope", cmd_scope, "does a confirmed reading hold everywhere or only here", "name", cls=False)
    s.add_argument("where", choices=["everywhere", "here"])
    s.add_argument("said", nargs="?")
    s = add("infer", cmd_infer, "a rule somebody derived without the person saying it", "rule")
    s.add_argument("--source", required=True, help="where it came from")
    s.add_argument("--steps", nargs="+", required=True, metavar="variable=step")
    add("say", cmd_say, "they used an unusual word: ask before it becomes a rule", "word", cls=False).add_argument("--like", help="the nearest English word, only to look up readings")
    s = add("mean", cmd_mean, "what they meant, in their words", "word", "means")
    s.add_argument("--steps", nargs="+", metavar="variable=step")
    s.add_argument("--unwanted", action="store_true", help="they said it as a complaint")
    s = add("pair", cmd_pair, "two pictures that differ in one thing; without a variable it picks the least known")
    s.add_argument("variable", nargs="?")
    s.add_argument("--said", help="test the meaning of this word instead of what they like")
    s.add_argument("--unwanted", action="store_true")
    s.add_argument("--low")
    s.add_argument("--high")
    s = add("choose", cmd_choose, "record their choice", cls=False)
    s.add_argument("number", type=int)
    s.add_argument("choice")
    s.add_argument("said", nargs="?")
    add("show", cmd_show, "what is known, what is open, how well it predicts them")
    add("amplify", cmd_amplify, "which craft makes their taste stronger, and where the two disagree", "work", cls=None)
    s = add("fit", cmd_fit, "does a ready thing (pack, asset, effect) fit their taste", "work", "thing", cls=False)
    s.add_argument("--reads", nargs="+", required=True, metavar="variable=step")
    s = add("version", cmd_version, "their idea as said against better built: what they took", "work", cls=False)
    s.add_argument("choice", choices=["as-said", "built", "neither"])
    s.add_argument("said")
    s.add_argument("--card", required=True)
    s.add_argument("--changed", required=True)
    add("keep", cmd_keep, "they keep their way against a card", "card", "said")
    args = p.parse_args()
    library = lib.Library(profile=args.profile)
    if library.kept_in and args.func not in (cmd_keep, cmd_show):
        die(f"This project keeps taste in {library.kept_in}. Nothing is asked or recorded here.")
    args.func(library, args)


if __name__ == "__main__":
    main()
