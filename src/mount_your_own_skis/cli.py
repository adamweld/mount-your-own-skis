"""Command line: ``build``, ``list``, ``check-template``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .bindings import BindingError, load_binding, load_bindings
from .featurescript import render_rod_jig
from .pdf_template import TemplateLayoutError, render_template
from .rod_jig import JigError, load_rod_jig


def _build(args) -> int:
    jig = load_rod_jig(args.jig)
    fs_dir = Path(args.out) / "featurescript"
    pdf_dir = Path(args.out) / "templates"
    fs_dir.mkdir(parents=True, exist_ok=True)
    for binding in load_bindings(args.bindings):
        if args.only and binding.id not in args.only:
            continue
        path = fs_dir / f"{binding.id}_rod_jig.fs"
        path.write_text(render_rod_jig(binding, jig))
        print(f"wrote {path}")
        path = render_template(binding, pdf_dir / f"{binding.id}_drilling_template_{args.lang}.pdf", lang=args.lang)
        print(f"wrote {path}")
    return 0


def _list(args) -> int:
    for b in load_bindings(args.bindings):
        g = b.geometry
        print(f"{b.id:24s} {b.display_name:28s} toe {g.toe_front_row_width:g}/{g.toe_rear_row_width:g} x {g.toe_row_spacing:g}"
              f"  heel {g.heel_front_row_width:g}/{g.heel_rear_row_width:g} x {g.heel_row_spacing:g}  adjust {g.heel_adjust_length:g}")
    return 0


def _check_template(args) -> int:
    from .template_check import compare, measure_template

    binding = load_binding(args.binding)
    m = measure_template(args.pdf)
    print(f"{Path(args.pdf).name} page {m.page} vs {binding.display_name} ({binding.path})")
    if m.scale_bar:
        print(f"scale bar {m.scale_bar:.2f} mm (expect 150.00); hole symmetry error {m.hole_symmetry_error:.2f} mm")
    print(f"\n{'name':24s} {'template':>9s} {'record':>9s} {'delta':>8s}")
    fails = 0
    for name, measured, ours, ok in compare(m, binding, args.tol):
        fails += not ok
        print(f"{name:24s} {measured:9.2f} {ours:9.2f} {ours - measured:+8.2f}  {'OK' if ok else 'MISMATCH'}")
    for name, value in m.info.items():
        print(f"{name:24s} {value:9.2f} {'(derived)':>9s}")
    print("\nALL OK" if not fails else f"\n{fails} mismatch(es) beyond ±{args.tol} mm")
    return 1 if fails else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Binding mounting jigs from binding geometry records.")
    parser.add_argument("--bindings", default="bindings", help="directory of binding TOML files (default: bindings)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("build", help="generate FeatureScript for every binding")
    p.add_argument("--jig", default="jigs/rod_jig.toml")
    p.add_argument("--out", default="build")
    p.add_argument("--only", nargs="*", help="binding ids to build (default: all)")
    p.add_argument("--lang", default="en", help="language for printed templates (default: en)")
    p.set_defaults(func=_build)

    p = sub.add_parser("list", help="list binding records")
    p.set_defaults(func=_list)

    p = sub.add_parser("check-template", help="compare a manufacturer's PDF drilling template with a binding record")
    p.add_argument("pdf")
    p.add_argument("binding", help="binding TOML file")
    p.add_argument("--tol", type=float, default=0.1, help="tolerance in mm (default 0.1)")
    p.set_defaults(func=_check_template)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (BindingError, JigError, TemplateLayoutError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
