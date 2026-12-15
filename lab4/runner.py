"""Lab 4: steganography demo on the examples from chapter 7 and on test images."""

import logging
import textwrap
import random
import re
from pathlib import Path
from typing import List, Optional, Tuple

from configs.cfg import SPACES_BASE, STEGO_NAME
from lab4 import bpcs, cpt, imageio, lsb, samples
from lab4 import textsteg as ts
from lab4.bits import format_bits, parse_bits
from lab4.imageio import Image

logger = logging.getLogger(__name__)

DEMO_MESSAGE = "Лебедевич Артем, лабораторная работа 4: стеганография, 2026"
CONTAINER = ("Хороший программист быстро находит ошибку в большом проекте. Он внимательно "
             "читает код и сразу видит проблему. Такая работа требует опыта и терпения.")

VARIANT_CONTAINER = (Path(__file__).with_name("container.txt")
                     .read_text(encoding="utf-8").strip())

# Manual examples (chapter 7)
LSB_BYTES = ["00100111", "11101001", "11001000", "00100111", "11001000", "11101001",
             "11001000", "01000111", "11101001"]
LSB_EXPECTED = ["00100110", "11101001", "11001000", "00100110", "11001000", "11101000",
                "11001000", "01000111", "11101001"]
CPT_IMAGE = ["01011000", "10001010", "10000111", "00000111"]
CPT_K = "1100/0100/1110/0010"
CPT_W = "1 2 3 4/5 6 7 1/2 3 4 5/6 7 1 2"
CPT_SETS = {1: [(2, 4)], 2: [(1, 2), (2, 2), (3, 1), (4, 4)], 3: [(1, 3), (2, 1)],
            4: [(1, 4), (3, 3)], 5: [(3, 2), (3, 4)], 6: [(4, 1)],
            7: [(1, 1), (2, 3), (4, 2), (4, 3)]}
MIMICRY_EXPECTED = "Иван поехал домой, чтобы забрать одежду."


def _wrap(text: str, indent: str = "  ") -> str:
    """Long texts wrapped to fit the report listing."""
    return textwrap.fill(text, 96, initial_indent=indent, subsequent_indent=indent)


def _mark(ok: bool) -> str:
    return "matches the manual" if ok else "MISMATCH with the manual"


def _matrix_lines(matrix: List[List[int]], indent: str = "  ") -> List[str]:
    return [indent + " ".join(map(str, row)) for row in matrix]


# ---------------------------------------------------------------------- variant
def digit_table(message: str, base: int) -> List[str]:
    """Letter, Windows-1251 code, base-k digits and the spaces that carry them."""
    lines = [f"{'symbol':<8}{'code':>5}  {'digits':<10}spaces between words"]
    for ch in message:
        code = ch.encode(ts.CODEC)[0]
        digits = ts.byte_digits(code, base)
        spaces = " ".join(str(d + 1) for d in digits)
        lines.append(f"{repr(ch):<8}{code:>5}  {ts.format_digits(digits):<10}{spaces}")
    return lines


def _variant(base: int, out_dir: Optional[Path]) -> None:
    """The lab variant: the full name in a text file, spaces in base `base`."""
    logger.info("=== Variant: full name in a text file, spaces in base %d ===\n", base)
    gaps = ts.spaces_capacity(VARIANT_CONTAINER)
    width = ts.digit_width(base)
    logger.info("Container lab4/container.txt: %d words, %d gaps;\nmessage: %s (%d symbols)",
                len(VARIANT_CONTAINER.split()), gaps, STEGO_NAME, len(STEGO_NAME))
    logger.info("Digit d is written as d + 1 spaces (1..%d), a Windows-1251 byte takes "
                "%d digits\n(%d^%d = %d >= 256); the message ends with a zero byte\n",
                base, width, base, width, base ** width)
    lines = digit_table(STEGO_NAME, base)
    logger.info("%s\n  ...\n%s\n", "\n".join(lines[:8]), "\n".join(lines[-3:]))
    stego = ts.embed("spaces", VARIANT_CONTAINER, STEGO_NAME, base=base)
    words = re.findall(r"[^·]+·*", stego.replace(" ", "·"))
    lines, line = [], ""
    for word in words[:40]:
        if len(line) + len(word) > 94:
            lines.append("  " + line)
            line = ""
        line += word
    logger.info("Stego text, beginning (· = space):\n%s\n  ...", "\n".join(lines))
    digits = ts.spaces_extract(stego, base)
    used = len(ts.message_digits(STEGO_NAME, base)) + width
    logger.info("Gaps used %d of %d, spaces added %d, text length %d -> %d symbols",
                used, gaps, len(stego) - len(VARIANT_CONTAINER), len(VARIANT_CONTAINER),
                len(stego))
    logger.info("Extracted digits: %s...", ts.format_digits(digits[:4 * width]))
    logger.info("Extracted message: %s; %s", ts.extract("spaces", stego, base),
                "correct" if ts.extract("spaces", stego, base) == STEGO_NAME else "WRONG")
    for wrong in (2, base + 1):
        if wrong == base or wrong not in ts.BASES:
            continue
        try:
            got = ts.extract("spaces", stego, wrong)
            logger.info("Read as base %d: %r", wrong, got[:24])
        except ValueError as error:
            logger.info("Read as base %d: %s", wrong, error)

    logger.info("\nAll variants on the same container and message:")
    logger.info("%-6s %-8s %10s %8s %14s %10s", "base", "spaces", "digits/B", "gaps",
                "added spaces", "capacity")
    for k in ts.BASES:
        text = ts.embed("spaces", VARIANT_CONTAINER, STEGO_NAME, base=k)
        assert ts.extract("spaces", text, k) == STEGO_NAME
        need = len(ts.message_digits(STEGO_NAME, k)) + ts.digit_width(k)
        logger.info("%-6d %-8s %10d %8d %14d %9dB", k, f"1..{k}", ts.digit_width(k),
                    min(need, gaps), len(text) - len(VARIANT_CONTAINER),
                    ts.capacity_bytes("spaces", VARIANT_CONTAINER, k))
    logger.info("")
    if out_dir:
        (out_dir / f"stego_base{base}.txt").write_text(stego + "\n", encoding="utf-8")


# ---------------------------------------------------------------------- text
def _text_methods() -> None:
    logger.info("=== Text steganography (sections 7.2-7.3) ===\n")
    bits = ts.message_bits("Hi")
    logger.info("Container (%d words):\n%s", len(CONTAINER.split()), _wrap(CONTAINER))
    logger.info("Message 'Hi' in Windows-1251: %s\n", format_bits(bits))

    for method, title in (("spaces", "Spaces of different length (1 = two spaces)"),
                          ("invisible", "Invisible characters (0 = no-break space)"),
                          ("case", "Letter case (1 = upper case)")):
        stego = ts.embed(method, CONTAINER, "Hi")
        shown = stego.replace(ts.NBSP, "~") if method == "invisible" else stego
        logger.info("--- %s ---", title)
        logger.info("capacity %d bits, stego text%s:\n%s",
                    ts.capacity(method, CONTAINER),
                    " (~ marks a no-break space)" if method == "invisible" else "", _wrap(shown))
        logger.info("extracted: %r\n", ts.extract(method, stego))

    example = ts.case_embed("компьютер", parse_bits("01010"))
    logger.info("Manual example: 'компьютер' + 01010 -> '%s'; %s\n", example,
                _mark(example == "кОмПьютер"))

    logger.info("--- Synonyms ---")
    group = [["propensity", "predilection", "penchant", "proximity"]]
    replaced = ts.synonyms_embed("penchant", parse_bits("01"), groups=group)
    logger.info("Manual example: S0 = {propensity, predilection, penchant, proximity},\n"
                "'penchant' + 01 -> '%s'; %s", replaced, _mark(replaced == "predilection"))
    groups = [["AAA", "BBB", "CCC"], ["MMM", "NNN", "OOO", "PPP", "QQQ"], ["WWW", "XXX", "YYY"]]
    plain = ts.synonyms_capacity("AAA MMM WWW", False, groups)
    mixed = ts.synonyms_capacity("AAA MMM WWW", True, groups)
    logger.info("Sets of 3, 5, 3 words: separate coding %d bits, mixed radix "
                "floor(log2 45) = %d bits;\n%s", plain, mixed, _mark((plain, mixed) == (4, 5)))
    code = parse_bits("10110")
    text = ts.synonyms_embed("AAA MMM WWW", code, True, groups)
    logger.info("Mixed radix: 10110 = 22 = 1 + 3*(2 + 5*1) -> '%s' -> %s",
                text, format_bits(ts.synonyms_extract(text, True, groups)))
    for mode in ("synonyms", "mixed"):
        stego = ts.embed(mode, CONTAINER, "Hi")
        logger.info("%s: capacity %d bits, stego text:\n%s\nextracted: %r",
                    "Separate sets" if mode == "synonyms" else "Mixed radix",
                    ts.capacity(mode, CONTAINER), _wrap(stego), ts.extract(mode, stego))
    logger.info("")

    logger.info("--- Mimicry (context-free grammar, figure 7.3) ---")
    trace: List[ts.Step] = []
    sentence = ts.mimicry_sentence(parse_bits("1010") + [1], trace)
    for step in trace:
        logger.info("  %-40s bit %d: %s -> %s", step.sentence, step.bit, step.rule, step.choice)
    logger.info("Code 1010 (+ filler bit 1 for the fifth node): %s\n%s", sentence,
                _mark(sentence == MIMICRY_EXPECTED))
    stego = ts.embed("mimicry", "", "Hi", seed="lab4")
    logger.info("'Hi' (%d bits + zero byte, %d sentences of %d bits):\n%s\nextracted: %r\n",
                len(bits), stego.count("."), ts.mimicry_depth(), _wrap(stego),
                ts.extract("mimicry", stego))


# ---------------------------------------------------------------------- LSB
def _lsb(photo: Image, flat: Image, figures: Optional[Path]) -> None:
    logger.info("=== LSB method (section 7.4.1) ===\n")
    source = [int(b, 2) for b in LSB_BYTES]
    result = [format(v, "08b") for v in lsb.embed_bits(source, parse_bits("01000001"))]
    logger.info("Symbol A = 01000001 in three RGB pixels:")
    for i in range(0, 9, 3):
        logger.info("  (%s) -> (%s)", ", ".join(LSB_BYTES[i:i + 3]), ", ".join(result[i:i + 3]))
    logger.info("%s; changed bytes: %d of 9\n", _mark(result == LSB_EXPECTED),
                sum(a != b for a, b in zip(LSB_BYTES, result)))
    raw = 1024 * 768 * 3 // 8
    logger.info("Capacity of a 1024x768 RGB image with 1 LSB: 1024*768*3/8 = %d bytes; %s\n",
                raw, _mark(raw == 294912))

    logger.info("Container: %dx%d RGB test photo, capacity %d bytes with 1 LSB",
                photo.width, photo.height, lsb.capacity(photo, 1))
    stego = lsb.embed(photo, DEMO_MESSAGE, key="ITMCP")
    logger.info("Message: %s (%d bytes)", DEMO_MESSAGE, len(DEMO_MESSAGE.encode()))
    logger.info("Embedded with key 'ITMCP': changed samples %d, PSNR %.1f dB",
                lsb.changed_samples(photo, stego), lsb.psnr(photo, stego))
    logger.info("Extracted with the key: %s", lsb.extract(stego, key="ITMCP"))
    try:
        wrong = lsb.extract(stego, key="ITMCQ")
        logger.info("Extracted with a wrong key: %r", wrong[:30])
    except ValueError as error:
        logger.info("Extracted with a wrong key:\n  %s", error)
    try:
        lsb.extract(stego)
    except ValueError as error:
        logger.info("Extracted without the key:\n  %s\n", error)

    logger.info("%-10s %12s %10s %10s", "LSBs", "capacity, B", "share", "PSNR, dB")
    rng = random.Random(4)
    full = {}
    for depth in (1, 2, 3, 4):
        room = lsb.capacity(photo, depth)
        message = "".join(rng.choice("abcdefghijklmnopqrstuvwxyz ") for _ in range(room))
        stego_full = lsb.embed(photo, message, depth)
        assert lsb.extract(stego_full, depth) == message
        full[depth] = stego_full
        logger.info("%-10d %12d %9.1f%% %10.1f", depth, room,
                    100 * room / len(photo.data), lsb.psnr(photo, stego_full))
    logger.info("(container filled completely, every extraction verified)\n")

    half = "".join(rng.choice("abcdefghijklmnopqrstuvwxyz ") for _ in range(lsb.capacity(flat) // 2))
    flat_stego = lsb.embed(flat, half)
    logger.info("Visual attack: half of the LSBs filled sequentially (upper half of the picture);\n"
                "share of equal horizontal neighbours in the red LSB plane, upper half:")
    for name, cover in (("noise-free picture", flat), ("photo with sensor noise", photo)):
        stego_half = flat_stego if cover is flat else lsb.embed(photo, half)
        logger.info("  %-24s cover %.3f -> stego %.3f", name,
                    _smoothness(lsb.bit_plane(cover, 0)), _smoothness(lsb.bit_plane(stego_half, 0)))
    logger.info("(0.5 means random bits)\n")

    if figures:
        imageio.save(photo, figures / "photo.png")
        imageio.save(full[1], figures / "lsb_full1.png")
        imageio.save(full[4], figures / "lsb_full4.png")
        imageio.save(lsb.bit_plane(photo, 0), figures / "lsb_plane_photo.png")
        imageio.save(lsb.bit_plane(flat, 0), figures / "lsb_plane_flat.png")
        imageio.save(lsb.bit_plane(flat_stego, 0), figures / "lsb_plane_flat_stego.png")


def _smoothness(plane: Image) -> float:
    """Share of equal horizontal neighbours in the upper half of a bit plane."""
    w, rows = plane.width, plane.height // 2
    same = sum(plane.data[y * w + x] == plane.data[y * w + x + 1]
               for y in range(rows) for x in range(w - 1))
    return same / (rows * (w - 1))


# ---------------------------------------------------------------------- BPCS
P_EXAMPLE = ["00000000", "00000000", "00111100", "00111100",
             "00111100", "00111100", "00000000", "00000000"]


def _bpcs(photo: Image, figures: Optional[Path]) -> None:
    logger.info("=== BPCS steganography (section 7.4.2) ===\n")
    rows = [("W (white)", 0), ("B (black)", (1 << 64) - 1), ("WC", bpcs.WC), ("BC", bpcs.BC)]
    for name, block in rows:
        logger.info("%-10s alpha = %d/112 = %.3f, beta = %d/64 = %.6f", name,
                    bpcs.border(block), bpcs.alpha(block), bpcs.regions(block), bpcs.beta(block))
    ok = (bpcs.alpha(0), bpcs.beta(0), bpcs.alpha(bpcs.WC), bpcs.beta(bpcs.WC)) == (0, 0.015625, 1, 1)
    logger.info("%s (figure 7.4)\n", _mark(ok))

    p = bpcs.from_rows(P_EXAMPLE)
    star = bpcs.conjugate(p)
    logger.info("Conjugation P* = P xor BC:")
    for left, right in zip(bpcs.to_rows(p), bpcs.to_rows(star)):
        logger.info("  %s    %s", left, right)
    logger.info("alpha(P) = %d/112 = %.2f, alpha(P*) = %d/112 = %.2f = 1 - alpha(P); "
                "(P*)* = P: %s\n", bpcs.border(p), bpcs.alpha(p), bpcs.border(star),
                bpcs.alpha(star), bpcs.conjugate(star) == p)

    logger.info("Capacity of the %dx%d test photo, 4 lowest bit planes of R, G, B "
                "(%d blocks 8x8):", photo.width, photo.height,
                3 * 4 * (photo.width // 8) * (photo.height // 8))
    logger.info("%-8s %14s %12s %8s", "alpha0", "noisy blocks", "bytes", "share")
    for alpha0 in (0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5):
        noisy, room = bpcs.capacity(photo, alpha0)
        logger.info("%-8.2f %14d %12d %7.1f%%", alpha0, noisy, room, 100 * room / len(photo.data))

    stego, stats = bpcs.embed(photo, DEMO_MESSAGE)
    logger.info("\nalpha0 = 0.3: message of %d bytes -> %d blocks, %d of them conjugated",
                len(DEMO_MESSAGE.encode()), stats.used, stats.conjugated)
    logger.info("Extracted: %s", bpcs.extract(stego))
    _, room = bpcs.capacity(photo)
    rng = random.Random(5)
    message = "".join(rng.choice("abcdefghijklmnopqrstuvwxyz ") for _ in range(room))
    full, stats = bpcs.embed(photo, message)
    assert bpcs.extract(full) == message
    logger.info("Container filled completely: %d bytes (%.1f%% of the image),\n%d of %d blocks "
                "conjugated, PSNR %.1f dB, extraction verified\n", room,
                100 * room / len(photo.data), stats.conjugated, stats.used, lsb.psnr(photo, full))
    if figures:
        imageio.save(full, figures / "bpcs_full.png")


# ---------------------------------------------------------------------- CPT
def _scale(image: Image, factor: int) -> Image:
    data = bytearray()
    step = image.channels
    for y in range(image.height * factor):
        for x in range(image.width * factor):
            i = ((y // factor) * image.width + x // factor) * step
            data += image.data[i:i + step]
    return Image(image.width * factor, image.height * factor, image.channels, data)


def _highlight(before: cpt.Matrix, after: cpt.Matrix) -> Image:
    """Changed pixels in red over the binary picture."""
    data = bytearray()
    for row_a, row_b in zip(before, after):
        for a, b in zip(row_a, row_b):
            data += bytes((220, 30, 30)) if a != b else bytes((0, 0, 0) if b else (255, 255, 255))
    return Image(len(before[0]), len(before), 3, data)


def _cpt(figures: Optional[Path]) -> None:
    logger.info("=== CPT method (section 7.4.4) ===\n")
    image = [[int(ch) for ch in row] for row in CPT_IMAGE]
    key = cpt.Key(cpt.parse_matrix(CPT_K), cpt.parse_matrix(CPT_W), 3)
    cpt.check_key(key)
    logger.info("P = F1 | F2 (4x8), m = n = 4, r = 3 <= floor(log2 17) = %d, b = 001001",
                cpt.max_r(4, 4))
    out, traces = cpt.embed_bits(image, parse_bits("001001"), key, seed="lab4")
    for number, trace in enumerate(traces, start=1):
        logger.info("--- Block F%d, b = %s ---", number, format_bits(trace.bits))
        logger.info("F xor K:\n%s", "\n".join(_matrix_lines(trace.xor)))
        logger.info("SUM((F xor K) * W) = %d, mod 8 = %d", trace.total, trace.total % 8)
        for w, cells in trace.sets.items():
            logger.info("  S%d = {%s}", w, ", ".join(f"({j + 1},{k + 1})" for j, k in cells))
        logger.info("d = %s - %s mod 8 = %d", format_bits(trace.bits),
                    format(trace.total % 8, "03b"), trace.d)
        if trace.flipped:
            logger.info("h = %d, changed bits: %s", trace.h,
                        ", ".join(f"({j},{k})" for j, k in trace.flipped))
        logger.info("F':\n%s", "\n".join(_matrix_lines(trace.result)))
        if number == 1:
            sets = {w: [(j + 1, k + 1) for j, k in cells] for w, cells in trace.sets.items()}
            ok = (trace.total % 8 == 0 and sets == {w: sorted(c) for w, c in CPT_SETS.items()}
                  and trace.d == 1 and trace.flipped == [(2, 4)])
            logger.info("SUM = 0, sets S1..S7, d = 1, changed bit (2,4): %s", _mark(ok))
        logger.info("")
    logger.info("Extraction: SUM((F' xor K) * W) mod 8 per block -> %s\n",
                format_bits(cpt.extract_bits(out, key)))
    logger.info("Weight matrices for m = n = 6, r = 4 (every value 1..15 present): %.3e\n",
                cpt.weight_matrix_count(6, 6, 4))

    logger.info("--- Modified CPT: distance matrix (section 7.4.5) ---")
    dist = cpt.distance_matrix(image)
    for row in dist:
        logger.info("  %s", " ".join(f"{v:4.2f}" for v in row))

    stamp = cpt.from_image(samples.stamp())
    key = cpt.generate_key(4, 4, 4, "ITMCP")
    logger.info("\nBinary %dx%d picture, blocks 4x4, r = 4, key K, W from the stego key "
                "'ITMCP'; capacity %d bytes", len(stamp[0]), len(stamp), cpt.capacity(stamp, key))
    results = {}
    for modified in (False, True):
        out, traces = cpt.embed(stamp, DEMO_MESSAGE, key, seed="lab4", modified=modified)
        assert cpt.extract(out, key) == DEMO_MESSAGE
        cells = [(y, x) for y, row in enumerate(stamp) for x, v in enumerate(row)
                 if out[y][x] != v]
        edge = [(y, x) for y, x in cells if _mixed_block(stamp, y, x)]
        border = sum(cpt.distance(stamp, y, x) == 1 for y, x in edge)
        isolated = sum(_isolated(out, y, x) for y, x in cells)
        results[modified] = out
        logger.info("%-9s changed bits %d (%.2f per block), isolated dots %d;\n"
                    "          in blocks with an edge %d, of them on the border %d (%.0f%%)",
                    "modified" if modified else "basic", len(cells), len(cells) / len(traces),
                    isolated, len(edge), border, 100 * border / max(1, len(edge)))
    logger.info("Extraction (both): %s", cpt.extract(results[True], key))
    wrong = cpt.generate_key(4, 4, 4, "ITMCQ")
    try:
        logger.info("Wrong key: %r\n", cpt.extract(results[True], wrong)[:30])
    except ValueError as error:
        logger.info("Wrong key: %s\n", error)
    if figures:
        imageio.save(_scale(_highlight(stamp, results[False]), 4), figures / "cpt_basic.png")
        imageio.save(_scale(_highlight(stamp, results[True]), 4), figures / "cpt_modified.png")


def _mixed_block(image: cpt.Matrix, y: int, x: int, side: int = 4) -> bool:
    """The 4x4 block holding (y, x) has both colours: there is an edge to hide in."""
    y0, x0 = y - y % side, x - x % side
    values = {v for row in image[y0:y0 + side] for v in row[x0:x0 + side]}
    return len(values) == 2


def _isolated(image: cpt.Matrix, y: int, x: int) -> bool:
    """A pixel whose four neighbours all have the other colour: a visible dot."""
    h, w = len(image), len(image[0])
    neighbours = [image[y + dy][x + dx] for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1))
                  if 0 <= y + dy < h and 0 <= x + dx < w]
    return all(v != image[y][x] for v in neighbours)


# ---------------------------------------------------------------------- self-check
def _self_check() -> None:
    rng = random.Random(7)
    alphabet = "абвгдежзийклмнопрстуфхцчшщъыьэюяABCXYZ0123456789 .,!"
    photo = samples.photo(64, 64, seed=11)
    stamp = cpt.from_image(samples.stamp())
    count = 0
    for _ in range(40):
        message = "".join(rng.choice(alphabet) for _ in range(rng.randrange(1, 30)))
        depth = rng.randrange(1, 4)
        key = rng.choice([None, str(rng.random())])
        assert lsb.extract(lsb.embed(photo, message, depth, key), depth, key) == message
        alpha0 = rng.choice([0.25, 0.3, 0.4, 0.5])
        assert bpcs.extract(bpcs.embed(photo, message, alpha0, 4)[0], alpha0, 4) == message
        m, n = rng.choice([(4, 4), (3, 4), (6, 6), (8, 8)])
        ckey = cpt.generate_key(m, n, rng.randrange(1, cpt.max_r(m, n) + 1), str(rng.random()))
        if len(message.encode()) <= cpt.capacity(stamp, ckey):
            out, traces = cpt.embed(stamp, message, ckey, str(rng.random()), rng.random() < 0.5)
            assert cpt.extract(out, ckey) == message
            assert all(len(t.flipped) <= 2 for t in traces)
        container = CONTAINER * 30
        for method in ts.METHODS:
            short = message[:2] if method in ("synonyms", "mixed") else message
            if method in ("synonyms", "mixed"):
                short = "".join(ch for ch in short if ch.isascii()) or "A"
                text = CONTAINER
            else:
                text = container
            assert ts.extract(method, ts.embed(method, text, short, "s")) == short
        count += 1
    logger.info("Self-check: %d random messages through LSB (random depth and key),\n"
                "BPCS (random alpha0), CPT (random block size, r, key; at most 2 changed bits\n"
                "per block) and all 6 text methods: every message recovered\n", count)


def run_lab4(figures: Optional[Path] = None) -> None:
    logger.info("=== Lab 4: steganography ===\n")
    if figures:
        figures.mkdir(parents=True, exist_ok=True)
    _variant(SPACES_BASE, figures.parent if figures else None)
    _text_methods()
    photo = samples.photo()
    flat = samples.photo(noise=0)
    _lsb(photo, flat, figures)
    _bpcs(photo, figures)
    _cpt(figures)
    _self_check()


# ---------------------------------------------------------------------- lab 5
STRIPES = ["11111111", "00000000"] * 4          # horizontal stripes: alpha = 0.5, but a simple picture


def _random_text(rng: random.Random, size: int) -> str:
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyz ") for _ in range(size))


def _to_cgc(image: Image) -> Image:
    """Pure binary code -> canonical Gray code of every sample: g = v xor (v >> 1)."""
    return Image(image.width, image.height, image.channels,
                 bytearray(v ^ v >> 1 for v in image.data))


def _from_cgc(image: Image) -> Image:
    def decode(g: int) -> int:
        g ^= g >> 1
        g ^= g >> 2
        return g ^ g >> 4
    return Image(image.width, image.height, image.channels, bytearray(map(decode, image.data)))


def _block_image(block: int, factor: int = 16) -> Image:
    """8x8 bit block as a picture: 1 = black."""
    bits = [255 - 255 * (block >> (bpcs.SIZE - 1 - i) & 1) for i in range(bpcs.SIZE)]
    return _scale(Image(bpcs.SIDE, bpcs.SIDE, 1, bytearray(bits)), factor)


def _grid(rows: List[List[Image]], gap: int = 6) -> Image:
    """Gray images in a table, grey gaps in between."""
    width = max(sum(i.width for i in row) + gap * (len(row) - 1) for row in rows)
    height = sum(max(i.height for i in row) for row in rows) + gap * (len(rows) - 1)
    data = bytearray([128]) * (width * height)
    top = 0
    for row in rows:
        left = 0
        for image in row:
            for y in range(image.height):
                start = (top + y) * width + left
                data[start:start + image.width] = image.data[y * image.width:(y + 1) * image.width]
            left += image.width + gap
        top += max(i.height for i in row) + gap
    return Image(width, height, 1, data)


def _plane_stats(image: Image, alpha0: float) -> List[Tuple[int, int, float]]:
    """Per bit plane: (blocks, noise-like blocks, mean alpha) over all colour channels."""
    total, noisy, alphas = [0] * 8, [0] * 8, [0.0] * 8
    for place in bpcs._places(image, 8):
        a = bpcs.alpha(bpcs.read_block(image, place))
        total[place.plane] += 1
        noisy[place.plane] += a >= alpha0
        alphas[place.plane] += a
    return [(total[p], noisy[p], alphas[p] / total[p]) for p in range(8)]


def _noise_map(image: Image, plane: int, alpha0: float) -> Image:
    """Red channel, one plane: white pixel = noise-like block, black = informative."""
    w, h = image.width // bpcs.SIDE, image.height // bpcs.SIDE
    data = bytearray()
    for by in range(h):
        for bx in range(w):
            block = bpcs.read_block(image, bpcs.Place(plane, 0, by * bpcs.SIDE, bx * bpcs.SIDE))
            data.append(255 if bpcs.alpha(block) >= alpha0 else 0)
    return _scale(Image(w, h, 1, data), 4)


def _lab5_border() -> None:
    logger.info("=== Block complexity by hand (8x8, max(B-W) = 2*8*7 = 112) ===\n")
    examples = [("W (white)", ["00000000"] * 8), ("stripes", STRIPES),
                ("P (square)", P_EXAMPLE), ("WC (chessboard)", bpcs.to_rows(bpcs.WC))]
    logger.info("%-16s %6s %6s %5s %8s %4s %8s", "block", "k_row", "k_col", "k", "alpha", "m", "beta")
    for name, rows in examples:
        k_row = sum(a != b for row in rows for a, b in zip(row, row[1:]))
        k_col = sum(a != b for up, down in zip(rows, rows[1:]) for a, b in zip(up, down))
        block = bpcs.from_rows(rows)
        assert k_row + k_col == bpcs.border(block)
        logger.info("%-16s %6d %6d %5d %8.3f %4d %8.4f", name, k_row, k_col, k_row + k_col,
                    bpcs.alpha(block), bpcs.regions(block), bpcs.beta(block))
    logger.info("(k_row: black-white changes between horizontal neighbours, k_col: between vertical)\n")


def _lab5_planes(photo: Image, figures: Optional[Path]) -> None:
    logger.info("=== Bit planes: pure binary code (PBC) and Gray code (CGC) ===\n")
    cgc = _to_cgc(photo)
    assert _from_cgc(cgc).data == photo.data
    logger.info("Example: pixel value 127 = %s, in Gray code %s; value 128 = %s, in Gray code %s",
                format(127, "08b"), format(127 ^ 127 >> 1, "08b"),
                format(128, "08b"), format(128 ^ 128 >> 1, "08b"))
    logger.info("(neighbouring values differ in 8 bits in PBC and in 1 bit in CGC)\n")
    logger.info("Share of noise-like blocks (alpha >= 0.3) in each plane of R, G, B, %d blocks per plane:",
                3 * (photo.width // 8) * (photo.height // 8))
    logger.info("%-6s %10s %10s %10s %10s", "plane", "PBC share", "PBC mean a", "CGC share", "CGC mean a")
    for plane, (pbc, gray) in enumerate(zip(_plane_stats(photo, 0.3), _plane_stats(cgc, 0.3))):
        logger.info("%-6d %9.1f%% %10.3f %9.1f%% %10.3f", plane, 100 * pbc[1] / pbc[0], pbc[2],
                    100 * gray[1] / gray[0], gray[2])
    logger.info("")
    if figures:
        shown = (7, 5, 3, 1, 0)
        imageio.save(_grid([[lsb.bit_plane(photo, p) for p in shown],
                            [lsb.bit_plane(cgc, p) for p in shown]]), figures / "bpcs_planes.png")
        imageio.save(_grid([[_noise_map(photo, p, 0.3) for p in (7, 6, 5, 4, 3, 2, 1, 0)]]),
                     figures / "bpcs_map.png")


def _lab5_conjugation(figures: Optional[Path]) -> None:
    logger.info("=== Conjugation of simple message blocks ===\n")
    alpha0 = 0.3
    rng = random.Random(8)
    messages = [("text, 200 letters", _random_text(rng, 200)), ("'a' * 200", "a" * 200),
                ("NUL bytes * 200", "\x00" * 200)]
    logger.info("%-18s %8s %12s %18s", "message", "blocks", "conjugated", "extracted equal")
    photo = samples.photo()
    for name, message in messages:
        blocks = bpcs.message_blocks(message, alpha0)
        stego, stats = bpcs.embed(photo, message, alpha0)
        same = bpcs.extract(stego, alpha0) == message
        assert same and all(bpcs.alpha(b) >= alpha0 for b, _ in blocks)
        logger.info("%-18s %8d %12d %18s", name, len(blocks), sum(c for _, c in blocks), same)
    logger.info("(every block written into the image has alpha >= alpha0 = %.1f)\n", alpha0)

    p = bpcs.from_rows(P_EXAMPLE)
    logger.info("Complement: alpha(P) = %.3f, alpha(P*) = %.3f, "
                "alpha(P) + alpha(P*) = %.1f", bpcs.alpha(p), bpcs.alpha(bpcs.conjugate(p)),
                bpcs.alpha(p) + bpcs.alpha(bpcs.conjugate(p)))
    rng = random.Random(9)
    checked = 0
    for _ in range(2000):
        block = rng.getrandbits(64)
        assert bpcs.border(block) + bpcs.border(bpcs.conjugate(block)) == bpcs.MAX_BORDER
        assert bpcs.conjugate(bpcs.conjugate(block)) == block
        checked += 1
    logger.info("Check on %d random blocks: k(S) + k(S*) = 112 and (S*)* = S hold for all\n", checked)
    if figures:
        star = bpcs.conjugate(p)
        imageio.save(_grid([[_block_image(p), _block_image(bpcs.BC), _block_image(star)]], 16),
                     figures / "bpcs_conj.png")


def _lab5_planes_capacity(photo: Image) -> None:
    logger.info("=== Capacity and distortion against the number of bit planes (alpha0 = 0.3, container filled) ===\n")
    logger.info("%-7s %8s %8s %10s %8s %10s", "planes", "blocks", "noisy", "bytes", "share", "PSNR, dB")
    rng = random.Random(5)
    for planes in range(1, 9):
        noisy, room = bpcs.capacity(photo, 0.3, planes)
        message = _random_text(rng, room)
        stego, stats = bpcs.embed(photo, message, 0.3, planes)
        assert bpcs.extract(stego, 0.3, planes) == message
        logger.info("%-7d %8d %8d %10d %7.1f%% %10.1f", planes, stats.blocks, noisy, room,
                    100 * room / len(photo.data), lsb.psnr(photo, stego))
    logger.info("(every extraction verified; the lowest plane is filled first)\n")


def _lab5_distortion(photo: Image, figures: Optional[Path]) -> None:
    logger.info("=== Distortion against the fill level (alpha0 = 0.3, 4 planes) ===\n")
    _, room = bpcs.capacity(photo, 0.3, 4)
    pixels = photo.width * photo.height
    logger.info("%-22s %8s %7s %9s %11s %9s %9s", "message", "bytes", "blocks", "samples",
                "pixels", "share", "PSNR, dB")
    rng = random.Random(6)
    cases = [(DEMO_MESSAGE, len(DEMO_MESSAGE.encode()))] + [
        (None, int(room * fraction)) for fraction in (0.1, 0.25, 0.5, 1.0)]
    diffs = {}
    for message, size in cases:
        text = message if message is not None else _random_text(rng, size)
        stego, stats = bpcs.embed(photo, text, 0.3, 4)
        assert bpcs.extract(stego, 0.3, 4) == text
        diff = lsb.difference(photo, stego)
        pixel_count = sum(v == 255 for v in diff.data)
        label = "demo message" if message else "%d%% of capacity" % round(100 * size / room)
        logger.info("%-22s %8d %7d %9d %11d %8.1f%% %9.1f", label, size, stats.used,
                    lsb.changed_samples(photo, stego), pixel_count, 100 * pixel_count / pixels,
                    lsb.psnr(photo, stego))
        diffs[label] = diff
    logger.info("(samples: changed bytes of R, G, B; pixels: pixels with at least one changed "
                "component, of %d)\n", pixels)
    if figures:
        imageio.save(_grid([[diffs["25% of capacity"], diffs["100% of capacity"]]]),
                     figures / "bpcs_diff.png")


def _lab5_gray(photo: Image) -> None:
    logger.info("=== Embedding into Gray code planes (CGC) and pure binary planes (PBC) ===\n")
    cgc = _to_cgc(photo)
    logger.info("%-7s %-5s %8s %10s %8s %12s %10s", "planes", "code", "noisy", "bytes", "share",
                "conjugated", "PSNR, dB")
    rng = random.Random(5)
    for planes in (4, 8):
        for name, cover in (("PBC", photo), ("CGC", cgc)):
            noisy, room = bpcs.capacity(cover, 0.3, planes)
            message = _random_text(rng, room)
            stego, stats = bpcs.embed(cover, message, 0.3, planes)
            result = _from_cgc(stego) if cover is cgc else stego
            received = bpcs.extract(_to_cgc(result) if cover is cgc else result, 0.3, planes)
            assert received == message
            logger.info("%-7d %-5s %8d %10d %7.1f%% %12d %10.1f", planes, name, noisy, room,
                        100 * room / len(photo.data), stats.conjugated, lsb.psnr(photo, result))
    logger.info("(CGC: image -> Gray code -> embedding -> back to binary; extraction verified)\n")


def _histogram(image: Image, plane: int, bins: int = 10) -> Tuple[List[int], float, float]:
    """Counts of alpha in bins, mean and standard deviation of alpha in one plane."""
    counts, values = [0] * bins, []
    for place in bpcs._places(image, plane + 1):
        if place.plane == plane:
            a = bpcs.alpha(bpcs.read_block(image, place))
            counts[min(int(a * bins), bins - 1)] += 1
            values.append(a)
    mean = sum(values) / len(values)
    return counts, mean, (sum((v - mean) ** 2 for v in values) / len(values)) ** 0.5


def _lab5_steganalysis(photo: Image) -> None:
    logger.info("=== Complexity histogram of a plane: cover and stego (alpha0 = 0.3, 4 planes, full) ===\n")
    _, room = bpcs.capacity(photo, 0.3, 4)
    stego, _ = bpcs.embed(photo, _random_text(random.Random(5), room), 0.3, 4)
    logger.info("Noise-like blocks: cover %d, stego %d (the set of used blocks does not change)",
                bpcs.capacity(photo, 0.3, 4)[0], bpcs.capacity(stego, 0.3, 4)[0])
    logger.info("Histogram of alpha, bins of 0.1 (counts over R, G, B):")
    logger.info("%-14s %s %8s %7s", "", " ".join("%5.1f" % (i / 10) for i in range(10)), "mean a", "std a")
    for plane in (0, 3):
        for name, image in (("cover", photo), ("stego", stego)):
            counts, mean, std = _histogram(image, plane)
            logger.info("plane %d %-6s %s %8.3f %7.3f", plane, name,
                        " ".join("%5d" % c for c in counts), mean, std)
    logger.info("(plane 0 is filled with the message: the mean of alpha moves from 0.5 to the value "
                "typical for ASCII text)\n")


def _lab5_extraction(photo: Image) -> None:
    logger.info("=== Extraction check (hidden: %r) ===\n", DEMO_MESSAGE)
    stego, _ = bpcs.embed(photo, DEMO_MESSAGE, 0.3, 4)
    attempts = [("alpha0 = 0.30, 4 planes (as embedded)", stego, 0.3, 4),
                ("alpha0 = 0.32, 4 planes", stego, 0.32, 4),
                ("alpha0 = 0.40, 4 planes", stego, 0.4, 4),
                ("alpha0 = 0.30, 1 plane", stego, 0.3, 1),
                ("container without a message", photo, 0.3, 4)]
    for name, image, alpha0, planes in attempts:
        try:
            result = bpcs.extract(image, alpha0, planes)
            logger.info("%-40s -> %s", name, result if result == DEMO_MESSAGE else repr(result[:40]))
        except ValueError as error:
            logger.info("%-40s -> error: %s", name, str(error).split(":")[0])
    logger.info("")


def _lab5_self_check() -> None:
    rng = random.Random(21)
    photo = samples.photo(64, 64, seed=3)
    count = 0
    for _ in range(60):
        message = _random_text(rng, rng.randrange(1, 40))
        alpha0 = rng.choice([0.2, 0.3, 0.4, 0.5])
        planes = rng.randrange(1, 9)
        stego, _ = bpcs.embed(photo, message, alpha0, planes)
        assert bpcs.extract(stego, alpha0, planes) == message
        assert bpcs.capacity(stego, alpha0, planes) == bpcs.capacity(photo, alpha0, planes)
        count += 1
    logger.info("Self-check: %d random messages with random alpha0 in {0.2, 0.3, 0.4, 0.5} and 1..8 planes: "
                "every message recovered,\nthe set of noise-like blocks is the same before and after embedding\n",
                count)


def run_lab5(figures: Optional[Path] = None) -> None:
    logger.info("=== Lab 5: BPCS steganography ===\n")
    if figures:
        figures.mkdir(parents=True, exist_ok=True)
    photo = samples.photo()
    if figures:
        imageio.save(photo, figures / "photo.png")
    _lab5_border()
    _bpcs(photo, figures)
    _lab5_conjugation(figures)
    _lab5_planes(photo, figures)
    _lab5_planes_capacity(photo)
    _lab5_distortion(photo, figures)
    _lab5_gray(photo)
    _lab5_steganalysis(photo)
    _lab5_extraction(photo)
    _lab5_self_check()
