<<<<<<< HEAD
import csv
import math
import os
import sys

# ── Haversine distance (meters) ──────────────────────────────────────────────
def haversine(lat1, lon1, lat2, lon2):
    R = 6_371_000  # Earth radius in metres
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

# ── Bearing from point A → B (degrees, 0° = North, clockwise) ───────────────
def bearing(lat1, lon1, lat2, lon2):
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlam = math.radians(lon2 - lon1)
    x = math.sin(dlam) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlam)
    return (math.degrees(math.atan2(x, y)) + 360) % 360

# ── Angular difference between two bearings (signed, -180 to +180) ──────────
def deviation(b1, b2):
    diff = (b2 - b1 + 180) % 360 - 180
    return diff

# ── Read CSV ─────────────────────────────────────────────────────────────────
def read_csv(path):
    points = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            points.append((int(row["index"]), float(row["latitude"]), float(row["longitude"])))
    return points

# ── Export results to CSV ─────────────────────────────────────────────────────
def export_csv(results, output_path):
    fieldnames = ["segment", "from_index", "to_index",
                  "from_lat", "from_lon", "to_lat", "to_lon",
                  "distance_m", "bearing_deg", "deviation_deg"]
    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    print(f"\nResults exported to: {output_path}")

# ── Main ─────────────────────────────────────────────────────────────────────
def main():
    if len(sys.argv) > 1:
        csv_path = sys.argv[1]
    else:
        csv_path = "C://Users//nayan//Desktop//HolyTrails//Navigation//route.csv"

    if not os.path.exists(csv_path):
        print(f"Error: File '{csv_path}' not found. Please check the path and try again.")
        sys.exit(1)

    points = read_csv(csv_path)
    if len(points) < 2:
        print("Need at least two points.")
        return

    header = f"{'Seg':>4}  {'From':>5} -> {'To':<5}  {'Distance(m)':>12}  {'Bearing(deg)':>12}  {'Deviation(deg)':>14}"
    print(header)
    print("-" * len(header))

    prev_bearing = None
    results = []

    for i in range(len(points) - 1):
        idx0, lat0, lon0 = points[i]
        idx1, lat1, lon1 = points[i + 1]

        dist = haversine(lat0, lon0, lat1, lon1)
        brng = bearing(lat0, lon0, lat1, lon1)
        dev  = deviation(prev_bearing, brng) if prev_bearing is not None else 0.0

        print(f"{i:>4}  {idx0:>5} -> {idx1:<5}  {dist:>12.4f}  {brng:>12.4f}  {dev:>+14.4f}")

        results.append({
            "segment":       i,
            "from_index":    idx0,
            "to_index":      idx1,
            "from_lat":      lat0,
            "from_lon":      lon0,
            "to_lat":        lat1,
            "to_lon":        lon1,
            "distance_m":    round(dist, 6),
            "bearing_deg":   round(brng, 6),
            "deviation_deg": round(dev, 6),
        })

        prev_bearing = brng

    # Summary
    total_dist = sum(r["distance_m"] for r in results)
    print("-" * len(header))
    print(f"\nTotal points   : {len(points)}")
    print(f"Total segments : {len(points) - 1}")
    print(f"Total distance : {total_dist:.4f} m  ({total_dist/1000:.4f} km)")

    # Export
    base = os.path.splitext(csv_path)[0]
    output_path = base + "_results.csv"
    export_csv(results, output_path)

if __name__ == "__main__":
=======
import csv
import math
import os
import sys

# ── Haversine distance (meters) ──────────────────────────────────────────────
def haversine(lat1, lon1, lat2, lon2):
    R = 6_371_000  # Earth radius in metres
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

# ── Bearing from point A → B (degrees, 0° = North, clockwise) ───────────────
def bearing(lat1, lon1, lat2, lon2):
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlam = math.radians(lon2 - lon1)
    x = math.sin(dlam) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlam)
    return (math.degrees(math.atan2(x, y)) + 360) % 360

# ── Angular difference between two bearings (signed, -180 to +180) ──────────
def deviation(b1, b2):
    diff = (b2 - b1 + 180) % 360 - 180
    return diff

# ── Read CSV ─────────────────────────────────────────────────────────────────
def read_csv(path):
    points = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            points.append((int(row["index"]), float(row["latitude"]), float(row["longitude"])))
    return points

# ── Export results to CSV ─────────────────────────────────────────────────────
def export_csv(results, output_path):
    fieldnames = ["segment", "from_index", "to_index",
                  "from_lat", "from_lon", "to_lat", "to_lon",
                  "distance_m", "bearing_deg", "deviation_deg"]
    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    print(f"\nResults exported to: {output_path}")

# ── Main ─────────────────────────────────────────────────────────────────────
def main():
    if len(sys.argv) > 1:
        csv_path = sys.argv[1]
    else:
        csv_path = "C://Users//nayan//Desktop//HolyTrails//Navigation//route.csv"

    if not os.path.exists(csv_path):
        print(f"Error: File '{csv_path}' not found. Please check the path and try again.")
        sys.exit(1)

    points = read_csv(csv_path)
    if len(points) < 2:
        print("Need at least two points.")
        return

    header = f"{'Seg':>4}  {'From':>5} -> {'To':<5}  {'Distance(m)':>12}  {'Bearing(deg)':>12}  {'Deviation(deg)':>14}"
    print(header)
    print("-" * len(header))

    prev_bearing = None
    results = []

    for i in range(len(points) - 1):
        idx0, lat0, lon0 = points[i]
        idx1, lat1, lon1 = points[i + 1]

        dist = haversine(lat0, lon0, lat1, lon1)
        brng = bearing(lat0, lon0, lat1, lon1)
        dev  = deviation(prev_bearing, brng) if prev_bearing is not None else 0.0

        print(f"{i:>4}  {idx0:>5} -> {idx1:<5}  {dist:>12.4f}  {brng:>12.4f}  {dev:>+14.4f}")

        results.append({
            "segment":       i,
            "from_index":    idx0,
            "to_index":      idx1,
            "from_lat":      lat0,
            "from_lon":      lon0,
            "to_lat":        lat1,
            "to_lon":        lon1,
            "distance_m":    round(dist, 6),
            "bearing_deg":   round(brng, 6),
            "deviation_deg": round(dev, 6),
        })

        prev_bearing = brng

    # Summary
    total_dist = sum(r["distance_m"] for r in results)
    print("-" * len(header))
    print(f"\nTotal points   : {len(points)}")
    print(f"Total segments : {len(points) - 1}")
    print(f"Total distance : {total_dist:.4f} m  ({total_dist/1000:.4f} km)")

    # Export
    base = os.path.splitext(csv_path)[0]
    output_path = base + "_results.csv"
    export_csv(results, output_path)

if __name__ == "__main__":
>>>>>>> e9323a13843326f1fdfd7bb4801c81967b0c2b9e
    main()