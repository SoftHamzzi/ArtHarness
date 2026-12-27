# Design of ArtHarness

Version 0.1, experimental: the structure, and one path through it that runs. Whether it helps has not been measured (section 9). The Korean summary is [DESIGN.ko.md](DESIGN.ko.md).

## 1. The goal, and what follows from it

A person who is not a trained designer works with an AI that has little sense of design. The package must bring **their taste** to **better-built design**. What somebody loves may be badly built, and well-built work may leave them cold, so preferences and craft checks are kept apart. This is a taste amplifier, not a beauty judge.

| What follows | Where it is built |
|---|---|
| Two ledgers that are never mixed. TASTE: the person's own words, choices and refusals. CRAFT: cards with graded evidence. Every recommendation names its source; there is no blended score | `taste.py` and `art-profile/taste.jsonl`; `art.py` and `library/cards/` |
| Everyday words become design variables only after the person confirmed the meaning on pictures | `taste.py say`, `mean`; a word with an open meaning blocks the method |
| Craft is used to explain why what they like works, and to strengthen exactly that | `taste.py amplify`, `version`: "as you said it" beside "same taste, better built", with one plain sentence |
| When the two disagree, both are shown with the cost in plain words. The person decides | `refused.cost` and `refused.keep` on a card; `taste.py keep` stores a choice, not a craft rule |
| The AI measures, compares, spots known faults and runs pairs. It never says "beautiful" | rules in `SKILL.md`; `check.by` on every card is script, reader or person |
| Questions a non-designer can answer, each teaching one small idea | `ask` and `idea` on every design variable |
| Two proofs that cannot replace each other | section 9 |

A **design variable** is one thing that can be turned up or down: roundness of edges, amount of detail, light and dark. There are 15. They are the only place where taste and craft meet: a taste is a position on some of them, a card says which it moves. This is what lets the tool find a craft rule that strengthens a liking, or one that stands against it.

Dropped: *a quality score.* It would hide whose opinion it is, and automatic judges are near chance on designers' choices [1]. *A fixed house style.* It would replace the person's taste with ours.

## 2. The one path every department follows

Model, material, light, UI, motion and effects all take the same decisions in the same order:

1. **Situation.** What is it for at that moment? Ten purposes: notice, identify, guide, warn, confirm, reward, threaten, rest, tell, own. Plus one line: what happens just before and after, how often, seen from how far. A burst that warns and a burst that rewards are two designs.
2. **Which design serves it best.** Cards for this class, stop and purpose; the person's known taste; the gaps to fill.
3. **Does a ready thing fit?** No pack, preset or known style is assumed to fit. `taste.py fit` compares it one variable at a time and names the gap. `--source use` is refused until it fits.
4. **It fits: use it. It does not: learn how it is made** (layers, order, timing), then adapt it if the gap can be changed without breaking the good part, or build.
5. **Check it in place:** in the real scene, at real size and distance, beside approved work.

An image model may draw options at step 2. They are sketches to choose between. A still proves no size, timing, or what the thing hides on screen, so an effect also needs a strip of key moments with times.

## 3. Categories

Twelve areas: process, form, model, material, color, light, space, ui, motion, fx, character, style. **A rule lives where the hand that fixes it works.** "Edges too sharp" is seen in the light but fixed in the mesh, so it is `model`. This gives each rule one home.

Everything else is a label on a card, never a second place:

- **classes**: what is being made (37, in a tree; a hand-held hard prop inherits from hand-held, from prop, from any);
- **stops**: when the question is asked, the earliest moment the mistake can be seen;
- **purposes**: only when a rule holds for that purpose alone;
- **variables**: what it moves;
- **generic**: the generic AI look, by cause: *what nobody said, the average that fills the gap, the line to say instead.* `art.py generic` and [the generated page](skills/art-direction/pages/generic-look.md) collect these from all areas, so it is a first-class view without a second copy.

What goes together lives in `style`: a combination card lists its parts, and `fits` / `clashes` link cards. A clash must say how to settle it.

Dropped: *folders by object* (a rule about edges would be copied into props, doors, weapons); *one agent skill per area* (they compete for the trigger, and a real job crosses five areas; in a published benchmark one to three focused skills helped more than four or more [2]).

## 4. The card

One TOML file, one rule, one yes/no question. The fields are defined once, in `library/schema.toml`; the checker, the empty form and [CARD.md](library/CARD.md) come from it. The part that matters most is `faults`: *what it looks like → the wrong method behind it → the method that replaces it.* `fix` searches it with the words people use.

Evidence has a grade: A measured or a published standard, B told by its maker, C taught, P popularity (shows what appears together, never why), L local (only in a project). A library card needs at least one A, B or C, and every number names its source. The evidence line says only what the source says; the rule drawn from it is our own, and a large step beyond the source is named in the line ("our inference").

Dropped: *Markdown with a header* (faults and links could not be checked); *YAML* (needs an install); *JSON as source* (poor for writing sentences).

## 5. Core and project

| Core, the same for everyone | `art-profile/` in the project |
|---|---|
| cards, variables, classes, words with **possible** meanings | what the person said, chose and refused |
| starting values | own values, facts (camera, engine, budget), own cards |
| | jobs, failed rounds, inferred rules, public reactions |

One removable folder holds all of the person's data. On a new project, `art.py init --from <old art-profile>` takes along only confirmed readings that they said hold everywhere, without the pictures.

**Four kinds of statement, by strength.** Only the first two move anything.
1. Their own words after the meaning was confirmed.
2. Their choices: a pair, or a reading confirmed on pictures by two different makers.
3. What a model reads in a picture. Any number of these stays a guess.
4. A rule somebody inferred. It moves nothing, and is suspended as soon as 1 to 3 speak against it.

## 6. Cold start, also from pictures without reasons

[The first 15 minutes](skills/art-direction/references/first-15-minutes.md) need no design knowledge: pictures liked and refused, six pairs that differ in one thing, own words.

Often only pictures come, without a reason. Then:

1. Record each with its maker. Two pictures by one maker are one voice.
2. Write down competing readings of what they share ("round shapes, one strong colour"), each with what would be lost ("every colour is equally strong").
3. First question, over all pictures: kept for the look, or to learn from and use? A tutorial somebody saved is not a taste.
4. Then `taste.py ask` picks the picture that separates the most readings: "Which change would spoil it most?" Up to four answers. Missed in pictures by two makers = confirmed; offered twice and never missed = dropped.
5. For each confirmed one: everywhere, or only in this project? Liking a film is not wanting it in the game.

How many questions this really takes is not known yet.

**Public reaction** is a third thing, neither taste nor craft. It has its own file with the kind of post and what the post asked for in return. A tutorial is often saved because it is useful, and a post that asks for comments gets them, so only posts of the same kind can be compared.

## 7. The working loop

| Stop | Decided there | Judge |
|---|---|---|
| brief | purpose, situation, gaps, chosen picture | person |
| method | how it is made, the other way and why not, what in it nobody else would have chosen, use / adapt / build | script refuses until complete |
| blockout | outline, proportion, size | script measures, reader answers, person approves |
| mid | parts, edges, big values | script, reader |
| finish | surface, wear, small detail | reader, person |
| cohesion | in the real scene, beside approved work | reader, person |

The order is cheap to costly: script, then a reader that did not make the piece, then the person.

**Limits.** Up to three printed cards for the method and up to six questions at each other stop. Up to six gap lines before the method, beside purpose and situation. One change per round, biggest first. The same check failed twice under one method at one stop after the brief: the method is wrong, return to grey shapes with another. Two failed methods: ask the person. `--quick` skips the records for throw-away work.

**Against the generic look:** gaps are listed before making; the `--own` line is required; known taste is carried to every stop; no model may praise or approve. This matters because AI help tends to make different people's work more alike [3].

## 8. Tools and adapters

- `art.py`, `taste.py`: the two desks. `outline.py`: compares and measures an outline from PNG pictures. It reads 8-bit, non-interlaced PNG by itself; other pictures need the optional Python package Pillow. `pairs.py`: draws ten kinds of picture pair without an image model.
- **Adapter contract:** a tool for Blender or an engine hands over straight front and side pictures on a plain background and plain facts (height in cm, triangles, materials). For motion and effects it will also hand over frames with times. It judges nothing. No adapter is shipped, because none has been run.
- Works with any agent that reads Agent Skills. The skill folder is complete by itself, so one copied folder is an installation. Its `pages/` and `data/` are generated from `library/`, `VERSION` from `plugin.json`, `LICENSE` from the one beside it.

Dropped: *a server or database* (a stranger must be able to read and delete everything); *an install step* (Python 3.11 alone is enough).

**Cost** (estimate: 4 characters = 1 token):

| Request | What the agent opens | Tokens |
|---|---|---|
| always in context | name and description | 119 |
| "make a hand lamp" | `SKILL.md`, output of `art.py make` | 892 + 1,477 = 2,369 |
| "this prop looks cheap" | `SKILL.md`, output of `art.py fix`, one card | 892 + 319 + 503 = 1,714 |

The output is limited per stop, not by library size. `python library/build.py --sizes` measures these numbers again.

## 9. Proof that it helps

Not run yet. Two measures. Neither may be traded for the other.

**Measure 1: does it know this person?** Where it already knows something about the variable, the tool stores a silent prediction before the pair is shown; `taste.py show` reports how many were right. Also on past choices kept hidden from it. Guessing gives half. Below 20 predictions the number means nothing. Expect modest numbers: with much more data per person, the best published result was about 60 percent [4]. The more useful question is therefore whether they choose "same taste, better built" over "as you said it".

**Measure 2: is it better built?**
- *Hidden faults.* A set of refused **and** accepted works, closed before any card is written and never shown to card authors. Count faults found and false alarms on accepted works.
- *Blind votes* by other people between work made with and without the package.

**Protocol.** The same six tasks, with and without, three fresh sessions each, same model and time limit. Record tokens, minutes, rounds and the person's corrections. Add an unguided twin of each request, to see how far the result moved from the default. Decide in advance what counts as a gain. Repeat after each large change to the library.

**Honest limits.** One person's result says little about the next. Few tasks show only large effects. The library cannot supply taste, only draw it out. A yes/no card can be passed by dull work; that is why the person's choice stays the last step.

## 10. How it learns

- In the project, at once: every choice enters `taste.jsonl`; when the person sends work back and the agent names the card that should have caught it (`art.py person ... --card`), that card enters `craft-misses.jsonl` and weighs more in the next choice of questions.
- Into the core, only through a card change: the fault appeared in several unrelated works, or an outside source supports it. Names, quotes and pictures are removed. A person's taste never enters the core.
- Cards that never catch anything in a proof run are removed. The library should get better, not only longer.

New kinds of effect or object need more classes in `taxonomy.toml`: one line each, no code.

## 11. What is not here

Cards for outdoor places, rocks, cutscenes and rare styles, any adapter, a reader for 3D files, a voting page for other people, pairs for space, weight and movement, and the proof of section 9.

## Sources

1. TASTE data set, arXiv 2605.20731: nine ready-made automatic judges, none above 0.55 agreement with designers' choices on average; guessing gives 0.5. See also AesEval-Bench, arXiv 2603.01083.
2. SkillsBench, arXiv 2602.12670: one skill per task raised the pass rate by 18.0 points, two or three by 19.0, four or more by 10.1.
3. Doshi and Hauser, Science Advances 2024, 10.1126/sciadv.adn5290 (short stories; read in summary only).
4. DesignPref, arXiv 2511.20513: 20 designers, 12,000 pairs, low agreement between them (alpha 0.25); a person's own data beat a pooled set 20 times larger; best accuracy 60.16 percent.

Structure: Agent Skills specification and its evaluation guide (agentskills.io), Agent Plugins specification (agent-plugins.org), Anthropic's skill guidance.

Ideas, rewritten from nothing, no code or text taken: majidmanzarpour/blender-game-skills (MIT; outline limits, its author's starting values), Dazedgenie/Dazed-Loop (MIT), Impeccable (Apache-2.0), OpenEyesAI/claude-blender-skills (GPL-3.0, idea only). Sources of single rules are on the cards.
