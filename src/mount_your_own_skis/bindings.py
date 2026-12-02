"""Binding geometry records (``bindings/*.toml``).

Conventions (see bindings/README.md): x along the ski, + toward the tip; every ``*_offset`` is
position(thing) - position(its datum). Hole coordinates returned here are ``(across, along)`` in mm,
``across`` from the ski centreline and ``along`` relative to the unit's datum.
"""

from __future__ import annotations

import datetime
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

SCHEMA_VERSION = 1
TOE_DATUMS = ("pin_axis", "boot_toe")
VERIFICATION_STATUSES = ("verified", "unverified")

POSITIVE_KEYS = (
    "toe_front_row_width",
    "toe_rear_row_width",
    "toe_row_spacing",
    "heel_front_row_width",
    "heel_rear_row_width",
    "heel_row_spacing",
)
SIGNED_KEYS = ("toe_rear_row_offset", "heel_front_row_offset")
NON_NEGATIVE_KEYS = ("heel_adjust_length", "heel_gap")
GEOMETRY_KEYS = POSITIVE_KEYS + SIGNED_KEYS + NON_NEGATIVE_KEYS

Point = tuple[float, float]


class BindingError(ValueError):
    """A binding file is missing data or violates the conventions."""


@dataclass(frozen=True)
class Geometry:
    toe_front_row_width: float
    toe_rear_row_width: float
    toe_row_spacing: float
    toe_rear_row_offset: float
    heel_front_row_width: float
    heel_rear_row_width: float
    heel_row_spacing: float
    heel_front_row_offset: float
    heel_adjust_length: float
    heel_gap: float

    @property
    def toe_front_row_offset(self) -> float:
        return self.toe_rear_row_offset + self.toe_row_spacing

    @property
    def heel_rear_row_offset(self) -> float:
        return self.heel_front_row_offset - self.heel_row_spacing

    def toe_holes(self) -> list[Point]:
        """Toe hole centres relative to the toe datum: front pair then rear pair, left to right."""
        f, r = self.toe_front_row_offset, self.toe_rear_row_offset
        fw, rw = self.toe_front_row_width / 2, self.toe_rear_row_width / 2
        return [(-fw, f), (fw, f), (-rw, r), (rw, r)]

    def heel_holes(self) -> list[Point]:
        """Heel hole centres relative to the heel datum (insert end), heel unit at the centre of its range."""
        f, r = self.heel_front_row_offset, self.heel_rear_row_offset
        fw, rw = self.heel_front_row_width / 2, self.heel_rear_row_width / 2
        return [(-fw, f), (fw, f), (-rw, r), (rw, r)]


@dataclass(frozen=True)
class Verification:
    """Human sign-off on the dimensions. Automated checks are recorded but never count as verification."""
    status: str = "unverified"
    verified_by: str = ""
    verified_on: datetime.date | None = None
    method: str = ""
    automated_checks: tuple[str, ...] = ()
    uncertain: tuple[str, ...] = ()   # geometry keys that are inferences rather than measurements

    @property
    def is_verified(self) -> bool:
        return self.status == "verified"


@dataclass(frozen=True)
class Binding:
    id: str
    manufacturer: str
    model: str
    variants: tuple[str, ...]
    toe_datum: str
    geometry: Geometry
    verification: Verification = field(default_factory=Verification)
    source: dict = field(default_factory=dict)
    path: Path | None = None

    @property
    def display_name(self) -> str:
        return f"{self.manufacturer} {self.model}"

    @property
    def is_verified(self) -> bool:
        return self.verification.is_verified


def _number(table: dict, key: str, where: str) -> float:
    if key not in table:
        raise BindingError(f"{where}: missing '{key}'")
    v = table[key]
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise BindingError(f"{where}: '{key}' must be a number, got {v!r}")
    return float(v)


def parse_binding(data: dict, binding_id: str, path: Path | None = None) -> Binding:
    where = str(path or binding_id)
    if data.get("schema_version") != SCHEMA_VERSION:
        raise BindingError(f"{where}: schema_version must be {SCHEMA_VERSION}")
    if data.get("length_unit") != "mm":
        raise BindingError(f"{where}: length_unit must be \"mm\"")

    meta = data.get("binding")
    if not isinstance(meta, dict):
        raise BindingError(f"{where}: missing [binding] table")
    for key in ("manufacturer", "model"):
        if not isinstance(meta.get(key), str) or not meta[key].strip():
            raise BindingError(f"{where}: [binding] needs a '{key}' string")
    toe_datum = meta.get("toe_datum")
    if toe_datum not in TOE_DATUMS:
        raise BindingError(f"{where}: toe_datum must be one of {TOE_DATUMS}, got {toe_datum!r}")

    geo = data.get("geometry")
    if not isinstance(geo, dict):
        raise BindingError(f"{where}: missing [geometry] table")
    unknown = set(geo) - set(GEOMETRY_KEYS)
    if unknown:
        raise BindingError(f"{where}: unknown [geometry] keys {sorted(unknown)}")
    values = {k: _number(geo, k, where) for k in GEOMETRY_KEYS}
    for k in POSITIVE_KEYS:
        if values[k] <= 0:
            raise BindingError(f"{where}: '{k}' must be > 0")
    for k in NON_NEGATIVE_KEYS:
        if values[k] < 0:
            raise BindingError(f"{where}: '{k}' must be >= 0")

    verification = _parse_verification(data.get("verification"), where)

    return Binding(
        id=binding_id,
        manufacturer=meta["manufacturer"].strip(),
        model=meta["model"].strip(),
        variants=tuple(meta.get("variants", ())),
        toe_datum=toe_datum,
        geometry=Geometry(**values),
        verification=verification,
        source=dict(data.get("source", {})),
        path=path,
    )


def _parse_verification(table, where: str) -> Verification:
    if not isinstance(table, dict):
        raise BindingError(f"{where}: missing [verification] table")
    status = table.get("status")
    if status not in VERIFICATION_STATUSES:
        raise BindingError(f"{where}: [verification] status must be one of {VERIFICATION_STATUSES}, got {status!r}")
    uncertain = tuple(table.get("uncertain", ()))
    bad = set(uncertain) - set(GEOMETRY_KEYS)
    if bad:
        raise BindingError(f"{where}: [verification] uncertain lists unknown keys {sorted(bad)}")
    verified_on = table.get("verified_on") or None
    if verified_on is not None and not isinstance(verified_on, datetime.date):
        raise BindingError(f"{where}: [verification] verified_on must be a TOML date, e.g. 2026-12-01")
    v = Verification(
        status=status,
        verified_by=str(table.get("verified_by", "")).strip(),
        verified_on=verified_on,
        method=str(table.get("method", "")).strip(),
        automated_checks=tuple(table.get("automated_checks", ())),
        uncertain=uncertain,
    )
    if v.is_verified:
        missing = [k for k in ("verified_by", "verified_on", "method") if not getattr(v, k)]
        if missing:
            raise BindingError(f"{where}: status \"verified\" needs a person's sign-off: fill in {missing}")
        if uncertain:
            raise BindingError(f"{where}: cannot be verified while values are listed as uncertain: {list(uncertain)}")
    return v


def load_binding(path: str | Path) -> Binding:
    path = Path(path)
    binding_id = path.stem
    if not re.fullmatch(r"[a-z0-9]+(_[a-z0-9]+)*", binding_id):
        raise BindingError(f"{path}: file name must be lower snake_case, e.g. atk_v_crest_10.toml")
    with path.open("rb") as f:
        return parse_binding(tomllib.load(f), binding_id, path)


def load_bindings(directory: str | Path) -> list[Binding]:
    paths = sorted(Path(directory).glob("*.toml"))
    if not paths:
        raise BindingError(f"no binding files in {directory}")
    return [load_binding(p) for p in paths]
