#!/usr/bin/env python3
"""Measure how much each word on each page of the scan leans, to find the italics the OCR lost.

    python3 scripts/read_slant.py            # every page
    python3 scripts/read_slant.py 120 140    # some pages

Apple Vision finds each word's box on the full-resolution page image (scripts/tools/vision_words.swift, compiled on
first use). The word is then un-sheared by italic angles: italic letters lean about 12°, so un-shearing makes their
strokes stand straighter and the column profile of the ink sharper. The score is the best sharpness un-sheared over
the sharpness as printed: about 0.9 for upright type, over 1.1 for italic.

Writes proofreading/readings/slant/NNN.txt: one line per word, "score<TAB>line<TAB>word". find_italics.py turns these
into the list of italic phrases the build uses. Needs the page images (render_pages.py renders any that are missing),
macOS with Xcode's command-line tools, and Pillow.
"""
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from render_pages import page_count, page_image  # noqa: E402

HELPER_SRC = ROOT / "scripts" / "tools" / "vision_words.swift"
OUT = ROOT / "proofreading" / "readings" / "slant"
SHEARS = (0.15, 0.2, 0.25, 0.3)


def column_sharpness(img):
    cols = list(img.resize((img.width, 1), Image.BOX).get_flattened_data())
    s = sum(cols)
    return sum(v * v for v in cols) / (s * s) * len(cols) if s else 0


def slant_score(page, box):
    x0, y0, x1, y1 = box
    word = page.crop((x0 - 4, y0, x1 + 4, y1)).point(lambda v: 255 if v < 128 else 0)
    w, h = word.size
    if h < 10 or w < 10:
        return None
    base = Image.new("L", (w + 2 * h, h), 0)
    base.paste(word, (h, 0))
    upright = column_sharpness(base)
    if not upright:
        return None
    leaning = max(column_sharpness(base.transform(base.size, Image.AFFINE, (1, -a, a * h / 2, 0, 1, 0),
                                                  resample=Image.NEAREST)) for a in SHEARS)
    return leaning / upright


def read_page(exe, pdf):
    page = page_image(pdf)
    rows = subprocess.run([str(exe), page.filename], capture_output=True, text=True, check=True).stdout.splitlines()
    page = page.convert("L")
    out = []
    for r in rows[1:]:
        line, x0, y0, x1, y1, word = r.split("\t", 5)
        sc = slant_score(page, (int(x0), int(y0), int(x1), int(y1)))
        out.append(f"{sc:.2f}\t{line}\t{word}" if sc else f"-\t{line}\t{word}")
    (OUT / f"{pdf:03d}.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    return len(out)


def main():
    args = [int(a) for a in sys.argv[1:]]
    OUT.mkdir(parents=True, exist_ok=True)
    first, last = (args + [1, page_count()])[:2] if len(args) != 1 else (args[0], args[0])
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "vision_words"
        subprocess.run(["swiftc", "-O", str(HELPER_SRC), "-o", str(exe)], check=True, capture_output=True)
        with ThreadPoolExecutor(6) as pool:
            for pdf, n in zip(range(first, last + 1), pool.map(lambda p: read_page(exe, p), range(first, last + 1))):
                print(f"scan page {pdf}: {n} words", flush=True)


if __name__ == "__main__":
    main()
