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
    "block_margin", "datum_margin", "layout_spacing",
    "press_fit_hole_diameter", "printed_hole_diameter", "printed_cone_height",
    "printed_cone_base_diameter", "printed_cone_top_diameter",
    "toe_window_width", "toe_window_length", "heel_window_width", "heel_window_margin",
    "window_corner_radius", "window_min_width", "min_wall",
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
    min_front: float                 # block front face must be at least this far forward (marks, window, rest)
    min_rear: float                  # block rear face must be at least this far back
    window: tuple[float, float]      # (width across, length along), centred on the datum
    deboss_rects: list[Rect] = field(default_factory=list)
    wall_rects: list[Rect] = field(default_factory=list)  # grooves down the window walls, cut full height
    deboss_labels: list[Label] = field(default_factory=list)
    front_text: Label | None = None  # raised "front" on the toe piece
    arrows: list[Rect] = field(default_factory=list)  # bounding boxes of the debossed edge arrows (drawn by the FS)
    heel_rest: bool = False          # piece can carry the optional heel rest

    def mark_rects(self) -> list[Rect]:
        rects = list(self.deboss_rects) + list(self.wall_rects) + [l.box for l in self.deboss_labels] + list(self.arrows)
        if self.front_text:
            rects.append(self.front_text.box)
        return rects

    def block(self, front_margin: float, rear_margin: float) -> tuple[float, float]:
        """Block faces (front, rear) for margins measured from the outermost hole row centres."""
        ys = [y for _, y in self.holes]
        return max(max(ys) + front_margin, self.min_front), min(min(ys) - rear_margin, self.min_rear)

    def window_rect(self) -> Rect:
        w, l = self.window
        return (-w / 2, -l / 2, w / 2, l / 2)


def _text_box(text: str, height: float, x0: float, y0: float) -> Label:
    return Label(text, (x0, y0, x0 + height * TEXT_WIDTH_PER_CHAR * len(text), y0 + height))


# Wall grooves start this far inside the window so the cut never leaves a coplanar sliver.
WALL_OVERLAP = 0.1


def _side_wall_groove(jig: RodJig, half_width: float, y: float) -> list[Rect]:
    """Grooves down both side walls of a window at y (continuing a datum line or tick)."""
    lw, d = jig.line_width / 2, jig.deboss_depth
    return [(half_width - WALL_OVERLAP, y - lw, half_width + d, y + lw), (-half_width - d, y - lw, -half_width + WALL_OVERLAP, y + lw)]


def _end_wall_grooves(jig: RodJig, half_length: float) -> list[Rect]:
    """Grooves down both end walls of a window on the ski centreline."""
    lw, d = jig.line_width / 2, jig.deboss_depth
    return [(-lw, half_length - WALL_OVERLAP, lw, half_length + d), (-lw, -half_length - d, lw, -half_length + WALL_OVERLAP)]


def _footprint(jig: RodJig) -> float:
    """Radius kept clear around every hole: the larger of the press-fit bushing hole and the printed cone base."""
    return max(jig.press_fit_hole_diameter, jig.printed_cone_base_diameter) / 2


def _max_half_width(holes: list[Point], radius: float, y0: float, y1: float, clearance: float) -> float:
    """Largest X such that the band |x| <= X, y0 <= y <= y1 stays `clearance` clear of every hole footprint."""
    limit = math.inf
    rr = radius + clearance
    for cx, cy in holes:
        dy = max(y0 - cy, 0.0, cy - y1)
        if dy < rr:
            limit = min(limit, abs(cx) - math.sqrt(rr * rr - dy * dy))
    return limit


def _clear_segments(a: float, b: float, holes: list[Point], radius: float, half_band: float, clearance: float,
                    min_length: float = 1.0) -> list[tuple[float, float]]:
    """Parts of the x-interval [a, b] on the band |y| <= half_band that stay clear of every hole footprint."""
    rr = radius + clearance
    blocked = []
    for cx, cy in holes:
        dy = max(abs(cy) - half_band, 0.0)
        if dy < rr:
            h = math.sqrt(rr * rr - dy * dy)
            blocked.append((cx - h, cx + h))
    segments, start = [], a
    for lo, hi in sorted(blocked):
        if hi <= start or lo >= b:
            continue
        if lo > start:
            segments.append((start, lo))
        start = max(start, hi)
    if start < b:
        segments.append((start, b))
    return [(x0, x1) for x0, x1 in segments if x1 - x0 >= min_length]


def _crosshair(jig: RodJig, width: float, length: float, holes: list[Point]) -> list[Rect]:
    """Centreline marks beyond the window ends, and datum lines from the window sides out into the edge arrows,
    broken where they would cross a hole / printed cone footprint."""
    lw, c = jig.line_width / 2, jig.crosshair_length
    w, l = width / 2, length / 2
    reach = jig.edge_x - jig.arrow_depth + 1.0  # 1 mm into the arrowhead so the grooves join
    rects = [(-lw, l, lw, l + c), (-lw, -l - c, lw, -l)]  # ski centreline
    r = _footprint(jig)
    for x0, x1 in _clear_segments(w, reach, holes, r, lw, jig.mark_clearance):
        rects.append((x0, -lw, x1, lw))
    mirrored = [(-x, y) for x, y in holes]
    for x0, x1 in _clear_segments(w, reach, mirrored, r, lw, jig.mark_clearance):
        rects.append((-x1, -lw, -x0, lw))
    return rects


def _window_half_width(binding: Binding, jig: RodJig, piece: str, holes: list[Point], configured_width: float,
                       half_length: float, tick_band: float | None = None) -> float:
    """Configured half width, narrowed until the window (and any scale ticks beside it) clear every footprint."""
    r = _footprint(jig)
    w = min(configured_width / 2, _max_half_width(holes, r, -half_length, half_length, jig.min_wall))
    if tick_band is not None:
        lw = jig.line_width / 2
        w = min(w, _max_half_width(holes, r, -tick_band - lw, tick_band + lw, jig.mark_clearance) - jig.tick_major_length)
    if 2 * w < jig.window_min_width:
        raise JigError(f"{binding.id}: {piece} window would be {max(2 * w, 0):.1f} mm wide (minimum {jig.window_min_width:g}); "
                       "the holes are too close to the datum")
    return w


def _arrows(jig: RodJig) -> list[Rect]:
    """Bounding boxes of the 50 degree edge arrowheads pointing at the datum line."""
    half = jig.arrow_depth * math.tan(math.radians(25))
    e = jig.edge_x
    return [(e - jig.arrow_depth, -half, e, half), (-e, -half, -e + jig.arrow_depth, half)]


def toe_layout(binding: Binding, jig: RodJig) -> PieceLayout:
    holes = binding.geometry.toe_holes()
    l = jig.toe_window_length
    w = 2 * _window_half_width(binding, jig, "toe", holes, jig.toe_window_width, l / 2)
    reach = l / 2 + jig.crosshair_length + jig.datum_margin
    # raised "front" near the left side, just ahead of the front hole row (independent of the block length)
    h = jig.front_text_height
    text = _text_box("front", h, -jig.edge_x + jig.arrow_depth + 0.4, max(y for _, y in holes) + 4.0)
    min_front = max(reach, text.box[3] + jig.datum_margin)
    walls = _side_wall_groove(jig, w / 2, 0.0) + _end_wall_grooves(jig, l / 2)
    return PieceLayout("toe", holes, min_front, -reach, (w, l), _crosshair(jig, w, l, holes), walls, [], text, _arrows(jig))


def heel_layout(binding: Binding, jig: RodJig) -> PieceLayout:
    g = binding.geometry
    holes = g.heel_holes()
    half_range = g.heel_adjust_length / 2
    l = 2 * (half_range + jig.heel_window_margin)
    w = 2 * _window_half_width(binding, jig, "heel", holes, jig.heel_window_width, l / 2, tick_band=half_range)
    rects = _crosshair(jig, w, l, holes)
    walls = _side_wall_groove(jig, w / 2, 0.0) + _end_wall_grooves(jig, l / 2)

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
        walls += _side_wall_groove(jig, w / 2, y)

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
    return PieceLayout("heel", holes, max(reach_front, rest_front), min(reach_rear, rest_rear), (w, l), rects, walls,
                       labels, None, _arrows(jig), heel_rest=True)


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
        if gap < jig.min_wall - 1e-6:
            problems.append(f"{piece.name}: window is {gap:.2f} mm from hole at ({cx:g}, {cy:g}); need {jig.min_wall:g}")
        for rect in piece.mark_rects():
            gap = _rect_circle_gap(rect, (cx, cy), footprint)
            if gap < jig.mark_clearance - 1e-6:
                problems.append(f"{piece.name}: mark {tuple(round(v, 2) for v in rect)} is {gap:.2f} mm from hole at ({cx:g}, {cy:g})")
        r = jig.press_fit_hole_diameter / 2
        if cx - r < lo + jig.min_wall or cx + r > hi - jig.min_wall:
            problems.append(f"{piece.name}: hole at ({cx:g}, {cy:g}) breaks into a rod pocket")

    # Through-windows must stay on the solid centre section; shallow debossed marks may cross the top over the rod pockets.
    if win[0] < lo + jig.min_wall or win[2] > hi - jig.min_wall:
        problems.append(f"{piece.name}: window {tuple(round(v, 2) for v in win)} leaves the solid centre section")
    return problems


def binding_layout(binding: Binding, jig: RodJig) -> tuple[PieceLayout, PieceLayout]:
    """Toe and heel layouts; raises JigError if anything collides."""
    toe, heel = toe_layout(binding, jig), heel_layout(binding, jig)
    problems = clearance_problems(toe, jig) + clearance_problems(heel, jig)
    if problems:
        raise JigError(f"{binding.id} does not fit the rod jig:\n  " + "\n  ".join(problems))
    return toe, heel
