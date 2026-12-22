#!/usr/bin/env python3
"""Make two independent readings of the 1926 scan, to check the main OCR against.

    python3 scripts/read_scan.py              # every page that has no reading yet
    python3 scripts/read_scan.py 12 120-130   # these scan pages (again)

For each scan page (= PDF page) it writes
    proofreading/readings/google/NNN.txt   Google's OCR of the page: the scan PDF's own invisible text layer
    proofreading/readings/vision/NNN.txt   Apple Vision's reading of the full-resolution page image

A word all three readings agree on is almost certainly what the page prints; where they differ, look at the scan.

The Google reading needs pdftotext (brew install poppler). The Vision reading needs the page images (rendered from
the scan by render_pages.py, not committed) and macOS with Xcode's command-line tools: the helper
scripts/tools/vision_ocr.swift is compiled on first use.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from render_pages import IMAGES, SCAN, page_count, render  # noqa: E402

OUT = ROOT / "proofreading" / "readings"
HELPER_SRC = ROOT / "scripts" / "tools" / "vision_ocr.swift"


def google_page(pdf):
    """The scan's text layer for one page, in reading order."""
    out = subprocess.run(["pdftotext", "-f", str(pdf), "-l", str(pdf), str(SCAN), "-"],
                         capture_output=True, text=True, check=True).stdout
    return "\n".join(l.rstrip() for l in out.replace("\f", "").splitlines() if l.strip()) + "\n"


def parse_pages(args, last):
    if not args:
        return list(range(1, last + 1))
    pages = []
    for a in args:
        lo, _, hi = a.partition("-")
        pages += range(int(lo), int(hi or lo) + 1)
    return pages


def main():
    pages = parse_pages(sys.argv[1:], page_count())
    redo = bool(sys.argv[1:])
    for kind in ("google", "vision"):
        (OUT / kind).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        exe = None
        todo = []
        for p in pages:
            out_g = OUT / "google" / f"{p:03d}.txt"
            if redo or not out_g.exists():
                out_g.write_text(google_page(p), encoding="utf-8")
            if redo or not (OUT / "vision" / f"{p:03d}.txt").exists():
                if not (IMAGES / f"{p:03d}.png").exists():
                    render(p)
                todo.append(p)
        # Vision reads many images per run: one call per batch of pages
        for k in range(0, len(todo), 20):
            batch = todo[k:k + 20]
            if exe is None:
                exe = Path(tmp) / "vision_ocr"
                subprocess.run(["swiftc", "-O", str(HELPER_SRC), "-o", str(exe)], check=True)
            out = subprocess.run([str(exe)] + [str(IMAGES / f"{p:03d}.png") for p in batch],
                                 capture_output=True, text=True, check=True).stdout
            chunks = out.split("== ")[1:]
            assert len(chunks) == len(batch), (batch, len(chunks))
            for p, chunk in zip(batch, chunks):
                head, _, body = chunk.partition("\n")
                if "FAILED" in head:
                    sys.exit(f"Vision could not read scan page {p}")
                (OUT / "vision" / f"{p:03d}.txt").write_text(body.rstrip("\n") + "\n", encoding="utf-8")
            print(f"{min(k + 20, len(todo))}/{len(todo)} pages", flush=True)


if __name__ == "__main__":
    main()
