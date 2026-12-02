from dataclasses import replace
from pathlib import Path

import pytest

from mount_your_own_skis.bindings import load_binding, load_bindings
from mount_your_own_skis.pdf_template import TemplateLayoutError, render_template
from mount_your_own_skis.template_check import compare, measure_template

ROOT = Path(__file__).resolve().parents[1]
VCREST = load_binding(ROOT / "bindings" / "atk_v_crest_10.toml")


@pytest.mark.parametrize("binding", load_bindings(ROOT / "bindings"), ids=lambda b: b.id)
def test_round_trip(binding, tmp_path):
    """Our printed template, measured the same way as a manufacturer's, reproduces the record."""
    pdf = render_template(binding, tmp_path / f"{binding.id}.pdf")
    m = measure_template(pdf)
    assert m.scale_bar == pytest.approx(150.0, abs=1e-3)
    assert m.hole_symmetry_error == pytest.approx(0.0, abs=1e-3)
    for name, measured, ours, ok in compare(m, binding, tol=0.01):
        assert ok, f"{name}: template {measured:.3f} vs record {ours:.3f}"


def test_unknown_language(tmp_path):
    with pytest.raises(ValueError, match="language"):
        render_template(VCREST, tmp_path / "x.pdf", lang="xx")


def test_too_long_for_page(tmp_path):
    huge = replace(VCREST, geometry=replace(VCREST.geometry, heel_row_spacing=180.0))
    with pytest.raises(TemplateLayoutError):
        render_template(huge, tmp_path / "x.pdf")


def test_unverified_banner(tmp_path):
    import pymupdf
    pdf = render_template(VCREST, tmp_path / "x.pdf")
    assert not VCREST.is_verified
    assert "UNVERIFIED" in pymupdf.open(pdf)[0].get_text()
