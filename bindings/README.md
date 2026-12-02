# Binding geometry files

One TOML file per binding model (`<manufacturer>_<model>.toml`), holding everything needed to place the
drill holes for that binding. Read it with Python's built-in `tomllib`. All lengths are in mm (`length_unit`).

## Coordinates and signs

- **x** runs along the ski, **positive toward the tip**. **y** runs across the ski from its centreline.
- Widths are centre-to-centre across the ski. Spacings are always positive.
- **Every `*_offset` = position(thing) − position(its datum), measured along x.**
  Positive means the thing is in front of (tipward of) the datum.
- **Toe datum:** the pin axis (tech) or the boot toe end (alpine), set by `toe_datum`.
- **Heel datum:** always the rear end of the boot heel insert, which sits at the boot heel for alpine and tech alike.

## `[geometry]` keys

| key | meaning |
|---|---|
| `toe_front_row_width` | across-ski spacing of the front toe holes |
| `toe_rear_row_width` | across-ski spacing of the rear toe holes |
| `toe_row_spacing` | front toe row to rear toe row |
| `toe_rear_row_offset` | rear toe row relative to the toe datum (usually negative) |
| `heel_front_row_width` | across-ski spacing of the front heel holes |
| `heel_rear_row_width` | across-ski spacing of the rear heel holes |
| `heel_row_spacing` | front heel row to rear heel row |
| `heel_front_row_offset` | front heel row relative to the heel datum, heel unit at the centre of its range |
| `heel_adjust_length` | total heel length adjustment, centred on nominal (±half) |
| `heel_gap` | gap between boot and heel unit assumed at nominal (tech gap / alpine forward-pressure reference) |

Derived, not stored:
`toe_front_row_offset = toe_rear_row_offset + toe_row_spacing`,
`heel_rear_row_offset = heel_front_row_offset - heel_row_spacing`.

## `[verification]`

A record is only marked verified after **a person** has checked its dimensions against the binding itself, for
example by test-fitting the binding on the printed template or on the fit-check plates, or by measuring it.
Automated checks (such as `check-template` against a manufacturer PDF) are recorded but never count.

| key | meaning |
|---|---|
| `status` | `"unverified"` or `"verified"` |
| `verified_by`, `verified_on`, `method` | who checked, when (TOML date), and how; required for `"verified"` |
| `automated_checks` | tool checks that have passed (informational) |
| `uncertain` | geometry keys that are inferences rather than measurements; must be empty to verify |

Unverified records still build, but every output says so: a red banner on the PDF, a header comment in the
FeatureScript, and "(UNVERIFIED)" in the feature name.

## Per-mount values (not stored here)

These describe one mount of one boot on one ski, so they belong to the mount, not the binding:

| name | meaning |
|---|---|
| `heel_adjust_setting` | where the heel sits in its range for this boot: 0 = centre, +n = binding set n mm long (boot at the long end, only shorter boots fit later). Range ±`heel_adjust_length`/2. Effective heel offset = `heel_front_row_offset + heel_adjust_setting`. |
| `datum_span` | toe datum to heel datum, positive (alpine: BSL; tech: pin axis to heel insert end, boot-specific) |
| `mount_offset` | boot placement relative to the ski's mount mark, + toward the tip |
| `mount_mark` | which boot feature the ski mark references: `boot_center` or `boot_toe` |
