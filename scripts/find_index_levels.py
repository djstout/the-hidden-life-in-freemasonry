#!/usr/bin/env python3
"""Find the index's sub-entries by their indentation, for build_epub.py.

    python3 scripts/find_index_levels.py

The OCR gives the index line by line but not its indentation, and many sub-entries begin with a capital
("Ritual, Co-Masonic, drafting of 115 / Co-Masonic, quoted … / English Craft …"). Apple Vision's line boxes on the
index pages (scan 397–410) give where each line starts: in each column a main entry starts at the column's margin,
the turnover of a long entry about 40 px in, and a sub-entry about 130 px in (at 600 dpi). Lines that start only
with page numbers are skipped.

Writes proofreading/index-subentries.md: one line per sub-entry, "scan page | text as Vision read it". Check it
against the page and correct the text where Vision misread its first words: the build matches an OCR line to it by
its first letters.
Needs the page images and the vision_boxes helper (scripts/tools/vision_boxes.swift, compiled into build/tools).
"""
import re
import subprocess
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from render_pages import page_image  # noqa: E402

PAGES = range(397, 411)
OUT = ROOT / "proofreading" / "index-subentries.md"
TOOL = ROOT / "build" / "tools" / "vision_boxes"
SUB = 90          # px in from the margin: more than a turnover, less than a sub-entry


def ink_lines(col):
    """The printed lines of a column, from its ink: (top, bottom, x of the first ink)."""
    g = col.convert("L").point(lambda v: 255 if v < 128 else 0)
    rows = [g.crop((0, y, g.width, y + 1)).getbbox() for y in range(g.height)]
    lines, top = [], None
    for y, box in enumerate(rows + [None]):
        if box and top is None:
            top = y
        elif not box and top is not None:
            if y - top > 25:                     # a line of type, not a speck
                lines.append((top, y))
            top = None
    if len(lines) < 3:
        return []
    # lines whose descenders touch the next line's capitals come as one band: split a band taller than a line
    # into lines at the column's line pitch
    pitch = sorted(b[0] - a[0] for a, b in zip(lines, lines[1:]))[len(lines) // 2]
    out = []
    for top, bottom in lines:
        n = max(1, round((bottom - top) / pitch))
        for k in range(n):
            t, b = top + (bottom - top) * k // n, top + (bottom - top) * (k + 1) // n
            out.append((t, b, min(r[0] for r in rows[t:b] if r)))
    return out


def indented_lines(pdf, tmp):
    """The lines of an index page set in from their column's margin by more than SUB, cropped for Vision."""
    im = page_image(pdf).convert("L")
    split = int(im.width * 0.47)                  # the gutter is a little left of the middle
    found = []
    for c, box in enumerate(((0, 0, split, im.height), (split, 0, im.width, im.height))):
        col = im.crop(box)
        lines = ink_lines(col)
        if not lines:
            continue
        margin = sorted(x for _, _, x in lines)[len(lines) // 10]   # robust against a stray line further left
        for top, bottom, x in lines:
            if x - margin > SUB:
                path = Path(tmp) / f"{pdf}-{c}-{top}.png"
                col.crop((0, max(0, top - 10), col.width, bottom + 10)).save(path)
                found.append((pdf, path))
    return found


def read_lines(paths):
    """Vision's reading of each cropped line."""
    if not TOOL.exists():
        TOOL.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["swiftc", "-O", "-o", TOOL, ROOT / "scripts" / "tools" / "vision_boxes.swift"], check=True)
    out = subprocess.run([TOOL, *paths], capture_output=True, text=True, check=True).stdout
    text, current = {}, None
    for row in out.splitlines():
        if row.startswith("== "):
            current = row[3:].rsplit(" ", 2)[0]
            text[current] = []
        elif current:
            x0, _, _, _, t = row.split("\t", 4)
            text[current].append((float(x0), t.strip()))
    return {p: " ".join(t for _, t in sorted(v)) for p, v in text.items()}


def main():
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        found = [f for pdf in PAGES for f in indented_lines(pdf, tmp)]
        read = read_lines([str(p) for _, p in found])
    for pdf, path in found:
        t = read.get(str(path), "").strip()
        # skip the page numbers carried to a line of their own, and the running head
        if t[:1].isalpha() or t[:1] in "“\"‘'":
            if not re.fullmatch(r"INDEX|PA[A-Z]{2}|THE HIDDEN LIFE.*", t.upper()):
                rows.append(f"{pdf} | {t}")
    OUT.write_text("# Index sub-entries, by indentation (scan page | text)\n\n" + "\n".join(rows) + "\n")
    print(f"{len(rows)} sub-entries in {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
