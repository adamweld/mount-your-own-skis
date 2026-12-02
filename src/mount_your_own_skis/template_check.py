"""Measure a manufacturer's 1:1 paper drilling template (vector PDF) and compare it with a binding record.

Written against ATK's templates:
  * hole centres   = crosshairs drawn as four short centre-line-style segments
  * SOLID LINE 2   = toe pins axis (toe datum); SOLID LINE 3 = rear end of the boot heel insert (heel datum)
  * centreline     = long horizontal line through the holes
  * scale          = the 150 mm "CHECK DIMENSION" bar
  * FRONT points toward -x on the page; toe holes are the front two rows, heel holes the rear two.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from pathlib import Path

from .bindings import Binding

PT_TO_MM = 25.4 / 72


class TemplateError(ValueError):
    """The PDF does not look like a supported drilling template."""


@dataclass
class TemplateMeasurement:
    page: int
    scale_bar: float | None
    hole_symmetry_error: float
    values: dict[str, float] = field(default_factory=dict)   # standard geometry names
    info: dict[str, float] = field(default_factory=dict)


def _cluster(values, tol):
    groups = []
    for v in sorted(values):
        if groups and v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return groups


def _segments(page):
    out = []
    for d in page.get_drawings():
        for it in d["items"]:
            if it[0] == "l":
                p, q = it[1], it[2]
                out.append((p.x * PT_TO_MM, p.y * PT_TO_MM, q.x * PT_TO_MM, q.y * PT_TO_MM, d))
    return out


def _solid(d) -> bool:
    return d.get("dashes") in (None, "[] 0")


def _template_page(doc):
    for label in ("TOE PART", "PUNTALE"):
        for page in doc:
            if page.search_for(label):
                return page
    raise TemplateError("no template page found (no 'TOE PART' / 'PUNTALE' label)")


def _holes(segs):
    arms = [((x0 + x1) / 2, (y0 + y1) / 2) for x0, y0, x1, y1, d in segs
            if len(d["items"]) == 1 and not _solid(d) and 1.0 < ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 < 4.0]
    # Single-linkage grouping: an arm joins a hole if it is within 5 mm of any arm already in it (opposite arms
    # of one crosshair are ~4 mm apart; neighbouring holes are tens of mm apart). Independent of drawing order.
    holes: list[list[tuple[float, float]]] = []
    for mx, my in arms:
        near = [h for h in holes if any((px - mx) ** 2 + (py - my) ** 2 < 25.0 for px, py in h)]
        merged = [(mx, my)] + [p for h in near for p in h]
        holes = [h for h in holes if h not in near] + [merged]
    centres = [(statistics.fmean(p[0] for p in h), statistics.fmean(p[1] for p in h)) for h in holes if len(h) == 4]
    if len(centres) != 8:
        raise TemplateError(f"expected 8 hole crosshairs, found {len(centres)}")
    return centres


def measure_template(pdf: str | Path) -> TemplateMeasurement:
    import pymupdf  # optional dependency, only needed here

    doc = pymupdf.open(pdf)
    page = _template_page(doc)
    segs = _segments(page)
    holes = _holes(segs)

    vsegs = [((x0 + x1) / 2, min(y0, y1), max(y0, y1)) for x0, y0, x1, y1, d in segs
             if _solid(d) and abs(x1 - x0) < 0.05 and abs(y1 - y0) > 20]
    hy = [(y0 + y1) / 2 for x0, y0, x1, y1, d in segs if _solid(d) and abs(y1 - y0) < 0.05 and abs(x1 - x0) > 60]
    hlines = [statistics.fmean(g) for g in _cluster(hy, 0.5)]

    rows = []
    for g in _cluster([x for x, _ in holes], 1.0):
        gx = statistics.fmean(g)
        rows.append(sorted((h for h in holes if abs(h[0] - gx) < 1), key=lambda h: h[1]))
    if len(rows) != 4 or any(len(r) != 2 for r in rows):
        raise TemplateError(f"expected 4 rows of 2 holes, got {[len(r) for r in rows]}")
    rx = [statistics.fmean(h[0] for h in r) for r in rows]   # page x, front row first
    width = [r[1][1] - r[0][1] for r in rows]

    centre_y = statistics.fmean(y for _, y in holes)
    if hlines:
        centre_y = min(hlines, key=lambda y: abs(y - centre_y))
    # scale bar: the horizontal segment closest to 150 mm that is not the centreline
    bars = [abs(x1 - x0) for x0, y0, x1, y1, d in segs
            if abs(y1 - y0) < 0.05 and 140 < abs(x1 - x0) < 160 and abs((y0 + y1) / 2 - centre_y) > 5]
    bar = min(bars, key=lambda length: abs(length - 150), default=None)
    # datum line candidates: long solid vertical lines that reach the ski centreline (excludes logos, text, borders)
    vx = [x for x, y0, y1 in vsegs if y0 - 1 <= centre_y <= y1 + 1]
    vlines = [statistics.fmean(g) for g in _cluster(vx, 0.5)]
    symmetry = max(abs((r[0][1] + r[1][1]) / 2 - centre_y) for r in rows)

    # SOLID LINE 2 / 3: the long vertical line nearest each part's hole rows (the datum need not lie between them)
    if len(vlines) < 2:
        raise TemplateError("could not find SOLID LINE 2 (toe datum) and SOLID LINE 3 (heel datum)")
    toe_mid, heel_mid = (rx[0] + rx[1]) / 2, (rx[2] + rx[3]) / 2
    pins = min(vlines, key=lambda x: abs(x - toe_mid))
    insert = min(vlines, key=lambda x: abs(x - heel_mid))
    if pins == insert:
        raise TemplateError("SOLID LINE 2 and SOLID LINE 3 resolve to the same line")

    # Page x grows toward the tail of the ski, so ski-forward offsets are (datum x - thing x).
    values = {
        "toe_front_row_width": width[0],
        "toe_rear_row_width": width[1],
        "toe_row_spacing": rx[1] - rx[0],
        "toe_rear_row_offset": pins - rx[1],
        "heel_front_row_width": width[2],
        "heel_rear_row_width": width[3],
        "heel_row_spacing": rx[3] - rx[2],
        "heel_front_row_offset": insert - rx[2],
    }
    info = {"toe_front_row_offset": pins - rx[0], "heel_rear_row_offset": insert - rx[3]}
    return TemplateMeasurement(page.number + 1, bar, symmetry, values, info)


def compare(measurement: TemplateMeasurement, binding: Binding, tol: float) -> list[tuple[str, float, float, bool]]:
    """(name, template value, binding value, within tolerance) for every measured geometry value."""
    rows = []
    for name, measured in measurement.values.items():
        ours = getattr(binding.geometry, name)
        rows.append((name, measured, ours, abs(ours - measured) <= tol))
    return rows
