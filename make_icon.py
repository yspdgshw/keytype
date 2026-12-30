"""High-res KeyType icon: Cursor-like dark tile + white I-beam caret."""

from __future__ import annotations

import struct
from pathlib import Path

BG = (30, 30, 30)  # Cursor-ish charcoal
FG = (255, 255, 255)
SRC = 1024
SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def _sd_round_box(px: float, py: float, cx: float, cy: float, hw: float, hh: float, r: float) -> float:
    qx = abs(px - cx) - hw + r
    qy = abs(py - cy) - hh + r
    return (max(qx, 0.0) ** 2 + max(qy, 0.0) ** 2) ** 0.5 + min(max(qx, qy), 0.0) - r


def _cover(sd: float) -> float:
    return max(0.0, min(1.0, 0.5 - sd))


def render(size: int) -> list[list[tuple[int, int, int, int]]]:
    """Rounded dark square with a classic text I-beam.

    Fill nearly to the canvas edge so the desktop icon matches other apps in size.
    """
    pixels: list[list[tuple[int, int, int, int]]] = []
    cx = cy = (size - 1) / 2
    # Other Windows icons sit almost edge-to-edge; large margins look "one size smaller".
    margin = size * 0.005
    half = (size - margin * 2) / 2
    radius = size * 0.18

    # I-beam geometry — slightly larger for small desktop sizes
    stem_w = size * 0.10
    stem_h = size * 0.48
    cap_w = size * 0.36
    cap_h = size * 0.09
    top_y = cy - stem_h / 2
    bot_y = cy + stem_h / 2

    for y in range(size):
        row = []
        for x in range(size):
            tile = _cover(_sd_round_box(x + 0.5, y + 0.5, cx, cy, half, half, radius))
            if tile <= 0:
                row.append((0, 0, 0, 0))
                continue

            stem = _cover(
                _sd_round_box(x + 0.5, y + 0.5, cx, cy, stem_w / 2, stem_h / 2, stem_w * 0.25)
            )
            top = _cover(
                _sd_round_box(
                    x + 0.5, y + 0.5, cx, top_y + cap_h / 2, cap_w / 2, cap_h / 2, cap_h * 0.35
                )
            )
            bot = _cover(
                _sd_round_box(
                    x + 0.5, y + 0.5, cx, bot_y - cap_h / 2, cap_w / 2, cap_h / 2, cap_h * 0.35
                )
            )
            glyph = max(stem, top, bot)

            r = int(FG[0] * glyph + BG[0] * (1 - glyph))
            g = int(FG[1] * glyph + BG[1] * (1 - glyph))
            b = int(FG[2] * glyph + BG[2] * (1 - glyph))
            row.append((r, g, b, int(tile * 255)))
        pixels.append(row)
    return pixels


def downsample(src: list, size: int) -> list:
    n = len(src)
    if size == n:
        return src
    step = n / size
    out = []
    for y in range(size):
        y0, y1 = int(y * step), int((y + 1) * step)
        row = []
        for x in range(size):
            x0, x1 = int(x * step), int((x + 1) * step)
            sr = sg = sb = sa = count = 0
            for yy in range(y0, max(y1, y0 + 1)):
                for xx in range(x0, max(x1, x0 + 1)):
                    r, g, b, a = src[yy][xx]
                    sr += r * a
                    sg += g * a
                    sb += b * a
                    sa += a
                    count += 1
            if sa == 0:
                row.append((0, 0, 0, 0))
            else:
                row.append((sr // sa, sg // sa, sb // sa, sa // count))
        out.append(row)
    return out


def to_dib(px) -> bytes:
    h, w = len(px), len(px[0])
    header = struct.pack("<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0, w * h * 4, 0, 0, 0, 0)
    xor = bytearray()
    for y in range(h - 1, -1, -1):
        for x in range(w):
            r, g, b, a = px[y][x]
            xor += bytes((b, g, r, a))
    row_bytes = ((w + 31) // 32) * 4
    and_rows = []
    for y in range(h - 1, -1, -1):
        bits = 0
        bit = 7
        raw = bytearray()
        for x in range(w):
            if px[y][x][3] < 128:
                bits |= 1 << bit
            bit -= 1
            if bit < 0:
                raw.append(bits)
                bits = 0
                bit = 7
        if bit != 7:
            raw.append(bits)
        raw += b"\x00" * (row_bytes - len(raw))
        and_rows.append(bytes(raw))
    return header + bytes(xor) + b"".join(and_rows)


def write_ico(path: Path) -> None:
    master = render(SRC)
    images = [to_dib(downsample(master, size)) for size in SIZES]
    count = len(images)
    offset = 6 + 16 * count
    out = bytearray(struct.pack("<HHH", 0, 1, count))
    for size, dib in zip(SIZES, images):
        wh = 0 if size >= 256 else size
        out += struct.pack("<BBBBHHII", wh, wh, 0, 0, 1, 32, len(dib), offset)
        offset += len(dib)
    for dib in images:
        out += dib
    path.write_bytes(out)


if __name__ == "__main__":
    dest = Path(__file__).with_name("keytype.ico")
    write_ico(dest)
    print(dest, dest.stat().st_size)
