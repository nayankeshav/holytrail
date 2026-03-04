<<<<<<< HEAD
"""
Route Interpolator using OSRM (OpenStreetMap Routing Machine) Free API
-----------------------------------------------------------------------
Fetches the real road route between two GPS coordinates and outputs
waypoints spaced exactly 50 cm apart that follow CURVES accurately.

ACCURACY APPROACH
-----------------
• Distance   : Vincenty formula on WGS-84 ellipsoid  (error < 0.06 mm)
• Curve fit  : Catmull-Rom spline through OSRM shape-points in ECEF 3-D space.
               Rather than straight lines that cut across bends, the spline
               passes smoothly through every road waypoint so curves are
               faithfully followed.
• Position   : All interpolation done in ECEF Cartesian (X,Y,Z), then
               converted back to geodetic lat/lon — no angular distortion.

Usage:
    python route_interpolator.py

Dependencies:
    pip install requests
"""

import requests
import math
import csv
import sys


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
OSRM_BASE_URL    = "http://router.project-osrm.org/route/v1/driving"
INTERVAL_METERS  = 0.50        # 50 cm in metres

# WGS-84 ellipsoid
WGS84_A = 6_378_137.0
WGS84_F = 1 / 298.257223563
WGS84_B = WGS84_A * (1 - WGS84_F)


# ---------------------------------------------------------------------------
# WGS-84 ↔ ECEF
# ---------------------------------------------------------------------------

def to_ecef(lat_deg: float, lon_deg: float) -> tuple[float, float, float]:
    lat = math.radians(lat_deg)
    lon = math.radians(lon_deg)
    e2  = 1 - (WGS84_B / WGS84_A) ** 2
    N   = WGS84_A / math.sqrt(1 - e2 * math.sin(lat) ** 2)
    x   = N * math.cos(lat) * math.cos(lon)
    y   = N * math.cos(lat) * math.sin(lon)
    z   = N * (1 - e2) * math.sin(lat)
    return x, y, z


def from_ecef(x: float, y: float, z: float) -> tuple[float, float]:
    e2  = 1 - (WGS84_B / WGS84_A) ** 2
    ep2 = (WGS84_A / WGS84_B) ** 2 - 1
    lon = math.atan2(y, x)
    p   = math.hypot(x, y)
    theta = math.atan2(z * WGS84_A, p * WGS84_B)
    lat = math.atan2(
        z + ep2 * WGS84_B * math.sin(theta) ** 3,
        p -  e2 * WGS84_A * math.cos(theta) ** 3,
    )
    N   = WGS84_A / math.sqrt(1 - e2 * math.sin(lat) ** 2)
    lat = math.atan2(z + e2 * N * math.sin(lat), p)
    return math.degrees(lat), math.degrees(lon)


# ---------------------------------------------------------------------------
# Vincenty distance (survey-grade, WGS-84 ellipsoidal)
# ---------------------------------------------------------------------------

def vincenty(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    L  = math.radians(lon2 - lon1)
    f, a, b = WGS84_F, WGS84_A, WGS84_B
    U1 = math.atan((1 - f) * math.tan(phi1))
    U2 = math.atan((1 - f) * math.tan(phi2))
    sinU1, cosU1 = math.sin(U1), math.cos(U1)
    sinU2, cosU2 = math.sin(U2), math.cos(U2)
    lam, lam_prev = L, None
    cos2SM = sinSig = cosSig = sigma = sinAlpha = cos2Alpha = 0.0
    for _ in range(300):
        sinLam, cosLam = math.sin(lam), math.cos(lam)
        sinSig  = math.hypot(cosU2 * sinLam, cosU1 * sinU2 - sinU1 * cosU2 * cosLam)
        if sinSig == 0:
            return 0.0
        cosSig  = sinU1 * sinU2 + cosU1 * cosU2 * cosLam
        sigma   = math.atan2(sinSig, cosSig)
        sinAlpha  = cosU1 * cosU2 * sinLam / sinSig
        cos2Alpha = 1 - sinAlpha ** 2
        cos2SM    = cosSig - 2 * sinU1 * sinU2 / cos2Alpha if cos2Alpha else 0.0
        C  = f / 16 * cos2Alpha * (4 + f * (4 - 3 * cos2Alpha))
        lam_prev = lam
        lam = L + (1 - C) * f * sinAlpha * (
            sigma + C * sinSig * (cos2SM + C * cosSig * (-1 + 2 * cos2SM ** 2))
        )
        if abs(lam - lam_prev) < 1e-12:
            break
    u2  = cos2Alpha * (a**2 - b**2) / b**2
    A_  = 1 + u2/16384 * (4096 + u2*(-768 + u2*(320 - 175*u2)))
    B_  = u2/1024     * (256  + u2*(-128 + u2*(74  - 47 *u2)))
    dS  = B_*sinSig*(cos2SM + B_/4*(cosSig*(-1+2*cos2SM**2)
          - B_/6*cos2SM*(-3+4*sinSig**2)*(-3+4*cos2SM**2)))
    return b * A_ * (sigma - dS)


# ---------------------------------------------------------------------------
# Catmull-Rom spline in ECEF space
# ---------------------------------------------------------------------------

def _catmull_rom_point(p0, p1, p2, p3, t: float):
    """Evaluate one Catmull-Rom segment at parameter t ∈ [0,1]."""
    t2, t3 = t*t, t*t*t
    result = []
    for i in range(3):
        v = (
            0.5 * ((-p0[i] + 3*p1[i] - 3*p2[i] + p3[i]) * t3
                  + (2*p0[i] - 5*p1[i] + 4*p2[i] -   p3[i]) * t2
                  + (-p0[i]              + p2[i]            ) * t
                  + 2*p1[i])
        )
        result.append(v)
    return tuple(result)


def build_spline_points(ecef_pts: list[tuple], interval: float) -> list[tuple]:
    """
    Walk a Catmull-Rom spline through `ecef_pts` and collect 3-D points
    every `interval` metres (measured along the curve).

    For N control points we have N-1 spline segments (indices 1..N-2 are
    interior; phantom endpoints are replicated for the first and last segments).
    """
    n = len(ecef_pts)
    if n < 2:
        return list(ecef_pts)

    # Replicate endpoints so all segments have four control points
    pts = [ecef_pts[0]] + ecef_pts + [ecef_pts[-1]]
    # Now pts[1] … pts[n] are the original points; segments are
    #   (pts[i], pts[i+1], pts[i+2], pts[i+3])  for i in 0..n-2

    result     = [ecef_pts[0]]
    carry_dist = 0.0

    for seg_idx in range(n - 1):
        p0, p1, p2, p3 = pts[seg_idx], pts[seg_idx+1], pts[seg_idx+2], pts[seg_idx+3]

        # Estimate segment length by sampling at ~1 cm steps
        seg_len = _catmull_rom_arc_length(p0, p1, p2, p3)
        if seg_len < 1e-9:
            continue

        dist_to_first = interval - carry_dist
        if dist_to_first > seg_len:
            carry_dist += seg_len
            continue

        # Walk along the spline segment placing samples every `interval` m
        d = dist_to_first
        while d <= seg_len + 1e-10:
            t   = _arc_length_to_t(p0, p1, p2, p3, seg_len, d)
            pt  = _catmull_rom_point(p0, p1, p2, p3, t)
            result.append(pt)
            d  += interval

        carry_dist = seg_len - (d - interval)

    return result


def _catmull_rom_arc_length(p0, p1, p2, p3, n_samples: int = 200) -> float:
    """Approximate arc length of a Catmull-Rom segment by summing chord lengths."""
    total = 0.0
    prev  = _catmull_rom_point(p0, p1, p2, p3, 0.0)
    for i in range(1, n_samples + 1):
        curr  = _catmull_rom_point(p0, p1, p2, p3, i / n_samples)
        dx, dy, dz = curr[0]-prev[0], curr[1]-prev[1], curr[2]-prev[2]
        total += math.sqrt(dx*dx + dy*dy + dz*dz)
        prev   = curr
    return total


def _arc_length_to_t(p0, p1, p2, p3, seg_len: float, target_dist: float,
                     n_samples: int = 200) -> float:
    """
    Binary-search + precomputed cumulative table to find parameter t
    at `target_dist` metres along the segment.
    """
    # Build cumulative arc-length table
    cum   = [0.0]
    prev  = _catmull_rom_point(p0, p1, p2, p3, 0.0)
    for i in range(1, n_samples + 1):
        t_i   = i / n_samples
        curr  = _catmull_rom_point(p0, p1, p2, p3, t_i)
        dx, dy, dz = curr[0]-prev[0], curr[1]-prev[1], curr[2]-prev[2]
        cum.append(cum[-1] + math.sqrt(dx*dx + dy*dy + dz*dz))
        prev  = curr

    # Clamp
    target_dist = max(0.0, min(target_dist, cum[-1]))

    # Binary search
    lo, hi = 0, n_samples
    while lo < hi - 1:
        mid = (lo + hi) // 2
        if cum[mid] < target_dist:
            lo = mid
        else:
            hi = mid

    # Linear interpolation between table entries
    span = cum[hi] - cum[lo]
    if span < 1e-12:
        return hi / n_samples
    frac = (target_dist - cum[lo]) / span
    return (lo + frac) / n_samples


# ---------------------------------------------------------------------------
# OSRM route fetching
# ---------------------------------------------------------------------------

def fetch_route(start: tuple[float, float],
                end:   tuple[float, float]) -> list[tuple[float, float]]:
    coord_str = f"{start[1]},{start[0]};{end[1]},{end[0]}"
    url       = f"{OSRM_BASE_URL}/{coord_str}"
    params    = {"overview": "full", "geometries": "geojson", "steps": "false"}

    print("\nCalling OSRM API …")
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    if data.get("code") != "Ok":
        raise RuntimeError(f"OSRM error: {data.get('message', 'unknown')}")

    raw       = data["routes"][0]["geometry"]["coordinates"]
    route_pts = [(lat, lon) for lon, lat in raw]
    dist_m    = data["routes"][0]["distance"]
    print(f"Route found  – {len(route_pts)} shape-points, "
          f"{dist_m:.3f} m ({dist_m/1000:.4f} km) by road.")
    return route_pts


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def interpolate_route(route_pts: list[tuple[float, float]],
                      interval:  float = INTERVAL_METERS
                      ) -> list[tuple[float, float]]:
    """
    1. Convert all OSRM shape-points to ECEF.
    2. Fit a Catmull-Rom spline through them (curves are followed in 3-D).
    3. Sample the spline every `interval` metres.
    4. Convert results back to geodetic lat/lon.
    """
    if len(route_pts) < 2:
        raise ValueError("Need at least 2 route points.")

    print("Building Catmull-Rom spline through route geometry …")
    ecef_pts    = [to_ecef(lat, lon) for lat, lon in route_pts]
    spline_ecef = build_spline_points(ecef_pts, interval)

    print(f"Converting {len(spline_ecef):,} spline points back to lat/lon …")
    return [from_ecef(x, y, z) for x, y, z in spline_ecef]


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def verify_spacing(points: list[tuple[float, float]], interval: float) -> None:
    if len(points) < 2:
        return
    dists = [vincenty(points[i][0], points[i][1],
                      points[i+1][0], points[i+1][1])
             for i in range(len(points) - 1)]
    mean  = sum(dists) / len(dists)
    sigma = math.sqrt(sum((d - interval)**2 for d in dists) / len(dists))
    print(f"\n── Spacing verification (target {interval*100:.0f} cm) ──────────────")
    print(f"   Min  : {min(dists)*100:.4f} cm")
    print(f"   Max  : {max(dists)*100:.4f} cm")
    print(f"   Mean : {mean*100:.4f} cm")
    print(f"   σ    : {sigma*1000:.4f} mm")
    print("────────────────────────────────────────────────────────────")


# ---------------------------------------------------------------------------
# I/O helpers
# ---------------------------------------------------------------------------

def parse_coordinate(prompt: str) -> tuple[float, float]:
    while True:
        raw = input(prompt).strip()
        try:
            parts = [p.strip() for p in raw.split(",")]
            if len(parts) != 2:
                raise ValueError
            return float(parts[0]), float(parts[1])
        except ValueError:
            print("  ⚠  Format: latitude, longitude  (e.g. 12.9716, 77.5946)")


def save_to_csv(points: list[tuple[float, float]],
                filename: str = "interpolated_route.csv") -> None:
    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["index", "latitude", "longitude"])
        for idx, (lat, lon) in enumerate(points):
            writer.writerow([idx, f"{lat:.10f}", f"{lon:.10f}"])
    print(f"Saved {len(points):,} points → {filename}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("  Route Interpolator  –  50 cm waypoints via OSRM")
    print("  (Catmull-Rom spline + ECEF + Vincenty — curve-following)")
    print("=" * 60)
    print("Enter coordinates as  latitude, longitude  (decimal degrees)\n")

    start = parse_coordinate("Start coordinate: ")
    end   = parse_coordinate("End   coordinate: ")

    try:
        route_pts    = fetch_route(start, end)
        interpolated = interpolate_route(route_pts, INTERVAL_METERS)
    except requests.exceptions.ConnectionError:
        sys.exit("\n✗  Cannot reach OSRM. Check your internet connection.")
    except requests.exceptions.HTTPError as e:
        sys.exit(f"\n✗  HTTP error: {e}")
    except RuntimeError as e:
        sys.exit(f"\n✗  {e}")

    print(f"\nInterpolated {len(interpolated):,} points "
          f"spaced {INTERVAL_METERS*100:.0f} cm apart (curves followed).\n")

    preview = min(20, len(interpolated))
    print(f"{'Index':>6}  {'Latitude':>16}  {'Longitude':>16}")
    print("-" * 46)
    for i in range(preview):
        lat, lon = interpolated[i]
        print(f"{i:>6}  {lat:>16.10f}  {lon:>16.10f}")
    if len(interpolated) > preview:
        print(f"  … {len(interpolated) - preview:,} more points …")

    verify_spacing(interpolated, INTERVAL_METERS)
    save_to_csv(interpolated)


if __name__ == "__main__":
    main()
=======
"""
Route Interpolator using OSRM (OpenStreetMap Routing Machine) Free API
-----------------------------------------------------------------------
Fetches the real road route between two GPS coordinates and outputs
waypoints spaced exactly 50 cm apart that follow CURVES accurately.

ACCURACY APPROACH
-----------------
• Distance   : Vincenty formula on WGS-84 ellipsoid  (error < 0.06 mm)
• Curve fit  : Catmull-Rom spline through OSRM shape-points in ECEF 3-D space.
               Rather than straight lines that cut across bends, the spline
               passes smoothly through every road waypoint so curves are
               faithfully followed.
• Position   : All interpolation done in ECEF Cartesian (X,Y,Z), then
               converted back to geodetic lat/lon — no angular distortion.

Usage:
    python route_interpolator.py

Dependencies:
    pip install requests
"""

import requests
import math
import csv
import sys


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
OSRM_BASE_URL    = "http://router.project-osrm.org/route/v1/driving"
INTERVAL_METERS  = 0.50        # 50 cm in metres

# WGS-84 ellipsoid
WGS84_A = 6_378_137.0
WGS84_F = 1 / 298.257223563
WGS84_B = WGS84_A * (1 - WGS84_F)


# ---------------------------------------------------------------------------
# WGS-84 ↔ ECEF
# ---------------------------------------------------------------------------

def to_ecef(lat_deg: float, lon_deg: float) -> tuple[float, float, float]:
    lat = math.radians(lat_deg)
    lon = math.radians(lon_deg)
    e2  = 1 - (WGS84_B / WGS84_A) ** 2
    N   = WGS84_A / math.sqrt(1 - e2 * math.sin(lat) ** 2)
    x   = N * math.cos(lat) * math.cos(lon)
    y   = N * math.cos(lat) * math.sin(lon)
    z   = N * (1 - e2) * math.sin(lat)
    return x, y, z


def from_ecef(x: float, y: float, z: float) -> tuple[float, float]:
    e2  = 1 - (WGS84_B / WGS84_A) ** 2
    ep2 = (WGS84_A / WGS84_B) ** 2 - 1
    lon = math.atan2(y, x)
    p   = math.hypot(x, y)
    theta = math.atan2(z * WGS84_A, p * WGS84_B)
    lat = math.atan2(
        z + ep2 * WGS84_B * math.sin(theta) ** 3,
        p -  e2 * WGS84_A * math.cos(theta) ** 3,
    )
    N   = WGS84_A / math.sqrt(1 - e2 * math.sin(lat) ** 2)
    lat = math.atan2(z + e2 * N * math.sin(lat), p)
    return math.degrees(lat), math.degrees(lon)


# ---------------------------------------------------------------------------
# Vincenty distance (survey-grade, WGS-84 ellipsoidal)
# ---------------------------------------------------------------------------

def vincenty(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    L  = math.radians(lon2 - lon1)
    f, a, b = WGS84_F, WGS84_A, WGS84_B
    U1 = math.atan((1 - f) * math.tan(phi1))
    U2 = math.atan((1 - f) * math.tan(phi2))
    sinU1, cosU1 = math.sin(U1), math.cos(U1)
    sinU2, cosU2 = math.sin(U2), math.cos(U2)
    lam, lam_prev = L, None
    cos2SM = sinSig = cosSig = sigma = sinAlpha = cos2Alpha = 0.0
    for _ in range(300):
        sinLam, cosLam = math.sin(lam), math.cos(lam)
        sinSig  = math.hypot(cosU2 * sinLam, cosU1 * sinU2 - sinU1 * cosU2 * cosLam)
        if sinSig == 0:
            return 0.0
        cosSig  = sinU1 * sinU2 + cosU1 * cosU2 * cosLam
        sigma   = math.atan2(sinSig, cosSig)
        sinAlpha  = cosU1 * cosU2 * sinLam / sinSig
        cos2Alpha = 1 - sinAlpha ** 2
        cos2SM    = cosSig - 2 * sinU1 * sinU2 / cos2Alpha if cos2Alpha else 0.0
        C  = f / 16 * cos2Alpha * (4 + f * (4 - 3 * cos2Alpha))
        lam_prev = lam
        lam = L + (1 - C) * f * sinAlpha * (
            sigma + C * sinSig * (cos2SM + C * cosSig * (-1 + 2 * cos2SM ** 2))
        )
        if abs(lam - lam_prev) < 1e-12:
            break
    u2  = cos2Alpha * (a**2 - b**2) / b**2
    A_  = 1 + u2/16384 * (4096 + u2*(-768 + u2*(320 - 175*u2)))
    B_  = u2/1024     * (256  + u2*(-128 + u2*(74  - 47 *u2)))
    dS  = B_*sinSig*(cos2SM + B_/4*(cosSig*(-1+2*cos2SM**2)
          - B_/6*cos2SM*(-3+4*sinSig**2)*(-3+4*cos2SM**2)))
    return b * A_ * (sigma - dS)


# ---------------------------------------------------------------------------
# Catmull-Rom spline in ECEF space
# ---------------------------------------------------------------------------

def _catmull_rom_point(p0, p1, p2, p3, t: float):
    """Evaluate one Catmull-Rom segment at parameter t ∈ [0,1]."""
    t2, t3 = t*t, t*t*t
    result = []
    for i in range(3):
        v = (
            0.5 * ((-p0[i] + 3*p1[i] - 3*p2[i] + p3[i]) * t3
                  + (2*p0[i] - 5*p1[i] + 4*p2[i] -   p3[i]) * t2
                  + (-p0[i]              + p2[i]            ) * t
                  + 2*p1[i])
        )
        result.append(v)
    return tuple(result)


def build_spline_points(ecef_pts: list[tuple], interval: float) -> list[tuple]:
    """
    Walk a Catmull-Rom spline through `ecef_pts` and collect 3-D points
    every `interval` metres (measured along the curve).

    For N control points we have N-1 spline segments (indices 1..N-2 are
    interior; phantom endpoints are replicated for the first and last segments).
    """
    n = len(ecef_pts)
    if n < 2:
        return list(ecef_pts)

    # Replicate endpoints so all segments have four control points
    pts = [ecef_pts[0]] + ecef_pts + [ecef_pts[-1]]
    # Now pts[1] … pts[n] are the original points; segments are
    #   (pts[i], pts[i+1], pts[i+2], pts[i+3])  for i in 0..n-2

    result     = [ecef_pts[0]]
    carry_dist = 0.0

    for seg_idx in range(n - 1):
        p0, p1, p2, p3 = pts[seg_idx], pts[seg_idx+1], pts[seg_idx+2], pts[seg_idx+3]

        # Estimate segment length by sampling at ~1 cm steps
        seg_len = _catmull_rom_arc_length(p0, p1, p2, p3)
        if seg_len < 1e-9:
            continue

        dist_to_first = interval - carry_dist
        if dist_to_first > seg_len:
            carry_dist += seg_len
            continue

        # Walk along the spline segment placing samples every `interval` m
        d = dist_to_first
        while d <= seg_len + 1e-10:
            t   = _arc_length_to_t(p0, p1, p2, p3, seg_len, d)
            pt  = _catmull_rom_point(p0, p1, p2, p3, t)
            result.append(pt)
            d  += interval

        carry_dist = seg_len - (d - interval)

    return result


def _catmull_rom_arc_length(p0, p1, p2, p3, n_samples: int = 200) -> float:
    """Approximate arc length of a Catmull-Rom segment by summing chord lengths."""
    total = 0.0
    prev  = _catmull_rom_point(p0, p1, p2, p3, 0.0)
    for i in range(1, n_samples + 1):
        curr  = _catmull_rom_point(p0, p1, p2, p3, i / n_samples)
        dx, dy, dz = curr[0]-prev[0], curr[1]-prev[1], curr[2]-prev[2]
        total += math.sqrt(dx*dx + dy*dy + dz*dz)
        prev   = curr
    return total


def _arc_length_to_t(p0, p1, p2, p3, seg_len: float, target_dist: float,
                     n_samples: int = 200) -> float:
    """
    Binary-search + precomputed cumulative table to find parameter t
    at `target_dist` metres along the segment.
    """
    # Build cumulative arc-length table
    cum   = [0.0]
    prev  = _catmull_rom_point(p0, p1, p2, p3, 0.0)
    for i in range(1, n_samples + 1):
        t_i   = i / n_samples
        curr  = _catmull_rom_point(p0, p1, p2, p3, t_i)
        dx, dy, dz = curr[0]-prev[0], curr[1]-prev[1], curr[2]-prev[2]
        cum.append(cum[-1] + math.sqrt(dx*dx + dy*dy + dz*dz))
        prev  = curr

    # Clamp
    target_dist = max(0.0, min(target_dist, cum[-1]))

    # Binary search
    lo, hi = 0, n_samples
    while lo < hi - 1:
        mid = (lo + hi) // 2
        if cum[mid] < target_dist:
            lo = mid
        else:
            hi = mid

    # Linear interpolation between table entries
    span = cum[hi] - cum[lo]
    if span < 1e-12:
        return hi / n_samples
    frac = (target_dist - cum[lo]) / span
    return (lo + frac) / n_samples


# ---------------------------------------------------------------------------
# OSRM route fetching
# ---------------------------------------------------------------------------

def fetch_route(start: tuple[float, float],
                end:   tuple[float, float]) -> list[tuple[float, float]]:
    coord_str = f"{start[1]},{start[0]};{end[1]},{end[0]}"
    url       = f"{OSRM_BASE_URL}/{coord_str}"
    params    = {"overview": "full", "geometries": "geojson", "steps": "false"}

    print("\nCalling OSRM API …")
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    if data.get("code") != "Ok":
        raise RuntimeError(f"OSRM error: {data.get('message', 'unknown')}")

    raw       = data["routes"][0]["geometry"]["coordinates"]
    route_pts = [(lat, lon) for lon, lat in raw]
    dist_m    = data["routes"][0]["distance"]
    print(f"Route found  – {len(route_pts)} shape-points, "
          f"{dist_m:.3f} m ({dist_m/1000:.4f} km) by road.")
    return route_pts


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def interpolate_route(route_pts: list[tuple[float, float]],
                      interval:  float = INTERVAL_METERS
                      ) -> list[tuple[float, float]]:
    """
    1. Convert all OSRM shape-points to ECEF.
    2. Fit a Catmull-Rom spline through them (curves are followed in 3-D).
    3. Sample the spline every `interval` metres.
    4. Convert results back to geodetic lat/lon.
    """
    if len(route_pts) < 2:
        raise ValueError("Need at least 2 route points.")

    print("Building Catmull-Rom spline through route geometry …")
    ecef_pts    = [to_ecef(lat, lon) for lat, lon in route_pts]
    spline_ecef = build_spline_points(ecef_pts, interval)

    print(f"Converting {len(spline_ecef):,} spline points back to lat/lon …")
    return [from_ecef(x, y, z) for x, y, z in spline_ecef]


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def verify_spacing(points: list[tuple[float, float]], interval: float) -> None:
    if len(points) < 2:
        return
    dists = [vincenty(points[i][0], points[i][1],
                      points[i+1][0], points[i+1][1])
             for i in range(len(points) - 1)]
    mean  = sum(dists) / len(dists)
    sigma = math.sqrt(sum((d - interval)**2 for d in dists) / len(dists))
    print(f"\n── Spacing verification (target {interval*100:.0f} cm) ──────────────")
    print(f"   Min  : {min(dists)*100:.4f} cm")
    print(f"   Max  : {max(dists)*100:.4f} cm")
    print(f"   Mean : {mean*100:.4f} cm")
    print(f"   σ    : {sigma*1000:.4f} mm")
    print("────────────────────────────────────────────────────────────")


# ---------------------------------------------------------------------------
# I/O helpers
# ---------------------------------------------------------------------------

def parse_coordinate(prompt: str) -> tuple[float, float]:
    while True:
        raw = input(prompt).strip()
        try:
            parts = [p.strip() for p in raw.split(",")]
            if len(parts) != 2:
                raise ValueError
            return float(parts[0]), float(parts[1])
        except ValueError:
            print("  ⚠  Format: latitude, longitude  (e.g. 12.9716, 77.5946)")


def save_to_csv(points: list[tuple[float, float]],
                filename: str = "interpolated_route.csv") -> None:
    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["index", "latitude", "longitude"])
        for idx, (lat, lon) in enumerate(points):
            writer.writerow([idx, f"{lat:.10f}", f"{lon:.10f}"])
    print(f"Saved {len(points):,} points → {filename}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("  Route Interpolator  –  50 cm waypoints via OSRM")
    print("  (Catmull-Rom spline + ECEF + Vincenty — curve-following)")
    print("=" * 60)
    print("Enter coordinates as  latitude, longitude  (decimal degrees)\n")

    start = parse_coordinate("Start coordinate: ")
    end   = parse_coordinate("End   coordinate: ")

    try:
        route_pts    = fetch_route(start, end)
        interpolated = interpolate_route(route_pts, INTERVAL_METERS)
    except requests.exceptions.ConnectionError:
        sys.exit("\n✗  Cannot reach OSRM. Check your internet connection.")
    except requests.exceptions.HTTPError as e:
        sys.exit(f"\n✗  HTTP error: {e}")
    except RuntimeError as e:
        sys.exit(f"\n✗  {e}")

    print(f"\nInterpolated {len(interpolated):,} points "
          f"spaced {INTERVAL_METERS*100:.0f} cm apart (curves followed).\n")

    preview = min(20, len(interpolated))
    print(f"{'Index':>6}  {'Latitude':>16}  {'Longitude':>16}")
    print("-" * 46)
    for i in range(preview):
        lat, lon = interpolated[i]
        print(f"{i:>6}  {lat:>16.10f}  {lon:>16.10f}")
    if len(interpolated) > preview:
        print(f"  … {len(interpolated) - preview:,} more points …")

    verify_spacing(interpolated, INTERVAL_METERS)
    save_to_csv(interpolated)


if __name__ == "__main__":
    main()
>>>>>>> e9323a13843326f1fdfd7bb4801c81967b0c2b9e
