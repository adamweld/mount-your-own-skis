# mount-your-own-skis

Open-source ski binding mounting jigs and drilling templates, generated from one geometry record per binding.

## How it works

```
bindings/*.toml ──┐
                  ├─► Python: validate, compute hole/datum/window/mark layout, check clearances
jigs/*.toml ──────┘            │
                               ├─► build/featurescript/<binding>_rod_jig.fs            (paste into an Onshape Feature Studio)
                               ├─► build/templates/<binding>_drilling_template_<lang>.pdf  (print at 100%)
                               └─► (planned) STEP / STL / 3MF, exported from Onshape
```

- **Binding records** (`bindings/`) hold the measured hole pattern of each binding relative to its datums.
  Conventions and every key are documented in [`bindings/README.md`](bindings/README.md).
- **Jig designs** (`jigs/`) hold the design parameters of each jig type (rods, saddle profile, bushings, windows, marks).
- **Every position is computed once, in Python**, and injected into the generated FeatureScript as literal numbers.
  The FeatureScript only builds solids from those numbers, so the safety-critical math lives in one tested place.
- **Onshape (Parasolid) is the geometry source of truth** for solid parts. Each binding gets its own self-contained
  FeatureScript file with the measurements hard-coded and a short dialog (bushing type, windows, heel rest).

## Quick start

```sh
uv sync
uv run mount-your-own-skis list     # binding records
uv run mount-your-own-skis build    # -> build/featurescript/*.fs, build/templates/*.pdf
uv run pytest
```

Use a generated file in Onshape: create a Feature Studio, paste the file's contents, then add
**Rod jig - <binding>** to a Part Studio from the custom features menu.

Check a manufacturer's paper template (or one of ours) against a record:

```sh
uv run mount-your-own-skis check-template ~/Downloads/V-CREST.pdf bindings/atk_v_crest_10.toml
```

## Printed templates

`build` writes one A4 landscape, 1:1 drilling template per binding, laid out like ATK's: toe holes **1** around
SOLID LINE 2 (toe datum: boot pin axis or boot toe), heel holes **2** around SOLID LINE 3 (boot heel / rear end of
the heel insert), SOLID LINE 1 on the ski centreline, a FRONT arrow, a dashed cut line and a 150 mm check bar.
The heel datum carries the same adjustment scale as the rod jig, for mounting off-centre in the heel range.
Text comes from `strings.py`; English is the only language so far (`build --lang en`).

The PDF is drawn with the same conventions as the manufacturer templates (centre-line crosshairs, solid datum
lines), so `check-template` measures our own output too: the test suite renders every binding, measures it and
requires the record back to 0.01 mm.

## The rod jig

Separate toe and heel pieces clip onto two ½" rods (hook onto the right rod, swing down onto the left). The length of
each piece along the rods is set in the feature dialog, per end, as a margin beyond the outermost hole centres.
Each piece has:

- drill bushing holes, either **press-fit** (11.95 mm for 12 mm metal bushings) or **printed** (7.98 mm guide hole
  in a cone rising 15 mm above the jig),
- a **through-window centred on the datum** with debossed crosshairs, to sight the lines marked on the ski:
  the toe datum (pin axis / boot toe) and the heel datum (rear end of the boot heel insert),
- debossed arrows on both side edges, joined to the window by the debossed datum line.

The heel window carries an **adjustment scale** spanning the binding's `heel_adjust_length` (1 mm ticks, 5 mm majors).
Line the ski's heel-insert line up with the centre to mount at mid-adjustment, or with another tick to mount
off-centre: toward **LONG** (tail end) leaves the heel unit set long, so later boots can only be shorter;
toward **SHORT** (tip end) the opposite.

## Repository layout

```
bindings/            binding geometry records (TOML) + conventions
jigs/                jig design parameters (TOML)
src/mount_your_own_skis/
  bindings.py        load + validate binding records, hole coordinates
  rod_jig.py         rod jig parameters, per-piece layout, clearance checks
  featurescript.py   render per-binding FeatureScript
  pdf_template.py    render printable 1:1 drilling templates
  strings.py         user-facing text per language
  template_check.py  measure manufacturer (and our own) PDF templates
  templates/         FeatureScript template(s)
tests/
build/               generated output (not committed)
```

## Roadmap

1. **Rod jig FeatureScript per binding** — in progress (ATK V-Crest 10 under test).
2. **Printable 1:1 PDF templates** — done for A4 / English; next: US Letter, more languages, a multi-page
   instruction sheet.
3. **Simple hand-aligned 3D-printed jigs** (no rods) as a second jig type.
4. **Fully automatic mounting jig** parts.
5. **Release builds**: STEP / STL / 3MF exported from Onshape per binding and jig type (kept to a minimum of API
   calls), plus PDFs and FeatureScript files, attached to tagged releases.
6. **GitHub Pages guide** for the 2D templates and 3D-printed jigs, with the binding table generated from `bindings/`.
7. **More bindings**, contributed as TOML records checked against manufacturer templates.
8. **Experiment with open-source code-to-CAD** (e.g. build123d / OCCT) and compare against the Onshape output.

## Safety

Binding mounting affects release and retention. Verify every record against the manufacturer's template and the
binding itself (the fit-check plates exist for this), and have a qualified shop check any mount you are unsure of.
