"""
Vehicle Navigation Simulation — Dead Reckoning
===============================================
Rules:
  • Deviation within ±10° → IGNORED (vehicle holds current heading)
  • Deviation outside ±10° → APPLIED (vehicle turns)
  • Position is computed purely from (distance_m + bearing_deg), NOT from CSV lat/lon
  • CSV lat/lon is used ONLY as the reference "actual GPS path" for comparison

Outputs:
  1. nav_map.html   — Interactive Leaflet map (Google Maps-style overlay)
                      showing simulated path vs actual GPS path, animated vehicle
  2. Matplotlib window — Bearing profile, deviation profile, position error

Usage:
    python nav_simulation.py                         # expects route.csv
    python nav_simulation.py --csv my_route.csv
"""

import argparse, json, math, os, sys, webbrowser
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec

# ── Args ─────────────────────────────────────────────────────────────────────
parser = argparse.ArgumentParser()
parser.add_argument("--csv", default="route.csv")
args = parser.parse_args()

# ── Load ──────────────────────────────────────────────────────────────────────
try:
    df = pd.read_csv(args.csv)
except FileNotFoundError:
    print(f"[INFO] '{args.csv}' not found – using embedded demo data.")
    n = 60
    base_lat, base_lon = 12.24338, 75.23294
    bearings = [97.4 + 5*math.sin(i/5) for i in range(n)]
    devs     = [0.0] + [bearings[i]-bearings[i-1] for i in range(1, n)]
    rows = []
    lat, lon = base_lat, base_lon
    for i in range(n):
        b = math.radians(bearings[i])
        d = 1.5
        R = 6371000
        lat2 = math.degrees(math.asin(
            math.sin(math.radians(lat))*math.cos(d/R) +
            math.cos(math.radians(lat))*math.sin(d/R)*math.cos(b)))
        lon2 = lon + math.degrees(math.atan2(
            math.sin(b)*math.sin(d/R)*math.cos(math.radians(lat)),
            math.cos(d/R)-math.sin(math.radians(lat))*math.sin(math.radians(lat2))))
        rows.append(dict(segment=i,from_index=i,to_index=i+1,
                         from_lat=lat,from_lon=lon,to_lat=lat2,to_lon=lon2,
                         distance_m=d,bearing_deg=bearings[i],deviation_deg=devs[i]))
        lat, lon = lat2, lon2
    df = pd.DataFrame(rows)

# ── Constants ─────────────────────────────────────────────────────────────────
R_EARTH       = 6371000.0   # metres
DEV_THRESHOLD = 10.0        # degrees – ignore deviations within this band

# ── Geodesic helpers ──────────────────────────────────────────────────────────
def destination(lat_deg, lon_deg, bearing_deg, dist_m):
    """Return (lat2, lon2) after travelling dist_m on bearing from (lat,lon)."""
    lat1 = math.radians(lat_deg)
    lon1 = math.radians(lon_deg)
    b    = math.radians(bearing_deg)
    d    = dist_m / R_EARTH
    lat2 = math.asin(math.sin(lat1)*math.cos(d) +
                     math.cos(lat1)*math.sin(d)*math.cos(b))
    lon2 = lon1 + math.atan2(math.sin(b)*math.sin(d)*math.cos(lat1),
                              math.cos(d) - math.sin(lat1)*math.sin(lat2))
    return math.degrees(lat2), math.degrees(lon2)

def haversine(lat1, lon1, lat2, lon2):
    """Great-circle distance in metres."""
    R = R_EARTH
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + \
        math.cos(math.radians(lat1))*math.cos(math.radians(lat2))*math.sin(dlon/2)**2
    return R * 2 * math.asin(math.sqrt(a))

# ── Dead reckoning ────────────────────────────────────────────────────────────
sim_lats  = []
sim_lons  = []
sim_brgs  = []   # effective bearing used each segment
eff_devs  = []   # effective deviation (0 if within threshold)
errors_m  = []   # position error vs GPS

cur_lat = df["from_lat"].iloc[0]
cur_lon = df["from_lon"].iloc[0]
cur_brg = df["bearing_deg"].iloc[0]  # initial heading

sim_lats.append(cur_lat)
sim_lons.append(cur_lon)

for i, row in df.iterrows():
    dev = row["deviation_deg"]

    # Apply turn only if deviation exceeds threshold
    if abs(dev) > DEV_THRESHOLD:
        cur_brg += dev          # relative turn applied to current heading
        eff_dev  = dev
    else:
        eff_dev  = 0.0          # ignored

    # Keep bearing in [0, 360)
    cur_brg = cur_brg % 360

    sim_brgs.append(cur_brg)
    eff_devs.append(eff_dev)

    # Move dead reckoning
    next_lat, next_lon = destination(cur_lat, cur_lon, cur_brg, row["distance_m"])

    # Error vs actual GPS "to" point
    err = haversine(next_lat, next_lon, row["to_lat"], row["to_lon"])
    errors_m.append(err)

    cur_lat, cur_lon = next_lat, next_lon
    sim_lats.append(cur_lat)
    sim_lons.append(cur_lon)

# Actual GPS path
gps_lats = list(df["from_lat"]) + [df["to_lat"].iloc[-1]]
gps_lons = list(df["from_lon"]) + [df["to_lon"].iloc[-1]]

# Cumulative distances
cum_dist = np.concatenate([[0], df["distance_m"].cumsum().values])
total_dist = cum_dist[-1]
n_seg = len(df)

# ── Statistics ────────────────────────────────────────────────────────────────
print("=" * 58)
print("  Navigation Simulation — Dead Reckoning Summary")
print("=" * 58)
print(f"  Segments         : {n_seg}")
print(f"  Total distance   : {total_dist:.3f} m")
print(f"  Deviation ignored: |dev| ≤ {DEV_THRESHOLD}°")
ignored = sum(1 for d in df["deviation_deg"] if abs(d) <= DEV_THRESHOLD)
applied = n_seg - ignored
print(f"  Segments ignored : {ignored}  ({100*ignored/n_seg:.1f}%)")
print(f"  Turns applied    : {applied}  ({100*applied/n_seg:.1f}%)")
print(f"  Final pos. error : {errors_m[-1]:.4f} m")
print(f"  Max pos. error   : {max(errors_m):.4f} m")
print(f"  Mean pos. error  : {sum(errors_m)/len(errors_m):.4f} m")
print("=" * 58)

# ── Export JSON for HTML viewer ───────────────────────────────────────────────
map_data = {
    "simPath": [[lat, lon] for lat, lon in zip(sim_lats, sim_lons)],
    "gpsPath": [[lat, lon] for lat, lon in zip(gps_lats, gps_lons)],
    "segments": [
        {
            "seg":      int(row["segment"]),
            "dist_m":   float(row["distance_m"]),
            "bearing":  float(sim_brgs[i]),
            "raw_dev":  float(row["deviation_deg"]),
            "eff_dev":  float(eff_devs[i]),
            "ignored":  bool(abs(row["deviation_deg"]) <= DEV_THRESHOLD),
            "error_m":  float(errors_m[i]),
            "cum_dist": float(cum_dist[i]),
        }
        for i, (_, row) in enumerate(df.iterrows())
    ],
    "totalDist": float(total_dist),
    "devThreshold": DEV_THRESHOLD,
    "stats": {
        "nSeg":      n_seg,
        "ignored":   ignored,
        "applied":   applied,
        "meanErr":   float(sum(errors_m)/len(errors_m)),
        "maxErr":    float(max(errors_m)),
        "finalErr":  float(errors_m[-1]),
    }
}

out_dir = os.path.dirname(os.path.abspath(__file__))

# ── Inject data directly into HTML (avoids file:// CORS issues with fetch) ───
html_template_path = os.path.join(out_dir, "nav_map.html")
html_out_path      = os.path.join(out_dir, "nav_map_out.html")

if not os.path.exists(html_template_path):
    print(f"[WARN] nav_map.html not found at {html_template_path}")
else:
    with open(html_template_path, "r", encoding="utf-8") as f:
        html = f.read()

    data_blob = json.dumps(map_data)
    inject = f"<script>\nwindow.NAV_DATA = {data_blob};\n</script>"
    html = html.replace("</head>", inject + "\n</head>", 1)

    with open(html_out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\n  Map HTML  → {html_out_path}")

# ── Matplotlib Analysis Window ────────────────────────────────────────────────
segs = np.arange(n_seg)

BG   = "#0F1923"
PAN  = "#162032"
GRID = "#1E3045"
TXT  = "#CFD8E3"
C1   = "#00C9FF"   # bearing
C2   = "#FF6B6B"   # deviation / turn
C3   = "#A8FF78"   # ignored
C4   = "#FFD700"   # error
C5   = "#FF9F43"   # cum dist

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": PAN,
    "axes.edgecolor": GRID, "axes.labelcolor": TXT,
    "xtick.color": TXT, "ytick.color": TXT,
    "text.color": TXT, "grid.color": GRID,
    "grid.linestyle": "--", "grid.alpha": 0.4,
    "font.family": "monospace",
})

fig, axes = plt.subplots(2, 2, figsize=(14, 8))
fig.patch.set_facecolor(BG)
fig.suptitle("Dead-Reckoning Analysis  ·  ±10° Deviation Threshold",
             fontsize=13, color=TXT, fontweight="bold", y=0.98)

# 1. Effective bearing used
ax = axes[0, 0]
ax.plot(segs, sim_brgs, color=C1, lw=1.8, label="Effective bearing")
ax.plot(segs, df["bearing_deg"], color=TXT, lw=0.8, ls="--", alpha=0.5,
        label="CSV bearing")
ax.fill_between(segs, sim_brgs, df["bearing_deg"], alpha=0.12, color=C1)
ax.set_title("Bearing (° true north)", fontsize=10)
ax.set_xlabel("Segment"); ax.set_ylabel("Degrees")
ax.legend(fontsize=8, facecolor=PAN, edgecolor=GRID)
ax.grid(True)

# 2. Deviation: ignored vs applied
ax = axes[0, 1]
applied_mask  = np.array([abs(d) > DEV_THRESHOLD for d in df["deviation_deg"]])
ignored_mask  = ~applied_mask
raw_devs = df["deviation_deg"].values
ax.bar(segs[ignored_mask], raw_devs[ignored_mask],
       color=C3, alpha=0.7, label="Ignored (|dev| ≤ 10°)", width=0.6)
ax.bar(segs[applied_mask], raw_devs[applied_mask],
       color=C2, alpha=0.9, label="Applied (|dev| > 10°)",  width=0.6)
ax.axhline(+DEV_THRESHOLD, color=C4, lw=1, ls="--", alpha=0.7)
ax.axhline(-DEV_THRESHOLD, color=C4, lw=1, ls="--", alpha=0.7)
ax.axhline(0, color=TXT, lw=0.7)
ax.set_title("Deviation per Segment", fontsize=10)
ax.set_xlabel("Segment"); ax.set_ylabel("Degrees")
ax.legend(fontsize=8, facecolor=PAN, edgecolor=GRID)
ax.grid(True)

# 3. Position error vs GPS
ax = axes[1, 0]
ax.plot(segs, errors_m, color=C4, lw=1.8)
ax.fill_between(segs, errors_m, alpha=0.2, color=C4)
ax.set_title("Position Error vs GPS (metres)", fontsize=10)
ax.set_xlabel("Segment"); ax.set_ylabel("Error (m)")
ax.grid(True)
mean_err = sum(errors_m)/len(errors_m)
ax.axhline(mean_err, color=C2, lw=1, ls="--",
           label=f"Mean {mean_err:.4f} m")
ax.legend(fontsize=8, facecolor=PAN, edgecolor=GRID)

# 4. Cumulative distance
ax = axes[1, 1]
ax.plot(segs, cum_dist[:-1], color=C5, lw=1.8)
ax.fill_between(segs, cum_dist[:-1], alpha=0.2, color=C5)
ax.set_title("Cumulative Distance Travelled (m)", fontsize=10)
ax.set_xlabel("Segment"); ax.set_ylabel("Metres")
ax.grid(True)

plt.tight_layout(rect=[0, 0, 1, 0.96])
png_path = os.path.join(out_dir, "nav_analysis.png")
plt.savefig(png_path, dpi=150, bbox_inches="tight", facecolor=BG)
print(f"  Analysis chart → {png_path}")

# Open the generated HTML map
if os.path.exists(html_out_path):
    print(f"  Opening map   → {html_out_path}\n")
    webbrowser.open(f"file://{html_out_path}")

plt.show()