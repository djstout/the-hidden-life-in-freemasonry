#!/usr/bin/env python3
"""Recover the footnotes the OCR left out, and write proofreading/footnotes.md.

    python3 scripts/find_footnotes.py

The ScanRead.AI OCR keeps only some of the book's footnotes (as blocks starting `$ ^{1} $`) and only some of the
markers in the text. The book numbers its notes 1, 2, 3 … on each page and sets them below the text, smaller.

The retyped text in original/ (from the 1928 second edition) gives every note in brackets straight after its marker:
"… forming an altar* (*Churchward, The Arcana of Freemasonry, p. 43.) upon which …". That list says which notes
there are and where their markers go. Each note is placed on its scan page by the words before its marker; the notes
the OCR already has are left out; the others are read from the foot of the page in Apple Vision's reading (the 1926
wording), with the retyped text's wording beside it. Where the OCR has no marker, `after` gives the words the marker
follows.

This only finds candidates (proofreading/readings/footnote-candidates.md). The notes the build uses are in
proofreading/footnotes.md, each read off the scan; the markers the OCR lacks are added in PROOFREADING.
"""
import re
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OCR = ROOT / "original" / "The Hidden Life in Freemasonry (1926) - OCR.md"
RETYPED = ROOT / "original" / "The Hidden Life in Freemasonry - Internet Archive retyped text.txt"
READINGS = ROOT / "proofreading" / "readings"
OUT = ROOT / "proofreading" / "readings" / "footnote-candidates.md"   # the checked list is proofreading/footnotes.md
BODY = range(11, 397)            # the Foreword to the end of Chapter X, in scan pages
WORD = re.compile(r"[A-Za-z0-9]+")
NOTE_MARK = r"\$\s*\^\{(\d)\}\s*\$"
NOTE = re.compile(NOTE_MARK)    # a block of the OCR that starts with a marker is a note


def words(t):
    return [w.lower() for w in WORD.findall(t)]


def ocr_pages():
    raw = OCR.read_text(encoding="utf-8")
    return {int(n): b for n, b in re.findall(r"<!-- Page (\d+) -->\n(.*?)(?=<!-- Page |\Z)", raw, re.S)
            if int(n) in BODY}


def retyped_notes():
    """[(the words before the marker, the note)] in the order of the book."""
    t = re.sub(r"\s*\n\s*", " ", RETYPED.read_text(encoding="utf-8", errors="replace"))
    t = re.sub(r"\s\d{2,4}\.\s", " ", t)          # the retyping numbers its paragraphs: "381. The seven …"
    out = []
    for m in re.finditer(r"([^()]{0,80}?)(?:\*|\s515)\s*\((?:[*^†‡]|515)\s*(.{3,400}?)\)(?=[\s.,;:\"”’]|$)", t):
        out.append((m.group(1).strip(), m.group(2).strip()))
    return out


def find_anchor(pages, before, start):
    """The scan page and the offset in its text (from page `start` on) where the words `before` end."""
    key = words(before)[-5:]
    if not key:
        return None, None
    for pdf in [p for p in sorted(pages) if p >= start]:
        toks = [(m.group().lower(), m.end()) for m in WORD.finditer(pages[pdf])]
        for i in range(len(toks) - len(key) + 1):
            window = [w for w, _ in toks[i:i + len(key)]]
            if window[-1] == key[-1] and SequenceMatcher(None, window, key).ratio() >= 0.8:
                return pdf, toks[i + len(key) - 1][1]
    return None, None


def vision_note(pdf, note):
    """The lines of Vision's reading of the page that best match the note, joined."""
    f = READINGS / "vision" / f"{pdf:03d}.txt"
    lines = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
    target = words(note)
    best, best_t = 0.0, ""
    for i in range(len(lines)):
        t = ""
        for j in range(i, min(i + 6, len(lines))):
            s = lines[j].strip()
            t = t[:-1] + s if t.endswith("-") else (t + " " + s if t else s)
            r = SequenceMatcher(None, words(t), target).ratio()
            if r > best:
                best, best_t = r, t
    best_t = re.sub(r"^[\d¹²³⁴'‘’\"*?°•ª]{1,2}\s?", "", best_t).strip()
    return best_t if best >= 0.5 else ""


def existing_rows():
    if not OUT.exists():
        return []
    return [(int(p), int(n), a, t, r, m) for p, n, a, t, r, m in
            re.findall(r"^\| (\d+) \| (\d+) \| (.*?) \| (.*?) \| (.*?) \| (ok|) \|$", OUT.read_text(encoding="utf-8"),
                       re.M)]


def main():
    pages = ocr_pages()
    notes = retyped_notes()
    found, lost = [], []
    pdf = min(BODY)
    for before, note in notes:
        at, off = find_anchor(pages, before, pdf)
        if at is None:
            lost.append((before, note))
            continue
        pdf = at
        blocks = [b.strip() for b in re.split(r"\n\s*\n", pages[pdf])]
        ocr_notes = [b for b in blocks if NOTE.match(b)]
        has_note = any(SequenceMatcher(None, words(NOTE.sub("", b)), words(note)).ratio() > 0.6 for b in ocr_notes)
        has_marker = bool(re.match(r"\W{0,3}\$\s*\^\{\d\}\s*\$", pages[pdf][off:off + 12]))
        found.append((pdf, off, before, note, has_note, has_marker))
    keep = {(p, r): (n, a, t, r, m) for p, n, a, t, r, m in existing_rows() if m == "ok"}
    rows = []
    for pdf in sorted({f[0] for f in found}):
        here = sorted((f for f in found if f[0] == pdf), key=lambda f: f[1])
        for n, (_, off, before, note, has_note, has_marker) in enumerate(here, 1):
            if has_note and has_marker:
                continue                                          # the OCR has both
            retyped = note.replace("|", "/")
            if (pdf, retyped) in keep:
                rows.append((pdf, *keep[(pdf, retyped)]))
                continue
            text = "(in the OCR)" if has_note else vision_note(pdf, note)
            after = "" if has_marker else " ".join(before.split()[-4:])
            rows.append((pdf, n, after, text.replace("|", "/") or "?", retyped, ""))
    lines = ["# Footnotes", "",
             "Written by `scripts/find_footnotes.py`, then checked against the scan: the footnotes and markers the "
             "OCR left out. `note` is the note's number on its page; `after`, where the OCR has no marker, the words "
             "of the text that the marker follows; `text`, the note as printed (from Apple Vision's reading), or "
             "`(in the OCR)`; `retyped`, the 1928 retyping's wording, for comparison. Mark a row `ok` once checked "
             "against the scan: a rerun keeps it. Italics as `<i>…</i>`.", "",
             f"{len(notes)} notes in the retyped text; {len(found)} placed in the 1926 text; {len(rows)} rows.", "",
             "| scan page | note | after | text | retyped | |", "| --- | --- | --- | --- | --- | --- |"]
    lines += [f"| {p} | {n} | {a} | {t} | {r} | {m} |" for p, n, a, t, r, m in rows]
    if lost:
        lines += ["", "## Not placed in the 1926 text", "",
                  "Notes of the second edition's new chapter, or anchors the OCR misread: place by hand.", ""]
        lines += [f"- … {b[-60:]} — {n}" for b, n in lost]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(found)} notes placed, {len(rows)} rows, {len(lost)} not placed")


if __name__ == "__main__":
    main()
