"""Draws the app icon (coral squircle, white ring and play triangle) as a 1024x1024 PNG.
Pure standard library: no Pillow needed. Usage: python make_icon.py out.png"""
import struct
import sys
import zlib

N, SS = 1024, 2
CORAL, WHITE = (255, 86, 63), (255, 255, 255)
X0, X1, R = 100, 924, 185  # squircle bounds and corner radius


def in_round_rect(x, y):
    if not (X0 <= x <= X1 and X0 <= y <= X1):
        return False
    cx = min(max(x, X0 + R), X1 - R)
    cy = min(max(y, X0 + R), X1 - R)
    return (x - cx) ** 2 + (y - cy) ** 2 <= R * R


def in_ring(x, y):
    d2 = (x - 512) ** 2 + (y - 512) ** 2
    return 250 * 250 <= d2 <= 300 * 300


def in_triangle(x, y):
    (ax, ay), (bx, by), (cx, cy) = (455, 372), (455, 652), (690, 512)
    def s(px, py, qx, qy, rx, ry):
        return (px - rx) * (qy - ry) - (qx - rx) * (py - ry)
    d1, d2, d3 = s(x, y, ax, ay, bx, by), s(x, y, bx, by, cx, cy), s(x, y, cx, cy, ax, ay)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


def main(out):
    raw = bytearray()
    offs = [(i + .5) / SS for i in range(SS)]
    for y in range(N):
        raw.append(0)
        for x in range(N):
            a = r = g = b = 0
            for oy in offs:
                for ox in offs:
                    px, py = x + ox, y + oy
                    if in_round_rect(px, py):
                        c = WHITE if (in_ring(px, py) or in_triangle(px, py)) else CORAL
                        a += 1; r += c[0]; g += c[1]; b += c[2]
            if a:
                raw += bytes((r // a, g // a, b // a, 255 * a // (SS * SS)))
            else:
                raw += b"\0\0\0\0"
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", N, N, 8, 6, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    open(out, "wb").write(png)


if __name__ == "__main__":
    main(sys.argv[1])
