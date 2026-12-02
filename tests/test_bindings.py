from pathlib import Path

import pytest

from mount_your_own_skis.bindings import BindingError, load_binding, load_bindings, parse_binding

ROOT = Path(__file__).resolve().parents[1]
VCREST = ROOT / "bindings" / "atk_v_crest_10.toml"


def flat(points):
    return [v for p in points for v in p]


def minimal(**geometry_overrides):
    geometry = {
        "toe_front_row_width": 30.0, "toe_rear_row_width": 45.0, "toe_row_spacing": 35.2, "toe_rear_row_offset": -21.7,
        "heel_front_row_width": 45.0, "heel_rear_row_width": 25.0, "heel_row_spacing": 59.4, "heel_front_row_offset": 10.6,
        "heel_adjust_length": 20.0, "heel_gap": 4.0,
    }
    geometry.update(geometry_overrides)
    return {
        "schema_version": 1, "length_unit": "mm",
        "binding": {"manufacturer": "Test", "model": "Binding", "toe_datum": "pin_axis"},
        "geometry": geometry,
        "verification": {"status": "unverified"},
    }


def test_all_records_load():
    assert load_bindings(ROOT / "bindings")


def test_vcrest_matches_atk_template():
    g = load_binding(VCREST).geometry
    # values measured from ATK's V-CREST.pdf template (REV. 00 29/05/2017)
    assert g.toe_front_row_offset == pytest.approx(13.5)
    assert g.heel_rear_row_offset == pytest.approx(-48.8)
    assert flat(g.toe_holes()) == pytest.approx(flat([(-15, 13.5), (15, 13.5), (-22.5, -21.7), (22.5, -21.7)]))
    assert flat(g.heel_holes()) == pytest.approx(flat([(-22.5, 10.6), (22.5, 10.6), (-12.5, -48.8), (12.5, -48.8)]))


def test_rejects_unknown_geometry_key():
    data = minimal()
    data["geometry"]["toe_front_width"] = 30.0  # old name / typo
    with pytest.raises(BindingError, match="unknown"):
        parse_binding(data, "x")


@pytest.mark.parametrize("key,value", [("toe_row_spacing", 0.0), ("heel_front_row_width", -1.0), ("heel_adjust_length", -2.0)])
def test_rejects_bad_values(key, value):
    with pytest.raises(BindingError):
        parse_binding(minimal(**{key: value}), "x")


def test_rejects_bad_toe_datum():
    data = minimal()
    data["binding"]["toe_datum"] = "boot_center"
    with pytest.raises(BindingError, match="toe_datum"):
        parse_binding(data, "x")


def test_rejects_non_numeric():
    with pytest.raises(BindingError, match="number"):
        parse_binding(minimal(toe_row_spacing="35"), "x")


def test_verified_needs_a_person():
    data = minimal()
    data["verification"] = {"status": "verified"}
    with pytest.raises(BindingError, match="sign-off"):
        parse_binding(data, "x")


def test_verified_record():
    import datetime
    data = minimal()
    data["verification"] = {"status": "verified", "verified_by": "A. Tester", "verified_on": datetime.date(2026, 12, 1),
                            "method": "fit-check plates on the binding"}
    assert parse_binding(data, "x").is_verified


def test_uncertain_values_block_verification():
    import datetime
    data = minimal()
    data["verification"] = {"status": "verified", "verified_by": "A. Tester", "verified_on": datetime.date(2026, 12, 1),
                            "method": "ruler", "uncertain": ["heel_gap"]}
    with pytest.raises(BindingError, match="uncertain"):
        parse_binding(data, "x")


def test_uncertain_keys_must_exist():
    data = minimal()
    data["verification"] = {"status": "unverified", "uncertain": ["toe_length"]}
    with pytest.raises(BindingError, match="unknown"):
        parse_binding(data, "x")
