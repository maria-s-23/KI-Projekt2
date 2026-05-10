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
    m = _DMS_RE.match(dms)
    if not m:
        raise ValueError(f"Unsupported DMS format: {dms!r}")

    deg = float(m.group("deg"))
    minutes = float(m.group("min"))
    seconds = float(m.group("sec"))
    hem = m.group("hem").upper()

    value = abs(deg) + minutes / 60.0 + seconds / 3600.0
    value = -abs(value) if hem in ("S", "W") else abs(value)

    return round(value, ndigits) if ndigits is not None else value


@dataclass(frozen=True)
class Geodetic:
    lat_dms: str
    lon_dms: str
    alt_m: float


@dataclass(frozen=True)
class Ecef:
    x_km: float
    y_km: float
    z_km: float


@dataclass(frozen=True)
class Satellite:
    name: str
    ecef: Ecef


def _round_half_up(value: float, ndigits: int) -> float:
    q = Decimal("1").scaleb(-ndigits)
    return float(Decimal(str(value)).quantize(q, rounding=ROUND_HALF_UP))


def geodetic_to_ecef_wgs84(
    lat_deg: float,
    lon_deg: float,
    alt_m: float,
    *,
    round_to_m: int | None = 2,
) -> Ecef:
    a = 6378137.0
    f = 1.0 / 298.257223563
    e2 = f * (2.0 - f)

    lat = math.radians(lat_deg)
    lon = math.radians(lon_deg)
    h = alt_m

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
    lower = {k.strip().lower(): k for k in row.keys()}

    for c in candidates:
        key = c.strip().lower()
        if key in lower:
            return row[lower[key]]

    raise KeyError(
        f"Missing any of fields {list(candidates)} in CSV header: {list(row.keys())}"
    )


def read_debris_csv(path: Path) -> list[Geodetic]:
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        if not reader.fieldnames:
            raise ValueError("CSV has no header row.")

        header_lc = [h.strip().lower() for h in reader.fieldnames if h]
        altitude_in_km = any(
            "alt_km" == h or h.endswith("_km") and "alt" in h
            for h in header_lc
        )

        items: list[Geodetic] = []

        for row in reader:
            lat_raw = _pick_field(row, ["latitude", "lat"])
            lon_raw = _pick_field(row, ["longitude", "lon", "lng", "long"])
            alt_raw = _pick_field(
                row,
                ["altitude", "alt_km", "alt", "height", "h", "msl"],
            )

            alt_value = float(alt_raw.strip().replace(",", "."))
            alt_m = alt_value * 1000.0 if altitude_in_km else alt_value

            items.append(Geodetic(lat_raw.strip(), lon_raw.strip(), alt_m))

    if not items:
        raise ValueError("CSV contains no data rows.")

    return items


def read_satellite_csv(path: Path) -> list[Satellite]:
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        satellites: list[Satellite] = []

        for row in reader:
            name = _pick_field(
                row,
                ["satelliteid", "satellite", "name", "id"]
            )

            x = float(
                _pick_field(row, ["x_m", "x", "x_km"]).replace(",", ".")
            ) / 1000.0

            y = float(
                _pick_field(row, ["y_m", "y", "y_km"]).replace(",", ".")
            ) / 1000.0

            z = float(
                _pick_field(row, ["z_m", "z", "z_km"]).replace(",", ".")
            ) / 1000.0

            satellites.append(
                Satellite(name, Ecef(x, y, z))
            )

    if not satellites:
        raise ValueError("Satellite CSV contains no data rows.")

    return satellites


def challenge_one(positions: list[Geodetic]) -> float:
    sum_lat = sum(dms_to_decimal(p.lat_dms, ndigits=6) for p in positions)
    sum_lon = sum(dms_to_decimal(p.lon_dms, ndigits=6) for p in positions)

    return sum_lat * sum_lon


def challenge_two(positions: list[Geodetic]) -> float:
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


def distance_km(a: Ecef, b: Ecef) -> float:
    return math.sqrt(
        (a.x_km - b.x_km) ** 2
        + (a.y_km - b.y_km) ** 2
        + (a.z_km - b.z_km) ** 2
    )


def challenge_three(
    debris_positions: list[Geodetic],
    satellites: list[Satellite],
) -> tuple[int, float]:
    total_distance_m = 0.0
    dangerous_pairs = 0

    debris_ecef: list[Ecef] = []

    for p in debris_positions:
        lat = dms_to_decimal(p.lat_dms, ndigits=6)
        lon = dms_to_decimal(p.lon_dms, ndigits=6)

        debris_ecef.append(
            geodetic_to_ecef_wgs84(lat, lon, p.alt_m, round_to_m=2)
        )

    for satellite in satellites:
        for debris in debris_ecef:
            dist_km = distance_km(satellite.ecef, debris)

            if dist_km <= 1.0:
                dangerous_pairs += 1
                total_distance_m += dist_km * 1000

    return dangerous_pairs, total_distance_m


def _self_test_dms() -> None:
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
            raise AssertionError(
                f"DMS test failed for {raw}: got {got}, expected {round(expected, 6)}"
            )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Orbital Watch – Space Debris Alert"
    )

    parser.add_argument(
        "csv_path",
        nargs="?",
        default="space_debris_positions.csv",
        help="Path to space_debris_positions.csv",
    )

    parser.add_argument(
        "--no-self-test",
        action="store_true",
        help="Skip built-in DMS conversion self-test",
    )

    args = parser.parse_args()

    if not args.no_self_test:
        _self_test_dms()

    debris_path = Path(args.csv_path)

    if not debris_path.exists():
        raise SystemExit(
            f"CSV not found: {debris_path}\n"
            f"Put 'space_debris_positions.csv' next to main.py."
        )

    satellite_path = Path("satellite_positions.csv")

    if not satellite_path.exists():
        raise SystemExit(
            f"CSV not found: {satellite_path}\n"
            f"Put 'satellite_positions.csv' next to main.py."
        )

    positions = read_debris_csv(debris_path)
    satellites = read_satellite_csv(satellite_path)

    c1 = challenge_one(positions)
    c2 = challenge_two(positions)
    dangerous_pairs, total_distance_m = challenge_three(positions, satellites)

    print(f"Challenge 1 result: {c1:.6f}")
    print(f"Challenge 2 result: {c2:.5f}")
    print(f"Challenge 3 dangerous pairs: {dangerous_pairs}")
    print(f"Challenge 3 total distance: {total_distance_m:.0f} m")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())