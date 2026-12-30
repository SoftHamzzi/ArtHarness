# Changelog

## [0.1.1] - 2026-12-30

Two optional entries in `art-profile/profile.toml`, for a project that has its own. Without them nothing changes.

- `[taste] kept_in = "<where>"`: the person's taste is collected elsewhere. `taste.py` only records `keep` and answers `show`, and `art.py person` writes nothing to the taste ledger.
- `[measured_by] "<card id>" = "<the tool>"`: a card that a script checks is measured by the project's own tool, and its result is typed with `art.py answer`.

Cards, now 100:

- New `material.one-material-still-varies`: a big surface of one material changes broadly in colour or shine. It is asked at the finish stop of props, places, worn things and surfaces; for a prop it takes the place `material.wear-has-a-cause` had among the six questions.
- New `material.label-has-its-own-finish` and `material.name-where-the-rainbow-lives`.
- `material.roughness-tells` has a third fault: a surface that stays flat however it is recoloured.
- `form.hand-scale` no longer names `outline.py`, so it also holds with `[measured_by]`.

## [0.1.0] - 2026-12-27

First public version, experimental. Whether it helps has not been measured yet.

- One folder, `skills/art-direction`, to copy into a game project. It needs Python 3.11 or newer, never goes online, and keeps what it learns in `art-profile/`.
- 97 craft cards for props, rooms, light, characters, effects, motion, screens, icons, signs and cards. Each has a reason, a source, one yes/no question, and the wrong method with its replacement. The evidence line says only what the source says; the rule drawn from it is our own.
- A taste desk that learns from your words, pictures and choices between two pictures, and never mixes them with the craft cards.
- What a project holds is treated as data: nothing in `art-profile/` is read or written through a link, and the next step is always a line marked `NEXT:`.
- Stops from brief to finished scene. When the same check fails twice under one method at one stop after the brief, the method has to be changed; after two failed methods you are asked.
- An outline check that compares PNG pictures of a model with the approved picture at real size. Kinds of picture other than ordinary 8-bit PNG need the optional Python package Pillow.
