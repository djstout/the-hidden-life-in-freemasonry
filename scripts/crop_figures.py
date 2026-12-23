#!/usr/bin/env python3
"""Crop the book's figures and plates from the full-resolution page images into artwork/.

    python3 scripts/crop_figures.py

    artwork/figures/fig01.png … fig16.png   the line figures in the text, greyscale
    artwork/plates/plate01.jpg … plate11.jpg the plates, in colour where the book has colour (I, VIII, XI)

Each box (in pixels of the 600 dpi page image, see render_pages.py) began as the box the ScanRead.AI OCR gives for
the image, scaled to the page, and was checked by eye; a figure made of parts (Figs. 4, 8, 14; Plates II, IV) is one
box round them all. The printed captions are left out: the edition sets them as text. Fig. 13's two tables are set as
text too, so only its two triangles are cropped. The crop is trimmed to the ink, and the paper is whitened.
Needs Pillow and the page images.
"""
import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from render_pages import page_image  # noqa: E402

FIG_OUT = ROOT / "artwork" / "figures"
PLATE_OUT = ROOT / "artwork" / "plates"

# name: (scan page, (left, top, right, bottom))
FIGURES = {
    "fig01": (28, (1063, 2062, 2233, 3939)),
    "fig02": (81, (565, 2180, 2370, 3925)),
    "fig03": (104, (1426, 2029, 1988, 2649)),
    "fig04": (104, (786, 3170, 2649, 4060)),       # (a), (b), (c), with their letters
    "fig05": (105, (788, 1928, 925, 2336)),
    "fig06": (105, (1847, 1726, 2126, 2623)),
    "fig07": (111, (359, 1705, 2592, 2670)),
    "fig08": (141, (417, 2394, 2503, 3370)),       # (a)–(d), with their letters
    "fig09": (144, (1464, 2165, 2133, 3731)),
    "fig10": (165, (973, 2266, 1971, 3333)),
    "fig11": (166, (944, 1569, 2678, 3273)),
    "fig12": (174, (603, 1251, 2640, 3863)),
    "fig13": (218, (557, 1452, 1302, 3101)),       # the two triangles; the tables beside them are set as text
    "fig14": (331, (434, 1207, 2617, 2110)),     # the caption sits right under the letters
    "fig15": (378, (751, 1240, 2657, 3273)),
    "fig16": (389, (1100, 2192, 2004, 3056)),
}
PLATES = {
    "plate01": (8, (378, 0, 2512, 4898)),
    "plate02": (35, (222, 741, 2503, 4108)),       # (a) and (b); the caption, set sideways at the right, is left out
    "plate03": (75, (242, 765, 2687, 4250)),
    "plate04": (91, (267, 771, 2623, 3959)),
    "plate05": (97, (309, 801, 2456, 4009)),
    "plate06": (109, (739, 389, 2173, 4318)),
    "plate07": (115, (296, 1030, 2542, 3848)),
    "plate08": (149, (300, 300, 2900, 4150)),      # no box in the OCR: above the caption
    "plate09": (207, (202, 351, 2968, 4494)),
    "plate10": (265, (303, 502, 2572, 4278)),
    "plate11": (379, (24, 44, 2700, 4871)),        # the caption, set sideways at the right, is left out
}
COLOURED = {"plate01", "plate08", "plate11"}     # the others are black and white; the scan gives some a tint
CAPTIONED = {"plate03", "plate06", "plate09"}   # plates whose box takes in the printed caption below them
# plates printed sideways, to fit a wide picture on the page (their captions run up the right-hand edge): turned
# upright here, so that a reader need not turn the book
SIDEWAYS = {"plate01", "plate02", "plate05", "plate07", "plate11"}
PLATE_HEIGHT = 1800        # plates are reduced to this height (about 300 dpi at their printed size)


def trim(region, pad=24, ink=150):
    """Trim a crop to its ink, with a little paper round it."""
    box = region.convert("L").point(lambda v: 255 if v < ink else 0).getbbox()
    if not box:
        return region
    return region.crop((max(0, box[0] - pad), max(0, box[1] - pad),
                        min(region.width, box[2] + pad), min(region.height, box[3] + pad)))


def drop_caption(region, ink=150, tallest=110, gap=20):
    """Take off a printed caption ("Fig. 7") at the foot of a crop: the last band of ink, if it is short and stands
    apart from what is above it."""
    g = region.convert("L")
    rows = [min(g.crop((0, y, g.width, y + 1)).get_flattened_data()) < ink for y in range(g.height)]
    y = len(rows) - 1
    while y >= 0 and not rows[y]:
        y -= 1
    bottom = y
    while y >= 0 and rows[y]:
        y -= 1
    top = y + 1
    blank = 0
    while y >= 0 and not rows[y]:
        y, blank = y - 1, blank + 1
    if bottom - top < tallest and blank >= gap and y > 0:
        return trim(region.crop((0, 0, region.width, y + 1)))
    return region


def whiten(im, paper):
    """Make the paper white and stretch the ink to black."""
    return im.point(lambda v: 255 if v > paper else int(v * 255 / paper))


def main():
    FIG_OUT.mkdir(parents=True, exist_ok=True)
    PLATE_OUT.mkdir(parents=True, exist_ok=True)
    for name, (pdf, box) in FIGURES.items():
        fig = whiten(drop_caption(trim(page_image(pdf).convert("L").crop(box))), 200)
        fig.convert("RGB").save(FIG_OUT / f"{name}.png", optimize=True)    # RGB: KOReader shows grayscale as a blank box
        print(f"{name}: scan page {pdf}, {fig.width} × {fig.height}")
    for name, (pdf, box) in PLATES.items():
        im = page_image(pdf)
        plate = trim(im.crop(box), pad=12, ink=200)
        if name in CAPTIONED:
            plate = drop_caption(plate, ink=120)
        if name not in COLOURED:
            plate = plate.convert("L")
        if plate.mode == "L":
            plate = whiten(plate, 235)
        else:
            plate = ImageOps.autocontrast(plate.convert("RGB"), cutoff=0.5)
        if plate.height > PLATE_HEIGHT:
            plate = plate.resize((plate.width * PLATE_HEIGHT // plate.height, PLATE_HEIGHT), Image.LANCZOS)
        if name in SIDEWAYS:
            plate = plate.rotate(-90, expand=True)                # a quarter turn clockwise
        plate.convert("RGB").save(PLATE_OUT / f"{name}.jpg", quality=82, optimize=True, progressive=False, subsampling=0)    # always RGB: KOReader shows grayscale as a blank box
        print(f"{name}: scan page {pdf}, {plate.width} × {plate.height} {plate.mode}")


if __name__ == "__main__":
    main()
