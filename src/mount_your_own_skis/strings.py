"""User-facing text for generated documents, one table per language (selected at build time with ``--lang``)."""

from __future__ import annotations

STRINGS: dict[str, dict] = {
    "en": {
        "title": "{name} - drilling template",
        "subtitle": "1:1 paper template. Hole centres are marked with crosshairs.",
        "print_note": "Print at 100% / actual size (no 'fit to page'). The bar at the bottom must measure exactly 150 mm.",
        "front": "FRONT",
        "toe_part": "TOE PART",
        "heel_part": "HEEL PART",
        "line1": "SOLID LINE 1: ski centreline",
        "line2": {"pin_axis": "SOLID LINE 2: boot pin axis", "boot_toe": "SOLID LINE 2: boot toe"},
        "line3": "SOLID LINE 3: boot heel (rear end of heel insert)",
        "short": "SHORT",
        "long": "LONG",
        "check": "CHECK DIMENSION 150 mm",
        "steps_title": "How to use",
        "steps": [
            "1. Draw the ski centreline. With the boot on the ski at its mount point, mark {toe_datum} across the ski.",
            "2. Tape the template on: SOLID LINE 1 on the centreline, SOLID LINE 2 on that mark, FRONT toward the tip.",
            "   Punch the 4 holes marked 1.",
            "3. Mount the toe. Click the boot in and mark the boot heel (rear end of the heel insert) across the ski.",
            "4. Tape the template on again: SOLID LINE 1 on the centreline, SOLID LINE 3 on the heel mark. Punch the 4 holes marked 2.",
            "   To mount off-centre in the heel adjustment range, put the heel mark on a scale tick instead of SOLID LINE 3.",
            "5. Drill to the ski manufacturer's specification (bit diameter and depth), then check the boot fits the bindings.",
        ],
        "toe_datum_phrase": {"pin_axis": "the boot pin axis", "boot_toe": "the boot toe"},
        "scale_note": "Heel adjustment +/-{half} mm (ticks every {step} mm). Centre = mid-adjustment.",
        "spec_title": "Hole pattern (mm)",
        "spec_toe": "Toe: {fw:g} front / {rw:g} rear wide, rows {sp:g} apart; rear row {off:g} {rel} SOLID LINE 2",
        "spec_heel": "Heel: {fw:g} front / {rw:g} rear wide, rows {sp:g} apart; front row {off:g} {rel} SOLID LINE 3",
        "ahead_of": "ahead of",
        "behind": "behind",
        "footer": "Generated from {record}{source}. Verify against the binding and the manufacturer's template before drilling.",
        "source_suffix": " (checked against {template}, {revision})",
        "unverified": "UNVERIFIED: these dimensions have not yet been checked by a person against the binding. "
                      "Check them (e.g. with the fit-check plates or the binding itself) before drilling.",
        "uncertain": " Inferred, not measured: {keys}.",
        "verified": "Dimensions verified by {who} on {date} ({method}).",
    },
}


def strings(lang: str) -> dict:
    try:
        return STRINGS[lang]
    except KeyError:
        raise ValueError(f"no strings for language '{lang}' (available: {', '.join(sorted(STRINGS))})") from None
