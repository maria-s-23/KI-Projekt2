#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import math
import re
from decimal import Decimal, ROUND_HALF_UP
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


_DMS_RE = re.compile(
    r"^\s*"
    r"(?P<deg>-?\d+(?:\.\d+)?)\s*[°º]\s*"
    r"(?P<min>\d+(?:\.\d+)?)\s*['’]\s*"
    r"(?P<sec>\d+(?:\.\d+)?)\s*\"?\s*"
    r"(?P<hem>[NSEW])"
    r"\s*$",
    re.IGNORECASE,
)


def dms_to_decimal(dms: str, *, ndigits: int | None = 6) -> float:
    """
    Wandelt DMS-Koordinaten (Grad/Minuten/Sekunden) in Dezimalgrad um.
    Beispiel: 11°37'44N -> 11.628889

    ndigits=6 entspricht der Vorgabe aus Challenge 1.
    Wenn ndigits=None ist, wird nicht gerundet.
    """
    m = _DMS_RE.match(dms)
    if not m:
        raise ValueError(f"Unsupported DMS format: {dms!r}")

    deg = float(m.group("deg"))
    minutes = float(m.group("min"))
    seconds = float(m.group("sec"))
    hem = m.group("hem").upper()

    value = abs(deg) + minutes / 60.0 + seconds / 3600.0
    if hem in ("S", "W"):
        value = -value
    # Falls jemand einen negativen Gradwert mit N/E liefert, folgt das Vorzeichen
    # trotzdem der Himmelsrichtung.
    value = -abs(value) if hem in ("S", "W") else abs(value)
    return round(value, ndigits) if ndigits is not None else value


@dataclass(frozen=True)
class Geodetic:
    # Originalwerte aus der CSV:
    # Breitengrad/Längengrad als DMS-Text, Höhe in Metern.
    lat_dms: str
    lon_dms: str
    alt_m: float


@dataclass(frozen=True)
class Ecef:
    # ECEF-Koordinaten in Kilometern.
    x_km: float
    y_km: float
    z_km: float


def _round_half_up(value: float, ndigits: int) -> float:
    # Klassische kaufmännische Rundung (0.5 wird aufgerundet).
    q = Decimal("1").scaleb(-ndigits)  # 10**(-ndigits)
    return float(Decimal(str(value)).quantize(q, rounding=ROUND_HALF_UP))


def geodetic_to_ecef_wgs84(lat_deg: float, lon_deg: float, alt_m: float, *, round_to_m: int | None = 2) -> Ecef:
    """
    Wandelt geodätische Koordinaten (Lat/Lon/Höhe) in ECEF um (WGS84-Ellipsoid).

    Wichtig für diese Aufgabenstellung:
    1) ECEF wird in Metern berechnet.
    2) X/Y/Z werden auf 2 Nachkommastellen (in Metern) gerundet.
    3) Erst danach wird in Kilometer umgerechnet.
    """
    # WGS84 constants in meters
    a = 6378137.0  # semi-major axis [m]
    f = 1.0 / 298.257223563
    e2 = f * (2.0 - f)

    lat = math.radians(lat_deg)
    lon = math.radians(lon_deg)
    h = alt_m  # [m]

    sin_lat = math.sin(lat)
    cos_lat = math.cos(lat)
    sin_lon = math.sin(lon)
    cos_lon = math.cos(lon)

    n = a / math.sqrt(1.0 - e2 * sin_lat * sin_lat)

    x_m = (n + h) * cos_lat * cos_lon
    y_m = (n + h) * cos_lat * sin_lon
    z_m = ((1.0 - e2) * n + h) * sin_lat

    if round_to_m is not None:
        x_m = _round_half_up(x_m, round_to_m)
        y_m = _round_half_up(y_m, round_to_m)
        z_m = _round_half_up(z_m, round_to_m)

    return Ecef(x_m / 1000.0, y_m / 1000.0, z_m / 1000.0)


def _pick_field(row: dict[str, str], candidates: Iterable[str]) -> str:
    # Sucht flexibel nach möglichen Spaltennamen (z.B. Lat oder Latitude).
    lower = {k.strip().lower(): k for k in row.keys()}
    for c in candidates:
        key = c.strip().lower()
        if key in lower:
            return row[lower[key]]
    raise KeyError(f"Missing any of fields {list(candidates)} in CSV header: {list(row.keys())}")


def read_debris_csv(path: Path) -> list[Geodetic]:
    # Liest die Debris-CSV und normalisiert die Höhe auf Meter.
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError("CSV has no header row.")

        header_lc = [h.strip().lower() for h in reader.fieldnames if h]
        # Wenn die Spalte alt_km heißt, interpretieren wir die Werte als Kilometer.
        altitude_in_km = any("alt_km" == h or h.endswith("_km") and "alt" in h for h in header_lc)

        items: list[Geodetic] = []
        for row in reader:
            lat_raw = _pick_field(row, ["latitude", "lat"])
            lon_raw = _pick_field(row, ["longitude", "lon", "lng", "long"])
            alt_raw = _pick_field(row, ["altitude", "alt_km", "alt", "height", "h", "msl"])

            # Erlaubt sowohl Dezimalpunkt als auch Dezimalkomma.
            alt_raw2 = alt_raw.strip().replace(",", ".")
            alt_value = float(alt_raw2)
            alt_m = alt_value * 1000.0 if altitude_in_km else alt_value

            items.append(Geodetic(lat_raw.strip(), lon_raw.strip(), alt_m))

    if not items:
        raise ValueError("CSV contains no data rows.")
    return items


def challenge_one(positions: list[Geodetic]) -> float:
    # Challenge 1:
    # 1) Alle Lat in Dezimalgrad aufsummieren
    # 2) Alle Lon in Dezimalgrad aufsummieren
    # 3) Beide Summen multiplizieren
    # (Das entspricht exakt der Aufgabenbeschreibung.)
    sum_lat = sum(dms_to_decimal(p.lat_dms, ndigits=6) for p in positions)
    sum_lon = sum(dms_to_decimal(p.lon_dms, ndigits=6) for p in positions)
    return sum_lat * sum_lon


def challenge_two(positions: list[Geodetic]) -> float:
    # Challenge 2:
    # Schritt 1: Für jede Debris-Position Lat/Lon von DMS nach Dezimalgrad umrechnen.
    # Schritt 2: Mit Lat/Lon/Höhe nach ECEF (X/Y/Z) umrechnen.
    # Schritt 3: Alle X-, Y- und Z-Werte aufsummieren.
    # Schritt 4: Gesamtsumme X+Y+Z zurückgeben.
    sum_x = 0.0
    sum_y = 0.0
    sum_z = 0.0
    for p in positions:
        lat = dms_to_decimal(p.lat_dms, ndigits=6)
        lon = dms_to_decimal(p.lon_dms, ndigits=6)
        e = geodetic_to_ecef_wgs84(lat, lon, p.alt_m, round_to_m=2)
        sum_x += e.x_km
        sum_y += e.y_km
        sum_z += e.z_km
    return sum_x + sum_y + sum_z


def _self_test_dms() -> None:
    # Mini-Selbsttest mit den Beispielwerten aus der Aufgabenstellung.
    tests = [
        ("11°37'44N", 11.628889),
        ("145°50'21W", -145.839167),
        ("12°30'00S", -12.5),
        ("74°00'00W", -74.0),
        ("120°45'30E", 120.758333),
        ("00°00'01N", 0.000278),
    ]
    for raw, expected in tests:
        got = dms_to_decimal(raw)
        if got != round(expected, 6):
            raise AssertionError(f"DMS test failed for {raw}: got {got}, expected {round(expected,6)}")


def main() -> int:
    # ============================================================
    # Schritt-für-Schritt-Ablauf des Programms:
    #   Schritt 1: Eingabeparameter lesen (optional eigener CSV-Pfad)
    #   Schritt 2: Optionalen Selbsttest für DMS-Umrechnung ausführen
    #   Schritt 3: CSV-Datei prüfen und einlesen
    #   Schritt 4: Challenge 1 und Challenge 2 berechnen
    #   Schritt 5: Ergebnisse formatiert ausgeben
    # ============================================================

    # Schritt 1: CLI-Argumente (optional CSV-Pfad)
    parser = argparse.ArgumentParser(
        description="Orbital Watch – Space Debris Alert (Challenge 1+2)"
    )
    parser.add_argument(
        "csv_path",
        nargs="?",
        default="space_debris_positions.csv",
        help="Path to space_debris_positions.csv (default: ./space_debris_positions.csv)",
    )
    parser.add_argument(
        "--no-self-test",
        action="store_true",
        help="Skip built-in DMS conversion self-test",
    )
    args = parser.parse_args()

    # Schritt 2: Selbsttest (kann mit --no-self-test deaktiviert werden)
    if not args.no_self_test:
        _self_test_dms()

    # Schritt 3: CSV-Datei prüfen/einlesen
    # Standard: Datei "space_debris_positions.csv" im Projektordner.
    path = Path(args.csv_path)
    if not path.exists():
        raise SystemExit(
            f"CSV not found: {path}\n"
            f"Put 'space_debris_positions.csv' next to main.py or pass a path argument."
        )

    positions = read_debris_csv(path)

    # Schritt 4: Beide Challenges berechnen
    c1 = challenge_one(positions)
    c2 = challenge_two(positions)

    # Schritt 5: Ergebnisse ausgeben
    # Ausgabe mit fester Darstellung:
    # Challenge 1 -> 6 Nachkommastellen, Challenge 2 -> 5 Nachkommastellen.
    print(f"Challenge 1 result: {c1:.6f}")
    print(f"Challenge 2 result: {c2:.5f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

