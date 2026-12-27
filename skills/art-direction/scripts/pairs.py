"""Draws the same small lamp twice, changed in one thing only, so that a choice between the two means something.

Everything is computed here from the same numbers; plain Python, no picture files in the package.
"""
import math

from outline import write_png

W, H = 230, 350
PAPER = (0.93, 0.925, 0.91)
DRAWN = ["edge", "highlight", "detail", "proportion", "dominance", "contrast", "saturation", "warmth", "light", "wear"]
LETTERS = {"A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"], "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"]}


def _between(level, table):
    """Value for a level from -2 to 2 out of five steps."""
    at = max(0.0, min(4.0, level + 2))
    i = min(3, int(at))
    return table[i] + (table[i + 1] - table[i]) * (at - i)


def _noise(x, y):
    n = (x * 374761393 + y * 668265263) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 1023) / 1023


def _soft_noise(x, y, size):
    gx, gy, fx, fy = int(x // size), int(y // size), x % size / size, y % size / size
    top = _noise(gx, gy) * (1 - fx) + _noise(gx + 1, gy) * fx
    low = _noise(gx, gy + 1) * (1 - fx) + _noise(gx + 1, gy + 1) * fx
    return top * (1 - fy) + low * fy


def _parts(v):
    """(centre x, y, half width, half height, corner radius, colour, brightness step, kind), back to front."""
    big, mid = 1 + 0.17 * v["dominance"], 1 - 0.12 * v["dominance"]
    head = big * (1 + 0.13 * v["proportion"])
    grip_w, grip_h = 27 * mid * (1 + 0.17 * v["proportion"]), 78 * (1 - 0.13 * v["proportion"])
    cx, hw, hh = W / 2, 56 * head, 46 * head
    top = (H - 2 * hh - 44 * mid - 16 - 2 * grip_h) / 2 - 6
    head_y = top + hh
    body_y = head_y + hh + 22 * mid
    grip_y = body_y + 22 * mid + grip_h - 6
    parts = [(cx, grip_y, grip_w, grip_h, min(grip_w * 0.75, 22), "shell", -1, "solid"), (cx, body_y, 38 * mid, 30 * mid, 9, "shell", 0, "solid"),
             (cx, head_y, hw, hh, 20, "shell", 1, "solid"), (cx, head_y, hh * 0.72, hh * 0.72, hh * 0.72, "shell", -1.6, "solid"),
             (cx, head_y, hh * 0.56, hh * 0.56, hh * 0.56, "lens", 0, "lens"), (cx, body_y + 2, 8, 12, 6, "accent", 0, "solid")]
    d = v["detail"]
    if d >= -1:
        parts += [(cx, grip_y - grip_h * 0.45 + i * 14, grip_w * 0.62, 2.2, 2, "shell", -2.2, "flat") for i in range(3)]
    if d >= 1:
        parts += [(cx + sx * (hw - 11), head_y + sy * (hh - 11), 4, 4, 4, "shell", -1, "solid") for sx in (-1, 1) for sy in (-1, 1)]
        parts += [(cx + sx * 24 * mid, body_y + dy, 5, 1.4, 1.2, "shell", -2.2, "flat") for sx in (-1, 1) for dy in (-10, -4, 2, 8)]
    if d >= 2:
        parts += [(cx, head_y - hh + 7, hw * 0.5, 1.2, 1, "shell", -2.2, "flat"), (cx, head_y + hh - 7, hw * 0.5, 1.2, 1, "shell", -2.2, "flat")]
        parts += [(cx + sx * grip_w * 0.55, grip_y + grip_h * 0.55, 3, 3, 3, "shell", -1, "solid") for sx in (-1, 1)]
        parts += [(cx, grip_y - grip_h * 0.45 + i * 14, grip_w * 0.62, 2.2, 2, "shell", -2.2, "flat") for i in range(3, 6)]
    return parts


def _shell_colour(v):
    """Body colour with the brightness held still while hue and strength of colour move."""
    warm = _between(v["warmth"], [-1, -0.5, 0, 0.5, 1])
    r, g, b = 0.5 + 0.2 * warm, 0.53 + 0.01 * warm, 0.48 - 0.2 * warm
    if abs(warm) < 0.01:
        r, g, b = 0.42, 0.56, 0.47
    grey = 0.3 * r + 0.59 * g + 0.11 * b
    strong = _between(v["saturation"], [0.0, 0.5, 1.0, 1.9, 2.9])
    return [max(0.02, grey + (c - grey) * strong) for c in (r, g, b)]


def draw(change):
    """One picture as rows of [r, g, b] floats. `change`: {variable: level -2..2}, everything else stays at 0."""
    v = {name: 0 for name in DRAWN} | change
    bevel = _between(v["edge"], [0.8, 3, 7, 12, 19])
    power, shine = _between(v["highlight"], [2, 5, 14, 60, 260]), _between(v["highlight"], [0.0, 0.1, 0.3, 0.8, 1.6])
    ambient, key = _between(v["light"], [0.98, 0.76, 0.5, 0.3, 0.12]), _between(v["light"], [0.05, 0.3, 0.62, 0.95, 1.25])
    lx, ly, lz = _between(v["light"], [0, -0.25, -0.5, -0.8, -0.95]), -0.6, _between(v["light"], [1.6, 1.1, 0.8, 0.5, 0.28])
    size = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / size, ly / size, lz / size
    hx, hy, hz = lx, ly, lz + 1
    size = math.sqrt(hx * hx + hy * hy + hz * hz)
    hx, hy, hz = hx / size, hy / size, hz / size
    spread, wear = _between(v["contrast"], [0.0, 0.07, 0.16, 0.28, 0.4]), max(0, v["wear"])
    shell = _shell_colour(v)
    image = [[list(PAPER) for _ in range(W)] for _ in range(H)]
    for cx, cy, hw, hh, radius, paint, step, kind in _parts(v):
        radius = min(radius, hw, hh)
        bev = min(bevel, min(hw, hh) * 0.85)
        base = {"shell": [max(0.015, c * (1 + spread * step * 1.3)) for c in shell], "accent": (0.8, 0.34, 0.16), "lens": (1.0, 0.93, 0.74)}[paint]
        pad = 9 if kind == "solid" else 1
        for y in range(max(0, int(cy - hh - pad)), min(H, int(cy + hh + pad) + 2)):
            row = image[y]
            for x in range(max(0, int(cx - hw - pad)), min(W, int(cx + hw + pad) + 2)):
                px, py = x - cx, y - cy
                qx, qy = abs(px) - hw + radius, abs(py) - hh + radius
                ox, oy = max(qx, 0.0), max(qy, 0.0)
                out = math.sqrt(ox * ox + oy * oy)
                d = out + min(max(qx, qy), 0.0) - radius
                if d >= 0.5:
                    if kind == "solid" and d < pad:  # soft contact shadow
                        k = 1 - 0.3 * (1 - d / pad) ** 2
                        row[x] = [c * k for c in row[x]]
                    continue
                if out > 0:
                    nx, ny = math.copysign(ox / out, px), math.copysign(oy / out, py)
                elif qx > qy:
                    nx, ny = math.copysign(1.0, px), 0.0
                else:
                    nx, ny = 0.0, math.copysign(1.0, py)
                tilt = max(0.0, 1 + d / bev) if kind == "solid" else 0.0
                tilt = min(tilt, 0.97)
                sx, sy = nx * tilt + px / hw * 0.26, ny * tilt + py / hh * 0.3
                sz = math.sqrt(max(0.03, 1 - sx * sx - sy * sy))
                colour, gloss = base, shine
                if wear and paint == "shell" and kind == "solid":
                    spot = _soft_noise(x, y, 7) * 0.65 + _soft_noise(x + 91, y, 2.5) * 0.35
                    if spot > 0.90 - 0.13 * wear - 0.2 * (d > -bev - 1.5):
                        colour, gloss = [c * 0.55 + 0.3 for c in base], shine * 0.4
                    elif _soft_noise(x, y + 57, 19) > 0.95 - 0.13 * wear:
                        colour = [c * 0.78 for c in base]
                lit = ambient + key * max(0.0, sx * lx + sy * ly + sz * lz)
                spot = gloss * max(0.0, sx * hx + sy * hy + sz * hz) ** power
                if kind == "lens":
                    lit, spot = 1.0 - 0.18 * (px * px + py * py) / (hw * hw), 0.0
                elif kind == "flat":
                    spot = 0.0
                a = min(1.0, 0.5 - d)
                row[x] = [old * (1 - a) + (c * lit + spot) * a for old, c in zip(row[x], colour)]
    return image


def draw_pair(path, left, right, gap=26):
    """Two pictures side by side with the letters A and B under them. left/right: {variable: level}."""
    a, b = draw(left), draw(right)
    paper = [list(PAPER)]
    rows = [ra + paper * gap + rb for ra, rb in zip(a, b)]
    rows += [paper * (2 * W + gap) for _ in range(40)]
    for letter, x0 in (("A", W // 2), ("B", W + gap + W // 2)):
        for j, line in enumerate(LETTERS[letter]):
            for i, on in enumerate(line):
                if on == "1":
                    for y in range(3):
                        for x in range(3):
                            rows[H + 6 + j * 3 + y][x0 - 7 + i * 3 + x] = [0.2, 0.2, 0.2]
    write_png(path, 2 * W + gap, [bytes(max(0, min(255, int(c ** 0.8 * 255 + 0.5))) for px in row for c in px) for row in rows])
