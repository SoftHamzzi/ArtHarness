<div align="center">

<img src="docs/icon.png" width="140" alt="ArtHarness icon: a paintbrush inside crop corners, on pink">

# ArtHarness

**Art direction for people who make game art with an AI agent and are not trained designers.**

**English** · [한국어](README.ko.md)

[Try it](#try-it-in-two-minutes-without-an-agent) · [Give it to your agent](#give-it-to-your-agent) · [What works](#what-it-can-do-today) · [Design](DESIGN.md) · [Changes](CHANGELOG.md)

</div>

![A nacre jewel box, a jewelled egg, a turntable, a tiara and a marble bust](docs/props.jpg)

*Props from the game ArtHarness was built beside. They were finished before that game started using this version, so they show the level to aim for, not proof that it helps.*

> **Experimental, version 0.1. Whether it helps has not been measured yet.** The tools run and are tested, and every card names its source. That it leads to better game art is still a hope, not a result. The planned test is in [DESIGN.md](DESIGN.md#9-proof-that-it-helps).

An AI has little sense of design and no idea what you like. Left alone it makes the average. This package gives your agent two things and keeps them apart:

- **Your taste**, collected from your own words, pictures and choices. Only you fill it.
- **Craft**, as 100 small cards: a rule, the reason, the evidence, one yes/no question, the wrong method and the one that replaces it.

The agent uses craft to make *your* taste come out stronger. It stops before making when something is undecided, has to change the method when the same check fails twice under it at one stop after the brief, asks you when two methods have failed, and is told never to call something beautiful.

![The same marble bust, whole and broken](docs/pair-broken.jpg)

*A question it may ask you: "Which one would you rather find on a shelf?" The two differ in one thing only.*

## Try it in two minutes, without an agent

You need Python 3.11 or newer (`python --version`; on some systems the command is `python3` or `py`). Nothing else has to be installed, and the tools never go online.

```sh
git clone https://github.com/SoftHamzzi/ArtHarness.git
cd ArtHarness
python skills/art-direction/scripts/art.py fix "this prop looks cheap"
python skills/art-direction/scripts/art.py make "a hand lamp"
```

## Give it to your agent

Copy the folder `skills/art-direction` into your game project. That one folder is complete.

| Agent | Copy it to |
|---|---|
| Claude Code | `.claude/skills/art-direction` |
| Codex | `.agents/skills/art-direction` |
| omp | `.omp/skills/art-direction` |
| Another one that reads Agent Skills | its skills folder |
| An agent without skills | anywhere, and tell it: "Read SKILL.md in that folder first" |

Then say: **"Set up art direction for this project with me."** That takes about 15 minutes: pictures you like and refuse, six choices between two pictures, and your own words. If you only have pictures and no reasons, that is enough to start. After that: "make a hand lamp", or "this looks cheap, why?"

- **What it writes:** only `art-profile/` in your project. Your project is the nearest folder with `.git`, or else the folder you run in; a profile above it is used only when you name it (`art.py --profile <that art-profile folder> ...`). It reads and writes nothing there through a link: `art-profile/` and what is in it must be real files and folders. One exception: if you ask for an outline picture under another name, it goes where you say, as a new file only and not through a linked folder.
- **Your agent sees what you show it.** The tools send nothing anywhere, but the agent you use may be an online service. It reads your words and pictures the way it reads the rest of your project.
- **Before you publish your project:** `art-profile/` holds your words and the pictures you collected, often made by other people. Leave it out of a public repository.
- **To update,** replace the folder with the new one; `VERSION` in it says which one you have. **To remove it,** delete the folder, and `art-profile/` too if you want your answers gone.

If your project already has its own taste record or its own measuring tool, say so in `art-profile/profile.toml`. Both entries are optional:

```toml
[taste]
kept_in = "docs/taste.md"

[measured_by]
"form.frozen-outline" = "python tools/axis_compare.py"
```

- **`[taste] kept_in`:** their taste is collected there, not here. `taste.py` then only records `keep` and answers `show`; every other command refuses. `art.py person` keeps their words in the record of that piece of work only. A ready thing cannot be recorded as `use`, because that needs `taste.py fit`: record it as `adapt`.
- **`[measured_by]`:** for a card that a script checks, your tool does the measuring in place of the built-in one. Run it yourself and type the result: `art.py answer <work> <card id>=yes:"<result>"` or `=no:"<result>"`. The result text is required both ways. The tools never run your tool.

## What it can do today

| Works | Not there yet |
|---|---|
| Cards for props, rooms, light, characters, effects, attacks and other motion, screens, icons, signs and cards | Few cards for outdoor places, rocks, cutscenes and rare styles. When it knows very little about a thing, it says so |
| Learning a taste from words, pictures and pairs; ten built-in pairs | Pairs for space, weight and movement need two pictures from your own work |
| Measuring an outline at real size from ordinary PNG pictures (8-bit, not interlaced). Other pictures need the optional Python package Pillow | Reading 3D files directly, and add-ons. Blender and Unreal come first |
| Without any image tool or game engine | A measured proof that it helps |

The link checks guard against what a project brings with it, not against a folder you linked on your own disk on purpose and then name yourself.

## Add what you know

Cards live in `library/cards/`, one file each. Read [library/CARD.md](library/CARD.md), then:

```sh
python library/build.py --new light.my-rule
python library/build.py
python -m unittest discover tests
```

`library/` is the source of `pages` and `data` in `skills/art-direction`. `VERSION` comes from `plugin.json` and `LICENSE` from the one beside it. `build.py` writes all four; do not edit them by hand.

The evidence line on a card says only what its source says; the rule drawn from it is our own. Found a line that its source does not carry? Please open an issue with the card's name.

## Releasing (maintainers)

Release only from the git tree. A zip of your working folder can carry `private/`, `__pycache__/` or your own `art-profile/`.

```sh
git ls-tree -r --name-only v0.1.1                                      # read the list first
git archive --format=zip --prefix=ArtHarness/ -o ArtHarness-0.1.1.zip v0.1.1
```

## Licence and sources

AGPL-3.0-only, see [LICENSE](LICENSE). It covers this package: code, cards and guides. Pictures, models, effects and anything else you make with its help are yours and are not covered by it. Your `art-profile/` is yours too.

All text, code and pictures were made for this package. The ideas have sources; see the end of [DESIGN.md](DESIGN.md) and the evidence on every card.
