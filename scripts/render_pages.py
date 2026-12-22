#!/usr/bin/env python3
"""Render the scan's pages at full resolution, for the readings and the crops.

    python3 scripts/render_pages.py            # every page that has no image yet
    python3 scripts/render_pages.py 8 33-35    # these scan pages (again)

The scan PDF holds each page as a 1-bit text layer at about 600 dpi, with greyscale and colour patches for the
figures and plates. This renders each at 600 dpi into original/…page images/NNN.png (not committed: rebuild them
from the scan), in greyscale unless the page has colour in it. Needs pdftoppm (brew install poppler) and Pillow.
"""
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
SCAN = ROOT / "original" / "The Hidden Life in Freemasonry (1926) - scan.pdf"
IMAGES = ROOT / "original" / "The Hidden Life in Freemasonry (1926) - page images"
DPI = 600


def page_count():
    info = subprocess.run(["pdfinfo", str(SCAN)], capture_output=True, text=True, check=True).stdout
    return int(next(l.split()[-1] for l in info.splitlines() if l.startswith("Pages:")))


def page_image(pdf):
    """Scan page `pdf` (counted from 1) as a Pillow image, rendering it first if need be."""
    f = IMAGES / f"{pdf:03d}.png"
    if not f.exists():
        render(pdf)
    return Image.open(f)


def has_colour(im):
    small = im.convert("RGB").resize((im.width // 8, im.height // 8))
    r, g, b = small.split()
    spread = max(ImageChops.difference(r, g).getextrema()[1], ImageChops.difference(g, b).getextrema()[1],
                 ImageChops.difference(r, b).getextrema()[1])
    return spread > 40


def render(pdf):
    IMAGES.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        stem = Path(tmp) / "p"
        subprocess.run(["pdftoppm", "-r", str(DPI), "-png", "-singlefile", "-f", str(pdf), "-l", str(pdf),
                        str(SCAN), str(stem)], check=True)
        im = Image.open(f"{stem}.png")
        im = im.convert("RGB") if has_colour(im) else im.convert("L")
        im.save(IMAGES / f"{pdf:03d}.png", optimize=False)
        return pdf, im.mode


def main():
    last = page_count()
    if sys.argv[1:]:
        pages = []
        for a in sys.argv[1:]:
            lo, _, hi = a.partition("-")
            pages += range(int(lo), int(hi or lo) + 1)
    else:
        pages = [p for p in range(1, last + 1) if not (IMAGES / f"{p:03d}.png").exists()]
    colour = []
    with ThreadPoolExecutor(8) as ex:
        for n, (pdf, mode) in enumerate(ex.map(render, pages), 1):
            if mode == "RGB":
                colour.append(pdf)
            if n % 50 == 0 or n == len(pages):
                print(f"{n}/{len(pages)} pages", flush=True)
    if colour:
        print("in colour:", " ".join(map(str, sorted(colour))))


if __name__ == "__main__":
    main()
