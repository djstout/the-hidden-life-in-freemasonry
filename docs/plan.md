# Plan: The Hidden Life in Freemasonry — Anamnesis Edition

Folder: `~/Projects/Anamnesis Editions/Leadbeater - The Hidden Life in Freemasonry (1926)`. Modelled on Tertium Organum, which is modelled on An Experiment
with Time and Stout & Allied Families.

## Decisions
- Book: C. W. Leadbeater, *The Hidden Life in Freemasonry* (Adyar, Madras: The Theosophical Publishing House, 1926),
  with a foreword by Annie Besant. Ten chapters, from the Lodge and its fittings through the three degrees to "Two
  Wonderful Rituals" and the closing of the Lodge; the author's index (p. 339); fourteen line figures and Plates 0
  (frontispiece) to X, some in colour.
- Edition: the first edition, 1926, which is what the scan is (its contents run to Chapter X, "Closing the Lodge").
  The second edition (1928) adds a chapter, "The Higher Degrees", which pushes the last two down to X and XI. No free
  scan of the second edition was found (Google Books has it with no view), and the retyped Archive text is the only
  source of the added chapter, so it is left out; the note on the text says so.
- Repo: the same GitHub account (djstout), in the same style. Ask before creating it.

## Why do it: the existing editions
- Free: Global Grey has an EPUB; the Internet Archive item `The_Hidden_Life_In_Freemasonry_-_C._W._Leadbeater`
  is not a scan but a retyped Word document (Times New Roman, every paragraph numbered "104.", "105.", figures pasted
  in at low resolution). Global Grey's text probably comes from the same transcription: inspect it before release.
- Not on Project Gutenberg, Standard Ebooks or Wikisource. Paid EPUBs (Jazzybee and other reprints) not inspected.
- The 1949 third edition at the Internet Archive (`hiddenlifeinfree0000cwle`) is lending-only, as are the reprints.

## 1. Sources and rights
- Scan: Google Books `sgrOAAAAMAAJ` (full view, 414 pages), the same University of Michigan copy that HathiTrust
  holds as `mdp.39015030677432` (full view, public domain in the US). Both sites block scripted downloads (a captcha
  and a Cloudflare check), so the user downloaded it in a browser.
- `original/The Hidden Life in Freemasonry (1926) - scan.pdf` is that download with Google's notice page left out and
  the "Digitized by Google" mark taken off every page. The mark was a separate image drawn over each page, so taking it
  away removes nothing of the scan. 412 pages: each a 1-bit text layer at about 600 dpi, with greyscale and colour
  patches for the figures and plates, and Google's invisible OCR text.
- The retyped Archive text (in `original/`) is kept only as a third reading to settle doubtful words.
- Rights: published 1926 (the second edition 1928), so public domain in the US. Leadbeater died in 1934 and Annie Besant in 1933, so the text is
  also public domain wherever copyright lasts the author's life plus 70 years. The plates name no artist; the
  preface thanks the Rev. E. Warner and Mrs. M. R. St. John for drawing the illustrations (dates unknown).

## 2. Layout (as in Tertium Organum)
- `original/`: the scan PDF, the retyped Archive text, the ScanRead.AI OCR with `<!-- Page N -->` markers, and page
  images rendered from the scan (gitignored).
- `scripts/`: build_epub.py with PROOFREADING, check_epub.py, build_pdf.py, read_scan.py, find_ocr_errors.py,
  read_slant.py and find_italics.py, find_small_print.py, crop_figures.py; `scripts/tools/` (Vision helpers).
  Copied from Tertium. The scan has no Archive jp2 or hOCR, so:
  - render the page images from the scan PDF (pdftoppm at full resolution) and point read_scan, read_slant and
    crop_figures at them;
  - readings: Apple Vision and the scan PDF's own text layer (Google's OCR, by pdftotext); the retyped text by hand;
  - find_small_print measures line pitch from the Vision boxes instead of the hOCR;
  - set BODY_PAGES, CONTINUED and TABLES in find_ocr_errors.py from the scan.
- `proofreading/`: worklist.md, book-errors.md, italics.md, small-print.md, readings/; `docs/`; `build/`; README.md.

## 3. Text
- The user runs the scan through ScanRead.AI. Compare it word by word with the readings; fixes go in PROOFREADING,
  the book's own misprints are kept and listed in book-errors.md.
- Foreword (Besant), author's preface, contents, then the chapters with their many section headings ("The Altar",
  "Pedestals and Columns", "The Blazing Star"…): h2 for chapters, h3 for sections.
- Lodge abbreviations and ritual elisions are printed as in the book: "R. W. M.", "I. G.", "Brn.", and the
  deliberately broken words ("t ... f ... i ... g"). Keep them exactly; do not "fix" them, and teach the error finder
  to leave them alone.
- Footnotes: keep each on its page and link both ways. Quotations (Mackey's Lexicon and others) in small print, as set.
- Italics and small print: the Tertium tools. Small capitals checked by eye.

## 4. Figures and plates
- Figures 1–14 (line drawings in the text): crop from the full-resolution pages, at about their printed size.
- Plates 0–X: full page each, in colour where the book is in colour, with their captions; plate references in the
  text ("See Plate II a") linked to the plate.
- If the scan's plates are poor, look for a better copy of the plates alone (HathiTrust, another library) and say
  where each came from.

## 5. Reader aids
- Linked contents; page markers with the printed numbers (roman and arabic) and a page list.
- The book's own index (p. 339), its page numbers linked to the pages.
- A short note on the text: edition, what was corrected, the rights note, and the "This Edition" credit
  (Anamnesis Edition 1.0, prepared by Daniel Stout II, with the repo link). No credit in the README.

## 6. Outputs
- EPUB (EPUBCheck clean) and a 6 × 9 PDF; a cover in the same style as the others; make_release.py and the GitHub
  Actions check; GitHub releases; then the Kindle and the library (Nonfiction or Esoteric, as the others).

## The scan, checked (22 Dec 2026)
- Every printed page is there: pp. i–xviii (half-title, title, Foreword v–vi, Preface vii–xii, Contents xiii–xv,
  Plates xvii) and 1–352 (Index 339–352, printer's imprint on 352). Scan 1–4 and 411–412 are the covers and the
  library's leaves.
- Scan page → printed page: p = scan − 24 from scan 25 (p. 1), rising by 4 after each plate on a leaf with a tissue
  guard (II, III, IV, V, VI, VII, VIII: the plate photographed through the tissue, the tissue's back, the plate, its
  blank back) and by 2 after each plain plate (IX, X, XI). Last text page: scan 410 = p. 352.
- The plates (list on p. xvii) are I–XI, not 0–X: I, An Egyptian Apron (coloured), the frontispiece (scan 8);
  II (a) An Egyptian Initiation, (b) Osiris on the Square (35); III The Plan of the Lodge (75); IV The Three Columns
  (91); V Ruins of a Greek Temple (97); VI A Pillar of the Porchway (109); VII The Chapiter (115); VIII The Arrow of
  Ra (coloured, 149); IX The Chakras (207); X The Second Portal (265); XI The Temple of the Angels (coloured, 379).
  Use the second, plain copy of II–VIII.
- Missing: the list's first item, "Rolled: The Masonic Temple (Coloured)", a folded or rolled plate that is not in
  this copy. Look for it elsewhere (HathiTrust's other copies, the retyped text's "Plate 0").
- Poor: Plate I is washed out and faded at the bottom (Google's colour scan); look for a better copy. p. 154
  (scan 206) is badly faded, a third of its words unreadable: fill from the retyped text where the scan cannot be
  read, and say so in the note on the text.
- Figures: 16 (Figs. 1–16), not 14. Tables on pp. 62, 164 (two, with Fig. 13), 182.
- The ScanRead.AI OCR (`original/…- OCR.md`) keeps the footnote markers only sometimes (61, as `$ ^{n} $`) and drops
  the footnote texts (one survives). The book numbers its notes 1–4 on each page, set smaller, often with italics.
  Recover them from the Vision and Google readings into a proofreading file, checked against the scan.
- The index (pp. 339–352, two columns) is in the OCR, but its sub-entries have lost their indent.

## Next steps
1. ~~Check the scan.~~ ~~ScanRead.AI~~ (in `original/`). ~~Render the page images~~ (`render_pages.py`, 600 dpi,
   colour only on colour pages). ~~Readings~~ (`read_scan.py`: Google's text layer and Apple Vision).
2. ~~build_epub.py~~ from the Tertium one: sections from the printed contents (two headings the OCR dropped, at the
   top of pp. 63 and 301, are put back), the 51 footnotes from `proofreading/footnotes.md`. EPUBCheck clean.
   The three faded pages (pp. 154, 210, 322) are `FADED_PAGES` in the build: the retyped 1928 text read against what
   the scan shows; p. 154 ends as in 1926 ("I have it in mind to publish a monograph on them, with coloured
   illustrations"). Say so in the note on the text and the README.
3. ~~Figures and plates~~ (`crop_figures.py`, boxes from the OCR checked by eye; captions set as text; Plates I, VIII
   and XI in colour; the frontispiece is as washed out as the scan). Figures shown at their printed width; alt texts
   in `FIG_ALT`.
4. ~~Index~~: read against the scan, column by column (`proofreading/index-corrections.md`: misreadings, the titles
   in italics, line-end hyphens). Sub-entries by indent (`find_index_levels.py` → `index-subentries.md`, plus
   `index-subentries-extra.md` by hand). Three misprinted page numbers corrected so the links work, and listed in
   the note on the text. "Egyptian Lodge" and "H.O.A.T.F." are headings printed without a page number; the repeat
   of "H.O.A.T.F." at the head of the next column is merged.
5. ~~Italics~~: `read_slant.py` (now on the page images) and `find_italics.py` → `proofreading/italics.md`, every row
   checked against the scan: 24 kept or added by hand (whole titles where only part was found; *Ida*), 26 dropped.
   A word that leans as printed ("very") must beat its own usual score. The faded pages' titles are set in the
   build.
6. ~~Small print~~: `find_small_print.py` → `proofreading/small-print.md` (87 paragraphs). Line pitch measured from
   the ink (the darkness of the rows repeats every line: 41 per 1,000 of the text width in small type, 56 in the
   main text, nothing between); Apple Vision's boxes give the text and the paragraphs, and any gap Vision skipped is
   read again from a crop (it drops lines of small print now and then). A small paragraph after a line of main text
   ("And again;") is not joined to it. The OCR's broken list of the forty qualities (pp. 292-3) is `TABLES` in the
   build, set from the scan; the OCR's other tables (pp. 62, 164, 182) were checked by eye.
7. ~~OCR worklist~~: `find_ocr_errors.py` (Google's text layer and Vision; running heads stripped by the side of the
   page) → `proofreading/worklist.md`, now empty. Fixed in `PROOFREADING`: words the OCR had "corrected" (chapiter
   ×12, ashlars ×4, tyling ×2, nowhither, transmuted, felicitous, assistant-angels, *īdā nādī*), a reader's pencil
   note at the foot of p. 38, a line read twice (p. 313), a footnote also given as text (p. 140; the build now drops
   any such). Two readings kept as printed are in `proofreading/book-errors.md`.
8. ~~README, cover, build_pdf.py, make_release.py, GitHub Actions~~. Repository created (djstout/the-hidden-life-in-freemasonry,
   public, 22 Dec 2026); the GitHub check passes; Anamnesis Edition 1.0 released as v1.0 (EPUB, PDF of 308 pages).
9. ~~The Kindle and the library~~: "C. W. Leadbeater - The Hidden Life in Freemasonry (Anamnesis Edition).epub" in
   `My Library/Spirituality`, with the other Anamnesis Editions, on the Mac and on the Kindle (22 Dec 2026; both the
   same bytes as the v1.0 release).
10. Anamnesis Edition 1.1 (22 Dec 2026). `compare_retyped.py`: the edition against the retyped text, word by word; a
    difference where Google or Vision has the retyped word is checked (`proofreading/retyped.md`, at zero, in the
    GitHub check), the rest read through (1928 changes, slips in the retyped text). Found: *Freemasoury*, *Timxus*,
    *archaeological*, two printer's sheet numbers in the text (32 on p. 249, 42 on p. 329), and p. 313 (two lines
    read twice, a line left out). The worklist had skipped stretches where the edition and a reading differ in their
    number of words; it now counts them, which found the same page. Paragraphs split at a page that ends in a full
    stop or a closing quote are joined when the next page starts in lower case, and across a table as across a
    figure. Verse (pp. 92, 93, 197, 256) is set line by line, in small type. Small capitals: the first word of each
    chapter (two the OCR set in lower case), the Foreword's signature, "O Lord" (p. 305); the Preface's signature,
    "C. W. L.", which the OCR lost, is put back. Plates I, II, V, VII and XI, printed sideways, are turned upright.
    The plates are not signed: the preface thanks the Rev. E. Warner and Mrs. M. R. St. John for the drawings
    (README and note on the text). Released as v1.1 (EPUB, PDF of 309 pages); the library and the Kindle have it.
11. Anamnesis Edition 1.2 (22 Dec 2026): the second edition's additions. The retyped text at the Internet Archive is the
    second edition (it cites *The Chakras*, 1927; Phoenixmasonry and Global Grey are the same transcription, with the
    same slips); no scan of the second edition is free. Its additions, found by comparing it with the edition, read
    through and put right, are in `text/second-edition.md`: 23 passages, sentences and notes (two of them rewrites,
    with the 1926 wording kept for the list at the back) and chapter IX, "The Higher Degrees", with the Triple Tau
    (redrawn from the transcription's image). The build puts them in after the italics, so the lists still match the
    1926 text; they are marked (rule in the margin, dotted underline, "second edition" on a note) and listed on a page
    "The Second Edition". The first edition's chapters IX and X are X and XI. The rolled plate, "The Masonic Temple",
    is the transcription's Plate 0. `find_ocr_errors.py` leaves the additions out (a rewrite keeps the 1926 words in
    the span); `compare_retyped.py` keeps them and never counts an added word as one to check. Kept as the
    transcription has it: "in the hands of the Bros. alone" in chapter IX, though "he" follows. Not found to be additions: Diagram 1, Fig. 13,
    Diagram X, p. 292's list, the notes to pp. 88 and 139.
    Released as v1.2 (EPUB, PDF of 346 pages); the library and the Kindle have it (the same bytes as the release).
