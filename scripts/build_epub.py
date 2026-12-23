#!/usr/bin/env python3
"""Build the Anamnesis Edition EPUB of *The Hidden Life in Freemasonry* (C. W. Leadbeater, 1926).

    python3 scripts/build_epub.py      # writes build/The Hidden Life in Freemasonry.epub

Reads the ScanRead.AI OCR in original/, which is never edited, applies the scan-checked corrections in PROOFREADING,
takes the footnotes from proofreading/footnotes.md (the OCR dropped most of them), and packages the text with the
figures and plates in artwork/ (cropped from the full-resolution page images).

Page numbers: the OCR's `<!-- Page N -->` markers are pages of the scan PDF. page_label() turns them into the printed
page numbers. The plates are on leaves of their own, outside the page numbering (four scan pages for a plate with a
tissue guard, two for one without), so the offset grows after each.
"""
import difflib
import html
import re
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OCR = ROOT / "original" / "The Hidden Life in Freemasonry (1926) - OCR.md"
FIGURES = ROOT / "artwork" / "figures"
PLATES_DIR = ROOT / "artwork" / "plates"
COVER = ROOT / "artwork" / "cover.jpg"
CSS = Path(__file__).resolve().parent / "book.css"
OUT = ROOT / "build" / "The Hidden Life in Freemasonry.epub"
FOOTNOTES = ROOT / "proofreading" / "footnotes.md"
BOOK_ID = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "reader-edition/the-hidden-life-in-freemasonry/1926"))


# ---------------------------------------------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------------------------------------------

ROMAN = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii", "xiv", "xv", "xvi",
         "xvii", "xviii"]
FRONT_LABELS = {5: "i", 6: "ii", 9: "iii", 10: "iv", **{pdf: ROMAN[pdf - 7] for pdf in range(11, 25)}}
# The plates' leaves, in scan pages: II–VIII each with a tissue guard (the plate seen through the tissue, the back of
# the tissue, the plate, its blank back), IX–XI without. The frontispiece (Plate I, scan 7–8) is in the front matter.
PLATE_LEAVES = [*range(33, 37), *range(73, 77), *range(89, 93), *range(95, 99), *range(107, 111), *range(113, 117),
                *range(147, 151), 207, 208, 265, 266, 379, 380]


def page_label(pdf):
    """The printed page number of a scan page, or None for the covers, the plates and the library's leaves."""
    if pdf in FRONT_LABELS:
        return FRONT_LABELS[pdf]
    if 25 <= pdf <= 410 and pdf not in PLATE_LEAVES:
        return str(pdf - 24 - sum(1 for p in PLATE_LEAVES if p < pdf))
    return None


# Plates: number → (scan page of the plate, scan page it follows, caption lines, coloured?)
PLATES = {
    "I": (8, None, ["An Egyptian Apron"], True),
    "II": (35, 32, ["(a) An Egyptian Initiation", "(b) Osiris on the Square"], False),
    "III": (75, 72, ["The Plan of the Lodge"], False),
    "IV": (91, 88, ["The Three Columns", "(a) Doric · (b) Ionic · (c) Corinthian"], False),
    "V": (97, 94, ["Ruins of a Greek Temple"], False),
    "VI": (109, 106, ["A Pillar of the Porchway"], False),
    "VII": (115, 112, ["The Chapiter"], False),
    "VIII": (149, 146, ["The Arrow of Ra"], True),
    "IX": (207, 206, ["The Chakras"], False),
    "X": (265, 264, ["The Second Portal"], False),
    "XI": (379, 378, ["The Temple of the Angels"], True),
}
PLATE_AFTER = {after: roman for roman, (_, after, _, _) in PLATES.items() if after}

# Chapters: (number, title, first scan page, sections as printed in the contents). Every chapter starts on a new page.
# A section whose title is in DIVISIONS is a larger division of its chapter, with its own running head.
CHAPTERS = [
    ("I", "Introductory", 25, [
        "Personal Experience", "Egyptian Evidences", "Preservation of Rituals and Symbols", "The Egyptian Outlook",
        "The Hidden Work", "The Egyptian Race", "The Grand Lodges", "The Ordinary Lodges", "The History of Masonry"]),
    ("II", "The Lodge", 71, [
        "Form and Extension", "Orientation", "The Celestial Canopy", "The Altar", "Pedestals and Columns",
        "Orders of Architecture", "Meaning of the Three Columns", "The Pillars of the Porchway"]),
    ("III", "The Fittings of the Lodge", 128, [
        "The Ornaments", "The Mosaic Pavement", "The Indented Border", "The Blazing Star", "The Furniture",
        "The Movable Jewels", "The Immovable Jewels"]),
    ("IV", "Preliminary Ceremonies", 167, [
        "The Co-Masonic Ritual", "The Procession", "The Apron", "The Ceremony of Censing", "Lighting the Candles"]),
    ("V", "The Opening of the Lodge", 188, [
        "The Brethren Assist", "Tyling the Lodge", "The E. A. S . . . n", "The Officers", "The Duties", "The Opening",
        "The E. A. K . . . s"]),
    ("VI", "Initiation", 242, [
        "The Candidate", "Divisions of the Ceremony", "Preparation of the Candidate", "The Inner Preparation",
        "The Three Symbolical Journeys", "The O . . .", "The E . . . l L . . . s", "The S . . . and P . . .",
        "Examination and Investiture", "The Working Tools", "Egyptian Interpretation of the Working Tools"]),
    ("VII", "The Second Degree", 290, [
        "The Questions", "The Preparation", "The Inner Preparation", "The Opening", "The E. A.’s Last Work",
        "The Five Stages", "The Five Steps", "The O . . .", "The Working Tools", "Closing the Lodge"]),
    ("VIII", "The Third Degree", 318, [
        "The Opening of the Lodge", "The C . . .", "The Preparation", "The Internal Preparation", "Entering the Lodge",
        "The Seven S . . .", "The O . . .", "The Etheric Forces", "Hiram Abiff", "Death and Resurrection", "The Star",
        "The Raising of Humanity", "Fire, Sun and Moon", "The Villains", "The Inscription"]),
    ("X", "Two Wonderful Rituals", 346, [          # chapter IX of the first edition: X of the second
        "The Workings in Egypt", "The Form of the Temple of Amen-Ra", "The Building of the Temple of Amen-Ra",
        "The Unveiling of the Hidden Light", "The Offerings", "The Descent of Osiris",
        "The Distribution of the Sacrament", "The Re-union of Osiris", "The Shining of the Light",
        "The Pledge and the Blessing", "The Ceremony of the Holy Angels", "The Lodge and Officers",
        "The Triangle of Adepts", "The Arrival of the Angels", "The Building of the Temple of the Angels",
        "The Ceremony in the Temple", "The Effect of the Festival"]),
    ("XI", "Closing the Lodge", 383, ["The Greetings", "Preparation for Closing", "The Closing"]),
]
DIVISIONS = {"The Ceremony of the Holy Angels"}
CHAPTER_STARTS = [(roman, pdf) for roman, _, pdf, _ in CHAPTERS]
FOREWORD_PAGES = range(11, 13)
PREFACE_PAGES = range(13, 19)
LAST_TEXT_PAGE = 396            # p. 338, blank, before the index
INDEX_PAGES = range(397, 411)


# ---------------------------------------------------------------------------------------------------------------
# Corrections, checked against the scan: (scan page, OCR text, corrected text). The OCR text must occur exactly
# once on that page.
# ---------------------------------------------------------------------------------------------------------------

M = "$ ^{1} $"         # a footnote marker, as the OCR writes it

VERSE_LINE = "\x07"       # a line break in verse, put in by PROOFREADING
VERSE_INDENT = "\x08"     # a line of verse set in


def verse(*lines):
    """The OCR's lines of a piece of verse, a paragraph each, and the one verse paragraph they become. A line that
    starts with a tab is set in, as printed."""
    plain = [l.lstrip("\t") for l in lines]
    return "\n\n".join(plain), f" {VERSE_LINE} ".join(VERSE_INDENT * (l != p) + p for l, p in zip(lines, plain))


PROOFREADING = [
    # the book's Masonic abbreviation sign, three dots in a triangle (∴)
    (12, "Our V.:.: I.:.: Brother", "Our V∴ I∴ Brother"),
    # footnote markers the OCR left out (the notes are in proofreading/footnotes.md)
    (294, "wisdom and labour.", "wisdom and labour. " + M),
    (295, "there shall be no war.”", "there shall be no war.” " + M),
    (308, "Ezek. xli, 7.)1", "Ezek. xli, 7.) " + M),
    (326, "of his great predecessor.\"", "of his great predecessor.\" " + M),
    (328, "rather than be false to his oath.", "rather than be false to his oath. " + M),
    (329, "subdues the lower through the higher.'", "subdues the lower through the higher.' " + M),
    # section headings the OCR left out, at the top of pp. 63 and 301
    (103, "Referring to King Solomon's temple,", "## THE PILLARS OF THE PORCHWAY\n\nReferring to King Solomon's temple,"),
    (357, "After a few minutes of meditation", "## THE UNVEILING OF THE HIDDEN LIGHT\n\nAfter a few minutes of meditation"),
    (277, "THE E. . . 1 L. . . s", "THE E. . . l L. . . s"),      # a small l, as in the contents
    # p. 49: the OCR missed the caption of Fig. 2, and took the text below the figure for a centred label (with the
    # printer's signature mark, 7)
    (81, '<div style="text-align: center;">light. In our', '<div style="text-align: center;">Fig. 2</div>\n\nlight. In our'),
    (81, "but they 7</div>", "but they"),
    (260, "the emblem- atical point", "the emblematical point"),     # a line-end hyphen kept mid-line
    (349, "\n\n### .Columns", ""),
    # a reader's pencilled note at the foot of the page, which the OCR read as text
    (66, "\n\na vire, e a l'uocare ne al diae est me me re de his  \nmeu al, e me, a angis, e fuiam, e eu, e doi um,  "
         "\na f, e o me, e o, e me al auinhe, e o, e o, e  \nde me, e de me al de, e", ""),
    (369, "His Light should shine.\n\nas His Light should shine.", "His Light should shine."),   # read twice
    # words the OCR "corrected" or misread, found by find_ocr_errors.py (both other readings agree with the scan)
    (32, " smooth ashlar with", " smooth ashlars with"),
    (156, "perfect ashlar are", "perfect ashlars are"),
    (156, " smooth ashlar are", " smooth ashlars are"),
    (164, " smooth ashlar, are", " smooth ashlars, are"),
    (64, "leading nowhere”", "leading nowhither”"),
    (106, "the chapter)", "the chapiter)"),
    (111, "and the chapter which", "and the chapiter which"),
    (112, "The chapters which fit", "The chapiters which fit"),
    (112, "e whole chapter swells", "e whole chapiter swells"),
    (117, " of the chapter below", " of the chapiter below"),
    (118, "own the chapter on the", "own the chapiter on the"),
    (118, " of the chapter. Betwee", " of the chapiter. Betwee"),
    (119, " of the chapter, and", " of the chapiter, and"),
    (120, "e whole chapter and all", "e whole chapiter and all"),
    (122, " of the chapter with", " of the chapiter with"),
    (124, "stem of chapter decorat", "stem of chapiter decorat"),
    (124, " of the chapter was tak", " of the chapiter was tak"),
    (201, "sity of tying the", "sity of tyling the"),
    (201, " actual tying of the", " actual tyling of the"),
    (212, "is transmitted into", "is transmuted into"),
    (226, "assist-tant-angels", "assistant-angels"),
    (248, "the ṯdā nādī", "the <i>īdā nādī</i>"),
    (292, "felicitus", "felicitous"),                                    # the brace's label, set in the table
    # a footnote the OCR read as text (the notes come from proofreading/footnotes.md)
    (294, "\n\nMorals and Dogma, by Albert Pike, p. 220.", ""),    # found by comparing with the retyped text (compare_retyped.py): misreadings the OCR shares with one reading
    (332, "from Freemasoury is", "from Freemasonry is"),
    (57, "the Timxus of Plato", "the <i>Timæus</i> of Plato"),
    (144, "extensive archaeological", "extensive archæological"),
    # the printer's signature numbers at the foot of the first page of a sheet, read as text
    (305, "about natural 32\n", "about natural\n"),
    (387, "that supports 42\n", "that supports\n"),
    # verse, which the OCR gives a paragraph a line
    (140, "## I strive to live with love and care Upon the level, by the square",       # read as a heading
     "I strive to live with love and care " + VERSE_LINE + " Upon the level, by the square."),
    (141, *verse("O square thyself for use; a stone that may", "Fit in the wall is not left in the way.")),
    (251, *verse("The rich man leaves his rank and state", "\tOutside the Mason's door ;",
                 "The poor man meets his true respect", "\tUpon the chequered floor.")),
    (312, *verse("Cease to do evil ;", "Learn to do well ;", "Cleanse your own heart ;",
                 "This is the religion of the Buddhas.")),
    # the Preface's signature, which the OCR left out
    (18, "would not have been possible.", "would not have been possible.\n\nC. W. L."),
    # chapter openings, set in small capitals, which the OCR read in lower case
    (71, "It is customary in speaking", "IT is customary in speaking"),
    (346, "In Chapter VI we have", "IN Chapter VI we have"),
    # p. 313: two lines read twice, two speeches run together, and a line left out
    (369, "His glance?\n\nHis glance?\n\nW. S. W.—The world would cease to be, R. W. M. R. W. M.—W. J. W., is His "
          "light then in all ?\n\nW. J. W.—It is, R. W. M., but in some it is\n\nW. J. W.—It is, R. W. M., but in some "
          "it is hidden through ignorance.\n\n",
     "His glance?\n\nW. S. W.—The world would cease to be, R. W. M.\n\nR. W. M.—W. J. W., is His light then in all "
     "?\n\nW. J. W.—It is, R. W. M., but in some it is hidden through ignorance.\n\nR. W. M.—W. S. W., what then is "
     "our work ?\n\n"),
]


def qualities_table(rows, columns=None):
    """The forty qualities of the Egyptian Grand Lodges and the officer who stood for each (pp. 292-3). The book
    sets them in two columns of small type, the last twenty-seven joined by a brace to "Columns"."""
    out = []
    for k, (n, quality, officer) in enumerate(rows):
        if officer is None:
            officer = f'<td rowspan="{columns}" class="brace">Columns</td>' if k == len(rows) - columns else ""
        else:
            officer = f"<td>{officer}</td>"
        out.append(f"<tr><td>{n}.</td><td>{quality}</td>{officer}</tr>")
    return '<table class="qualities">' + "".join(out) + "</table>"


QUALITIES = [
    (1, "Love and Wisdom", "R. W. M."), (2, "Strength", "W. S. W."),
    (3, "The Power to discover and appreciate Beauty", "W. J. W."),
    (4, "Discernment (Good Judgment or Discrimination)", "I. P. M."), (5, "Eloquence", "Orator or Mouthpiece"),
    (6, "Truth and Accuracy", "Secretary (Recorder and Librarian)"),
    (7, "Industry (Diligence)", "Administrator (Treasurer)"), (8, "Efficiency", "Director of Ceremonies"),
    (9, "Sense of Unity (Sympathy)", "Director of Music"), (10, "Courtesy", "S. D."), (11, "Tact", "J. D."),
    (12, "Decision (Promptitude)", "I. G."), (13, "Courage", "Tyler"),
] + [(n, q, None) for n, q in enumerate([
    "Cheerfulness", "Confidence", "Calm", "Balance", "Perseverance (Steadfastness)", "Reverence", "Devotion",
    "Foresight (Calculation or Prescience)", "One-pointedness", "Sense of Honour", "Impartiality (Unprejudicedness)",
    "Justice", "Desirelessness", "Control of Thought", "Control of Emotion", "Control of Body", "Judicious Speech",
    "Control of Memory (Knowing what to remember and what to forget)", "Meditation", "Purity",
    "Patience and Gentleness", "Persuasiveness", "Adaptability", "Tolerance", "Eagerness for Service (Humility)",
    "Study", "Perspicuity"], start=14)]

# The OCR breaks the list up (the officers apart from their qualities, No. 10 lost, four lines twice): the list
# is set from the scan instead, as a table, one for each page. (scan page, first and last line the OCR gives)
TABLES = {
    348: ("1. Love and Wisdom", "Director of Ceremonies", qualities_table(QUALITIES[:8])),
    349: ("9. Sense of Unity (Sympathy)", "40. Perspicuity", qualities_table(QUALITIES[8:], columns=27)),
}

# Three pages that face an unguarded plate are badly faded in the scan (pp. 154, 210 and 322), and every reading of
# them is garbled. Their text is the 1928 retyped text, read line by line against what the scan still shows; where
# the two differ, the scan wins (p. 154 ends differently in 1926). The note on the text says so.
FADED_PAGES = {
    206: """in the etheric double, where they show themselves as saucer-like depressions or vortices in its surface. When
quite undeveloped they appear as small circles about two inches in diameter, glowing dully in the ordinary man; but
when awakened and vivified they appear as blazing, coruscating saucers, much increased in size. We sometimes speak
of them as roughly corresponding to certain physical organs; in reality they show themselves at the surface of the
etheric double, which projects slightly beyond the outline of the dense body. If we imagine ourselves to be looking
straight down into the bell of a flower of the convolvulus type, we shall get some idea of the general appearance
of a chakra. The stalk of the flower in each case springs from a point in the spine, so another view might show the
spine as a central stem, from which flowers shoot forth at intervals, showing the opening of their bells at the
surface of the etheric body.

The seven centres with which we are at present concerned are indicated in the accompanying illustration. (Plate
IX.) It will be seen that they are situated at: (1) the base of the spine; (2) the spleen; (3) the navel or solar
plexus; (4) the heart; (5) the throat; (6) the space between the eyebrows; and (7) the top of the head. I have
described them fully in <i>The Inner Life</i>; and I have it in mind to publish a monograph on them, with coloured
illustrations.
""",
    264: """to the north and makes a suitable offering to the earth-elementals, and then to the south to make his offering
to the elementals of the water. They are not the same creatures as those who were engaged in building the temple,
but they stand quite definitely under their captain, who in turn obeys the W. J. W. as the guardian of the second
portal. These elementals, which are of the kind sometimes called nature-spirits, gather round, and recognize
thenceforth the man who has been presented to them. After this ceremony, should the man find himself in any kind of
non-physical danger, or in the presence of a malignant influence, he can draw round him a bodyguard of these
beings, on account of the brotherhood with them that has now been established.

Plate X is an attempt to show the appearance of this portal. The W. J. W. is seen seated at his pedestal, which
is as it were within the thickness of the wall of the second portal. Over his head floats the sphere of his
deva-representative, who is surrounded by his band of assistants. At the right hand side of the portal the earth
elementals are grouped, and on the left side those of the water--tricksy sprites, ready to play with great gusto
their part of resisting intrusion upon their domain until the candidate is properly presented to them, and
demonstrates his friendly intentions by a formal offering. For the purpose of clearness we
""",
    378: """representing the central plane. A "bird's eye view" of this form is attempted in Fig. 15, and Plate XI is
another effort to show it in perspective in colour.

<div style="text-align: center;">Fig. 15</div>

## THE CEREMONY IN THE TEMPLE

Having thus built for themselves a temple of this strange form, the Angels proceeded to perform a most interesting
ceremony inside it. They moved in a wonderful choric dance, arranging themselves in various figures much as the
Adepts do at the Wesak ceremony, which I have described in <i>The Masters and the Path</i>, though the figures were not
""",
}

# Lines the OCR made headings (`## …`) that are ordinary text: they are kept as paragraphs. Section headings are
# recognised by their titles (CHAPTERS), so anything else marked as a heading is text.

# Pages whose OCR is not used: the plates' leaves (their captions are rebuilt) and the library's leaves.
SKIP_PAGES = set(PLATE_LEAVES) | {1, 2, 3, 4, 7, 8, 22, 24, 411, 412}
# the pages of running text: the Foreword, the Preface and the chapters
BODY_PAGES = set(FOREWORD_PAGES) | set(PREFACE_PAGES) | {p for p in range(25, 397) if p not in SKIP_PAGES}


# ---------------------------------------------------------------------------------------------------------------
# Reading the OCR
# ---------------------------------------------------------------------------------------------------------------

ITALICS = ROOT / "proofreading" / "italics.md"
SMALL_PRINT = ROOT / "proofreading" / "small-print.md"
SMALL = "\x05"          # marks a paragraph the book sets in smaller type
NOTE_IN = "\x0e"        # \x0e n \x0f: a footnote marker in the text
NOTE_OUT = "\x0f"


def start_key(s):
    """The first letters of a paragraph, for matching it against a list whatever its spacing or hyphens."""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"<[^>]+>", "", s).lower())[:30]


def small_print():
    if not SMALL_PRINT.exists():
        return set()
    return {(int(p), start_key(b)) for p, b in
            re.findall(r"^\| (\d+) \| ([^|]+?) \|$", SMALL_PRINT.read_text(encoding="utf-8"), re.M)}


def apply_italics(pages):
    """Set the phrases listed in proofreading/italics.md (made by find_italics.py) in italics."""
    if not ITALICS.exists():
        return 0
    rows = re.findall(r"^\| (\d+) \| (\d+) \| (.+?) \| (?:keep)? ?\|$", ITALICS.read_text(encoding="utf-8"), re.M)
    # (rows marked `drop` do not match, and so are skipped)
    done = 0
    spans = {}                     # every phrase is found in the text as it was, then all are set at once
    for pdf, n, phrase in rows:
        pdf, n = int(pdf), int(n)
        rx = re.compile(r"(?<!\w)" + r"\s+".join(re.escape(w) for w in phrase.split(" ")) + r"(?!\w)")
        found = list(rx.finditer(pages.get(pdf, "")))
        if len(found) < n:
            sys.exit(f"italics.md: {phrase!r} occurs {len(found)} times on scan page {pdf}, not {n} or more")
        spans.setdefault(pdf, set()).add(found[n - 1].span())
    for pdf, sp in spans.items():
        text, last = pages[pdf], None
        for a, b in sorted(sp, reverse=True):
            if last is not None and b > last:
                continue                                 # overlaps a phrase already set
            text = text[:a] + "<i>" + text[a:b] + "</i>" + text[b:]
            last, done = a, done + 1
        pages[pdf] = text
    paras = re.findall(r"^\| (\d+) \| ([^|]+?) \|$", ITALICS.read_text(encoding="utf-8").split("## Whole paragraphs")[-1], re.M)
    for pdf, begins in paras:
        pdf = int(pdf)
        rx = re.compile(r"(^\s*|\n\s*\n)(" + r"\s+".join(re.escape(w) for w in begins.split()) + r"(?:.|\n(?!\n))*)")
        m = rx.search(pages[pdf])
        if not m:
            sys.exit(f"italics.md: no paragraph on scan page {pdf} begins {begins!r}")
        pages[pdf] = pages[pdf][:m.start(2)] + "<i>" + m.group(2).rstrip() + "</i>" + pages[pdf][m.start(2) + len(m.group(2).rstrip()):]
        done += 1
    return done


def footnotes():
    """{scan page: [(number, text)]} from proofreading/footnotes.md."""
    out = {}
    for p, n, t in re.findall(r"^\| (\d+) \| (\d) \| (.+?) \|$", FOOTNOTES.read_text(encoding="utf-8"), re.M):
        out.setdefault(int(p), []).append((int(n), t))
    return out


MARKER = re.compile(r"\s?\$\s*\^\{(\d)\}\s*\$")
# italics the OCR marked in Markdown ("*ātmā*"); its asterisks alone are the book's own (censer swings, "*** *")
MD_ITALIC = re.compile(r"(?<![*\w])\*(\w[^*\n]*?)\*(?![*\w])")
# the OCR writes the book's fractions in LaTeX: "$ 22\frac{1}{2} $"
FRACTION = re.compile(r"\$\s*(\d*)\\frac\{(\d)\}\{(\d)\}\s*\$")
FRACTIONS = {("1", "2"): "½", ("1", "3"): "⅓", ("2", "3"): "⅔", ("1", "4"): "¼", ("3", "4"): "¾"}


INDEX_CORRECTIONS = ROOT / "proofreading" / "index-corrections.md"


def index_corrections():
    """The index read against the scan: (scan page, OCR text, corrected), "\\n" for a line break."""
    out = []
    for row in INDEX_CORRECTIONS.read_text(encoding="utf-8").splitlines():
        m = re.fullmatch(r"(\d+) \| (.+?) \| (.+)", row)
        if m:
            out.append((int(m.group(1)), m.group(2).replace("\\n", "\n"), m.group(3).replace("\\n", "\n")))
    return out


SECOND_EDITION = ROOT / "text" / "second-edition.md"
ADD_IN, ADD_OUT = "\x10", "\x11"     # \x10 … \x11: words the second edition added
NEW_NOTE, NEW_NOTE_OUT = "\x12", "\x13"   # \x12 n \x13: a note the second edition added, before it is numbered
FIRST_IN, FIRST_OUT = "\x14", "\x15"     # \x10\x14 … \x15: after the mark, the first edition's words it replaces


def second_edition():
    """The second edition's additions, text/second-edition.md: [(scan page, old, new, remark)] and the text of its
    new chapter."""
    text = SECOND_EDITION.read_text(encoding="utf-8")
    body, _, chapter = text.partition("\n# Chapter IX: The Higher Degrees\n")
    entries = []
    for m in re.finditer(r"^@ (\d+) ([^\n]+)\n(.*?)(?=^@ |^#|\Z)", body, re.S | re.M):
        lines = m.group(3).rstrip("\n").split("\n")
        new = "\n".join(l for l in lines if not l.startswith("% ")).strip("\n")
        remark = " ".join(l[2:] for l in lines if l.startswith("% "))
        entries.append((int(m.group(1)), m.group(2), new, remark))
    return entries, chapter


def md_italic(s):
    return MD_ITALIC.sub(r"<i>\1</i>", s)


def added_markup(s, notes):
    """The additions file's marks as the build's: {+ +}, [^ ], *…*, > and | (see text/second-edition.md)."""
    s = md_italic(s)

    def note(m):
        notes.append(ADD_IN + m.group(1) + ADD_OUT)
        return NEW_NOTE + str(len(notes)) + NEW_NOTE_OUT
    s = re.sub(r"\[\^(.+?)\]", note, s)
    out = []
    for para in s.split("\n\n"):
        whole = re.fullmatch(r"\{\+(.*)\+\}", para, re.S)
        if whole and "{+" not in whole.group(1):
            t = whole.group(1)
            small = t.startswith("> ")
            t = t[2:] if small else t
            if t.startswith("| "):
                t = f" {VERSE_LINE} ".join(l[2:] for l in t.split("\n"))
            out.append((SMALL if small else "") + ADD_IN + t + ADD_OUT)
        else:
            out.append(para.replace("{+", ADD_IN).replace("+}", ADD_OUT))
    return "\n\n".join(out)


def first_edition_words(old, new):
    """The words of the first edition that an entry drops (a rewrite), or ""."""
    kept = re.sub(ADD_IN + "[^" + ADD_OUT + "]*" + ADD_OUT, "", new)
    a = 0
    while a < min(len(old), len(kept)) and old[a] == kept[a]:
        a += 1
    b = 0
    while b < min(len(old), len(kept)) - a and old[-1 - b] == kept[-1 - b]:
        b += 1
    replaced = old[a:len(old) - b].strip()
    return replaced if len(re.findall(r"\w+", replaced)) > 1 else ""     # not a capital or a stop changed


def renumber_notes(text, new_notes):
    """Number a page's notes, its own and the second edition's, in the order of their markers."""
    own = {int(n): t for n, t in re.findall(NOTE_IN + r"(\d)" + NOTE_OUT + r"= (.+?)(?=\n\n|\Z)", text, re.S)}
    text = re.sub(r"\n*" + NOTE_IN + r"\d" + NOTE_OUT + r"= .+?(?=\n\n|\Z)", "", text, flags=re.S)
    order = []

    def mark(m):
        order.append(own[int(m.group(2))] if m.group(1) == NOTE_IN else new_notes[int(m.group(2)) - 1])
        return NOTE_IN + str(len(order)) + NOTE_OUT
    text = re.sub("(" + NOTE_IN + "|" + NEW_NOTE + r")(\d+)(?:" + NOTE_OUT + "|" + NEW_NOTE_OUT + ")", mark, text)
    if len(order) > 9:
        sys.exit("a page with more than nine notes")
    return text.rstrip() + "".join(f"\n\n{NOTE_IN}{k}{NOTE_OUT}= {t}" for k, t in enumerate(order, 1)) + "\n\n"


def load_pages(italics=True):
    raw = OCR.read_text(encoding="utf-8")
    pages = {int(n): body for n, body in re.findall(r"<!-- Page (\d+) -->\n(.*?)(?=<!-- Page |\Z)", raw, re.S)}
    pages.update(FADED_PAGES)
    for pdf, (first, last, table) in TABLES.items():
        a, b = pages[pdf].index(first), pages[pdf].index(last) + len(last)
        if pages[pdf].count(first) != 1 or pages[pdf].count(last) != 1:
            sys.exit(f"TABLES: scan page {pdf}: the list's first or last line is not found once")
        pages[pdf] = pages[pdf][:a] + table + pages[pdf][b:]
    for pdf, wrong, right in PROOFREADING + index_corrections():
        n = pages[pdf].count(wrong)
        if n != 1:
            sys.exit(f"PROOFREADING: {wrong!r} occurs {n} times on scan page {pdf}, not once")
        pages[pdf] = pages[pdf].replace(wrong, right)
    notes = footnotes()
    for pdf in pages:
        # the OCR's own footnotes (a block that starts with a marker) give way to the checked list
        blocks = re.split(r"(\n\s*\n)", pages[pdf])
        # and so does a note the OCR gave without its marker, as if it were text
        starts = [start_key(t) for _, t in notes.get(pdf, [])]
        pages[pdf] = "".join(b for b in blocks if not (MARKER.match(b.strip()) and b.strip().startswith("$"))
                             and not (b.strip() and start_key(b) in starts))
        pages[pdf] = MARKER.sub(lambda m: NOTE_IN + m.group(1) + NOTE_OUT, pages[pdf])
        pages[pdf] = MD_ITALIC.sub(r"<i>\1</i>", pages[pdf])
        if pdf in INDEX_PAGES:     # the OCR reads the index's ranges as "273.5" or "183—4"
            pages[pdf] = re.sub(r"(?<=\d)[.—](?=\d)", "-", pages[pdf])
        pages[pdf] = FRACTION.sub(lambda m: m.group(1) + FRACTIONS[m.group(2, 3)], pages[pdf])
        # the notes go at the foot of the page, as printed, so that the italics finder sees them too
        for n, t in notes.get(pdf, []):
            pages[pdf] = pages[pdf].rstrip() + f"\n\n{NOTE_IN}{n}{NOTE_OUT}= {t}\n\n"
    if italics:
        apply_italics(pages)
    # the second edition's additions go in last, so that the lists above find the first edition's text as it was
    new_notes = {}
    for pdf, old, new, _ in second_edition()[0]:
        n = pages[pdf].count(old)
        if n != 1:
            sys.exit(f"text/second-edition.md: {old!r} occurs {n} times on scan page {pdf}, not once")
        new = added_markup(new, new_notes.setdefault(pdf, []))
        replaced = first_edition_words(old, new)
        if replaced:            # a rewrite: its span keeps the first edition's words, for the checks
            new = new.replace(ADD_IN, ADD_IN + FIRST_IN + replaced + FIRST_OUT, 1)
        pages[pdf] = pages[pdf].replace(old, new)
    for pdf, notes in new_notes.items():
        if notes:
            pages[pdf] = renumber_notes(pages[pdf], notes)
    return pages


IMG = re.compile(r'<div[^>]*>\s*<img[^>]*>\s*</div>|<img[^>]*>')
CENTRED = re.compile(r'^<div style="text-align: center;">(.*?)</div>$', re.S)
FOOTNOTE = re.compile(NOTE_IN + r"(\d)" + NOTE_OUT + r"= (.+)", re.S)
TABLE = re.compile(r"^<table.*</table>$", re.S)
PAGE_NUMBER = re.compile(r"^\d{1,3}$")          # a printer's signature mark, or a page number the OCR kept


def heading_key(s):
    """A heading's letters, for matching the OCR's heading against the contents whatever its case and spacing."""
    return re.sub(r"[^a-z]", "", s.lower().replace("’", "").replace("'", ""))


def blocks_of(text):
    """Split a page into blocks: ('p', text), ('h', text), ('fig', n), ('note', (n, text)), ('table', html)."""
    out = []
    for b in re.split(r"\n\s*\n", text):
        b = b.strip()
        if not b or b == "---" or PAGE_NUMBER.match(b):
            continue
        b = IMG.sub("", b).strip()
        if not b:
            continue
        if TABLE.match(b):
            out.append(("table", b))
            continue
        m = CENTRED.match(b)
        if m:
            f = re.fullmatch(r"F(?:ig|IG)\.\s*(\d+)\.?", m.group(1).strip())
            if f:
                out.append(("fig", int(f.group(1))))
            continue                                     # labels from inside a figure
        m = FOOTNOTE.match(b)
        if m:
            out.append(("note", (int(m.group(1)), join_lines(m.group(2)))))
            continue
        f = re.fullmatch(r"F(?:ig|IG)\.\s*(\d+)\.?", b)
        if f:
            out.append(("fig", int(f.group(1))))         # a caption the OCR did not centre
            continue
        if b.startswith("#"):
            out.append(("h", join_lines(b.lstrip("#").strip())))
            continue
        out.append(("p", join_lines(b)))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Words
# ---------------------------------------------------------------------------------------------------------------

VOCAB = set()


def build_vocab(pages):
    for t in pages.values():
        VOCAB.update(w.lower() for w in re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)*", t))


def join_hyphen(left, right):
    """Join a word split at a line or page end: keep the hyphen only where the book uses the hyphenated form."""
    a = re.search(r"([A-Za-z]+)-$", left)
    b = re.match(r"([A-Za-z]+)", right)
    if a and b:
        whole, hyph = (a.group(1) + b.group(1)).lower(), (a.group(1) + "-" + b.group(1)).lower()
        if hyph in VOCAB and whole not in VOCAB:
            return left + right
    return left[:-1] + right


def join_lines(b):
    lines = [l.strip() for l in b.split("\n") if l.strip()]
    s = lines[0] if lines else ""
    for l in lines[1:]:
        s = join_hyphen(s, l) if s.endswith("-") and not s.endswith("--") else s + " " + l
    return s


def double_quotes(s):
    """Curl the straight double quotes of one paragraph. A mark after a space, a dash, a bracket, an italic tag or the
    start opens; one before a space or punctuation closes. The OCR sometimes spaces a mark on both sides
    (`the " images " is`): that one is decided by whether a quotation is open."""
    out, open_, i = [], False, 0
    for m in re.finditer(r' *["“”] *', s):
        before = s[:m.start()]
        after = s[m.end():m.end() + 1]
        spaced_before = m.group().startswith(" ") or not before or before[-1] in "(—[\x04\x01\x10" or before.endswith("<i>")
        spaced_after = (m.group().endswith(" ") or not after or after in ".,;:!?)]—\x03\x11" + NOTE_IN
                        or s[m.end():].startswith("</i>"))
        if "“" in m.group() or "”" in m.group():        # curled already: keep it, and count it
            opening = "“" in m.group()
        elif re.search(r"[:;]$", s[:m.start()].rstrip()) and after.isupper():   # enquired : " Did
            opening = True
        elif spaced_before and not spaced_after:
            opening = True
        elif spaced_after and not spaced_before:
            opening = False
        else:
            opening = not open_
        out.append(s[i:m.start()])
        if opening:
            out.append((" " if m.group().startswith(" ") and before else "") + "“")
        else:
            out.append("”" + (" " if m.group().endswith(" ") and after not in ",;:!?)]" else ""))
        open_, i = opening, m.end()
    out.append(s[i:])
    return "".join(out)


def typeset(s):
    """Escape, then set quotation marks, apostrophes, dashes and spacing."""
    s = html.unescape(s)
    s = flat_italics(s.replace("<i>", "\x01").replace("</i>", "\x02"))
    s = html.escape(s, quote=False)
    s = s.replace("\x01", "<i>").replace("\x02", "</i>")
    s = re.sub(r"\s+([:;!?])", r"\1", s)                       # "then :" -> "then:"
    s = re.sub(r"\s+,", ",", s)
    s = s.replace("--", "—")
    s = re.sub(r"\s*—\s*", "—", s)
    s = re.sub(r"(?<=\w)\.\.\.(?=\w)", ". . . ", s)            # an elision run on to the next letter: "S...M"
    s = re.sub(r"\.\s?\.\s?\.", ". . .", s)
    s = s.replace("''", '"').replace("‘‘", "“").replace("’’", "”")
    s = double_quotes(s)
    s = re.sub(r"“\s+", "“", s)
    s = re.sub(r"\s+”", "”", s)
    s = re.sub(r"(^|[\s(—\[“\x04\x01\x10]|<i>)'", lambda m: m.group(1) + "‘", s)
    s = s.replace("'", "’")
    s = re.sub(r"‘\s+", "‘", s)
    s = re.sub(r"\s+’(?=[\s,.;:—”)]|$)", "’", s)
    s = re.sub(r"\s+" + NOTE_IN, NOTE_IN, s)                    # a marker sits on its word
    s = re.sub(r"\s{2,}", " ", s).strip()
    s = re.sub(r"\s*" + VERSE_LINE + r"\s*", "<br/>", s)
    s = s.replace(VERSE_INDENT, '<span class="verse-indent"></span>')
    return re.sub(r"\x03([^\x04]+)\x04", lambda m: pb(m.group(1)), s)


def flat_italics(s):
    """Italics inside italics are just italics."""
    out, depth = [], 0
    for ch in s:
        if ch == "\x01":
            depth += 1
            if depth > 1:
                continue
        elif ch == "\x02":
            depth -= 1
            if depth > 0:
                continue
        out.append(ch)
    return "".join(out)


def small_caps_opening(s):
    """The book sets the first word of a chapter or section in capitals ("THE origins …"): show it in small
    capitals."""
    m = re.match(r"([“\"‘]?)((?:A )?[A-Z][A-Z’']+)(?=[\s,.:;—])", s)        # “THE interior …; A PARALLEL
    if m:
        q, w = m.groups()
        return q + f'<span class="sc">{w[0]}{w[1:].lower()}</span>' + s[m.end():]
    return s


# ---------------------------------------------------------------------------------------------------------------
# Building the text
# ---------------------------------------------------------------------------------------------------------------

def pb(label):
    return (f'<span class="pb" id="p{label}" epub:type="pagebreak" role="doc-pagebreak" '
            f'aria-label="Page {label}" title="Page {label}"></span>')


def runs_on(prev, text):
    """Does `text` continue the paragraph `prev`? When `prev` stops mid-sentence, or `text` starts in lower case
    (a page that ends with a full stop after an abbreviation, "the S.D.", or a closing quotation mark)."""
    prev = re.sub(r"\x03[^\x04]*\x04|</?i>|[\x05\x10\x11]|" + NOTE_IN + r"\d" + NOTE_OUT, "", prev).rstrip()
    if not prev or prev.upper() == prev:
        return False
    if re.match(r"(\x03[^\x04]*\x04)*[a-z]", text):
        return True
    if prev.endswith("-") and not prev.endswith("--"):
        return True
    return bool(re.search(r"[A-Za-z0-9,;—]$", prev))


class Section:
    """One file of the book: paragraphs flow from page to page; page markers go where each printed page starts."""

    def __init__(self, file, title):
        self.file, self.title = file, title
        self.items = []            # [kind, text, marks]
        self.pending = []          # page markers waiting for the next block
        self.notes = []            # (scan page, number, text) in the order they are printed
        self.labels = []

    def page(self, label):
        if label:
            self.pending.append(f"\x03{label}\x04")
            self.labels.append(label)

    def flush(self):
        """Page markers of blank pages at the end of the section go after its last paragraph."""
        if self.pending:
            for it in reversed(self.items):
                if it[0] == "p":
                    it[1] += "".join(self.pending)
                    break
            self.pending = []

    def add(self, kind, text, joinable=True):
        marks = "".join(self.pending)
        self.pending = []
        k = len(self.items) - 1
        while k >= 0 and self.items[k][0] in ("fig", "newfig", "plate", "table"):     # set in the text, or at the foot of the page
            k -= 1
        last = self.items[k] if k >= 0 else None
        # a quotation in small print after a line of the main text ("And again;") starts a paragraph of its own
        new_size = (kind == "p" and last and text.startswith(SMALL)
                    and not re.sub("^(\x03[^\x04]*\x04)*", "", last[1]).startswith(SMALL))
        if kind == "p" and joinable and last and last[0] == "p" and not new_size and runs_on(last[1], text.lstrip(SMALL)):
            text = text.lstrip(SMALL)
            if last[1].rstrip().endswith("</i>") and text.startswith("<i>"):
                last[1], text = last[1].rstrip()[:-4], text[3:]      # italics running on across the page
            if last[1].rstrip().endswith("-"):
                left = last[1].rstrip()
                joined = join_hyphen(left, text)
                last[1] = joined[:len(left) - 1] + marks + joined[len(left) - 1:]
            else:
                last[1] = last[1].rstrip() + " " + marks + text
            return
        self.items.append([kind, marks + text if kind in ("p", "h", "h2") else text,
                           marks if kind not in ("p", "h", "h2") else ""])


def build_sections(pages):
    title = Section("title.xhtml", "Title Page")
    for pdf in (5, 6, 9, 10):
        title.page(page_label(pdf))
    foreword = Section("foreword.xhtml", "Foreword")
    preface = Section("preface.xhtml", "Author’s Preface")
    contents = Section("contents.xhtml", "Contents")
    plates = Section("plates.xhtml", "Plates")
    index = Section("index.xhtml", "Index")
    chapters = []
    starts = {pdf: (roman, name, secs) for roman, name, pdf, secs in CHAPTERS}
    small = small_print()
    current = None
    for pdf in sorted(pages):
        if pdf in SKIP_PAGES or pdf < 11 or pdf > 410:
            continue
        label = page_label(pdf)
        if 19 <= pdf <= 21:
            contents.page(label)              # the contents and the list of plates are rebuilt
            continue
        if pdf == 23:
            plates.page(label)
            continue
        if pdf in FOREWORD_PAGES:
            current = foreword
        elif pdf in PREFACE_PAGES:
            current = preface
        elif pdf in starts:
            roman, name, secs = starts[pdf]
            current = Section(f"ch{len(chapters) + 1:02d}.xhtml", f"Chapter {roman}")
            current.roman, current.name, current.sections = roman, name, secs
            current.section_keys = {heading_key(s): s for s in secs}
            current.found = []
            chapters.append(current)
        elif pdf in INDEX_PAGES:
            current = index
        current.page(label)
        if pdf in INDEX_PAGES:
            # one entry a line; the column heads ("PAGE") and the page's title are dropped by render_index
            for line in pages[pdf].splitlines():
                line = line.strip().lstrip("#").strip()
                if line and line != "---":
                    current.items.append(["p", "".join(current.pending) + line, pdf])
                    current.pending = []
            continue
        page_notes = []
        for kind, text in blocks_of(pages[pdf]):
            if kind == "note":
                page_notes.append((pdf, *text))
                continue
            if kind in ("h", "p") and current in chapters:
                key = heading_key(text)
                if re.fullmatch(r"chapter[ivxl]+", key) or key == heading_key(current.name):
                    continue                     # the chapter's number and title: the build makes its own
                if key in current.section_keys and len(text) < 60:
                    name = current.section_keys[key]
                    current.found.append(name)
                    current.add("h2" if name in DIVISIONS else "h", name)
                    continue
            if kind == "h":
                if current in (foreword, preface) and heading_key(text) in ("foreword", "authorspreface"):
                    continue
                kind = "p"                       # a line the OCR took for a heading
            if kind == "p" and any(start_key(text).startswith(k) for p, k in small if p == pdf):
                text = SMALL + text
            # the signature at the end of the Foreword and the Preface: short lines, each its own
            signature = current in (foreword, preface) and len(re.sub(r"<[^>]+>", "", text)) < 30
            current.add(kind, text, joinable=not signature)
        numbers = sorted(n for _, n, _ in page_notes)
        markers = sorted(int(n) for n in re.findall(NOTE_IN + r"(\d)" + NOTE_OUT + r"(?!=)", pages[pdf]))
        if numbers != markers:
            sys.exit(f"scan page {pdf}: footnote markers {markers} but notes {numbers}")
        if numbers and numbers != list(range(1, len(numbers) + 1)):
            sys.exit(f"scan page {pdf}: notes numbered {numbers}")
        current.notes += sorted(page_notes, key=lambda n: n[1])
        if pdf in PLATE_AFTER:
            current.add("plate", PLATE_AFTER[pdf])
    for sec in (foreword, preface, *chapters):
        sec.flush()
    for c in chapters:
        missing = [s for s in c.sections if s not in c.found]
        extra = [s for s in set(c.found) if c.found.count(s) > c.sections.count(s)]
        if missing or extra:
            sys.exit(f"Chapter {c.roman}: sections not found {missing}, found twice {extra}")
        if c.items and c.items[0][0] == "h":
            c.first_section = c.items.pop(0)     # the first section's heading is set under the chapter title
    return title, foreword, preface, contents, plates, chapters, index


# ---------------------------------------------------------------------------------------------------------------
# XHTML
# ---------------------------------------------------------------------------------------------------------------

def page_doc(title, body, extra_head=""):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head>
  <meta charset="UTF-8"/>
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" type="text/css" href="style.css"/>{extra_head}
</head>
<body>
{body}
</body>
</html>
"""


# Figures: number → (description for screen readers, width as a share of the text width)
FIG_ALT = {
    1: "A tall block of three cubes stacked one on another, their faces carved with double axes.",
    2: "A Masonic altar, a cube with horns at its corners and an open book on top, marked East above and West below; "
       "three stars round it stand for the lighted candles and a black dot on the north side for the vacancy.",
    3: "Two upright rods, each crossed near the top by four short bars.",
    4: "Three signs: (a) an upright line with a small circle at each end; (b) the same line with a triangle on it; "
       "(c) a square set on its point, divided by its diagonals.",
    5: "A short column, banded at the top.",
    6: "A tall column crossed by many bars, like a ladder.",
    7: "Ground-plan of King Solomon's temple: a narrow porchway opening into the longer temple, with the two pillars "
       "B and J as circles before the porch.",
    8: "Four signs on upright rods: (a) a rod with an X across its top; (b) a rod with two crossbars; (c) a rod with "
       "an open square across it; (d) a rod with a double axe.",
    9: "A double axe set upright on a stepped base.",
    10: "The lewis: wedge-shaped pieces of steel fitted into a dovetailed mortise in a stone, with a ring above "
        "to hoist it by.",
    11: "A circle with a vertical diameter and a horizontal one; lines from its foot to the ends of the horizontal "
        "diameter form triangles, with the points lettered.",
    12: "Two men side by side, an ancient Egyptian in the triangular apron and headdress, and a modern Mason in "
        "evening dress with the square apron.",
    13: "Two triangles, one pointing upward, numbered 1, 2, 3, and one pointing downward, numbered 4 to 7.",
    14: "Four drawings: in (a), (b) and (c) a man's torso with lines running up the spine, one, two and then three "
        "lines twining; (d) the caduceus, a winged staff with two snakes twined round it.",
    15: "A bird's-eye view in dashed lines of the Angels' temple: the figure of the forty-seventh proposition of "
        "Euclid, a triangle with a square on each side, with pyramids raised on the squares and a tetrahedron on "
        "the triangle.",
    16: "A five-pointed star.",
}
MEASURE = 2240    # the width of the printed text, in pixels of the 600 dpi crops


def figure(n, marks):
    img = f"fig{n:02d}.png"
    if not (FIGURES / img).exists():
        MISSING.append(img)
        return f'<div class="figure" id="fig{n}">{marks}<p class="figure-caption"><span class="sc">Fig</span>. {n}</p></div>'
    pixels = int.from_bytes((FIGURES / img).read_bytes()[16:20], "big")      # the PNG's width, from its header
    width = max(10, min(100, round(pixels * 100 / MEASURE)))                 # its printed size
    return (f'<div class="figure" id="fig{n}" style="width: {width}%">{marks}'
            f'<p class="figure-img"><img src="images/{img}" alt="{html.escape(FIG_ALT.get(n, f"Figure {n}"))}"/></p>'
            f'<p class="figure-caption"><span class="sc">Fig</span>. {n}</p></div>')


def plate(roman, marks=""):
    _, _, caption, _ = PLATES[roman]
    n = ROMAN.index(roman.lower()) + 1
    img = f"plate{n:02d}.jpg"
    cap = (f'<p class="figure-caption"><span class="sc">Plate</span> {roman}</p>'
           + "".join(f'<p class="plate-title">{typeset(c)}</p>' for c in caption))
    if not (PLATES_DIR / img).exists():
        MISSING.append(img)
        return f'<div class="plate" id="plate{roman}">{marks}{cap}</div>'
    return (f'<div class="plate" id="plate{roman}">{marks}<p class="figure-img"><img src="images/{img}" '
            f'alt="Plate {roman}: {html.escape(" ".join(caption))}"/></p>{cap}</div>')


MISSING = []


def clean_table(t, marks):
    """A table from the OCR: keep its rows and cells and their spans, drop the OCR's inline styles."""
    t = re.sub(r"<(table|tr|td|th)\b([^>]*)>",
               lambda m: "<" + m.group(1) + "".join(f' {a}="{v}"' for a, v in
                                                    re.findall(r'(colspan|rowspan|class)="?([\w ]+)"?', m.group(2))) + ">", t)
    t = re.sub(r"<td([^>]*)>(.*?)</td>", lambda m: f"<td{m.group(1)}>" + typeset(m.group(2)) + "</td>", t, flags=re.S)
    t = re.sub(r'<table(?: class="([^"]*)")?>', lambda m: f'<table class="{" ".join(["book-table", *(m.group(1) or "").split()])}">',
               t, count=1)
    return f'<div class="table-wrap">{marks}{t}</div>'


def render_items(sec, refs=None):
    out = []
    refs = [] if refs is None else refs
    first = True
    for kind, text, marks in sec.items:
        if kind == "fig":
            out.append(figure(text, typeset(marks)))
            continue
        if kind == "plate":
            out.append(plate(text, typeset(marks)))
            continue
        if kind == "newfig":
            out.append(new_figure(text, typeset(marks)))
            continue
        if kind == "table":
            out.append(clean_table(text, typeset(marks)))
            continue
        small_type = SMALL in text
        t = typeset(text.replace(SMALL, ""))
        if kind == "h":
            out.append(f'<h3 class="subheading" id="s{len(out)}">{t}</h3>')
            first = True
            continue
        if kind == "h2":
            out.append(f'<h2 class="section-heading division" id="s{len(out)}">{t}</h2>')
            first = True
            continue

        def mark(m):
            refs.append(m.group(1))
            k = len(refs)
            return (f'<a class="fn-ref" epub:type="noteref" role="doc-noteref" id="ref{k}" '
                    f'href="#note{k}">{m.group(1)}</a>')
        t = re.sub(NOTE_IN + r"(\d)" + NOTE_OUT, mark, t)
        t = re.sub(r"\bO LORD\b", 'O <span class="sc">Lord</span>', t)      # p. 305, in small capitals
        if first:
            t = after_marks(t, small_caps_opening)
        t, whole = added(t)
        cls = " ".join(c for c, on in (("first", first), ("small-print", small_type), ("verse", "<br/>" in t),
                                       ("added", whole)) if on)
        out.append(f'<p class="{cls}">{t}</p>' if cls else f"<p>{t}</p>")
        first = False
    return out, len(refs)


def added(t):
    """A paragraph the second edition added (the whole of it: True), or words it added in one (a span)."""
    pb = r"((?:<span class=\"pb\"[^>]*></span>)*)"
    m = re.fullmatch(pb + ADD_IN + "([^" + ADD_IN + ADD_OUT + "]*)" + ADD_OUT + pb, t, re.S)
    if m:
        return m.group(1) + m.group(2) + m.group(3), True
    t = re.sub(ADD_IN + FIRST_IN + "([^" + FIRST_OUT + "]*)" + FIRST_OUT,
               lambda m: f'<span class="added" data-first-edition="{html.escape(re.sub("<[^>]+>", "", m.group(1)))}">', t)
    return t.replace(ADD_IN, '<span class="added">').replace(ADD_OUT, "</span>"), False


# figures the second edition added: (file in artwork/figures, caption, description, width in % of the text)
NEW_FIGURES = {"triple-tau": ("The Triple Tau", "Three tau crosses joined in one figure: a T standing upright on "
                              "the crossbar of an H, all drawn in outline.", 28)}


def new_figure(name, marks):
    caption, alt, width = NEW_FIGURES[name]
    return (f'<div class="figure added-figure" id="{name}" style="width: {width}%">{marks}'
            f'<p class="figure-img"><img src="images/{name}.png" alt="{html.escape(alt)}"/></p>'
            f'<p class="figure-caption">{caption}</p></div>')


def after_marks(t, f):
    """Apply f to a paragraph's text after any page markers it starts with."""
    m = re.match(r"((?:<span class=\"pb\"[^>]*></span>)*)(.*)", t, re.S)
    return m.group(1) + f(m.group(2))


def notes_html(sec, nrefs):
    if len(sec.notes) != nrefs:
        sys.exit(f"{sec.file}: {nrefs} footnote markers but {len(sec.notes)} footnotes")
    if not sec.notes:
        return ""
    asides = []
    for k, (pdf, n, text) in enumerate(sec.notes, 1):
        body, new = added(typeset(text))
        t = f'<a class="fn-back" href="#ref{k}" title="Back to the text">{n}</a> ' + body
        t += f' <span class="fn-page">(p. {page_label(pdf)}{", second edition" if new else ""})</span>'
        cls = ' class="added"' if new else ""
        asides.append(f'<aside class="footnote" epub:type="footnote" role="doc-footnote" id="note{k}"><p{cls}>{t}</p>'
                      '</aside>')
    return ('<section class="footnotes" epub:type="footnotes" role="doc-endnotes">'
            '<h2 class="footnotes-heading">Footnote' + ("s" if len(asides) > 1 else "") + "</h2>"
            + "\n".join(asides) + "</section>")


def header(kicker, h1, sub=None):
    return ('<div class="chapter-header">'
            + (f'<p class="chapter-kicker">{kicker}</p>' if kicker else "")
            + f"<h1>{h1}</h1>"
            + (f'<p class="chapter-subtitle">{sub}</p>' if sub else "")
            + '<p class="chapter-fleuron" aria-hidden="true">❦</p></div>')


def signed(sec):
    """The Foreword and the Preface end with a signature, a place and a date: short lines."""
    sigs = []
    while sec.items and sec.items[-1][0] == "p" and len(re.sub(r"\x03[^\x04]*\x04", "", sec.items[-1][1])) < 40:
        sigs.insert(0, sec.items.pop())
    return sigs


def render_signed(sec, heading):
    sigs = signed(sec)
    later, later_sigs = [], []
    if sigs and ADD_IN in sigs[-1][1] and sec.items and ADD_IN in sec.items[-1][1]:
        later_sigs, later = sigs, [sec.items.pop()]     # the second edition's note, signed after the first's signature
        sigs = signed(sec)
    body, n = render_items(sec)

    def line(t):
        t = added(typeset(t))[0]
        if re.fullmatch(r"[A-Z]{2,}( [A-Z]{2,})+", t):           # ANNIE BESANT, in small capitals
            return f'<p><span class="sc">{t.title()}</span></p>'
        return f"<p>{t}</p>"
    body.append('<div class="signature">' + "".join(line(t) for _, t, _ in sigs) + "</div>")
    for _, t, _ in later:
        body.append(f'<p class="added first">{added(typeset(t))[0]}</p>')
    if later_sigs:
        body.append('<div class="signature added">' + "".join(line(t) for _, t, _ in later_sigs) + "</div>")
    return page_doc(sec.title, header("", heading) + "\n".join(body) + notes_html(sec, n))


def title_page(sec):
    marks = typeset("".join(sec.pending))
    return page_doc("The Hidden Life in Freemasonry", f"""<div class="title-page" epub:type="titlepage">{marks}
  <p class="edition-tag">1926 · with the additions of the second edition · Anamnesis Edition</p>
  <h1 class="book-title">The Hidden Life<br/>in Freemasonry</h1>
  <hr class="ornament-rule"/>
  <p class="book-by">By</p>
  <p class="book-author">C. W. Leadbeater 33°</p>
  <p class="book-author-sub">Author of <i>The Hidden Side of Things</i>, <i>The Science of the Sacraments</i>,
  <i>The Masters and the Path</i>, etc., etc.</p>
  <p class="book-author-sub">With a Foreword by Annie Besant</p>
  <p class="colophon-small">Adyar, Madras, India: The Theosophical Publishing House · 1926</p>
  <p class="colophon-small">Anamnesis Edition {EDITION} · Prepared by {EDITOR}</p>
</div>""")


def frontispiece():
    return page_doc("Frontispiece", f'<div class="frontispiece-page">{plate("I")}</div>')


def chapter_ix():
    """The second edition's chapter IX, "The Higher Degrees", from text/second-edition.md."""
    c = Section("ch09.xhtml", "Chapter IX")
    c.roman, c.name, c.sections, c.found, c.added = "IX", "The Higher Degrees", [], [], True
    for b in re.split(r"\n\s*\n", second_edition()[1].strip()):
        figure_ = re.fullmatch(r"\[figure: ([\w-]+)\]", b)
        if b.startswith("### "):
            c.sections.append(b[4:].strip())
            c.add("h", b[4:].strip())
        elif figure_:
            c.add("newfig", figure_.group(1))
        elif b.startswith("| "):
            c.add("p", f" {VERSE_LINE} ".join(l[2:] for l in b.split("\n")), joinable=False)
        elif b.startswith("> "):
            c.add("p", SMALL + md_italic(b[2:]), joinable=False)
        else:
            c.add("p", md_italic(b), joinable=False)
    return c


def additions_page(where):
    """A list of everything the second edition adds, with the first edition's wording where it rewrites."""
    rows = []
    for pdf, old, new, remark in second_edition()[0]:
        label = page_label(pdf)
        words = re.findall(r"\{\+(.*?)\+\}", new, re.S)
        text = " ".join(re.sub(r"\[\^.*?\]|[*>|]", "", w).strip() for w in words)
        short = " ".join(text.split()[:14]) + (" …" if len(text.split()) > 14 else "")
        notes = len(re.findall(r"\[\^", new))
        what = f"{len(text.split())} words" + (f", {notes} note{'s' if notes > 1 else ''}" if notes else "")
        link = f'<a href="{where[label]}#p{label}">p. {label}</a>' if label in where else f"p. {label}"
        rows.append(f'<li>{link}: “{typeset(md_italic(short))}” <span class="toc-pg">{what}</span>'
                    + (f'<p class="toc-summary">{typeset(md_italic(remark))}</p>' if remark else "") + "</li>")
    return page_doc("The Second Edition", header("", "The Second Edition") + """
<p class="first readers-note">The second edition adds a chapter, a figure, and the passages, sentences and notes listed
here, all taken into this edition. In the text, a paragraph the second edition added has a rule in the margin, and
words it added inside a paragraph are underlined with dots; its notes say “second edition”. Two sentences it rewrote are
given in its wording, with the first edition’s below. The second edition’s “few trifling corrections” are not taken
over.</p>
<ul class="toc-list">
<li><a href="ch09.xhtml">Chapter IX: The Higher Degrees</a>, with a figure, the Triple Tau
<span class="toc-pg">a new chapter</span></li>
""" + "\n".join(rows) + "</ul>")


def chapter_doc(c):
    body, n = render_items(c)
    first = ""
    if getattr(c, "first_section", None):
        kind, text, _ = c.first_section
        m = re.match(r"((?:\x03[^\x04]*\x04)*)(.*)", text, re.S)
        first = typeset(m.group(1)) + f'<h3 class="subheading" id="s-first">{typeset(m.group(2))}</h3>'
        marks = ""
    else:
        marks = ""
    head = header(f"Chapter {c.roman}", typeset(c.name),
                  "Added in the second edition" if getattr(c, "added", False) else None)
    return page_doc(f"Chapter {c.roman}: {c.name}", marks + head + first + "\n".join(body) + notes_html(c, n)), n


INDEX_NO_NUMBER = {"Egyptian Lodge", "H.O.A.T.F."}   # headings printed without a page number; other lines without
                                                    # one run on to the next
INDEX_SUBENTRIES = ROOT / "proofreading" / "index-subentries.md"            # by find_index_levels.py
INDEX_SUBENTRIES_EXTRA = ROOT / "proofreading" / "index-subentries-extra.md"  # by hand


def index_key(text):
    """The first letters of an index line, for matching the OCR's line to Vision's."""
    return re.sub(r"[^a-z]", "", re.sub(r"\d.*", "", text.lower()))[:12]


def render_index(sec, where):
    """The book's index, its page numbers linked to the pages. Its sub-entries lost their indent in the OCR; they
    are listed by find_index_levels.py in proofreading/index-subentries.md, matched here by their first letters."""
    out = [header("", "Index"),
           '<p class="readers-note first">The 1926 index. Tap a page number to go to that page.</p>']
    pages_linked = 0

    def link(m):
        nonlocal pages_linked
        a, b = m.group(1), m.group(3)
        if a not in where:
            return m.group(0)
        pages_linked += 1
        return f'<a class="idx-link" href="{where[a]}#p{a}">{a}</a>' + (m.group(2) + b if b else "")

    letter, marks = "", ""
    items, carry = [], None
    for it in sec.items:                 # an entry too long for its column runs on to the next line, unnumbered
        if carry is not None:
            it = [it[0], join_hyphen(carry, it[1]) if carry.endswith("-") else carry + " " + it[1], it[2]]
            carry = None
        plain = re.sub(r"\x03[^\x04]*\x04", "", it[1]).strip()
        if plain and heading_key(plain) not in ("index", "page") and not re.search(r"\d", plain) \
                and plain not in INDEX_NO_NUMBER:
            carry = it[1]
            continue
        # a heading the book repeats at the head of the next column, to carry its sub-entries over
        if plain in INDEX_NO_NUMBER and any(re.sub(r"\x03[^\x04]*\x04", "", t).strip() == plain for _, t, _ in items):
            continue
        items.append(it)
    subs = {}
    for row in (INDEX_SUBENTRIES.read_text() + INDEX_SUBENTRIES_EXTRA.read_text()).splitlines():
        m = re.match(r"(\d+) \| (.+)", row)
        if m:
            subs.setdefault(int(m.group(1)), []).append(index_key(m.group(2)))

    def is_sub(line, pdf):
        line = re.sub(r"<[^>]+>", "", line)                 # a title in italics
        if line[:1].islower() or line[:1] in "“\"‘'(-":     # a line that starts small is always a sub-entry
            return True
        if re.match(r"[A-Z]{3,}\b", line):                 # a letter's first entry, in small caps
            return False
        key = index_key(line)
        return any(difflib.SequenceMatcher(None, key, k[:len(key)]).ratio() >= 0.65 for k in subs.get(pdf, []))

    def initial(line):
        return re.sub(r"[^A-Za-z]", "", re.sub(r"<[^>]+>", "", line))[:1].upper()     # not the i of an <i>

    # a letter opens where an entry and the two main entries after it agree on a later letter, so that one entry out
    # of order (or misread) does not open a letter of its own
    mains = [(i, initial(re.sub(r"\x03[^\x04]*\x04", "", t))) for i, (_, t, p) in enumerate(items)
             if not is_sub(re.sub(r"\x03[^\x04]*\x04", "", t).strip(), p)]
    opens, current = set(), ""
    for k, (i, c) in enumerate(mains):
        line = re.sub(r"\x03[^\x04]*\x04", "", items[i][1]).strip()
        if heading_key(line) in ("index", "page", ""):
            continue
        small_caps = re.match(r"[A-Z]{3,}\b", line)       # a letter's first entry opens in small caps, when the OCR saw it
        if c > current and (small_caps or all(c2 == c for _, c2 in mains[k + 1:k + 3])):
            opens.add(i)
            current = c
    letters = sorted({c for i, c in mains if i in opens})
    out.append('<p class="az-bar">' + " ".join(f'<a href="#idx-{c}">{c}</a>' for c in letters) + "</p>")
    for n, (kind, text, pdf) in enumerate(items + [["p", "".join(sec.pending), None]]):
        marks += "".join(re.findall(r"\x03[^\x04]*\x04", text))      # carried to the next entry
        line = re.sub(r"\x03[^\x04]*\x04", "", text).strip()
        if heading_key(line) in ("index", "page", ""):
            if marks and not line and kind == "p" and text == "".join(sec.pending):
                out.append(f'<p class="idx-pb">{typeset(marks)}</p>')
            continue
        if True:
            t = typeset(line)
            body = re.sub(r"(?<![\w-])(\d{1,3})(?:(-|–)(\d{1,3}))?(?![\w-])", link, t)
            sub = is_sub(line, pdf)
            first = initial(line)
            if n in opens:
                letter = first
                out.append(f'<h2 class="idx-letter" id="idx-{letter}">{letter}</h2>')
            out.append(f'<p class="idx-entry{" idx-sub" if sub else ""}">{typeset(marks)}{body}</p>')
            marks = ""
    return page_doc("Index", "\n".join(out)), pages_linked


# ---------------------------------------------------------------------------------------------------------------
# Packaging
# ---------------------------------------------------------------------------------------------------------------

# The book's references to its own pages, chapters and plates, which become links: (the text as built, the part that
# links, the target: a page number, "ch:II" or "plate:II").
REFERENCES = [("(See p. 175.)", "p. 175", "175")]     # in chapter IX, the second edition's


def link_references(docs, chapters):
    page_file = {pid: f for f, x in docs.items() for pid in re.findall(r'id="p([^"]+)"', x)}
    plate_file = {r: f for f, x in docs.items() for r in re.findall(r'id="plate([IVX]+)"', x)}
    chapter_file = {c.roman: c.file for c in chapters}
    for text, part, target in REFERENCES:
        kind, _, t = target.partition(":")
        href = (chapter_file[t] if kind == "ch" else f"{plate_file[t]}#plate{t}" if kind == "plate"
                else f"{page_file[target]}#p{target}")
        found = [f for f, x in docs.items() if x.count(text) == 1]
        if len(found) != 1 or sum(x.count(text) for x in docs.values()) != 1:
            sys.exit(f"REFERENCES: {text!r} is not in the book exactly once")
        f = found[0]
        docs[f] = docs[f].replace(text, text.replace(part, f'<a class="xref" href="{href}">{part}</a>', 1))


# The Anamnesis Edition: its number (raise it for each release) and who prepared it
EDITION, EDITION_YEAR, EDITOR = "1.4", "2026", "Daniel Stout II"
REPO = "https://github.com/djstout/the-hidden-life-in-freemasonry"


def edition_credit():
    return (f'<h2 class="section-heading">This Edition</h2>'
            f'<p class="first">Anamnesis Edition {EDITION}, {EDITION_YEAR}. Prepared by {EDITOR}.</p>'
            f'<p>The latest version, the scan it was made from and the scripts that build it are at '
            f'<a href="{REPO}">{REPO.removeprefix("https://")}</a>, where you can also report a mistake.</p>')


def about_page():
    return page_doc("About This Edition", header("", "About This Edition") + """
<p class="first">This Anamnesis Edition follows the first edition of <i>The Hidden Life in Freemasonry</i>, published
by the Theosophical Publishing House at Adyar, Madras, in 1926, and takes in what the second edition (1928) adds: a
chapter, “The Higher Degrees”, which comes in as chapter IX (the first edition’s IX and X become X and XI), with a
figure, the Triple Tau, and some twenty passages, sentences and notes in the other chapters. In the text a paragraph the
second edition added has a rule in the margin, and words it added inside a paragraph are underlined with dots; its notes
say “second edition”, and the page “The Second Edition” at the back lists every addition. Where it rewrites a sentence,
which it does twice, its wording is given, and the first edition’s is on that page. Its “few trifling corrections” are
not taken over, and the index, the book’s own, does not cover the additions.</p>
<p>No scan of the second edition is to be had. Its additions are taken from a retyped text of it (Internet Archive,
<i>The Hidden Life in Freemasonry</i> by C. W. Leadbeater, a transcription of the 1926 “Second Edition”), read through
for the retyping’s slips (“slowing” for showing, “map” for may, “zee” for we), which are put right. The rolled plate,
“The Masonic Temple”, which is missing from the copy of the first edition, is taken from the same source, at the low
resolution it has there.</p>
<p>The text was read from Google’s scan of the University of Michigan’s copy and checked against two further
readings of the same scan, and against a retyped text of the second edition. The footnotes, which the reading of the scan mostly lost, were read off the page one by
one. The figures and plates are cropped from the scan; the five plates the book prints sideways
(I, II, V, VII and XI) are turned upright. The 1926 page numbers are kept: your reader’s “go to page”
uses them, and the book’s index links to its pages. The long quotations, which the book sets in smaller type, are
smaller here too, and the list of the forty qualities (pp. 292–3) is set as a table. A former reader’s pencilled note
at the foot of p. 38 is left out.</p>
<p>Three pages face a plate and are too faded in the scan to read whole (pp. 154, 210 and 322). Their text is taken
from the second edition, checked word by word against what the scan still shows; where the two editions differ, the
first is followed.</p>
<p>The index is the book’s own. Where it gives a wrong page, the right one is put in, so that the link goes there:
“Consecration, incense used at” (printed 182, for 132), “Elementals” (168-0, for 168-70) and “Fire, the sacred”
(182-3, for 132-3). “Mauls” is printed “Manls”.</p>
<p>The book is in the public domain: C. W. Leadbeater died in 1934 and Annie Besant in 1933. The plates and figures
are not signed; the author’s preface thanks the Rev. E. Warner and Mrs. M. R. St. John for drawing the
illustrations.</p>""" + edition_credit())


def contents_page(chapters, sec):
    marks = typeset("".join(sec.pending))
    rows = [f'{marks}<h2 class="toc-group">Front Matter</h2><ul class="toc-list">',
            '<li><a href="plates.xhtml">Plates</a></li>',
            '<li><a href="foreword.xhtml">Foreword</a></li>',
            '<li><a href="preface.xhtml">Author’s Preface</a></li></ul>',
            '<h2 class="toc-group">Chapters</h2><ul class="toc-list">']
    for c in chapters:
        where = f"p. {c.labels[0]}" if c.labels else "second edition"
        rows.append(f'<li><a href="{c.file}">Chapter {c.roman}: {typeset(c.name)}</a> '
                    f'<span class="toc-pg">{where}</span>'
                    f'<p class="toc-summary">{typeset(". ".join(c.sections))}.</p></li>')
    rows.append("</ul>")
    rows.append('<h2 class="toc-group">Back Matter</h2><ul class="toc-list">'
                '<li><a href="additions.xhtml">The Second Edition</a></li>'
                '<li><a href="index.xhtml">Index</a></li>'
                '<li><a href="about.xhtml">About This Edition</a></li></ul>')
    return page_doc("Contents", header("Anamnesis Edition", "Contents") + "\n".join(rows))


def plates_page(sec, plate_file):
    marks = typeset("".join(sec.pending))
    rows = []
    for roman, (_, after, caption, coloured) in PLATES.items():
        where = "Frontispiece" if after is None else f"facing p. {page_label(after)}"
        rows.append(f'<li><a href="{plate_file[roman]}#plate{roman}">{roman}. {typeset(" ".join(caption))}</a>'
                    f'{" (coloured)" if coloured else ""} <span class="toc-pg">{where}</span></li>')
    rows.insert(0, '<li><a href="#rolled">Rolled: The Masonic Temple</a> (coloured)</li>')
    rolled = ('<div class="plate" id="rolled"><p class="figure-img"><img src="images/plate00.jpg" alt="The Masonic '
              'Temple: a long pillared hall in a Greek style, the Brethren seated along its sides, seen from one '
              'end."/></p><p class="figure-caption">Rolled plate</p><p class="plate-title">The Masonic Temple</p>'
              '<p class="readers-note">The book’s list of plates begins with this one, issued rolled; it is not in '
              'the copy this edition was made from, and is taken from the second edition (its Plate 0) at the low '
              'resolution of the Internet Archive’s copy.</p></div>')
    return page_doc("Plates", header("", "Plates") + marks + '<ul class="toc-list">' + "".join(rows) + "</ul>" + rolled)


def nav_doc(chapters, page_targets):
    toc = ['<li><a href="plates.xhtml">Plates</a></li>',          # in the book's order: the list follows the contents
           '<li><a href="foreword.xhtml">Foreword</a></li>',
           '<li><a href="preface.xhtml">Author’s Preface</a></li>']
    for c in chapters:
        toc.append(f'<li><a href="{c.file}">Chapter {c.roman}: {typeset(c.name)}</a></li>')
    toc += ['<li><a href="additions.xhtml">The Second Edition</a></li>', '<li><a href="index.xhtml">Index</a></li>',
            '<li><a href="about.xhtml">About This Edition</a></li>']
    plist = "\n".join(f'<li><a href="{f}#p{l}">{l}</a></li>' for l, f in page_targets)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head><meta charset="UTF-8"/><title>Contents</title><link rel="stylesheet" type="text/css" href="style.css"/></head>
<body>
<nav epub:type="toc" id="toc"><h1>Contents</h1><ol>
{chr(10).join(toc)}
</ol></nav>
<nav epub:type="page-list" id="page-list" hidden="hidden"><h1>Pages</h1><ol>
{plist}
</ol></nav>
<nav epub:type="landmarks" id="landmarks" hidden="hidden"><h1>Landmarks</h1><ol>
<li><a epub:type="titlepage" href="title.xhtml">Title Page</a></li>
<li><a epub:type="toc" href="contents.xhtml">Contents</a></li>
<li><a epub:type="bodymatter" href="ch01.xhtml">Chapter I</a></li>
<li><a epub:type="index" href="index.xhtml">Index</a></li>
</ol></nav>
</body>
</html>
"""


def opf(files, images):
    modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    items = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
             '<item id="css" href="style.css" media-type="text/css"/>']
    for f in files:
        items.append(f'<item id="{Path(f).stem}" href="{f}" media-type="application/xhtml+xml"/>')
    for img in images:
        mt = "image/jpeg" if img.endswith(".jpg") else "image/png"
        props = ' properties="cover-image"' if img == "cover.jpg" else ""
        items.append(f'<item id="img-{Path(img).stem}" href="images/{img}" media-type="{mt}"{props}/>')
    spine = "\n".join(f'<itemref idref="{Path(f).stem}"/>' for f in files)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bookid">{BOOK_ID}</dc:identifier>
<dc:title>The Hidden Life in Freemasonry</dc:title>
<dc:creator>C. W. Leadbeater</dc:creator>
<dc:contributor>Annie Besant</dc:contributor>
<dc:contributor id="editor">{EDITOR}</dc:contributor>
<meta refines="#editor" property="role" scheme="marc:relators">edt</meta>
<dc:language>en</dc:language>
<dc:date>1926</dc:date>
<dc:publisher>Anamnesis Edition</dc:publisher>
<dc:description>The first edition (Adyar, Madras: The Theosophical Publishing House, 1926), with a foreword by Annie Besant, rebuilt from a scan, with the additions of the second edition (1928): a chapter on the higher degrees and some twenty passages, marked in the text.</dc:description>
<dc:source>https://books.google.com/books?id=sgrOAAAAMAAJ</dc:source>
<meta property="dcterms:modified">{modified}</meta>
<meta property="schema:accessMode">textual</meta>
<meta property="schema:accessMode">visual</meta>
<meta property="schema:accessModeSufficient">textual</meta>
<meta property="schema:accessibilityFeature">structuralNavigation</meta>
<meta property="schema:accessibilityFeature">printPageNumbers</meta>
<meta property="schema:accessibilityFeature">alternativeText</meta>
<meta property="schema:accessibilityFeature">index</meta>
<meta property="schema:accessibilityHazard">none</meta>
<meta property="schema:accessibilitySummary">Headings, linked footnotes, the printed page numbers, the book's index linked to its pages, and a description of every figure and plate.</meta>
<meta property="pageBreakSource">The Hidden Life in Freemasonry, Theosophical Publishing House, 1926</meta>
</metadata>
<manifest>
{chr(10).join(items)}
</manifest>
<spine>
{spine}
</spine>
</package>
"""


def with_dimensions(doc):
    """Give every image its width and height, which KOReader needs to lay out a page before the image loads."""
    def add(m):
        tag = m.group(0)
        src = re.search(r'src="images/([^"]+)"', tag)
        if " width=" in tag or not src:
            return tag
        name = src.group(1)
        with Image.open(COVER if name == "cover.jpg" else (PLATES_DIR / name if (PLATES_DIR / name).exists() else FIGURES / name)) as im:
            w, h = im.size
        return tag.replace("<img ", f'<img width="{w}" height="{h}" ', 1)
    return re.sub(r"<img [^>]*>", add, doc)


def main():
    pages = load_pages()
    build_vocab(pages)
    title, foreword, preface, contents, plates_sec, chapters, index = build_sections(pages)
    chapters.insert(8, chapter_ix())                           # the second edition's chapter, after the Third Degree
    for k, c in enumerate(chapters, 1):
        c.file = f"ch{k:02d}.xhtml"
    sections = [title, foreword, preface, contents, plates_sec] + chapters + [index]
    page_targets = [(l, s.file) for s in sections for l in s.labels]

    docs = {}
    if COVER.exists():
        docs["cover.xhtml"] = page_doc("Cover", '<div class="cover"><img src="images/cover.jpg" alt="Cover"/></div>')
    docs["frontispiece.xhtml"] = frontispiece()
    docs["title.xhtml"] = title_page(title)
    docs["contents.xhtml"] = contents_page(chapters, contents)
    docs["plates.xhtml"] = ""                                   # filled in below, once the plates are placed
    docs["foreword.xhtml"] = render_signed(foreword, "Foreword")
    docs["preface.xhtml"] = render_signed(preface, "Author’s Preface")
    nfoot = len(foreword.notes) + len(preface.notes)
    for c in chapters:
        docs[c.file], n = chapter_doc(c)
        nfoot += n
    where = {l: f for l, f in page_targets}
    docs["additions.xhtml"] = additions_page(where)
    docs["index.xhtml"], linked = render_index(index, where)
    docs["about.xhtml"] = about_page()
    plate_file = {r: f for f, x in docs.items() for r in re.findall(r'id="plate([IVX]+)"', x)}
    docs["plates.xhtml"] = plates_page(plates_sec, plate_file)
    link_references(docs, chapters)

    leftovers = [f for f, x in docs.items() if re.search(r"[\x00-\x08\x0e-\x15]|\$", x)]
    if leftovers:
        sys.exit(f"control characters or OCR math left in {leftovers}")
    files = list(docs)
    images = (["cover.jpg"] if COVER.exists() else [])
    images += sorted(p.name for p in FIGURES.glob("*.png")) if FIGURES.exists() else []
    images += sorted(p.name for p in PLATES_DIR.glob("*.jpg")) if PLATES_DIR.exists() else []

    OUT.parent.mkdir(exist_ok=True)
    tmp = OUT.with_suffix(".tmp.epub")
    docs = {f: with_dimensions(d) for f, d in docs.items()}
    with zipfile.ZipFile(tmp, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/package.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
""", compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/package.opf", opf(files, images), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", nav_doc(chapters, page_targets), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/style.css", CSS.read_text(encoding="utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        for f, d in docs.items():
            z.writestr(f"OEBPS/{f}", d, compress_type=zipfile.ZIP_DEFLATED)
        for img in images:
            src = COVER if img == "cover.jpg" else (FIGURES if img.endswith(".png") else PLATES_DIR) / img
            z.write(src, f"OEBPS/images/{img}", compress_type=zipfile.ZIP_STORED)
    tmp.replace(OUT)
    print(f"Built {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e6:.1f} MB): {len(chapters)} chapters, "
          f"{nfoot} footnotes, {len(page_targets)} page markers, {linked} index links")
    if MISSING:
        print(f"Not yet cropped ({len(set(MISSING))}): {', '.join(sorted(set(MISSING)))}")


if __name__ == "__main__":
    main()
