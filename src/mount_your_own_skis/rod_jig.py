"""Rod jig: design parameters (``jigs/rod_jig.toml``), per-binding piece layout, and clearance checks.

Everything that positions a feature is computed here, once, and injected into the generated FeatureScript
as literal numbers. Coordinates are ``(x, y)`` in mm: x across the ski from its centreline, y along the ski
(+ toward the tip) relative to the piece's datum (toe datum for the toe piece, heel insert end for the heel).
"""

from __future__ import annotations

import math
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .bindings import Binding, Point

SCHEMA_VERSION = 1

REQUIRED_KEYS = (
    "rod_diameter", "rod_spacing", "rod_length",
    "profile_height", "side_margin", "floor_below_rod", "hook_offset",
    "block_margin", "datum_margin", "set_screw_diameter", "layout_spacing",
    "press_fit_hole_diameter", "printed_hole_diameter", "printed_cone_height",
    "printed_cone_base_diameter", "printed_cone_top_diameter",
    "toe_window_width", "toe_window_length", "heel_window_width", "heel_window_margin",
    "window_corner_radius", "min_wall",
    "deboss_depth", "line_width", "crosshair_length", "tick_step", "tick_minor_length",
    "tick_major_length", "tick_major_every", "label_height", "raised_height", "arrow_depth",
    "front_text_height", "mark_clearance",
    "heel_rest_width", "heel_rest_wall_length", "heel_rest_wall_height",
    "heel_rest_step_length", "heel_rest_step_height",
    "plate_hole_diameter", "plate_thickness", "plate_margin", "plate_chamfer",
)

# Rough advance width of a capital in the FeatureScript sketch font, as a fraction of text height.
TEXT_WIDTH_PER_CHAR = 0.65

Rect = tuple[float, float, float, float]  # x0, y0, x1, y1


class JigError(ValueError):
    """The jig parameter file is invalid."""


@dataclass(frozen=True)
class RodJig:
    params: dict[str, float]
    path: Path | None = None

    def __getattr__(self, name: str) -> float:
        try:
            return self.params[name]
        except KeyError:
            raise AttributeError(name) from None

    # Profile landmarks (x across the ski)
    @property
    def edge_x(self) -> float:
        return self.rod_spacing / 2 + self.side_margin

    @property
    def centre_region(self) -> tuple[float, float]:
        """x range of the solid centre section between the rod pockets (left seat, right swing clearance)."""
        r = self.rod_diameter / 2
        rx = self.rod_spacing / 2
        return (-rx + r, rx + self.hook_offset - 2 * r)


def load_rod_jig(path: str | Path) -> RodJig:
    path = Path(path)
    with path.open("rb") as f:
        data = tomllib.load(f)
    if data.get("schema_version") != SCHEMA_VERSION:
        raise JigError(f"{path}: schema_version must be {SCHEMA_VERSION}")
    if data.get("length_unit") != "mm":
        raise JigError(f"{path}: length_unit must be \"mm\"")
    params: dict[str, float] = {}
    for section, table in data.items():
        if not isinstance(table, dict):
            continue
        for key, value in table.items():
            if key in params:
                raise JigError(f"{path}: duplicate key '{key}' in [{section}]")
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise JigError(f"{path}: [{section}] '{key}' must be a number")
            params[key] = float(value)
    missing = [k for k in REQUIRED_KEYS if k not in params]
    if missing:
        raise JigError(f"{path}: missing keys {missing}")
    return RodJig(params, path)


@dataclass
class Label:
    text: str
    box: Rect


@dataclass
class PieceLayout:
    """One jig piece, all coordinates relative to its datum."""
    name: str
    holes: list[Point]
    front: float                     # block front face (y)
    rear: float                      # block rear face (y)
    window: tuple[float, float]      # (width across, length along), centred on the datum
    deboss_rects: list[Rect] = field(default_factory=list)
    deboss_labels: list[Label] = field(default_factory=list)
    front_text: Label | None = None  # raised "front" on the toe piece
    heel_rest: bool = False          # piece can carry the optional heel rest

    def mark_rects(self) -> list[Rect]:
        rects = list(self.deboss_rects) + [l.box for l in self.deboss_labels]
        if self.front_text:
            rects.append(self.front_text.box)
        return rects

    def window_rect(self) -> Rect:
        w, l = self.window
        return (-w / 2, -l / 2, w / 2, l / 2)


def _text_box(text: str, height: float, x0: float, y0: float) -> Label:
    return Label(text, (x0, y0, x0 + height * TEXT_WIDTH_PER_CHAR * len(text), y0 + height))


def _crosshair(jig: RodJig, width: float, length: float) -> list[Rect]:
    """Centreline marks beyond the window ends and datum marks beyond the window sides."""
    lw, c = jig.line_width / 2, jig.crosshair_length
    w, l = width / 2, length / 2
    return [
        (-lw, l, lw, l + c), (-lw, -l - c, lw, -l),   # ski centreline
        (w, -lw, w + c, lw), (-w - c, -lw, -w, lw),   # datum line
    ]


def toe_layout(binding: Binding, jig: RodJig) -> PieceLayout:
    holes = binding.geometry.toe_holes()
    w, l = jig.toe_window_width, jig.toe_window_length
    reach = l / 2 + jig.crosshair_length + jig.datum_margin
    front = max(max(y for _, y in holes) + jig.block_margin, reach)
    rear = min(min(y for _, y in holes) - jig.block_margin, -reach)
    # raised "front" on the left front corner of the top face
    h = jig.front_text_height
    text = _text_box("front", h, -jig.edge_x + jig.arrow_depth + 0.4, front - 11 - h)
    return PieceLayout("toe", holes, front, rear, (w, l), _crosshair(jig, w, l), [], text)


def heel_layout(binding: Binding, jig: RodJig) -> PieceLayout:
    g = binding.geometry
    holes = g.heel_holes()
    half_range = g.heel_adjust_length / 2
    w = jig.heel_window_width
    l = 2 * (half_range + jig.heel_window_margin)
    rects = _crosshair(jig, w, l)

    # Adjustment scale on both window sides. A tick at y = -s means: line the ski's heel-insert line up here
    # and the heel unit ends up s mm long of centre (+s = boot at the long end, toward the rear of the window).
    lw = jig.line_width / 2
    n = round(g.heel_adjust_length / jig.tick_step)
    if g.heel_adjust_length and not math.isclose(n * jig.tick_step, g.heel_adjust_length, abs_tol=1e-6):
        raise JigError(f"{binding.id}: heel_adjust_length {g.heel_adjust_length} is not a multiple of tick_step")
    for i in range(n + 1):
        s = -half_range + i * jig.tick_step
        if math.isclose(s, 0.0, abs_tol=1e-9):
            continue  # the datum crosshair marks the centre
        major = i in (0, n) or math.isclose(s / jig.tick_major_every, round(s / jig.tick_major_every), abs_tol=1e-6)
        length = jig.tick_major_length if major else jig.tick_minor_length
        y = -s
        rects += [(w / 2, y - lw, w / 2 + length, y + lw), (-w / 2 - length, y - lw, -w / 2, y + lw)]

    h = jig.label_height
    x0 = lw + 0.8
    labels = [
        _text_box("SHORT", h, x0, l / 2 + 1.0),       # front end: heel unit set short
        _text_box("LONG", h, x0, -l / 2 - 1.0 - h),   # rear end: heel unit set long
    ]

    reach_front = max(l / 2 + jig.crosshair_length, labels[0].box[3]) + jig.datum_margin
    reach_rear = min(-l / 2 - jig.crosshair_length, labels[1].box[1]) - jig.datum_margin
    rest_front = jig.heel_rest_step_length + jig.datum_margin
    rest_rear = -jig.heel_rest_wall_length - jig.datum_margin
    front = max(max(y for _, y in holes) + jig.block_margin, reach_front, rest_front)
    rear = min(min(y for _, y in holes) - jig.block_margin, reach_rear, rest_rear)
    return PieceLayout("heel", holes, front, rear, (w, l), rects, labels, None, heel_rest=True)


def _rect_circle_gap(rect: Rect, centre: Point, radius: float) -> float:
    x0, y0, x1, y1 = rect
    cx, cy = centre
    dx = max(x0 - cx, 0.0, cx - x1)
    dy = max(y0 - cy, 0.0, cy - y1)
    return math.hypot(dx, dy) - radius


def clearance_problems(piece: PieceLayout, jig: RodJig) -> list[str]:
    """Windows and marks must clear every bushing hole and printed cone footprint, and stay on the solid centre."""
    problems = []
    footprint = max(jig.press_fit_hole_diameter, jig.printed_cone_base_diameter) / 2
    lo, hi = jig.centre_region
    win = piece.window_rect()

    for (cx, cy) in piece.holes:
        gap = _rect_circle_gap(win, (cx, cy), footprint)
        if gap < jig.min_wall:
            problems.append(f"{piece.name}: window is {gap:.2f} mm from hole at ({cx:g}, {cy:g}); need {jig.min_wall:g}")
        for rect in piece.mark_rects():
            gap = _rect_circle_gap(rect, (cx, cy), footprint)
            if gap < jig.mark_clearance:
                problems.append(f"{piece.name}: mark {tuple(round(v, 2) for v in rect)} is {gap:.2f} mm from hole at ({cx:g}, {cy:g})")
        r = jig.press_fit_hole_diameter / 2
        if cx - r < lo + jig.min_wall or cx + r > hi - jig.min_wall:
            problems.append(f"{piece.name}: hole at ({cx:g}, {cy:g}) breaks into a rod pocket")

    for rect in [win] + piece.deboss_rects:
        if rect[0] < lo + jig.min_wall or rect[2] > hi - jig.min_wall:
            problems.append(f"{piece.name}: {tuple(round(v, 2) for v in rect)} leaves the solid centre section")
    return problems


def binding_layout(binding: Binding, jig: RodJig) -> tuple[PieceLayout, PieceLayout]:
    """Toe and heel layouts; raises JigError if anything collides."""
    toe, heel = toe_layout(binding, jig), heel_layout(binding, jig)
    problems = clearance_problems(toe, jig) + clearance_problems(heel, jig)
    if problems:
        raise JigError(f"{binding.id} does not fit the rod jig:\n  " + "\n  ".join(problems))
    return toe, heel
