#!/usr/bin/env python3
"""Compare the edition with two independent readings of the scan, word by word, and write proofreading/worklist.md.

    python3 scripts/find_ocr_errors.py

The edition's text comes from the built EPUB, so the worklist checks what readers get, after the build's own
changes. The readings are Google's OCR (the scan's text layer) and Apple Vision (proofreading/readings/, made by
read_scan.py). Each printed page of the edition is aligned with each reading; a word is listed when

  - both readings agree with each other and not with the edition ("Both readings disagree"), or
  - both readings have words at the same place that the edition lacks ("Missing from the edition"), or
  - neither reading has the edition's word ("Only in the edition").

Two OCRs rarely make the same mistake, so the first two kinds are usually the edition's mistakes. Settled cases go
into proofreading/book-errors.md as "Reading:" rows, with the page and the word, and are not listed again.
"""
import html
import unicodedata
import re
import sys
import zipfile
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_epub import BODY_PAGES as BOOK_PAGES, CHAPTERS, FADED_PAGES, FOREWORD_PAGES, PREFACE_PAGES, INDEX_PAGES, page_label  # noqa: E402

HEAD_WORDS = ["THE", "HIDDEN", "LIFE", "IN", "FREEMASONRY"]
CHAPTER_PAGES = {pdf: name for _, name, pdf, _ in CHAPTERS}
CHAPTER_PAGES.update({FOREWORD_PAGES[0]: "Foreword", PREFACE_PAGES[0]: "Author's Preface"})
FIGURE_WORDS = {"fig", "north", "south", "east", "west"}     # captions and the compass points in figures

EPUB = ROOT / "build" / "The Hidden Life in Freemasonry.epub"
READINGS = ROOT / "proofreading" / "readings"
OUT = ROOT / "proofreading" / "worklist.md"
SETTLED = ROOT / "proofreading" / "book-errors.md"


def norm_word(w):
    w = w.lower().replace("’", "'").replace("‘", "'")
    w = re.sub(r"^'+|'+$", "", w)
    return w


def tokens(text):
    """Words, case and punctuation ignored. Hyphens are dropped, so "enor-/mous" and "sought-for" compare equal
    whichever way a line end split them."""
    text = text.replace("′", "'").replace("″", "''")
    text = re.sub(r"-\s*\n\s*", "", text)          # line-end hyphens in the readings
    text = re.sub(r"(?<=\w)-(?=\w)", "", text)
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))     # Brahmā
    text = text.replace("æ", "ae").replace("Æ", "Ae").replace("œ", "oe").replace("Œ", "Oe")      # anæsthesia
    return [norm_word(w) for w in re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)*", text) if norm_word(w)]


# ---------------------------------------------------------------------------------------------------------------
# The edition, page by page
# ---------------------------------------------------------------------------------------------------------------

# words the second edition added inside a paragraph; where it rewrote, the first edition's words are kept with them
ADDED_SPAN = re.compile(r'<span class="added"(?: data-first-edition="([^"]*)")?>'
                        r'((?:<span class="pb"[^>]*></span>|[^<]|<(?!/?span\b)[^>]*>)*)</span>')


def edition_pages(second_edition=False):
    """The edition's text by printed page. The second edition's additions are left out, unless `second_edition`:
    then they are kept, and its chapter IX, which has no page of the first edition, goes with the page before it."""
    z = zipfile.ZipFile(EPUB)
    opf = z.read("OEBPS/package.opf").decode()
    items = dict(re.findall(r'<item id="([^"]+)" href="([^"]+)"', opf))
    spine = [items[i] for i in re.findall(r'<itemref idref="([^"]+)"', opf)]
    pages, foot = defaultdict(str), defaultdict(str)
    last = None
    for f in spine:
        x = z.read(f"OEBPS/{f}").decode()
        if f == "additions.xhtml" or (not second_edition and "Added in the second edition" in x):
            continue
        if not second_edition:
            x = re.sub(r'<aside class="footnote"[^>]*><p class="added">.*?</aside>', "", x, flags=re.S)
            x = re.sub(r'<p class="[^"]*\badded\b[^"]*">.*?</p>', "", x, flags=re.S)
            x = re.sub(r'<div class="signature added">.*?</div>', "", x, flags=re.S)
            x = ADDED_SPAN.sub(lambda m: " " + (m.group(1) or "") + " "
                               + "".join(re.findall(r'<span class="pb"[^>]*></span>', m.group(2))), x)
        x = re.sub(r'<div class="chapter-header">.*?</div>', "", x, flags=re.S)
        x = re.sub(r'<p class="(readers-note|az-bar)[^"]*">.*?</p>', "", x, flags=re.S)
        x = re.sub(r'<div class="plate".*?</div>', "", x, flags=re.S)          # printed on the plate's own leaf
        x = re.sub(r'<div class="figure added-figure".*?</div>', "", x, flags=re.S)   # the second edition's figure
        x = re.sub(r'<div class="table-wrap">.*?</div>', "", x, flags=re.S)    # the tables: checked by hand (TABLES)
        x = re.sub(r'<h2 class="idx-letter"[^>]*>(<span class="pb"[^>]*></span>)*[^<]*</h2>',
                   lambda m: m.group(1) or "", x)
        # footnotes go back to the page they are printed on
        notes = re.findall(r'<aside class="footnote".*?</aside>', x, flags=re.S)
        x = re.sub(r'<section class="footnotes".*?</section>', "", x, flags=re.S)
        for n in notes:
            m = re.search(r'\(p\. ([^)]+?)(?:, second edition)?\)</span>', n)
            foot[m.group(1)] += "\n" + re.sub(r"<[^>]+>", " ", n.replace(m.group(0), ""))
        x = re.sub(r'<a class="fn-ref"[^>]*>[^<]*</a>', "", x)
        x = x[x.find("<body"):]
        parts = re.split(r'<span class="pb" id="p([^"]+)"[^>]*></span>', x)
        if second_edition and len(parts) == 1 and last:
            pages[last] += "\n" + html.unescape(re.sub(r"<[^>]+>", " ", parts[0]))
        for k in range(1, len(parts), 2):
            last = parts[k]
            pages[parts[k]] += "\n" + html.unescape(re.sub(r"<[^>]+>", " ", parts[k + 1]))
    for label, t in foot.items():                     # footnotes are printed at the foot of the page
        pages[label] += "\n" + html.unescape(t)
    return pages


# ---------------------------------------------------------------------------------------------------------------
# The readings
# ---------------------------------------------------------------------------------------------------------------



def is_number(w):
    return bool(re.fullmatch(r"[\d\]IlOSo]{1,3}\.?|[ivxl]{1,5}\.?", w))


def head_word(w):
    return max(SequenceMatcher(None, w.upper(), h).ratio() for h in HEAD_WORDS) > 0.6


def strip_head(lines, pdf):
    """Drop the running head. A left-hand page has its number and then THE HIDDEN LIFE IN FREEMASONRY (Google
    gives the head a word to a line); a right-hand page has the chapter's title and then its number. A chapter's
    first page has its number and title instead, in capitals."""
    top = []                                          # the lines at the top without a lowercase word
    for l in lines[:8]:
        if re.search(r"[a-z]{2}", l) and not is_number(l.strip()):
            break
        top.append(l)
    if pdf in CHAPTER_PAGES:                          # the chapter's number and title, not a heading under them
        title = CHAPTER_PAGES[pdf].upper().split()
        k = 0
        while k < len(top) and (top[k].startswith("CHAPTER") or not re.search("[A-Za-z]", top[k]) or all(
                max(SequenceMatcher(None, w, t).ratio() for t in title) > 0.6 for w in top[k].split())):
            k += 1
        return lines[k:]
    label = page_label(pdf) or ""
    words, k = [], 0
    if label.isdigit() and int(label) % 2 == 0 or label in ("vi", "viii", "x", "xii", "xiv"):
        for k, l in enumerate(top, 1):
            words += l.split()
            if not all(is_number(w) or head_word(w) for w in l.split()) or len(words) >= 6:
                k -= not all(is_number(w) or head_word(w) for w in l.split())
                break
        return lines[k:]
    for k, l in enumerate(top, 1):
        if l.split() and is_number(l.split()[-1]):
            return lines[k:]
    return lines[1:] if top else lines


def reading(kind, pdf):
    f = READINGS / kind / f"{pdf:03d}.txt"
    if not f.exists():
        return ""
    lines = strip_head([l for l in f.read_text(encoding="utf-8").splitlines() if l.strip()], pdf)
    if lines and re.fullmatch(r"\s*[\d\]IlO]{1,3}\s*", lines[-1]):
        lines = lines[:-1]                            # the page number at the foot of a chapter's first page
    return "\n".join(lines)


def align(ed, rd):
    """For each edition word: the reading's word at that place, or "" if the reading has none there. Also the words the reading has before each edition word that the edition lacks."""
    mapped = [None] * len(ed)
    inserted = defaultdict(list)
    for op, i1, i2, j1, j2 in SequenceMatcher(None, ed, rd, autojunk=False).get_opcodes():
        if op == "equal" or (op == "replace" and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                mapped[i1 + k] = rd[j1 + k]
        elif op == "replace" and "".join(ed[i1:i2]) == "".join(rd[j1:j2]):
            for k in range(i1, i2):                   # the same letters, split differently ("live—a" read "live-a")
                mapped[k] = ed[k]
        elif op == "delete" or op == "replace":
            # a stretch with more or fewer words than the reading has: not found there, and the reading's words
            # missing (a line read twice or dropped shows up only this way)
            for k in range(i1, i2):
                mapped[k] = ""
            inserted[i1] += rd[j1:j2] if op == "replace" else []
        elif op == "insert":
            inserted[i1] += rd[j1:j2]
    return mapped, inserted


# ---------------------------------------------------------------------------------------------------------------

def settled():
    """(page, word) pairs already checked: "Reading: word, p. N" rows in book-errors.md."""
    out = set()
    if SETTLED.exists():
        for word, page in re.findall(r"Reading: `?([^`,|]+?)`?, p\. ([0-9ivx]+)", SETTLED.read_text(encoding="utf-8")):
            out.add((page, norm_word(word.strip())))
    return out


OLDSTYLE = str.maketrans("ilo", "110")

# Footnotes that run on to the foot of the next page. The edition gives each note whole, on the page its marker is on,
# so the end of the note is "only in the edition" there and "missing" from the next page: long runs on these pages
# are not listed.
CONTINUED = set()
# Tables, which the readings take column by column; checked by hand against the scan.
TABLES = {102, 218, 236, 348, 349}
# The faded pages are set from the 1928 text read against the scan by hand: the readings of them are garbled.
BODY_PAGES = sorted(p for p in BOOK_PAGES if p not in FADED_PAGES and p not in INDEX_PAGES)


def context(ed, i, n=5):
    return " ".join(ed[max(0, i - n):i]) + " **" + " ".join(ed[i:i + 1]) + "** " + " ".join(ed[i + 1:i + 1 + n])


def main():
    if not EPUB.exists():
        sys.exit("Build the EPUB first: python3 scripts/build_epub.py")
    pages = edition_pages()
    done = settled()
    disagree, missing, only = [], [], []
    for pdf in BODY_PAGES:      # the title pages and the contents are rebuilt
        label = page_label(pdf)
        if label not in pages:
            continue
        ed = tokens(pages[label])
        a, b = tokens(reading("google", pdf)), tokens(reading("vision", pdf))
        if not ed or not a or not b:
            continue
        ma, ia = align(ed, a)
        mb, ib = align(ed, b)
        where = f"p. {label} (scan {pdf})"
        run = [0] * len(ed)                               # length of the run of words neither reading has
        for i in range(len(ed)):
            if ma[i] == "" and mb[i] == "":
                run[i] = run[i - 1] + 1 if i else 1
        for i in range(len(ed) - 2, -1, -1):
            if run[i] and run[i + 1]:
                run[i] = run[i + 1]
        for i, w in enumerate(ed):
            x, y = ma[i], mb[i]
            if (pdf in CONTINUED and run[i] >= 8) or pdf in TABLES:
                continue
            if (label, w) in done:
                continue
            if w.isdigit() and x and x.translate(OLDSTYLE) == w:
                continue                                  # the readings take old-style figures for letters (i2, ioi)
            if x and y and x == y and x != w and not (x.startswith(w) and re.fullmatch(r"[0-9il]+", x[len(w):])):
                disagree.append((where, w, x, context(ed, i)))
            elif x == "" and y == "" and not w.isdigit() and w != "fig":    # captions: the readings garble "FIG."
                only.append((where, w, context(ed, i)))
        for i in sorted(set(ia) & set(ib)):
            common = [w for w in ia[i] if w in ib[i] and not re.fullmatch(r"[0-9il]+|[a-z]", w)   # single letters: labels in a figure
                      and w not in FIGURE_WORDS]
            if (pdf - 1 in CONTINUED and len(common) >= 8) or pdf in TABLES:
                continue
            if common and not all((label, w) in done for w in common):
                missing.append((where, " ".join(common), context(ed, i) if i < len(ed) else "(end of page)"))

    lines = ["# Proofreading worklist", "",
             "Written by `scripts/find_ocr_errors.py`: the edition compared word by word with two other readings of "
             "the scan (Google's OCR and Apple Vision). Check each against the scan. Fix the edition's "
             "mistakes in `PROOFREADING` in `scripts/build_epub.py`; record a reading that is right as printed in "
             "`proofreading/book-errors.md` as `Reading: word, p. N`.", "",
             f"- Both readings disagree with the edition: **{len(disagree)}**",
             f"- Missing from the edition: **{len(missing)}**",
             f"- Only in the edition: **{len(only)}**", ""]
    lines += [f"## Both readings disagree with the edition ({len(disagree)})", ""]
    lines += [f"- {p}: edition `{w}`, readings `{x}` — {c}" for p, w, x, c in disagree] or ["_None._"]
    lines += ["", f"## Missing from the edition ({len(missing)})", ""]
    lines += [f"- {p}: readings have `{w}` before — {c}" for p, w, c in missing] or ["_None._"]
    lines += ["", f"## Only in the edition ({len(only)})", ""]
    lines += [f"- {p}: `{w}` — {c}" for p, w, c in only] or ["_None._"]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(disagree)} disagreements, {len(missing)} missing, {len(only)} only in the edition")


if __name__ == "__main__":
    main()
