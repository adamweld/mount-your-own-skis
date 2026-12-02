"""Printable 1:1 drilling templates, laid out like ATK's paper templates.

One strip per binding: toe holes ("1") around SOLID LINE 2 (toe datum), heel holes ("2") around SOLID LINE 3
(heel datum), SOLID LINE 1 on the ski centreline, FRONT toward the tip (page left), a dashed cut outline and a
150 mm check bar. Hole centres are crosshairs drawn in a centre-line style, so ``template_check`` can measure
our own output exactly as it measures the manufacturer's (round-trip tested).

Page coordinates are in mm, origin top-left, x to the right (toward the ski tail), y down.
"""

from __future__ import annotations

from pathlib import Path

import pymupdf

from .bindings import Binding
from .strings import strings

MM = 72 / 25.4  # points per mm
PAGE_W, PAGE_H = 297.0, 210.0  # A4 landscape

BLACK = (0, 0, 0)
GREY = (0.45, 0.45, 0.45)
RED = (0.8, 0.0, 0.0)
LINE = 0.35            # solid line width
THIN = 0.18
CENTRE_DASH = "[12 2 2 2] 0"    # centre-line style for crosshair arms (pt)
CUT_DASH = "[7.2 3.6] 0"        # dashed cut line (pt)

HOLE_RADIUS = 2.5      # drawn hole circle
ARM_GAP, ARM_END = 1.0, 3.0     # crosshair arms run from 1 to 3 mm off the centre
GAP_BETWEEN_PARTS = 35.0
STRIP_END_MARGIN = 22.0
STRIP_SIDE_MARGIN = 15.0


class TemplateLayoutError(ValueError):
    """The hole pattern does not fit on the page."""


def _p(x: float, y: float) -> pymupdf.Point:
    return pymupdf.Point(x * MM, y * MM)


class _Page:
    def __init__(self, page):
        self.page = page

    def line(self, x0, y0, x1, y1, width=LINE, dashes=None, color=BLACK):
        self.page.draw_line(_p(x0, y0), _p(x1, y1), color=color, width=width * MM, dashes=dashes)

    def circle(self, x, y, r, width=THIN):
        self.page.draw_circle(_p(x, y), r * MM, color=BLACK, width=width * MM)

    def polygon(self, pts, fill=None, width=THIN):
        self.page.draw_polyline([_p(x, y) for x, y in pts] + [_p(*pts[0])], color=BLACK, fill=fill, width=width * MM)

    def rounded_rect(self, x0, y0, x1, y1, radius, dashes=None):
        rect = pymupdf.Rect(x0 * MM, y0 * MM, x1 * MM, y1 * MM)
        self.page.draw_rect(rect, color=BLACK, width=THIN * MM, dashes=dashes, radius=radius / min(x1 - x0, y1 - y0))

    def text(self, x, y, s, size=8.0, bold=False, color=BLACK, align="left"):
        """Text with its baseline at y. align: left / centre / right of x."""
        font = "hebo" if bold else "helv"
        width = pymupdf.get_text_length(s, fontname=font, fontsize=size) / MM
        if align == "centre":
            x -= width / 2
        elif align == "right":
            x -= width
        self.page.insert_text(_p(x, y), s, fontname=font, fontsize=size, color=color)
        return width


def _crosshair(pg: _Page, x: float, y: float):
    pg.circle(x, y, HOLE_RADIUS)
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        pg.line(x + dx * ARM_GAP, y + dy * ARM_GAP, x + dx * ARM_END, y + dy * ARM_END, width=THIN, dashes=CENTRE_DASH)


def render_template(binding: Binding, path: str | Path, lang: str = "en") -> Path:
    s = strings(lang)
    g = binding.geometry
    toe, heel = g.toe_holes(), g.heel_holes()   # (across, along) relative to each datum, along + = toward the tip

    # Datum positions on the page: ski "along" maps to page x = datum_x - along.
    toe_front = max(y for _, y in toe)
    toe_rear = min(y for _, y in toe)
    heel_front = max(y for _, y in heel)
    heel_rear = min(y for _, y in heel)
    length = 2 * STRIP_END_MARGIN + (toe_front - toe_rear) + GAP_BETWEEN_PARTS + (heel_front - heel_rear)
    if length > PAGE_W - 2 * 45:
        raise TemplateLayoutError(f"{binding.id}: template strip is {length:.0f} mm long and does not fit on A4")
    strip_left = (PAGE_W - length) / 2
    x2 = strip_left + STRIP_END_MARGIN + toe_front
    x3 = x2 - toe_rear + GAP_BETWEEN_PARTS + heel_front
    strip_right = strip_left + length

    yc = 88.0
    half_w = max(abs(x) for x, _ in toe + heel)
    strip_half = half_w + STRIP_SIDE_MARGIN

    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_W * MM, height=PAGE_H * MM)
    pg = _Page(page)

    # Title block
    pg.text(15, 16, s["title"].format(name=binding.display_name), size=16, bold=True)
    pg.text(15, 23, s["subtitle"], size=8.5, color=GREY)
    pg.text(15, 28.5, s["print_note"], size=8.5, bold=True)
    v = binding.verification
    rect = pymupdf.Rect(15 * MM, 31.5 * MM, (PAGE_W - 15) * MM, 41 * MM)
    if v.is_verified:
        page.insert_textbox(rect, s["verified"].format(who=v.verified_by, date=v.verified_on, method=v.method),
                            fontname="helv", fontsize=8, color=GREY)
    else:
        text = s["unverified"] + (s["uncertain"].format(keys=", ".join(v.uncertain)) if v.uncertain else "")
        page.insert_textbox(rect, text, fontname="hebo", fontsize=8.5, color=RED)

    # Cut outline around the strip
    top, bottom = yc - strip_half, yc + strip_half
    pg.rounded_rect(strip_left, top, strip_right, bottom, 12.0, dashes=CUT_DASH)

    # SOLID LINE 1: ski centreline, beyond the outline at both ends
    pg.line(strip_left - 8, yc, strip_right + 8, yc)
    pg.text(strip_right + 9.5, yc + 1.0, s["line1"], size=7)

    # SOLID LINE 2 / 3: datum lines across the strip
    for x in (x2, x3):
        pg.line(x, top + 3, x, bottom + 3)
    pg.text(x2 + 1.2, bottom + 6.5, s["line2"][binding.toe_datum], size=7.5, bold=True)
    pg.text(x3 + 1.2, bottom + 6.5, s["line3"], size=7.5, bold=True)

    # Holes
    for (across, along), label in [(h, "1") for h in toe]:
        x, y = x2 - along, yc + across
        _crosshair(pg, x, y)
        pg.text(x + 3.2, y - 3.2, label, size=9, bold=True)
    for (across, along), label in [(h, "2") for h in heel]:
        x, y = x3 - along, yc + across
        _crosshair(pg, x, y)
        pg.text(x + 3.2, y - 3.2, label, size=9, bold=True)

    # Part labels
    toe_label_w = pymupdf.get_text_length(s["toe_part"], fontname="hebo", fontsize=9) / MM
    toe_label_x = strip_left + 8
    if toe_label_x + toe_label_w > x2 - 1.5:   # would cross SOLID LINE 2: put it just behind the line instead
        toe_label_x = x2 + 2
    pg.text(toe_label_x, top + 7, s["toe_part"], size=9, bold=True)
    pg.text(x3 + 14, top + 7, s["heel_part"], size=9, bold=True)

    # FRONT arrow pointing at the ski tip (page left), just above the centreline
    ax, ay = strip_left + 4, yc - 5
    pg.polygon([(ax, ay), (ax + 5, ay - 2.5), (ax + 5, ay - 1), (ax + 13, ay - 1), (ax + 13, ay + 1), (ax + 5, ay + 1), (ax + 5, ay + 2.5)],
               fill=BLACK)
    pg.text(ax, ay + 8, s["front"], size=9, bold=True)

    # Heel adjustment scale on SOLID LINE 3: tick at page x = x3 + s means the heel unit ends up s mm long.
    if g.heel_adjust_length > 0:
        half = g.heel_adjust_length / 2
        step = 1.0
        n = round(g.heel_adjust_length / step)
        base = top + 3  # top end of SOLID LINE 3
        for i in range(n + 1):
            sft = -half + i * step
            major = i in (0, n) or abs(sft % 5) < 1e-9
            pg.line(x3 + sft, base, x3 + sft, base - (3.0 if major else 1.5), width=THIN)
        pg.line(x3 - half, base, x3 + half, base, width=THIN)
        pg.text(x3 - half - 1, base - 0.4, s["short"], size=5.5, align="right")
        pg.text(x3 + half + 1, base - 0.4, s["long"], size=5.5)

    # Instructions and hole pattern summary
    y = bottom + 15
    pg.text(15, y, s["steps_title"], size=9, bold=True)
    datum_phrase = s["toe_datum_phrase"][binding.toe_datum]
    for line in s["steps"]:
        y += 4.4
        pg.text(15, y, line.format(toe_datum=datum_phrase), size=7)

    sy = bottom + 15
    sx = 182
    pg.text(sx, sy, s["spec_title"], size=9, bold=True)
    toe_rel = s["ahead_of"] if g.toe_rear_row_offset > 0 else s["behind"]
    heel_rel = s["ahead_of"] if g.heel_front_row_offset > 0 else s["behind"]
    spec = [
        s["spec_toe"].format(fw=g.toe_front_row_width, rw=g.toe_rear_row_width, sp=g.toe_row_spacing,
                             off=abs(g.toe_rear_row_offset), rel=toe_rel),
        s["spec_heel"].format(fw=g.heel_front_row_width, rw=g.heel_rear_row_width, sp=g.heel_row_spacing,
                              off=abs(g.heel_front_row_offset), rel=heel_rel),
    ]
    if g.heel_adjust_length > 0:
        spec.append(s["scale_note"].format(half=f"{g.heel_adjust_length / 2:g}", step="1"))
    for line in spec:
        sy += 4.4
        rect = pymupdf.Rect(sx * MM, (sy - 3) * MM, (PAGE_W - 10) * MM, (sy + 8) * MM)
        page.insert_textbox(rect, line, fontname="helv", fontsize=6.5)
        sy += 3.6

    # 150 mm check bar
    bx0, by = (PAGE_W - 150) / 2, 197.0
    pg.line(bx0, by, bx0 + 150, by)
    for x in (bx0, bx0 + 150):
        pg.line(x, by - 2.5, x, by + 2.5)
    pg.text(PAGE_W / 2, by - 2, s["check"], size=8, align="centre")

    # Footer
    src = binding.source
    source = s["source_suffix"].format(template=src["template_file"], revision=src.get("template_revision", "")) \
        if src.get("template_file") else ""
    record = binding.path.name if binding.path else binding.id
    pg.text(PAGE_W / 2, 205.5, s["footer"].format(record=record, source=source), size=6, color=GREY, align="centre")

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.set_metadata({"title": s["title"].format(name=binding.display_name), "creator": "mount-your-own-skis"})
    doc.save(path)
    return path
