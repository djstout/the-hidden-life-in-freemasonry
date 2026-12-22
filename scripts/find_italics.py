#!/usr/bin/env python3
"""Find the book's italics from the slant of each word on the scan, and write proofreading/italics.md.

    python3 scripts/find_italics.py

The OCR has no italics. read_slant.py scores every word on the scan by how much it leans (proofreading/readings/
slant/). Here a word counts as italic when it scores high, or fairly high next to another italic word; runs of italic
words become phrases. Each phrase is then found in the OCR text of its page (after the PROOFREADING fixes), by
aligning the scan's words with the OCR's, and written to proofreading/italics.md as

    | scan page | occurrence | phrase |

The build sets each listed phrase in italics: the occurrence-th time that text appears on that page. The list is
generated, but it is also a proofreading file: mark a wrong row `drop` in its last column, and add a missed one
marked `keep`. A rerun remembers both; the build skips `drop` rows. Words the OCR has in capitals are never italic:
they are the run-in headings, in small capitals, which lean a little too.
"""
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_epub  # noqa: E402

SLANT = ROOT / "proofreading" / "readings" / "slant"
OUT = ROOT / "proofreading" / "italics.md"

# The scores of words of five letters or more fall in two groups, upright around 0.9 and italic around 1.1, with the
# valley between at 1.04–1.06, as in Tertium Organum.
HIGH = 1.06        # italic on its own (words of three letters or more)
LOW = 1.02         # italic next to an italic word in the same sentence
WORD = re.compile(r"[A-Za-z0-9]+")


def read_slant(pdf):
    """[(score or None, line, word)] in reading order."""
    f = SLANT / f"{pdf:03d}.txt"
    if not f.exists():
        return []
    out = []
    for row in filter(None, f.read_text(encoding="utf-8").splitlines()):   # blank pages have no rows
        sc, line, word = row.split("\t", 2)
        out.append((None if sc == "-" else float(sc), int(line), word))
    return out


def usual_scores():
    """The median score of each word that occurs at least 20 times: its upright score. Most words score about 0.9
    upright, but some lean as printed ("very", with its diagonals, scores 1.06)."""
    scores = {}
    for f in SLANT.glob("*.txt"):
        for sc, _, w in read_slant(int(f.stem)):
            if sc is not None:
                scores.setdefault(re.sub(r"\W", "", w).lower(), []).append(sc)
    return {w: sorted(v)[len(v) // 2] for w, v in scores.items() if len(v) >= 20}


USUAL = {}
MARGIN = 0.12      # a word with a usual score of its own must beat it by this much


def threshold(word, base):
    usual = USUAL.get(re.sub(r"\W", "", word).lower())
    return max(base, usual + MARGIN) if usual else base


def italic_flags(words):
    """Which words are italic: high scorers, then spread to fairly high neighbours until nothing changes."""
    n = len(words)
    letters = [len(re.sub(r"[^A-Za-z]", "", w)) for _, _, w in words]
    flag = [sc is not None and sc >= threshold(w, HIGH) and letters[i] >= 3 for i, (sc, _, w) in enumerate(words)]
    changed = True
    while changed:
        changed = False
        for i in range(n):
            sc = words[i][0]
            if flag[i] or sc is None or sc < threshold(words[i][2], LOW) or not letters[i]:
                continue
            ends = lambda k: re.search(r"[.?!:;]\W*$", words[k][2])   # a sentence (or clause) ends after word k
            if (i > 0 and flag[i - 1] and not ends(i - 1)) or (i + 1 < n and flag[i + 1] and not ends(i)):
                flag[i] = changed = True
    # a single short italic word on its own is more often noise than emphasis
    for i in range(n):
        if flag[i] and letters[i] < 4 and not ((i > 0 and flag[i - 1]) or (i + 1 < n and flag[i + 1])):
            if words[i][0] < 1.2:
                flag[i] = False
    return flag


def marked_rows(mark):
    """Rows marked by hand: `keep` (added, or checked) and `drop` (wrong), remembered by a rerun."""
    if not OUT.exists():
        return []
    return [(int(p), int(n), ph) for p, n, ph in
            re.findall(rf"^\| (\d+) \| (\d+) \| (.+?) \| {mark} \|$", OUT.read_text(encoding="utf-8"), re.M)]


def main():
    USUAL.update(usual_scores())
    pages = build_epub.load_pages(italics=False)
    rows, paras = [], []
    unplaced = 0
    for pdf in sorted(pages):
        # the Foreword, the Preface and the chapters; the index's italics are in index-corrections.md, and the
        # faded pages' in the build's FADED_PAGES
        if pdf not in build_epub.BODY_PAGES or pdf in build_epub.FADED_PAGES:
            continue
        words = read_slant(pdf)
        if not words:
            continue
        flags = italic_flags(words)
        # the scan's words, split at hyphens like the OCR's tokens, each remembering its italic flag
        scan_tok, scan_it = [], []
        for (sc, line, w), f in zip(words, flags):
            for t in WORD.findall(w):
                scan_tok.append(t.lower())
                scan_it.append(f)
        text = full = pages[pdf]
        words_in = [m for m in WORD.finditer(text) if not re.search(r"</?$", text[:m.start()])]   # not the tags' "i"
        ocr = [(m.group().lower(), m.start(), m.end()) for m in words_in]
        caps = [len(m.group()) > 1 and m.group().isupper() for m in words_in]
        it = [False] * len(ocr)
        sm = SequenceMatcher(None, [t for t, _, _ in ocr], scan_tok, autojunk=False)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal" or (op == "replace" and i2 - i1 == j2 - j1):
                for k in range(i2 - i1):
                    it[i1 + k] = scan_it[j1 + k] and not caps[i1 + k]   # small capitals lean too, a little
        # paragraphs set wholly in italic (quotations, and the chapter summaries, which the build sets in italics anyway)
        for m in re.finditer(r"[^\n](?:.|\n(?!\n))*", text):
            inside = [i for i, (_, a, b) in enumerate(ocr) if m.start() <= a and b <= m.end()]
            if len(inside) >= 8 and sum(it[i] for i in inside) >= 0.85 * len(inside) and "<" not in m.group() and not m.group().startswith("#"):
                paras.append((pdf, " ".join(m.group().split()[:8])))
                for i in inside:
                    it[i] = False
        # runs of italic OCR tokens, never across a paragraph break
        k = 0
        while k < len(ocr):
            if not it[k]:
                k += 1
                continue
            j = k
            while j + 1 < len(ocr) and it[j + 1] and "\n\n" not in text[ocr[j][2]:ocr[j + 1][1]]:
                j += 1
            start, end = ocr[k][1], ocr[j][2]
            while start > 0 and re.match(r"\w", text[start - 1]):      # whole words: "Sharîra", not "Shar"
                start -= 1
            while end < len(text) and re.match(r"\w", text[end]):
                end += 1
            phrase = text[start:end]
            inside = text[:start].count("<i>") > text[:start].count("</i>")   # already italic (a checked note)
            if inside:
                pass
            elif "<" in phrase or ">" in phrase or "\n\n" in phrase:
                unplaced += 1
                print(f"  skipped on scan page {pdf}: {phrase!r}")
            else:
                rows.append((pdf, len(re.findall(r"(?<!\w)" + r"\s+".join(map(re.escape, phrase.split())) + r"(?!\w)",
                                                 full[:start])) + 1, phrase.replace("\n", " ")))
            k = j + 1
    keep, drop = marked_rows("keep"), marked_rows("drop")
    rows = sorted((set(rows) | set(keep) | set(drop)))
    keepset, dropset = set(keep), set(drop)
    lines = ["# Italics", "",
             "Written by `scripts/find_italics.py` from the slant of each word on the scan (`scripts/read_slant.py`). "
             "The build sets each phrase in italics: the given occurrence of that text on that scan page. Mark a "
             "wrong row `drop` in the last column, and add a missed one marked `keep`: a rerun remembers both.", "",
             f"{len(rows)} phrases.", "",
             "## Phrases", "", "| scan page | occurrence | phrase | |", "| --- | --- | --- | --- |"]
    for p, n, ph in rows:
        mark = "keep" if (p, n, ph) in keepset else "drop" if (p, n, ph) in dropset else ""
        lines.append(f"| {p} | {n} | {ph} | {mark} |".replace(" |  |", " | |"))
    lines += ["", "## Whole paragraphs", "",
              "Paragraphs set wholly in italic, by the words they begin with.", "",
              "| scan page | paragraph begins |", "| --- | --- |"]
    lines += [f"| {p} | {b} |" for p, b in paras]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(rows)} italic phrases and {len(paras)} paragraphs ({unplaced} runs crossing markup skipped)")


if __name__ == "__main__":
    main()
