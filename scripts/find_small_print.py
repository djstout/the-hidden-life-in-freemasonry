#!/usr/bin/env python3
"""Find the passages the book sets in smaller type, and write proofreading/small-print.md.

    python3 scripts/find_small_print.py

The book sets its long quotations (Churchward, Bose, The Secret Doctrine, Professor Wood's pages on the officers) in
smaller type. The OCR does not say which. Smaller type sits on closer lines, so this measures, in Apple Vision's line
boxes on the page images, the distance from one line to the next as a share of the width of the text: about 55 per
1,000 in the main text and 41 in the small print (a share, not pixels, because the pages were scanned at slightly
different scales). The lines are grouped into paragraphs by the indent of a first line or a wider gap, and a paragraph
of two or more lines counts as small print when its median distance is under 47.5; a one-line paragraph (nothing to
measure) counts as small print when the paragraphs either side of it do.

The paragraphs found are matched to the OCR's by aligning the two texts word by word, and listed by scan page and the
words they begin with. The build sets them in a smaller size. The boxes are kept in build/vision-boxes/.
"""
import re
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_epub  # noqa: E402
from render_pages import IMAGES  # noqa: E402

OUT = ROOT / "proofreading" / "small-print.md"
BOXES = ROOT / "build" / "vision-boxes"
TOOL_SRC = ROOT / "scripts" / "tools" / "vision_boxes.swift"
TOOL = ROOT / "build" / "tools" / "vision_boxes"
# verse in small type, two to four short lines: too few to measure their spacing (checked on the scan)
VERSE = [(140, "I strive to live with love and care"), (141, "O square thyself for use; a stone that may"),
         (251, "The rich man leaves his rank and state"), (312, "Cease to do evil;")]
SMALL_BELOW = 47.5           # line pitch per 1,000 of the text width: main text about 55, small print about 41
WORD = re.compile(r"[A-Za-z0-9]+")


def run_vision(paths):
    out, cur = {}, None
    for line in subprocess.run([str(TOOL), *map(str, paths)], capture_output=True, text=True,
                               check=True).stdout.splitlines():
        if line.startswith("== "):
            cur = out.setdefault(line[3:].rsplit(" ", 2)[0], [])
        elif cur is not None:
            x0, y0, x1, y1, text = line.split("\t", 4)
            cur.append([int(x0), int(y0), int(x1), int(y1), text])
    return out


def read_page(pdf):
    """Vision's boxes for the page. Vision now and then skips a few lines of small print outright, so every gap
    wider than two lines (and the space below the last line) is cropped and read again on its own."""
    image = IMAGES / f"{pdf:03d}.png"
    pieces = run_vision([image]).get(str(image), [])
    if len(pieces) >= 3:
        pieces.sort(key=lambda b: b[1])
        pitch = statistics.median(b[1] - a[1] for a, b in zip(pieces, pieces[1:]) if b[1] - a[1] > 30)
        with Image.open(image) as im:
            height, width = im.height, im.width
            gaps = [(a[3], b[1]) for a, b in zip(pieces, pieces[1:]) if b[1] - a[3] > 1.6 * pitch]
            gaps.append((pieces[-1][3], height))
            with tempfile.TemporaryDirectory() as tmp:
                crops = {}
                for k, (top, bottom) in enumerate(gaps):
                    path = Path(tmp) / f"{k}.png"
                    im.crop((0, top, width, bottom)).save(path)
                    crops[str(path)] = top
                for path, found in run_vision(list(crops)).items():
                    for x0, y0, x1, y1, text in found:
                        pieces.append([x0, y0 + crops[path], x1, y1 + crops[path], text])
    return pieces


def vision_boxes(pdf):
    """The page's text lines as (x0, y0, x1, y1, text), in pixels; Vision's pieces of one line are joined."""
    f = BOXES / f"{pdf:03d}.txt"
    if not f.exists():
        f.write_text("".join(f"{x0}\t{y0}\t{x1}\t{y1}\t{t}\n" for x0, y0, x1, y1, t in read_page(pdf)),
                     encoding="utf-8")
    pieces = []
    for line in f.read_text(encoding="utf-8").splitlines():
        x0, y0, x1, y1, text = line.split("\t", 4)
        pieces.append([int(x0), int(y0), int(x1), int(y1), text])
    pieces.sort(key=lambda b: (b[1] + b[3]) / 2)
    lines = []
    for b in pieces:
        if lines and abs((lines[-1][1] + lines[-1][3]) / 2 - (b[1] + b[3]) / 2) < 0.4 * (b[3] - b[1]):
            last = lines[-1]
            parts = sorted([last, b], key=lambda x: x[0])
            lines[-1] = [min(last[0], b[0]), min(last[1], b[1]), max(last[2], b[2]), max(last[3], b[3]),
                         " ".join(x[4] for x in parts)]
        else:
            lines.append(b)
    return lines


def paragraphs(pdf):
    """[(line pitch per 1,000 of the text width, or None for a one-line paragraph, text)]"""
    lines = [l for l in vision_boxes(pdf) if l[2] - l[0] > 0]
    if len(lines) < 3:
        return []
    lefts, rights = sorted(l[0] for l in lines), sorted(l[2] for l in lines)
    left, right = lefts[len(lefts) // 10], rights[len(rights) * 9 // 10]
    width = right - left
    centre = [(l[1] + l[3]) / 2 for l in lines]
    pitch = [b - a for a, b in zip(centre, centre[1:])]
    usual = statistics.median(pitch)
    pars, cur = [], [0]
    for i in range(1, len(lines)):
        indented = lines[i][0] - left > 0.03 * width
        if indented or pitch[i - 1] > 1.3 * usual or pitch[i - 1] > 1.25 * min(pitch[max(0, i - 3):i + 1]):
            pars.append(cur)
            cur = []
        cur.append(i)
    pars.append(cur)
    with Image.open(IMAGES / f"{pdf:03d}.png") as im:
        g = im.convert("L").crop((left, 0, right, im.height))
        ink = [255 - v for v in g.resize((1, g.height), Image.BOX).get_flattened_data()]
    out = []
    for p in pars:
        top, bottom = lines[p[0]][1], lines[p[-1]][3]
        d = ink_pitch(ink[top:bottom]) if len(p) > 1 else None
        out.append((d / width * 1000 if d else None, " ".join(lines[i][4] for i in p)))
    return out


def ink_pitch(profile, lags=range(60, 170)):
    """The line pitch of a stretch of lines, in pixels: the lag at which the darkness of the rows best repeats."""
    mean = sum(profile) / len(profile)
    x = [v - mean for v in profile]
    best, score = None, 0
    for lag in lags:
        if lag >= len(x) - 20:
            break
        c = sum(a * b for a, b in zip(x, x[lag:])) / (len(x) - lag)
        if c > score:
            best, score = lag, c
    return best


def main():
    if not TOOL.exists():
        TOOL.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["swiftc", "-O", "-o", str(TOOL), str(TOOL_SRC)], check=True)
    BOXES.mkdir(parents=True, exist_ok=True)
    pages = build_epub.load_pages(italics=False)
    body = sorted(p for p in build_epub.BODY_PAGES if p not in build_epub.INDEX_PAGES)
    with ThreadPoolExecutor(6) as ex:
        found = dict(zip(body, ex.map(paragraphs, body)))
    # a flat run of paragraphs through the book, so that short ones can follow their neighbours across pages
    flat = [(pdf, d, t) for pdf in body for d, t in found[pdf] if t.strip()]
    small = [d is not None and d < SMALL_BELOW for _, d, _ in flat]
    measured = [i for i, (_, d, _) in enumerate(flat) if d is not None]
    for a, b in zip(measured, measured[1:]):
        if small[a] and small[b]:
            for i in range(a + 1, b):
                small[i] = True
    rows = []
    for pdf in body:
        blocks = [t for kind, t in build_epub.blocks_of(pages.get(pdf, "")) if kind == "p"]
        if not blocks:
            continue
        scan_tok, scan_small = [], []
        for (p, _, t), s in zip(flat, small):
            if p == pdf:
                for w in WORD.findall(t):
                    scan_tok.append(w.lower())
                    scan_small.append(s)
        ocr, owner = [], []
        for k, b in enumerate(blocks):
            for w in WORD.findall(re.sub(r"<[^>]+>", " ", b)):
                ocr.append(w.lower())
                owner.append(k)
        flag = [None] * len(ocr)
        for op, i1, i2, j1, j2 in SequenceMatcher(None, ocr, scan_tok, autojunk=False).get_opcodes():
            if op == "equal" or (op == "replace" and i2 - i1 == j2 - j1):
                for k in range(i2 - i1):
                    flag[i1 + k] = scan_small[j1 + k]
        # words Vision misread take the size of the nearest word before them that it read (or after, at the top)
        known = [f for f in flag if f is not None]
        last = known[0] if known else False
        for i, f in enumerate(flag):
            flag[i] = last = last if f is None else f
        for k, b in enumerate(blocks):
            inside = [i for i, o in enumerate(owner) if o == k]
            share = sum(flag[i] for i in inside) / len(inside) if inside else 0
            if 0.2 < share < 0.8:
                print(f"  scan {pdf}: {share:.0%} small: {' '.join(b.split()[:8])}")
            if share > 0.6:
                rows.append((pdf, " ".join(re.sub(r"<[^>]+>", "", b).split()[:8])))
    rows = sorted(rows + [v for v in VERSE if v not in rows], key=lambda r: r[0])
    lines = ["# Small print", "",
             "Written by `scripts/find_small_print.py`: the paragraphs the book sets in smaller type (mostly long "
             "quotations), found by the spacing of their lines. The build sets them smaller. Delete a wrong row, or "
             "add a missed one.", "",
             f"{len(rows)} paragraphs.", "",
             "| scan page | paragraph begins |", "| --- | --- |"]
    lines += [f"| {p} | {b.replace('|', '/')} |" for p, b in rows]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(rows)} paragraphs")


if __name__ == "__main__":
    main()
