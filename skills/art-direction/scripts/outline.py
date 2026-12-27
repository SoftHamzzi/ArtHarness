"""Compare the outline of a model with the outline of the approved picture, at real size.

  outline.py compare ref.png model.png --ref-height 18 --model-height 17.4 [--stage blockout] [--out overlay.png]
  outline.py freeze  <work> --view front --ref ref.png --height 18
  outline.py measure <work> --view front=model.png:17.4 [--view side=model_side.png:17.4]

Pictures: straight view (no perspective), plain or transparent background, whole object visible, same direction.
Heights are the real height in cm of what is visible; take the model's from the mesh, not from the picture.
The pictures are never stretched to fit each other, so a size error stays visible.
Plain Python. PNG with 8 bits per channel is read directly; other formats need the optional package Pillow.
"""
import argparse
import hashlib
import io
import struct
import sys
import zlib
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__: nothing is written outside art-profile/
import cards as lib
from boundary import destination, inside, new_file, picture

PNG = b"\x89PNG\r\n\x1a\n"
CARD = "form.frozen-outline"
ROWS = 200    # rows the reference height is divided into
BANDS = 10
PLAIN = 40    # how far a channel may differ from the corner colour and still be background


def read_picture(path):
    """Return (width, height, channels, [row bytes])."""
    data = Path(path).read_bytes()
    if data[:8] == PNG:
        size, body, palette, clear, at = None, b"", None, b"", 8
        while at < len(data):
            length, kind = struct.unpack(">I4s", data[at:at + 8])
            chunk = data[at + 8:at + 8 + length]
            at += 12 + length
            if kind == b"IHDR":
                size = struct.unpack(">IIBBBBB", chunk)
            elif kind == b"PLTE":
                palette = chunk
            elif kind == b"tRNS":
                clear = chunk
            elif kind == b"IDAT":
                body += chunk
        w, h, bits, kind, _, _, interlaced = size
        if bits == 8 and not interlaced:
            n = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[kind]
            rows = _unfilter(zlib.decompress(body), w * n, h, n)
            if kind == 3:
                colors = [palette[i * 3:i * 3 + 3] + (clear[i:i + 1] or b"\xff") for i in range(len(palette) // 3)]
                rows, n = [b"".join(colors[v] for v in row) for row in rows], 4
            return w, h, n, rows
    try:
        from PIL import Image
    except ModuleNotFoundError:
        sys.exit(f"{path}: only 8-bit PNG is read without extras. Save it as PNG, or: pip install pillow")
    image = Image.open(path).convert("RGBA")
    raw, stride = image.tobytes(), image.width * 4
    return image.width, image.height, 4, [raw[y * stride:(y + 1) * stride] for y in range(image.height)]


def _unfilter(raw, stride, height, n):
    rows, last = [], bytearray(stride)
    for y in range(height):
        at = y * (stride + 1)
        how, row = raw[at], bytearray(raw[at + 1:at + 1 + stride])
        if how == 1:
            for i in range(n, stride):
                row[i] = (row[i] + row[i - n]) & 255
        elif how == 2:
            row = bytearray((a + b) & 255 for a, b in zip(row, last))
        elif how == 3:
            for i in range(stride):
                row[i] = (row[i] + ((row[i - n] if i >= n else 0) + last[i]) // 2) & 255
        elif how == 4:
            for i in range(stride):
                a, b, c = (row[i - n] if i >= n else 0), last[i], (last[i - n] if i >= n else 0)
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(row))
        last = row
    return rows


def write_png(path, width, rows, mode="wb"):
    """rows: RGB bytes, one per line. mode "xb": only as a new file."""
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    head = struct.pack(">IIBBBBB", width, len(rows), 8, 2, 0, 0, 0)
    with open(path, mode) as f:
        f.write(PNG + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + r for r in rows))) + chunk(b"IEND", b""))


def outline(path):
    """The object as rows of 0/1 bytes, cropped to its own box."""
    w, h, n, rows = read_picture(path)
    if n in (2, 4) and any(min(row[n - 1::n]) < 128 for row in rows):
        table = bytes(int(v >= 128) for v in range(256))
        mask = [row[n - 1::n].translate(table) for row in rows]
    else:
        colors = n - 1 if n in (2, 4) else n
        tables = [bytes(int(abs(v - rows[0][c]) > PLAIN) for v in range(256)) for c in range(colors)]
        mask = []
        for row in rows:
            bits = 0
            for c in range(colors):
                bits |= int.from_bytes(row[c::n].translate(tables[c]), "big")
            mask.append(bits.to_bytes(w, "big"))
    filled = [y for y, row in enumerate(mask) if 1 in row]
    if not filled:
        sys.exit(f"{path}: no object found. The background must be plain or transparent.")
    left = min(row.find(1) for row in mask if 1 in row)
    right = max(row.rfind(1) for row in mask if 1 in row)
    if filled[0] == 0 or filled[-1] == h - 1 or left == 0 or right == w - 1:
        sys.exit(f"{path}: the object touches the edge of the picture, so its size cannot be trusted. Leave a margin.")
    return [row[left:right + 1] for row in mask[filled[0]:filled[-1] + 1]]


def to_grid(mask, height_cm, cell, cols, rows):
    """Rows as integers of `cols` bits, bottom row first, object centred. Cells are `cell` cm wide."""
    per_px = height_cm / len(mask)
    width = len(mask[0])
    grid = []
    for r in range(rows):
        y = len(mask) - 1 - int((r + 0.5) * cell / per_px)
        bits = 0
        if y >= 0:
            row = mask[y]
            for c in range(cols):
                x = int(((c + 0.5 - cols / 2) * cell) / per_px + width / 2)
                bits = bits << 1 | (row[x] if 0 <= x < width else 0)
        grid.append(bits)
    return grid


def compare(ref, ref_cm, model, model_cm, limits):
    """limits: overlap (min), band and size (max). Returns numbers, faults (worst first) and both grids."""
    cell = ref_cm / ROWS
    ref_w, model_w = (len(m[0]) * cm / len(m) for m, cm in ((ref, ref_cm), (model, model_cm)))
    cols = int(max(ref_w, model_w) / cell * 1.2) + 4
    rows = int(max(ref_cm, model_cm) / cell) + 1
    a = to_grid(ref, ref_cm, cell, cols, rows)
    b = to_grid(model, model_cm, cell, cols, rows)
    full = (1 << cols) - 1

    def overlap(shift):
        moved = [(r << shift if shift >= 0 else r >> -shift) & full for r in b]
        both = sum((x & y).bit_count() for x, y in zip(a, moved))
        return both / sum((x | y).bit_count() for x, y in zip(a, moved)), -abs(shift), moved

    # Only sideways: a part sticking out on one side moves the middle of the box, not the object.
    reach = max(1, cols // 12)
    share, _, b = max((overlap(s) for s in range(-reach, reach + 1)), key=lambda t: t[:2])
    faults, bands = [], []
    for name, want, got in (("height", ref_cm, model_cm), ("width", ref_w, model_w)):
        off = (got - want) / want
        if abs(off) > limits["size"]:
            faults.append((abs(off) / limits["size"], f"{name} is {got:.1f} cm, should be {want:.1f} cm ({off:+.0%})"))
    for i in range(BANDS):
        lo, hi = i * ROWS // BANDS, (i + 1) * ROWS // BANDS
        want, got = (sum(r.bit_count() for r in g[lo:hi]) / (hi - lo) * cell for g in (a, b))
        bands.append((lo * cell, hi * cell, want, got))
        off = abs(got - want) / ref_cm
        if off > limits["band"]:
            word = "wide" if got > want else "narrow"
            faults.append((off / limits["band"], f"from {lo * cell:.1f} to {hi * cell:.1f} cm height it is {got:.1f} cm, "
                                                 f"should be {want:.1f} cm: {abs(got - want):.1f} cm too {word}"))
    if share < limits["overlap"]:
        faults.append(((1 - share) / (1 - limits["overlap"]), f"only {share:.0%} of the outline is shared, at least {limits['overlap']:.0%} is needed"))
    faults.sort(reverse=True)
    return {"overlap": round(share, 3), "bands": bands, "faults": [f for _, f in faults], "grids": (a, b, cols)}


def write_overlay(path, result, mode="wb"):
    """Grey = both, blue = missing in the model, red = too much in the model."""
    a, b, cols = result["grids"]
    color = {(0, 0): b"\xff\xff\xff", (1, 1): b"\x96\x96\x96", (1, 0): b"\x28\x5a\xd2", (0, 1): b"\xd2\x3c\x28"}
    rows = []
    for x, y in zip(reversed(a), reversed(b)):
        line = b"".join(color[x >> c & 1, y >> c & 1] * 3 for c in range(cols - 1, -1, -1))
        rows += [line] * 3
    write_png(path, cols * 3, rows, mode)


def limits_for(library, stage):
    return {"overlap": library.value(CARD, f"overlap-{stage}")["min"], "band": library.value(CARD, f"band-{stage}")["max"],
            "size": library.value(CARD, f"size-{stage}")["max"]}


def report(title, result, bands=True):
    print(f"{title}: {'passed' if not result['faults'] else 'NOT PASSED'}, outline in common {result['overlap']:.0%}")
    for fault in result["faults"][:3]:
        print(f"  - {fault}")
    if len(result["faults"]) > 3:
        print(f"  ({len(result['faults']) - 3} smaller ones not listed; fix the first, then measure again)")
    if bands:
        print("  width in cm, bottom to top (picture/model): " + " ".join(f"{w:.1f}/{g:.1f}" for _, _, w, g in result["bands"]))


def cmd_compare(library, args):
    out = new_file(args.out) if args.out else None
    ref, model = picture(args.ref), picture(args.model)
    result = compare(outline(ref), args.ref_height, outline(model), args.model_height, limits_for(library, args.stage))
    report(args.stage, result)
    if out:
        write_overlay(out, result, "xb")
        print(f"  {args.out}: grey both, blue missing, red too much")
    sys.exit(1 if result["faults"] else 0)


def cmd_freeze(library, args):
    from art import die, open_job, plain_name, save_job
    plain_name(args.view)
    job = open_job(library, args.work)
    if args.view in job["frozen"] and job["rounds"] and job["stage"] not in ("brief", "method"):
        die("This view is already frozen and work has been measured against it. If the person chose another picture:\n"
            f"NEXT: art.py person {args.work} back brief \"their words\"")
    ref = picture(args.ref)
    outline(ref)  # refuses an unusable picture now, not after the model is built
    data = ref.read_bytes()
    if not data.startswith(PNG):  # the frozen copy is always a PNG, so its name follows from the view alone
        from PIL import Image  # reading the picture above needed it already
        made = io.BytesIO()
        Image.open(io.BytesIO(data)).convert("RGBA").save(made, "PNG")
        data = made.getvalue()
    destination(library.root, "jobs", args.work, f"frozen-{args.view}.png").write_bytes(data)
    job["frozen"][args.view] = {"height": args.height, "sha256": hashlib.sha256(data).hexdigest()}
    save_job(library, args.work, job)
    print(f"Frozen {args.view}: {args.height} cm high. The model is measured against this copy from now on.")


def cmd_measure(library, args):
    from art import die, job_path, open_job, plain_name, save_job
    job = open_job(library, args.work)
    if job["stage"] not in library.cards[CARD]["stages"] or job["state"] != "open":
        die(f"Nothing to measure at this stop ({job['stage']}).\nNEXT: art.py stop {args.work}")
    given = {}
    for item in args.view:
        view, _, rest = item.partition("=")
        file, _, height = rest.rpartition(":")
        try:
            given[view] = (file, float(height))
        except ValueError:
            die(f"Not understood: {item!r}. Write front=picture.png:17.4")
    if not job["frozen"]:
        die(f"No frozen picture yet.\nNEXT: outline.py freeze {args.work} --view front --ref <picture> --height <cm>")
    if set(given) != set(job["frozen"]):
        die(f"Measure exactly the frozen views together: {', '.join(job['frozen'])}")
    folder, faults, low = job_path(library, args.work).parent, [], 1.0
    for view, (file, height) in given.items():
        frozen = job["frozen"][view]
        plain_name(view)
        ref = inside(library.root, "jobs", args.work, f"frozen-{view}.png")
        if not ref.is_file() or hashlib.sha256(ref.read_bytes()).hexdigest() != frozen["sha256"]:
            die(f"{ref} was changed after it was frozen. The outline may not move to meet the model.")
        result = compare(outline(ref), frozen["height"], outline(picture(file)), height, limits_for(library, job["stage"]))
        report(f"{job['stage']} {view}", result)
        write_overlay(destination(library.root, "jobs", args.work, f"overlay-{view}.png"), result)
        faults += [f"{view}: {f}" for f in result["faults"]]
        low = min(low, result["overlap"])
    print(f"  pictures: {folder / 'overlay-*.png'} (grey both, blue missing, red too much)")
    job["measured"][CARD] = {"ok": not faults, "note": faults[0] if faults else f"overlap {low}"}
    save_job(library, args.work, job)
    sys.exit(1 if faults else 0)


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="outline.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--profile", help="use the art-profile/ folder named here, not this project's")
    sub = p.add_subparsers(required=True, metavar="command")
    s = sub.add_parser("compare", help="two pictures, nothing recorded")
    s.set_defaults(func=cmd_compare)
    s.add_argument("ref")
    s.add_argument("model")
    s.add_argument("--ref-height", type=float, required=True)
    s.add_argument("--model-height", type=float, required=True)
    s.add_argument("--stage", choices=["blockout", "finish"], default="blockout")
    s.add_argument("--out")
    s = sub.add_parser("freeze", help="lock the approved picture and its size")
    s.set_defaults(func=cmd_freeze)
    s.add_argument("work")
    s.add_argument("--view", required=True)
    s.add_argument("--ref", required=True)
    s.add_argument("--height", type=float, required=True)
    s = sub.add_parser("measure", help="measure the model against the locked pictures")
    s.set_defaults(func=cmd_measure)
    s.add_argument("work")
    s.add_argument("--view", action="append", required=True)
    args = p.parse_args()
    args.func(lib.Library(profile=args.profile), args)


if __name__ == "__main__":
    main()
