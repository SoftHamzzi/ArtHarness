"""The one path policy for everything read or written below art-profile/.

A project may arrive with anything in it. Its profile is the real folder art-profile/ inside it: no link on the way
into it is followed, names are plain, and text read from it is data that cannot start a line of its own."""
import json
import os
import re
import stat
import sys
from pathlib import Path

DEVICES = {"con", "prn", "aux", "nul", "conin$", "conout$"} | {p + n for p in ("com", "lpt") for n in "0123456789¹²³"}
NAME_SURROGATE = 0x20000000  # Windows: the reparse point stands for another path (symlink, junction), unlike a cloud file
BREAKS = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+")


def refuse(why):
    print(f"Refused: {why}", file=sys.stderr)
    sys.exit(2)


def plain(name):
    """One file or folder name that means the same everywhere: no drive, no stream, no device, no other spelling."""
    return (bool(name) and not name.endswith((".", " ")) and not BREAKS.search(name) and not any(c in '<>:"/\\|?*' for c in name)
            and name.split(".")[0].rstrip(" ").lower() not in DEVICES)


def refuse_link(path):
    """Refuses `path` if it is a link. Whether anything is there."""
    try:
        info = os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_reparse_tag", 0) & NAME_SURROGATE:
        refuse(f"{path} is a link. Links are not followed here: make it a real file or folder.")
    return True


def unlinked(base, names):
    """`base`/`names`, looked at from the top down: a part is asked about only after all above it proved to be no link,
    so no question goes through one. `base` itself is not looked at."""
    path, there = base, True
    for name in names:
        path = path / name
        there = there and refuse_link(path)
    return path


def walk(base, names):
    """`unlinked`, for a path below a project: each name must be a plain one."""
    for name in names:
        if not plain(name):
            refuse(f"{name!r} is not a plain file name.")
    return unlinked(base, names)


def inside(root, *names):
    """The path `names` below `root`, refused before anything opens, lists or follows it if it or `root` has a link."""
    refuse_link(root)
    return walk(root, names)


def project_root(start=None):
    """The nearest folder with .git, else the working folder, as written: no link is resolved. It is searched from the
    top down, and below the first folder with .git no link on the way to the working folder is followed."""
    here, top = Path(os.path.abspath(start or os.getcwd())), None
    for folder in (*reversed(here.parents), here):
        if top:
            refuse_link(folder)
        if os.path.lexists(folder / ".git"):
            top = folder
    return top or here


def typed(text):
    """A path the user typed, made absolute (that is what gets opened), with the folders above it walked: from the
    project root if it lies below that, else from the top of its drive, where network and device paths are refused."""
    path, top = Path(os.path.abspath(text)), project_root()
    if path.is_relative_to(top):
        parts = path.relative_to(top).parts
        if parts and not plain(parts[-1]):
            refuse(f"{parts[-1]!r} is not a plain file name.")
        walk(top, parts[:-1])
    else:
        if str(path).startswith(("\\\\", "//")) or any(part.split(".")[0].rstrip(" ").lower() in DEVICES for part in path.parts[1:]):
            refuse(f"{text} is a network or device path.")
        unlinked(Path(path.anchor), path.parts[1:-1])
    return path


def picture(text):
    """A picture the user names, from anywhere: it and every folder walked to it must be real ones."""
    path = typed(text)
    refuse_link(path)
    if not path.is_file():
        refuse(f"{text} is not a file.")
    return path


def new_file(text):
    """Where a new file the user names may be made: nothing there yet, and no folder walked to it is a link."""
    path = typed(text)
    if os.path.lexists(path):
        refuse(f"--out makes a new file only, and {text} is already there. Name another.")
    return path


def destination(root, *names):
    """`inside`, for a write. The folder that holds it is made if missing: git keeps no empty folder."""
    path = inside(root, *names)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def files(root, *names):
    """Every file below `root`/`names`, none of them reached through a link."""
    folder, found = inside(root, *names), []
    if folder.is_dir():
        for name in sorted(os.listdir(folder)):
            path = inside(root, *names, name)
            found += files(root, *names, name) if path.is_dir() else [path]
    return found


def flat(value):
    """Text from a project on one line, so none of it can pass for a line the scripts wrote."""
    if isinstance(value, str):
        return BREAKS.sub(" ", value)
    if isinstance(value, dict):
        return {flat(k): flat(v) for k, v in value.items()}
    if isinstance(value, list):
        return [flat(v) for v in value]
    return value


def load_json(path):
    return flat(json.loads(path.read_text("utf-8")))


def load_jsonl(path):
    """The entries of a one-line-per-event file, none if there is no file."""
    return [flat(json.loads(line)) for line in path.read_text("utf-8").split("\n") if line.strip()] if path.is_file() else []
