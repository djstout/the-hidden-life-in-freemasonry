#!/usr/bin/env python3
"""Compare the edition with the Internet Archive's retyped text, word by word, and write proofreading/retyped.md.

    python3 scripts/compare_retyped.py

The worklist (find_ocr_errors.py) lists a word when both of the scan's readings, Google's and Apple Vision's,
disagree with the edition. A misreading that the OCR shares with one of them ("Freemasoury") is not listed there.
The retyped text was typed by a person from the second edition (1928), so its mistakes are not an OCR's: where it
differs from the edition, and one of the readings has its word, the edition is probably wrong. Those are the
worklist part of this file, which must be cleared like the worklist: fix the edition in PROOFREADING, or record the
reading in proofreading/book-errors.md as `Retyped: word, p. N`.

The other differences are 1928 changes, slips in the retyped text, and spellings the edition keeps as printed. They
are listed below the worklist part for reading through, not for clearing. Figure captions and note numbers, which
the retyped text lacks, and the ritual's "l. . ." (left), which it types as "1", are not listed.
"""
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from find_ocr_errors import BODY_PAGES, align, edition_pages, page_label, reading, tokens, TABLES  # noqa: E402
from build_epub import FADED_PAGES  # noqa: E402

RETYPED = ROOT / "original" / "The Hidden Life in Freemasonry - Internet Archive retyped text.txt"
OUT = ROOT / "proofreading" / "retyped.md"
SETTLED = ROOT / "proofreading" / "book-errors.md"
LONG = 12          # a run longer than this is a passage the 1928 edition added, dropped or rewrote


def retyped_tokens():
    text = RETYPED.read_text(encoding="utf-8")
    text = re.sub(r"(?m)^\s*\d+\.\s*$", "", text)         # a paragraph's number on a line of its own
    text = re.sub(r"(?m)^\s*\d+\.\s+(?=\S)", "", text)    # or at the start of its first line
    return tokens(text)


def settled():
    out = set()
    if SETTLED.exists():
        for word, page in re.findall(r"Retyped: `?([^`,|]+?)`?, p\. ([0-9ivx]+)", SETTLED.read_text(encoding="utf-8")):
            out.add((page, " ".join(tokens(word))))
    return out


def main():
    pages = edition_pages(second_edition=True)          # the additions too: they are proofread against it
    first = edition_pages()                              # and without them, to know which words they are
    ed, where, ga, vi, is_new = [], [], [], [], []           # the edition's words, their page, and the readings' words there
    for pdf in BODY_PAGES:
        label = page_label(pdf)
        if label not in pages:
            continue
        words = tokens(pages[label])
        new = set(range(len(words)))                      # the second edition's words on this page
        for blk in SequenceMatcher(None, tokens(first.get(label, "")), words, autojunk=False).get_matching_blocks():
            new -= set(range(blk.b, blk.b + blk.size))
        a, b = tokens(reading("google", pdf)), tokens(reading("vision", pdf))
        ma, ia = align(words, a) if a else ([None] * len(words), {})
        mb, ib = align(words, b) if b else ([None] * len(words), {})
        for i, w in enumerate(words):
            ed.append(w)
            is_new.append(i in new)
            where.append((label, pdf))
            ga.append((ma[i], ia.get(i, [])))
            vi.append((mb[i], ib.get(i, [])))
    rt = retyped_tokens()
    done = settled()

    def readings_have(i1, i2, want):
        """Does Google's or Vision's reading of the edition's words i1:i2 give the retyped words?"""
        for r in (ga, vi):
            got = []
            for i in range(i1, i2):
                got += r[i][1] + ([r[i][0]] if r[i][0] else [])
            if i2 < len(r):
                got += r[i2][1]                   # words the reading has before the next edition word
            if got == want:
                return True
        return False

    def ctx(i, n=5):
        return " ".join(ed[max(0, i - n):i])

    suspect, other, passages = [], [], []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, ed, rt, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        k = min(i1, len(ed) - 1)
        label, pdf = where[k]
        edw, rtw = " ".join(ed[i1:i2]), " ".join(rt[j1:j2])
        if max(i2 - i1, j2 - j1) > LONG:
            passages.append((label, i2 - i1, j2 - j1, ctx(i1), edw[:80], rtw[:80]))
            continue
        if (op == "delete" and all(w.isdigit() or w == "fig" for w in ed[i1:i2])) or (
                op == "replace" and [w.replace("l", "1") for w in ed[i1:i2]] == rt[j1:j2]):
            continue       # captions and note numbers, which it lacks; l. . . (left), which it types as 1
        row = (f"p. {label} (scan {pdf})", edw or "—", rtw or "—",
               f"{ctx(i1)} *{edw or '^'}* {' '.join(ed[i2:i2 + 5])}")        # not bold: a bold number is a count
        if (pdf not in FADED_PAGES and pdf not in TABLES and not (i2 > i1 and all(is_new[k] or ed[k].isdigit() for k in range(i1, i2)))
                and readings_have(i1, i2, rt[j1:j2])
                and (label, edw) not in done):
            suspect.append(row)
        else:
            other.append(row)

    lines = ["# The edition and the retyped text", "",
             "Written by `scripts/compare_retyped.py`: the edition compared word by word with the Internet Archive's "
             "retyped text (from the 1928 edition). Check the first list against the scan: fix the edition in "
             "`PROOFREADING` in `scripts/build_epub.py`, or record the edition's word in "
             "`proofreading/book-errors.md` as `Retyped: word, p. N`.", "",
             f"- The retyped text and a reading of the scan disagree with the edition: **{len(suspect)}**", "",
             f"## The retyped text and a reading of the scan disagree with the edition ({len(suspect)})", ""]
    lines += [f"- {p}: edition `{e}`, retyped `{r}` — {c}" for p, e, r, c in suspect] or ["_None._"]
    lines += ["", f"## Other differences ({len(other)})", "",
              "1928 changes, slips in the retyped text, and spellings kept as printed: for reading, not clearing.", ""]
    lines += [f"- {p}: edition `{e}`, retyped `{r}` — {c}" for p, e, r, c in other]
    lines += ["", f"## Longer passages ({len(passages)})", "",
              "Runs of more than a dozen words: passages the 1928 edition added, dropped or moved.", ""]
    lines += [f"- p. {p}: {n} words in the edition, {m} in the retyped text, after “{c}”: edition `{e}…`, "
              f"retyped `{r}…`" for p, n, m, c, e, r in passages]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(suspect)} to check, {len(other)} other differences, "
          f"{len(passages)} longer passages")


if __name__ == "__main__":
    main()
