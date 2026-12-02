"""Render per-binding FeatureScript from the template in ``templates/``."""

from __future__ import annotations

import re
from importlib import resources

from .bindings import Binding
from .rod_jig import Label, PieceLayout, RodJig, binding_layout

TEMPLATE = "rod_jig.fs"
_PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


def fmt(value: float) -> str:
    """Compact, exact-enough decimal for FeatureScript (0.1 µm)."""
    s = f"{value:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def fs_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _numbers(values) -> str:
    return "[" + ", ".join(fmt(v) for v in values) + "]"


def _label(label: Label | None) -> str:
    if label is None:
        return "undefined"
    return "[" + fs_string(label.text) + ", " + ", ".join(fmt(v) for v in label.box) + "]"


def _map(entries: list[tuple[str, str]], indent: str) -> str:
    inner = indent + "    "
    return "{\n" + ",\n".join(f'{inner}"{k}" : {v}' for k, v in entries) + "\n" + indent + "}"


def _piece(piece: PieceLayout) -> str:
    entries = [
        ("holes", "[" + ", ".join(_numbers(h) for h in piece.holes) + "]"),
        ("min_front", fmt(piece.min_front)),
        ("min_rear", fmt(piece.min_rear)),
        ("window", _numbers(piece.window)),
        ("deboss_rects", "[\n" + ",\n".join(" " * 12 + _numbers(r) for r in piece.deboss_rects) + "\n        ]"),
        ("wall_rects", "[\n" + ",\n".join(" " * 12 + _numbers(r) for r in piece.wall_rects) + "\n        ]"),
        ("deboss_labels", "[" + ", ".join(_label(l) for l in piece.deboss_labels) + "]"),
        ("front_text", _label(piece.front_text)),
    ]
    return _map(entries, "    ")


def feature_name(binding: Binding) -> str:
    return f"Rod jig - {binding.display_name}" + ("" if binding.is_verified else " (UNVERIFIED)")


def render_rod_jig(binding: Binding, jig: RodJig, header: str = "Generated file: do not edit; regenerate from the TOML sources.") -> str:
    toe, heel = binding_layout(binding, jig)
    v = binding.verification
    if v.is_verified:
        header += f"\n// Dimensions verified by {v.verified_by} on {v.verified_on} ({v.method})."
    else:
        header += ("\n// UNVERIFIED: these dimensions have not yet been checked by a person against the binding."
                   + (f" Inferred, not measured: {', '.join(v.uncertain)}." if v.uncertain else "")
                   + " Check them before drilling.")
    values = {
        "GENERATED_HEADER": header,
        "BINDING_NAME": binding.display_name,
        "FEATURE_NAME": feature_name(binding),
        "JIG_MAP": _map([(k, f"{fmt(v)} * millimeter") for k, v in sorted(jig.params.items())], ""),
        "LAYOUT_MAP": _map([("toe", _piece(toe)), ("heel", _piece(heel))], ""),
        "press_fit_hole_diameter": fmt(jig.press_fit_hole_diameter),
        "printed_hole_diameter": fmt(jig.printed_hole_diameter),
        "printed_cone_height": fmt(jig.printed_cone_height),
        "block_margin": fmt(jig.block_margin),
    }
    template = resources.files(__package__).joinpath("templates", TEMPLATE).read_text()

    def substitute(m: re.Match) -> str:
        key = m.group(1)
        if key not in values:
            raise KeyError(f"template placeholder {{{{{key}}}}} has no value")
        return values[key]

    return _PLACEHOLDER.sub(substitute, template)
