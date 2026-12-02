import re
from dataclasses import replace
from pathlib import Path

import pytest

from mount_your_own_skis.bindings import load_binding, load_bindings
from mount_your_own_skis.featurescript import render_rod_jig
from mount_your_own_skis.rod_jig import JigError, binding_layout, heel_layout, load_rod_jig, toe_layout

ROOT = Path(__file__).resolve().parents[1]
JIG = load_rod_jig(ROOT / "jigs" / "rod_jig.toml")
VCREST = load_binding(ROOT / "bindings" / "atk_v_crest_10.toml")


@pytest.mark.parametrize("binding", load_bindings(ROOT / "bindings"), ids=lambda b: b.id)
def test_every_binding_fits(binding):
    binding_layout(binding, JIG)  # raises on any collision


def test_blocks_contain_holes_and_datum():
    for piece in binding_layout(VCREST, JIG):
        ys = [y for _, y in piece.holes]
        assert piece.front >= max(ys) + JIG.block_margin - 1e-9
        assert piece.rear <= min(ys) - JIG.block_margin + 1e-9
        assert piece.rear < 0 < piece.front


def test_heel_scale_spans_adjustment_range():
    heel = heel_layout(VCREST, JIG)
    half = VCREST.geometry.heel_adjust_length / 2
    lw = JIG.line_width / 2
    tick_ys = sorted({round((r[1] + r[3]) / 2, 6) for r in heel.deboss_rects if r[0] >= heel.window[0] / 2 - 1e-9 and abs(r[3] - r[1] - 2 * lw) < 1e-9})
    # ticks every mm from -10 to +10 (centre included via the datum crosshair)
    assert tick_ys[0] == pytest.approx(-half) and tick_ys[-1] == pytest.approx(half)
    assert len(tick_ys) == round(VCREST.geometry.heel_adjust_length / JIG.tick_step) + 1
    # window covers the whole scale
    assert heel.window[1] / 2 >= half


def test_heel_labels_orientation():
    heel = heel_layout(VCREST, JIG)
    labels = {l.text: l.box for l in heel.deboss_labels}
    assert labels["SHORT"][1] > 0 > labels["LONG"][3]  # SHORT toward the tip, LONG toward the tail


def test_collision_is_reported():
    wide = replace(VCREST, geometry=replace(VCREST.geometry, heel_front_row_width=20.0))  # holes run into the heel window
    with pytest.raises(JigError, match="window"):
        binding_layout(wide, JIG)


def test_render_has_no_placeholders_and_injects_holes():
    fs = render_rod_jig(VCREST, JIG)
    assert "{{" not in fs
    assert fs.startswith("FeatureScript ")
    assert '"Rod jig - ATK V-Crest 10"' in fs
    assert "[-15, 13.5], [15, 13.5], [-22.5, -21.7], [22.5, -21.7]" in fs
    assert "[-22.5, 10.6], [22.5, 10.6], [-12.5, -48.8], [12.5, -48.8]" in fs
    # braces balance (cheap syntax sanity check for the generated file)
    stripped = re.sub(r'"(?:[^"\\]|\\.)*"', "", fs)
    assert stripped.count("{") == stripped.count("}")
    assert stripped.count("[") == stripped.count("]")
