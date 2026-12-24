"""
Pure-Python ISO/IEC 18004 Byte-Mode QR Code SVG Generator (ECC Level L, Versions 1-10).
Zero external dependencies; renders crisp scannable <svg> QR codes for ZATCA invoices & official contracts.
"""
from typing import List, Tuple


# GF(256) with primitive polynomial 0x11D
_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _EXP[_LOG[a] + _LOG[b]]


def _rs_gen_poly(degree: int) -> List[int]:
    poly = [1]
    for i in range(degree):
        new_poly = [0] * (len(poly) + 1)
        factor = _EXP[i]
        for j, coef in enumerate(poly):
            new_poly[j] ^= coef
            new_poly[j + 1] ^= _gf_mul(coef, factor)
        poly = new_poly
    return poly


def _rs_remainder(data: List[int], ec_len: int) -> List[int]:
    gen = _rs_gen_poly(ec_len)
    res = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = res[i]
        if coef != 0:
            for j in range(1, len(gen)):
                res[i + j] ^= _gf_mul(gen[j], coef)
    return res[len(data):]


# (version: (total_data_bytes, ec_per_block, g1_blocks, g1_data, g2_blocks, g2_data, align_coords))
_QR_SPECS = {
    1: (19, 7, 1, 19, 0, 0, []),
    2: (34, 10, 1, 34, 0, 0, [6, 18]),
    3: (55, 15, 1, 55, 0, 0, [6, 22]),
    4: (80, 20, 1, 80, 0, 0, [6, 26]),
    5: (108, 26, 1, 108, 0, 0, [6, 30]),
    6: (136, 18, 2, 68, 0, 0, [6, 34]),
    7: (156, 20, 2, 78, 0, 0, [6, 22, 38]),
    8: (194, 24, 2, 97, 0, 0, [6, 24, 42]),
    9: (232, 30, 2, 116, 0, 0, [6, 26, 46]),
    10: (274, 18, 2, 68, 2, 69, [6, 28, 50]),
}

_FORMAT_STRINGS_L = {
    0: 0x77C4, 1: 0x72F3, 2: 0x7DAA, 3: 0x789D,
    4: 0x662F, 5: 0x6318, 6: 0x6C41, 7: 0x6976,
}


def _select_version(payload_len: int) -> int:
    for v in range(1, 11):
        cap = _QR_SPECS[v][0]
        hdr_bits = 4 + (8 if v <= 9 else 16)
        max_bytes = (cap * 8 - hdr_bits) // 8
        if payload_len <= max_bytes:
            return v
    return 10


def _encode_codewords(payload: bytes, version: int) -> List[int]:
    total_data, ec_len, g1_b, g1_d, g2_b, g2_d, _ = _QR_SPECS[version]
    cc_bits = 8 if version <= 9 else 16
    max_bytes = (total_data * 8 - (4 + cc_bits)) // 8
    raw = payload[:max_bytes]

    bits: List[int] = []
    def _push(val: int, width: int):
        for s in range(width - 1, -1, -1):
            bits.append((val >> s) & 1)

    _push(0b0100, 4)  # Byte mode
    _push(len(raw), cc_bits)
    for b in raw:
        _push(b, 8)
    for _ in range(min(4, total_data * 8 - len(bits))):
        bits.append(0)
    while len(bits) % 8 != 0:
        bits.append(0)

    data_bytes = []
    for i in range(0, len(bits), 8):
        val = 0
        for b in bits[i:i + 8]:
            val = (val << 1) | b
        data_bytes.append(val)

    pad_cycle = (0xEC, 0x11)
    idx = 0
    while len(data_bytes) < total_data:
        data_bytes.append(pad_cycle[idx % 2])
        idx += 1

    blocks: List[List[int]] = []
    ec_blocks: List[List[int]] = []
    pos = 0
    for count, size in ((g1_b, g1_d), (g2_b, g2_d)):
        for _ in range(count):
            blk = data_bytes[pos:pos + size]
            pos += size
            blocks.append(blk)
            ec_blocks.append(_rs_remainder(blk, ec_len))

    out: List[int] = []
    max_d = max(len(b) for b in blocks)
    for i in range(max_d):
        for blk in blocks:
            if i < len(blk):
                out.append(blk[i])
    for i in range(ec_len):
        for ecb in ec_blocks:
            out.append(ecb[i])
    return out


def _build_matrix(payload: bytes) -> List[List[int]]:
    version = _select_version(len(payload))
    size = 17 + 4 * version
    mat = [[-1] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    def _set_func(r: int, c: int, val: int):
        if 0 <= r < size and 0 <= c < size:
            mat[r][c] = val
            reserved[r][c] = True

    def _finder(r0: int, c0: int):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                if 0 <= dr <= 6 and 0 <= dc <= 6:
                    dark = (dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4))
                    _set_func(r0 + dr, c0 + dc, 1 if dark else 0)
                else:
                    _set_func(r0 + dr, c0 + dc, 0)

    _finder(0, 0)
    _finder(0, size - 7)
    _finder(size - 7, 0)

    # Alignment patterns
    align = _QR_SPECS[version][6]
    for ar in align:
        for ac in align:
            if reserved[ar][ac]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dark = max(abs(dr), abs(dc)) != 1
                    _set_func(ar + dr, ac + dc, 1 if dark else 0)

    # Timing patterns & dark module
    for i in range(8, size - 8):
        val = 1 if i % 2 == 0 else 0
        if not reserved[6][i]:
            _set_func(6, i, val)
        if not reserved[i][6]:
            _set_func(i, 6, val)
    _set_func(4 * version + 9, 8, 1)

    # Reserve format info cells
    for i in range(9):
        if i != 6:
            reserved[8][i] = True
            reserved[i][8] = True
    for i in range(size - 8, size):
        reserved[8][i] = True
    for i in range(size - 7, size):
        reserved[i][8] = True

    # Place codeword bits
    codewords = _encode_codewords(payload, version)
    bit_stream = []
    for cw in codewords:
        for s in range(7, -1, -1):
            bit_stream.append((cw >> s) & 1)

    b_idx = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not reserved[r][c]:
                    mat[r][c] = bit_stream[b_idx] if b_idx < len(bit_stream) else 0
                    b_idx += 1
        col -= 2
        upward = not upward

    # Apply mask 0 ((r + c) % 2 == 0) & embed format info (ECC L + Mask 0)
    mask_id = 0
    for r in range(size):
        for c in range(size):
            if not reserved[r][c] and ((r + c) % 2 == 0):
                mat[r][c] ^= 1

    fmt = _FORMAT_STRINGS_L[mask_id]
    for i in range(15):
        bit = (fmt >> (14 - i)) & 1
        # Copy 1
        if i < 6:
            mat[8][i] = bit
        elif i < 8:
            mat[8][i + 1] = bit
        elif i == 8:
            mat[7][8] = bit
        else:
            mat[14 - i][8] = bit
        # Copy 2
        if i < 7:
            mat[size - 1 - i][8] = bit
        else:
            mat[8][size - 15 + i] = bit
    return mat


def generate_qr_svg(data: str, size_px: int = 84) -> str:
    """Renders a crisp scannable QR code as an inline <svg> element."""
    payload = (data or "RECRM").encode("utf-8")
    mat = _build_matrix(payload)
    n = len(mat)
    quiet = 2
    total = n + quiet * 2
    rects = []
    for r in range(n):
        for c in range(n):
            if mat[r][c] == 1:
                rects.append(f'<rect x="{c + quiet}" y="{r + quiet}" width="1" height="1"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size_px}" height="{size_px}" '
        f'viewBox="0 0 {total} {total}" shape-rendering="crispEdges" role="img" aria-label="QR Code">'
        f'<rect width="{total}" height="{total}" fill="#ffffff"/>'
        f'<g fill="#0f172a">{"".join(rects)}</g></svg>'
    )
