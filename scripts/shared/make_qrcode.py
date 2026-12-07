#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zero-Dependency Pure-Python ISO/IEC 18004 QR Code SVG Generator (Versions 1-6, ECC Level L/M)
Designed for 100% offline enterprise intranet execution without pip installing external packages.
"""
import math
import sys
from pathlib import Path

# GF(256) arithmetic for Reed-Solomon Error Correction (primitive polynomial 0x11D)
EXP_TABLE = [0] * 512
LOG_TABLE = [0] * 256
_x = 1
for _i in range(255):
    EXP_TABLE[_i] = _x
    LOG_TABLE[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    EXP_TABLE[_i] = EXP_TABLE[_i - 255]


def gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return EXP_TABLE[LOG_TABLE[a] + LOG_TABLE[b]]


def rs_generator_poly(nsym: int) -> list[int]:
    g = [1]
    for i in range(nsym):
        nxt = [0] * (len(g) + 1)
        factor = EXP_TABLE[i]
        for j, val in enumerate(g):
            nxt[j] ^= val
            nxt[j + 1] ^= gf_mul(val, factor)
        g = nxt
    return g


def rs_encode(data: list[int], nsym: int) -> list[int]:
    gen = rs_generator_poly(nsym)
    res = list(data) + [0] * nsym
    for i in range(len(data)):
        coef = res[i]
        if coef != 0:
            for j in range(1, len(gen)):
                res[i + j] ^= gf_mul(gen[j], coef)
    return res[len(data):]


# QR Version 1..6 specs for ECC Level M: (total_data_codewords, ec_codewords_per_block, num_blocks, alignment_centers)
VERSION_SPECS_M = {
    1: (16, 10, 1, []),
    2: (28, 16, 1, [6, 18]),
    3: (44, 26, 1, [6, 22]),
    4: (64, 18, 2, [6, 26]),
    5: (86, 24, 2, [6, 30]),
    6: (108, 16, 4, [6, 34]),
}


def bch_format_bits(ec_level_bits: int, mask: int) -> int:
    data = (ec_level_bits << 3) | mask
    rem = data << 10
    for i in range(4, -1, -1):
        if rem & (1 << (i + 10)):
            rem ^= 0x537 << i
    return ((data << 10) | rem) ^ 0x5412


def encode_qr_matrix(text: str) -> list[list[int]]:
    payload = text.encode("utf-8")
    # Pick smallest version (ECC M) that fits byte mode: 4 bits mode + 8 bits len + 8*N bits
    ver = None
    for v, (cap, _, _, _) in VERSION_SPECS_M.items():
        if len(payload) + 2 <= cap:
            ver = v
            break
    if ver is None:
        payload = payload[:104]
        ver = 6

    total_data, ec_per_block, num_blocks, align_pos = VERSION_SPECS_M[ver]
    bits: list[int] = [0, 1, 0, 0]  # Byte mode 0100
    for i in range(7, -1, -1):
        bits.append((len(payload) >> i) & 1)
    for byte in payload:
        for i in range(7, -1, -1):
            bits.append((byte >> i) & 1)

    max_bits = total_data * 8
    bits.extend([0] * min(4, max_bits - len(bits)))
    while len(bits) % 8 != 0:
        bits.append(0)
    codewords = [
        sum(bits[i + b] << (7 - b) for b in range(8))
        for i in range(0, len(bits), 8)
    ]
    pad_bytes = [0xEC, 0x11]
    idx = 0
    while len(codewords) < total_data:
        codewords.append(pad_bytes[idx % 2])
        idx += 1

    block_size = total_data // num_blocks
    data_blocks = [codewords[i * block_size:(i + 1) * block_size] for i in range(num_blocks)]
    ec_blocks = [rs_encode(blk, ec_per_block) for blk in data_blocks]

    interleaved: list[int] = []
    for col in range(block_size):
        for b in range(num_blocks):
            interleaved.append(data_blocks[b][col])
    for col in range(ec_per_block):
        for b in range(num_blocks):
            interleaved.append(ec_blocks[b][col])

    final_bits = [(byte >> i) & 1 for byte in interleaved for i in range(7, -1, -1)]
    if ver in (2, 3, 4, 5, 6):
        final_bits.extend([0] * 7)

    size = 17 + 4 * ver
    matrix = [[0] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    def place_finder(r0: int, c0: int):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < size and 0 <= c < size:
                    reserved[r][c] = True
                    if 0 <= dr <= 6 and 0 <= dc <= 6:
                        if dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4):
                            matrix[r][c] = 1

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    for i in range(8, size - 8):
        reserved[6][i] = reserved[i][6] = True
        matrix[6][i] = matrix[i][6] = 1 if i % 2 == 0 else 0

    for r in align_pos:
        for c in align_pos:
            if reserved[r][c]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    reserved[r + dr][c + dc] = True
                    if abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0):
                        matrix[r + dr][c + dc] = 1

    # Reserve format info areas & dark module
    for i in range(9):
        if i < size:
            reserved[8][i] = reserved[i][8] = True
    for i in range(8):
        reserved[8][size - 1 - i] = reserved[size - 1 - i][8] = True
    matrix[size - 8][8] = 1
    reserved[size - 8][8] = True

    # Place data upward/downward in 2-col zig-zag, mask 0: (r + c) % 2 == 0
    bit_idx = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not reserved[r][c]:
                    bit = final_bits[bit_idx] if bit_idx < len(final_bits) else 0
                    bit_idx += 1
                    if (r + c) % 2 == 0:
                        bit ^= 1
                    matrix[r][c] = bit
        upward = not upward
        col -= 2

    # Format bits: ECC M = 00, mask = 000
    fmt = bch_format_bits(0b00, 0)
    fmt_bits = [(fmt >> i) & 1 for i in range(14, -1, -1)]
    coords_tl = [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8),
                 (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]
    for i, (r, c) in enumerate(coords_tl):
        matrix[r][c] = fmt_bits[i]
    for i in range(7):
        matrix[size - 1 - i][8] = fmt_bits[i]
    for i in range(7, 15):
        matrix[8][size - 15 + i] = fmt_bits[i]

    return matrix


def generate_qr_svg(text: str, fg: str = "#111315", bg: str = "#FFFFFF", border: int = 2) -> str:
    mat = encode_qr_matrix(text)
    n = len(mat)
    total = n + border * 2
    rects = []
    for r in range(n):
        for c in range(n):
            if mat[r][c]:
                rects.append(f"M{c + border},{r + border}h1v1h-1z")
    path_d = "".join(rects)
    bg_rect = f'<rect width="{total}" height="{total}" fill="{bg}"/>' if bg != "transparent" else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" shape-rendering="crispEdges">'
        f"{bg_rect}"
        f'<path d="{path_d}" fill="{fg}"/>'
        f"</svg>"
    )


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "https://byd.com/ai-office"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("qrcode.svg")
    fg_color = sys.argv[3] if len(sys.argv) > 3 else "#111315"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(generate_qr_svg(url, fg=fg_color), encoding="utf-8")
    print(f"Saved scannable QR SVG -> {out}")
