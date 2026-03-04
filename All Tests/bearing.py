<<<<<<< HEAD
"""
============================================================
  visualize_route.py
  Per-point Bearing & Deviation visual representation
  Input CSV: index, latitude, longitude

  Requirements:  pip install pandas matplotlib numpy
  Usage:         python visualize_route.py
============================================================
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.collections import LineCollection
from matplotlib.patches import FancyArrowPatch
import matplotlib.colors as mcolors
import matplotlib.cm as cm
import warnings
warnings.filterwarnings("ignore")

CSV_FILE = "route.csv"
DPI      = 130
BG       = "#0d1117"
PANEL    = "#161b22"
GRID_C   = "#21262d"
WHITE    = "#e6edf3"
ACCENT   = "#58a6ff"


# ═══════════════════════════════════════════════════════════
# MATH HELPERS
# ═══════════════════════════════════════════════════════════
def haversine_m(lat1, lon1, lat2, lon2):
    R = 6_371_000
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    a = (np.sin(np.radians(lat2-lat1)/2)**2
         + np.cos(phi1)*np.cos(phi2)*np.sin(np.radians(lon2-lon1)/2)**2)
    return 2 * R * np.arcsin(np.sqrt(a))

def compute_bearing(lat1, lon1, lat2, lon2):
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dlam = np.radians(lon2 - lon1)
    x = np.sin(dlam) * np.cos(phi2)
    y = np.cos(phi1)*np.sin(phi2) - np.sin(phi1)*np.cos(phi2)*np.cos(dlam)
    return np.degrees(np.arctan2(x, y)) % 360

def angle_diff(b2, b1):
    return (b2 - b1 + 180) % 360 - 180


# ═══════════════════════════════════════════════════════════
# LOAD & COMPUTE PER-POINT VALUES
# ═══════════════════════════════════════════════════════════
def load_data(path):
    df = pd.read_csv(path)
    df.columns = df.columns.str.strip()
    print(f"  Columns found : {list(df.columns)}")

    # Use from_lat/from_lon as the point coordinates
    # bearing_deg and deviation_deg are already in the CSV
    df = df.rename(columns={
        "from_lat":     "lat",
        "from_lon":     "lon",
        "bearing_deg":  "bearing",
        "deviation_deg":"deviation",
        "distance_m":   "dist_m",
    }).reset_index(drop=True)

    df["cum_dist"] = df["dist_m"].cumsum()
    df["point_id"] = df.index

    n = len(df)
    print(f"  ✔ {n} points loaded | Total distance: {df['cum_dist'].iloc[-1]:.1f} m")
    return df


# ═══════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════
def style(ax, title, xlabel="", ylabel=""):
    ax.set_facecolor(PANEL)
    ax.set_title(title, color=WHITE, fontsize=11, fontweight="bold", pad=8)
    ax.set_xlabel(xlabel, color=WHITE, fontsize=9)
    ax.set_ylabel(ylabel, color=WHITE, fontsize=9)
    ax.tick_params(colors=WHITE, labelsize=8)
    for sp in ax.spines.values():
        sp.set_edgecolor("#30363d")
    ax.grid(color=GRID_C, linestyle="--", linewidth=0.5)

def colorbar(fig, mappable, ax, label):
    cb = fig.colorbar(mappable, ax=ax, pad=0.01, fraction=0.035)
    cb.set_label(label, color=WHITE, fontsize=8)
    cb.ax.yaxis.set_tick_params(color=WHITE, labelsize=7)
    plt.setp(cb.ax.yaxis.get_ticklabels(), color=WHITE)
    return cb


# ═══════════════════════════════════════════════════════════
# FIGURE 1 — Map: each point coloured by BEARING
# ═══════════════════════════════════════════════════════════
def fig1_map_bearing(df):
    fig, ax = plt.subplots(figsize=(9, 7), dpi=DPI)
    fig.patch.set_facecolor(BG)

    lons, lats = df["lon"].values, df["lat"].values
    bear = df["bearing"].values

    # Grey route line underneath
    ax.plot(lons, lats, color="#30363d", linewidth=1.2, zorder=1)

    # Per-point scatter coloured by bearing
    norm = mcolors.Normalize(0, 360)
    sc   = ax.scatter(lons, lats, c=bear, cmap="hsv", norm=norm,
                      s=30, zorder=3, edgecolors="none")

    # Direction arrows every N points
    step = max(1, len(df) // 30)
    for i in range(1, len(df), step):
        angle_rad = np.radians(90 - bear[i])       # convert N-clockwise → math
        dx = np.cos(angle_rad) * 0.00003
        dy = np.sin(angle_rad) * 0.00003
        ax.annotate("", xy=(lons[i]+dx, lats[i]+dy), xytext=(lons[i], lats[i]),
                    arrowprops=dict(arrowstyle="->", color="white",
                                   lw=0.8, mutation_scale=8),
                    zorder=4)

    # Start / End
    ax.scatter(lons[0],  lats[0],  s=120, color="#3fb950", zorder=6,
               edgecolors="white", linewidths=0.8, label="Start")
    ax.scatter(lons[-1], lats[-1], s=120, marker="^", color="#f85149", zorder=6,
               edgecolors="white", linewidths=0.8, label="End")

    colorbar(fig, sc, ax, "Bearing (°)")
    ax.set_aspect("equal")
    style(ax, "Per-Point Bearing on Route Map", "Longitude", "Latitude")
    ax.legend(facecolor=PANEL, edgecolor="none", labelcolor=WHITE, fontsize=8,
              loc="best")
    fig.tight_layout()
    plt.savefig("fig1_map_bearing.png", dpi=DPI, bbox_inches="tight",
                facecolor=BG)
    plt.close()
    print("  ✔ fig1_map_bearing.png")


# ═══════════════════════════════════════════════════════════
# FIGURE 2 — Map: each point coloured by DEVIATION
# ═══════════════════════════════════════════════════════════
def fig2_map_deviation(df):
    fig, ax = plt.subplots(figsize=(9, 7), dpi=DPI)
    fig.patch.set_facecolor(BG)

    lons, lats = df["lon"].values, df["lat"].values
    dev  = df["deviation"].values
    vmax = max(abs(dev.min()), abs(dev.max()), 1)

    ax.plot(lons, lats, color="#30363d", linewidth=1.2, zorder=1)

    norm = mcolors.TwoSlopeNorm(vmin=-vmax, vcenter=0, vmax=vmax)
    sc   = ax.scatter(lons, lats, c=dev, cmap="RdYlGn_r", norm=norm,
                      s=35, zorder=3, edgecolors="none")

    # Annotate the biggest deviations
    top_idx = np.argsort(np.abs(dev))[-8:]
    for i in top_idx:
        if abs(dev[i]) > 0.5:
            ax.annotate(f"{dev[i]:.1f}°",
                        xy=(lons[i], lats[i]),
                        xytext=(6, 6), textcoords="offset points",
                        color="white", fontsize=6.5,
                        bbox=dict(boxstyle="round,pad=0.2",
                                  fc="#1f2937", ec="none", alpha=0.8))

    ax.scatter(lons[0],  lats[0],  s=120, color="#3fb950", zorder=6,
               edgecolors="white", linewidths=0.8, label="Start")
    ax.scatter(lons[-1], lats[-1], s=120, marker="^", color="#f85149", zorder=6,
               edgecolors="white", linewidths=0.8, label="End")

    colorbar(fig, sc, ax, "Deviation (°)  red=left  green=right")
    ax.set_aspect("equal")
    style(ax, "Per-Point Deviation on Route Map  (annotated = largest turns)",
          "Longitude", "Latitude")
    ax.legend(facecolor=PANEL, edgecolor="none", labelcolor=WHITE, fontsize=8)
    fig.tight_layout()
    plt.savefig("fig2_map_deviation.png", dpi=DPI, bbox_inches="tight",
                facecolor=BG)
    plt.close()
    print("  ✔ fig2_map_deviation.png")


# ═══════════════════════════════════════════════════════════
# FIGURE 3 — Per-Point Bearing bar chart (stem plot style)
# ═══════════════════════════════════════════════════════════
def fig3_bearing_per_point(df):
    fig, ax = plt.subplots(figsize=(14, 4), dpi=DPI)
    fig.patch.set_facecolor(BG)

    ids  = df["point_id"].values
    bear = df["bearing"].values

    norm = mcolors.Normalize(0, 360)
    cmap = cm.get_cmap("hsv")

    for i in ids:
        ax.vlines(i, 0, bear[i], color=cmap(norm(bear[i])),
                  linewidth=0.9, alpha=0.85)
    ax.scatter(ids, bear, c=bear, cmap="hsv", norm=norm,
               s=12, zorder=3, edgecolors="none")

    sm = cm.ScalarMappable(cmap="hsv", norm=norm)
    sm.set_array([])
    colorbar(fig, sm, ax, "Bearing (°)")

    style(ax, "Bearing Angle — Every Point",
          "Point Index", "Bearing (°)")
    ax.set_ylim(0, 380)
    ax.set_xlim(ids[0]-1, ids[-1]+1)
    fig.tight_layout()
    plt.savefig("fig3_bearing_per_point.png", dpi=DPI, bbox_inches="tight",
                facecolor=BG)
    plt.close()
    print("  ✔ fig3_bearing_per_point.png")


# ═══════════════════════════════════════════════════════════
# FIGURE 4 — Per-Point Deviation bar chart (above/below zero)
# ═══════════════════════════════════════════════════════════
def fig4_deviation_per_point(df):
    fig, ax = plt.subplots(figsize=(14, 4), dpi=DPI)
    fig.patch.set_facecolor(BG)

    ids = df["point_id"].values
    dev = df["deviation"].values

    colors = ["#3fb950" if d >= 0 else "#f85149" for d in dev]
    ax.bar(ids, dev, color=colors, width=0.85, alpha=0.9)
    ax.axhline(0, color=WHITE, linewidth=0.8, linestyle="--")

    # Mark the largest absolute deviations
    top = np.argsort(np.abs(dev))[-6:]
    for i in top:
        if abs(dev[i]) > 0.2:
            ax.text(ids[i], dev[i] + np.sign(dev[i])*0.3,
                    f"{dev[i]:.1f}°", ha="center", va="bottom",
                    color=WHITE, fontsize=6.5, fontweight="bold")

    style(ax, "Deviation Angle — Every Point  (green=right turn  red=left turn)",
          "Point Index", "Deviation (°)")
    ax.set_xlim(ids[0]-1, ids[-1]+1)
    fig.tight_layout()
    plt.savefig("fig4_deviation_per_point.png", dpi=DPI, bbox_inches="tight",
                facecolor=BG)
    plt.close()
    print("  ✔ fig4_deviation_per_point.png")


# ═══════════════════════════════════════════════════════════
# FIGURE 5 — Combined 4-panel dashboard
# ═══════════════════════════════════════════════════════════
def fig5_dashboard(df):
    fig = plt.figure(figsize=(16, 10), dpi=DPI)
    fig.patch.set_facecolor(BG)
    gs  = gridspec.GridSpec(2, 2, figure=fig, hspace=0.38, wspace=0.28)

    lons, lats = df["lon"].values, df["lat"].values
    bear = df["bearing"].values
    dev  = df["deviation"].values
    ids  = df["point_id"].values
    cum  = df["cum_dist"].values

    # ── Panel A: Map bearing ────────────────────────────────
    ax_a = fig.add_subplot(gs[0, 0])
    ax_a.plot(lons, lats, color="#30363d", linewidth=1, zorder=1)
    norm_b = mcolors.Normalize(0, 360)
    sc_b   = ax_a.scatter(lons, lats, c=bear, cmap="hsv", norm=norm_b,
                          s=20, zorder=3, edgecolors="none")
    ax_a.scatter(lons[0], lats[0], s=80, color="#3fb950", zorder=5,
                 edgecolors="white", linewidths=0.6)
    ax_a.scatter(lons[-1], lats[-1], s=80, marker="^", color="#f85149",
                 zorder=5, edgecolors="white", linewidths=0.6)
    ax_a.set_aspect("equal")
    style(ax_a, "A  Bearing per Point (map)", "Lon", "Lat")
    cb_a = fig.colorbar(sc_b, ax=ax_a, pad=0.01, fraction=0.04)
    cb_a.set_label("°", color=WHITE, fontsize=7)
    cb_a.ax.yaxis.set_tick_params(color=WHITE, labelsize=6)
    plt.setp(cb_a.ax.yaxis.get_ticklabels(), color=WHITE)

    # ── Panel B: Map deviation ──────────────────────────────
    ax_b = fig.add_subplot(gs[0, 1])
    ax_b.plot(lons, lats, color="#30363d", linewidth=1, zorder=1)
    vmax = max(abs(dev.min()), abs(dev.max()), 1)
    norm_d = mcolors.TwoSlopeNorm(vmin=-vmax, vcenter=0, vmax=vmax)
    sc_d   = ax_b.scatter(lons, lats, c=dev, cmap="RdYlGn_r", norm=norm_d,
                          s=20, zorder=3, edgecolors="none")
    ax_b.scatter(lons[0], lats[0], s=80, color="#3fb950", zorder=5,
                 edgecolors="white", linewidths=0.6)
    ax_b.scatter(lons[-1], lats[-1], s=80, marker="^", color="#f85149",
                 zorder=5, edgecolors="white", linewidths=0.6)
    ax_b.set_aspect("equal")
    style(ax_b, "B  Deviation per Point (map)", "Lon", "Lat")
    cb_b = fig.colorbar(sc_d, ax=ax_b, pad=0.01, fraction=0.04)
    cb_b.set_label("°", color=WHITE, fontsize=7)
    cb_b.ax.yaxis.set_tick_params(color=WHITE, labelsize=6)
    plt.setp(cb_b.ax.yaxis.get_ticklabels(), color=WHITE)

    # ── Panel C: Bearing vs Point ───────────────────────────
    ax_c = fig.add_subplot(gs[1, 0])
    cmap_h = cm.get_cmap("hsv")
    for i in ids:
        ax_c.vlines(i, 0, bear[i], color=cmap_h(norm_b(bear[i])),
                    linewidth=0.7, alpha=0.8)
    ax_c.scatter(ids, bear, c=bear, cmap="hsv", norm=norm_b,
                 s=8, zorder=3, edgecolors="none")
    style(ax_c, "C  Bearing Angle — Every Point",
          "Point Index", "Bearing (°)")
    ax_c.set_ylim(0, 380)
    ax_c.set_xlim(ids[0]-1, ids[-1]+1)

    # ── Panel D: Deviation vs Point ─────────────────────────
    ax_d = fig.add_subplot(gs[1, 1])
    bar_colors = ["#3fb950" if d >= 0 else "#f85149" for d in dev]
    ax_d.bar(ids, dev, color=bar_colors, width=0.85, alpha=0.9)
    ax_d.axhline(0, color=WHITE, linewidth=0.8, linestyle="--")
    style(ax_d, "D  Deviation Angle — Every Point",
          "Point Index", "Deviation (°)")
    ax_d.set_xlim(ids[0]-1, ids[-1]+1)

    fig.suptitle("Route Analysis — Per-Point Bearing & Deviation",
                 color=WHITE, fontsize=15, fontweight="bold", y=1.01)
    plt.savefig("fig5_dashboard.png", dpi=DPI, bbox_inches="tight",
                facecolor=BG)
    plt.close()
    print("  ✔ fig5_dashboard.png")


# ═══════════════════════════════════════════════════════════
# FIGURE 6 — Compass Rose per point (polar scatter)
# ═══════════════════════════════════════════════════════════
def fig6_compass(df):
    fig = plt.figure(figsize=(12, 5), dpi=DPI)
    fig.patch.set_facecolor(BG)
    gs = gridspec.GridSpec(1, 2, figure=fig, wspace=0.35)

    bear = df["bearing"].values
    dev  = df["deviation"].values
    ids  = df["point_id"].values

    # ── Left: Bearing polar scatter ─────────────────────────
    ax1 = fig.add_subplot(gs[0], polar=True)
    ax1.set_facecolor("#161b22")
    norm_b = mcolors.Normalize(0, 360)
    sc1 = ax1.scatter(np.radians(bear), np.ones(len(bear)),
                      c=bear, cmap="hsv", norm=norm_b,
                      s=18, alpha=0.8, edgecolors="none")
    ax1.set_theta_zero_location("N")
    ax1.set_theta_direction(-1)
    ax1.set_ylim(0, 1.4)
    ax1.set_yticks([])
    ax1.set_title("Bearing Rose\n(each dot = one point)",
                  color=WHITE, fontsize=10, fontweight="bold", pad=14)
    ax1.tick_params(colors=WHITE, labelsize=8)
    ax1.set_facecolor(PANEL)
    for lbl in ax1.get_xticklabels():
        lbl.set_color(WHITE)
    cb1 = fig.colorbar(sc1, ax=ax1, pad=0.1, fraction=0.04,
                       orientation="vertical")
    cb1.set_label("Bearing (°)", color=WHITE, fontsize=8)
    cb1.ax.yaxis.set_tick_params(color=WHITE, labelsize=7)
    plt.setp(cb1.ax.yaxis.get_ticklabels(), color=WHITE)

    # ── Right: Deviation polar scatter ──────────────────────
    ax2 = fig.add_subplot(gs[1], polar=True)
    ax2.set_facecolor(PANEL)
    vmax = max(abs(dev).max(), 1)
    norm_d = mcolors.TwoSlopeNorm(vmin=-vmax, vcenter=0, vmax=vmax)
    # Use cumulative distance as radius for spacing
    r = df["cum_dist"].values / df["cum_dist"].values.max()
    sc2 = ax2.scatter(np.radians(dev), r + 0.1,
                      c=dev, cmap="RdYlGn_r", norm=norm_d,
                      s=18, alpha=0.85, edgecolors="none")
    ax2.set_theta_zero_location("N")
    ax2.set_theta_direction(-1)
    ax2.set_yticks([])
    ax2.set_title("Deviation Polar Plot\n(angle=deviation  radius=distance)",
                  color=WHITE, fontsize=10, fontweight="bold", pad=14)
    for lbl in ax2.get_xticklabels():
        lbl.set_color(WHITE)
    ax2.tick_params(colors=WHITE, labelsize=8)
    cb2 = fig.colorbar(sc2, ax=ax2, pad=0.1, fraction=0.04,
                       orientation="vertical")
    cb2.set_label("Deviation (°)", color=WHITE, fontsize=8)
    cb2.ax.yaxis.set_tick_params(color=WHITE, labelsize=7)
    plt.setp(cb2.ax.yaxis.get_ticklabels(), color=WHITE)

    fig.suptitle("Compass Views — Per-Point Bearing & Deviation",
                 color=WHITE, fontsize=13, fontweight="bold")
    plt.savefig("fig6_compass.png", dpi=DPI, bbox_inches="tight",
                facecolor=BG)
    plt.close()
    print("  ✔ fig6_compass.png")


# ═══════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════
if __name__ == "__main__":
    print(f"\n📂 Loading {CSV_FILE} …")
    df = load_data(CSV_FILE)

    print("\n📊 Generating per-point figures …")
    fig1_map_bearing(df)
    fig2_map_deviation(df)
    fig3_bearing_per_point(df)
    fig4_deviation_per_point(df)
    fig5_dashboard(df)
    fig6_compass(df)

    print("\n✅  All 6 figures saved.")
    print("   fig1_map_bearing.png    — map coloured by bearing + direction arrows")
    print("   fig2_map_deviation.png  — map coloured by deviation + labels on turns")
    print("   fig3_bearing_per_point.png — stem chart, one bar per point")
    print("   fig4_deviation_per_point.png — bar chart per point (green/red)")
    print("   fig5_dashboard.png      — 4-panel summary dashboard")
    print("   fig6_compass.png        — polar/compass view of both metrics")
=======
"""
============================================================
  visualize_route.py
  Per-point Bearing & Deviation visual representation
  Input CSV: index, latitude, longitude

  Requirements:  pip install pandas matplotlib numpy
  Usage:         python visualize_route.py
============================================================
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.collections import LineCollection
from matplotlib.patches import FancyArrowPatch
import matplotlib.colors as mcolors
import matplotlib.cm as cm
import warnings
warnings.filterwarnings("ignore")

CSV_FILE = "route.csv"
DPI      = 130
BG       = "#0d1117"
PANEL    = "#161b22"
GRID_C   = "#21262d"
WHITE    = "#e6edf3"
ACCENT   = "#58a6ff"


# ═══════════════════════════════════════════════════════════
# MATH HELPERS
# ═══════════════════════════════════════════════════════════
def haversine_m(lat1, lon1, lat2, lon2):
    R = 6_371_000
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    a = (np.sin(np.radians(lat2-lat1)/2)**2
         + np.cos(phi1)*np.cos(phi2)*np.sin(np.radians(lon2-lon1)/2)**2)
    return 2 * R * np.arcsin(np.sqrt(a))

def compute_bearing(lat1, lon1, lat2, lon2):
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dlam = np.radians(lon2 - lon1)
    x = np.sin(dlam) * np.cos(phi2)
    y = np.cos(phi1)*np.sin(phi2) - np.sin(phi1)*np.cos(phi2)*np.cos(dlam)
    return np.degrees(np.arctan2(x, y)) % 360

def angle_diff(b2, b1):
    return (b2 - b1 + 180) % 360 - 180


# ═══════════════════════════════════════════════════════════
# LOAD & COMPUTE PER-POINT VALUES
# ═══════════════════════════════════════════════════════════
def load_data(path):
    df = pd.read_csv(path)
    df.columns = df.columns.str.strip()
    print(f"  Columns found : {list(df.columns)}")

    # Use from_lat/from_lon as the point coordinates
    # bearing_deg and deviation_deg are already in the CSV
    df = df.rename(columns={
        "from_lat":     "lat",
        "from_lon":     "lon",
        "bearing_deg":  "bearing",
        "deviation_deg":"deviation",
        "distance_m":   "dist_m",
    }).reset_index(drop=True)

    df["cum_dist"] = df["dist_m"].cumsum()
    df["point_id"] = df.index

    n = len(df)
    print(f"  ✔ {n} points loaded | Total distance: {df['cum_dist'].iloc[-1]:.1f} m")
    return df


# ═══════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════
def style(ax, title, xlabel="", ylabel=""):
    ax.set_facecolor(PANEL)
    ax.set_title(title, color=WHITE, fontsize=11, fontweight="bold", pad=8)
    ax.set_xlabel(xlabel, color=WHITE, fontsize=9)
    ax.set_ylabel(ylabel, color=WHITE, fontsize=9)
    ax.tick_params(colors=WHITE, labelsize=8)
    for sp in ax.spines.values():
        sp.set_edgecolor("#30363d")
    ax.grid(color=GRID_C, linestyle="--", linewidth=0.5)

def colorbar(fig, mappable, ax, label):
    cb = fig.colorbar(mappable, ax=ax, pad=0.01, fraction=0.035)
    cb.set_label(label, color=WHITE, fontsize=8)
    cb.ax.yaxis.set_tick_params(color=WHITE, labelsize=7)
    plt.setp(cb.ax.yaxis.get_ticklabels(), color=WHITE)
    return cb


# ═══════════════════════════════════════════════════════════
# FIGURE 1 — Map: each point coloured by BEARING
# ═══════════════════════════════════════════════════════════
def fig1_map_bearing(df):
    fig, ax = plt.subplots(figsize=(9, 7), dpi=DPI)
    fig.patch.set_facecolor(BG)

    lons, lats = df["lon"].values, df["lat"].values
    bear = df["bearing"].values

    # Grey route line underneath
    ax.plot(lons, lats, color="#30363d", linewidth=1.2, zorder=1)

    # Per-point scatter coloured by bearing
    norm = mcolors.Normalize(0, 360)
    sc   = ax.scatter(lons, lats, c=bear, cmap="hsv", norm=norm,
                      s=30, zorder=3, edgecolors="none")

    # Direction arrows every N points
    step = max(1, len(df) // 30)
    for i in range(1, len(df), step):
        angle_rad = np.radians(90 - bear[i])       # convert N-clockwise → math
        dx = np.cos(angle_rad) * 0.00003
        dy = np.sin(angle_rad) * 0.00003
        ax.annotate("", xy=(lons[i]+dx, lats[i]+dy), xytext=(lons[i], lats[i]),
                    arrowprops=dict(arrowstyle="->", color="white",
                                   lw=0.8, mutation_scale=8),
                    zorder=4)

    # Start / End
    ax.scatter(lons[0],  lats[0],  s=120, color="#3fb950", zorder=6,
               edgecolors="white", linewidths=0.8, label="Start")
    ax.scatter(lons[-1], lats[-1], s=120, marker="^", color="#f85149", zorder=6,
               edgecolors="white", linewidths=0.8, label="End")

    colorbar(fig, sc, ax, "Bearing (°)")
    ax.set_aspect("equal")
    style(ax, "Per-Point Bearing on Route Map", "Longitude", "Latitude")
    ax.legend(facecolor=PANEL, edgecolor="none", labelcolor=WHITE, fontsize=8,
              loc="best")
    fig.tight_layout()
    plt.savefig("fig1_map_bearing.png", dpi=DPI, bbox_inches="tight",
                facecolor=BG)
    plt.close()
    print("  ✔ fig1_map_bearing.png")


# ═══════════════════════════════════════════════════════════
# FIGURE 2 — Map: each point coloured by DEVIATION
# ═══════════════════════════════════════════════════════════
def fig2_map_deviation(df):
    fig, ax = plt.subplots(figsize=(9, 7), dpi=DPI)
    fig.patch.set_facecolor(BG)

    lons, lats = df["lon"].values, df["lat"].values
    dev  = df["deviation"].values
    vmax = max(abs(dev.min()), abs(dev.max()), 1)

    ax.plot(lons, lats, color="#30363d", linewidth=1.2, zorder=1)

    norm = mcolors.TwoSlopeNorm(vmin=-vmax, vcenter=0, vmax=vmax)
    sc   = ax.scatter(lons, lats, c=dev, cmap="RdYlGn_r", norm=norm,
                      s=35, zorder=3, edgecolors="none")

    # Annotate the biggest deviations
    top_idx = np.argsort(np.abs(dev))[-8:]
    for i in top_idx:
        if abs(dev[i]) > 0.5:
            ax.annotate(f"{dev[i]:.1f}°",
                        xy=(lons[i], lats[i]),
                        xytext=(6, 6), textcoords="offset points",
                        color="white", fontsize=6.5,
                        bbox=dict(boxstyle="round,pad=0.2",
                                  fc="#1f2937", ec="none", alpha=0.8))

    ax.scatter(lons[0],  lats[0],  s=120, color="#3fb950", zorder=6,
               edgecolors="white", linewidths=0.8, label="Start")
    ax.scatter(lons[-1], lats[-1], s=120, marker="^", color="#f85149", zorder=6,
               edgecolors="white", linewidths=0.8, label="End")

    colorbar(fig, sc, ax, "Deviation (°)  red=left  green=right")
    ax.set_aspect("equal")
    style(ax, "Per-Point Deviation on Route Map  (annotated = largest turns)",
          "Longitude", "Latitude")
    ax.legend(facecolor=PANEL, edgecolor="none", labelcolor=WHITE, fontsize=8)
    fig.tight_layout()
    plt.savefig("fig2_map_deviation.png", dpi=DPI, bbox_inches="tight",
                facecolor=BG)
    plt.close()
    print("  ✔ fig2_map_deviation.png")


# ═══════════════════════════════════════════════════════════
# FIGURE 3 — Per-Point Bearing bar chart (stem plot style)
# ═══════════════════════════════════════════════════════════
def fig3_bearing_per_point(df):
    fig, ax = plt.subplots(figsize=(14, 4), dpi=DPI)
    fig.patch.set_facecolor(BG)

    ids  = df["point_id"].values
    bear = df["bearing"].values

    norm = mcolors.Normalize(0, 360)
    cmap = cm.get_cmap("hsv")

    for i in ids:
        ax.vlines(i, 0, bear[i], color=cmap(norm(bear[i])),
                  linewidth=0.9, alpha=0.85)
    ax.scatter(ids, bear, c=bear, cmap="hsv", norm=norm,
               s=12, zorder=3, edgecolors="none")

    sm = cm.ScalarMappable(cmap="hsv", norm=norm)
    sm.set_array([])
    colorbar(fig, sm, ax, "Bearing (°)")

    style(ax, "Bearing Angle — Every Point",
          "Point Index", "Bearing (°)")
    ax.set_ylim(0, 380)
    ax.set_xlim(ids[0]-1, ids[-1]+1)
    fig.tight_layout()
    plt.savefig("fig3_bearing_per_point.png", dpi=DPI, bbox_inches="tight",
                facecolor=BG)
    plt.close()
    print("  ✔ fig3_bearing_per_point.png")


# ═══════════════════════════════════════════════════════════
# FIGURE 4 — Per-Point Deviation bar chart (above/below zero)
# ═══════════════════════════════════════════════════════════
def fig4_deviation_per_point(df):
    fig, ax = plt.subplots(figsize=(14, 4), dpi=DPI)
    fig.patch.set_facecolor(BG)

    ids = df["point_id"].values
    dev = df["deviation"].values

    colors = ["#3fb950" if d >= 0 else "#f85149" for d in dev]
    ax.bar(ids, dev, color=colors, width=0.85, alpha=0.9)
    ax.axhline(0, color=WHITE, linewidth=0.8, linestyle="--")

    # Mark the largest absolute deviations
    top = np.argsort(np.abs(dev))[-6:]
    for i in top:
        if abs(dev[i]) > 0.2:
            ax.text(ids[i], dev[i] + np.sign(dev[i])*0.3,
                    f"{dev[i]:.1f}°", ha="center", va="bottom",
                    color=WHITE, fontsize=6.5, fontweight="bold")

    style(ax, "Deviation Angle — Every Point  (green=right turn  red=left turn)",
          "Point Index", "Deviation (°)")
    ax.set_xlim(ids[0]-1, ids[-1]+1)
    fig.tight_layout()
    plt.savefig("fig4_deviation_per_point.png", dpi=DPI, bbox_inches="tight",
                facecolor=BG)
    plt.close()
    print("  ✔ fig4_deviation_per_point.png")


# ═══════════════════════════════════════════════════════════
# FIGURE 5 — Combined 4-panel dashboard
# ═══════════════════════════════════════════════════════════
def fig5_dashboard(df):
    fig = plt.figure(figsize=(16, 10), dpi=DPI)
    fig.patch.set_facecolor(BG)
    gs  = gridspec.GridSpec(2, 2, figure=fig, hspace=0.38, wspace=0.28)

    lons, lats = df["lon"].values, df["lat"].values
    bear = df["bearing"].values
    dev  = df["deviation"].values
    ids  = df["point_id"].values
    cum  = df["cum_dist"].values

    # ── Panel A: Map bearing ────────────────────────────────
    ax_a = fig.add_subplot(gs[0, 0])
    ax_a.plot(lons, lats, color="#30363d", linewidth=1, zorder=1)
    norm_b = mcolors.Normalize(0, 360)
    sc_b   = ax_a.scatter(lons, lats, c=bear, cmap="hsv", norm=norm_b,
                          s=20, zorder=3, edgecolors="none")
    ax_a.scatter(lons[0], lats[0], s=80, color="#3fb950", zorder=5,
                 edgecolors="white", linewidths=0.6)
    ax_a.scatter(lons[-1], lats[-1], s=80, marker="^", color="#f85149",
                 zorder=5, edgecolors="white", linewidths=0.6)
    ax_a.set_aspect("equal")
    style(ax_a, "A  Bearing per Point (map)", "Lon", "Lat")
    cb_a = fig.colorbar(sc_b, ax=ax_a, pad=0.01, fraction=0.04)
    cb_a.set_label("°", color=WHITE, fontsize=7)
    cb_a.ax.yaxis.set_tick_params(color=WHITE, labelsize=6)
    plt.setp(cb_a.ax.yaxis.get_ticklabels(), color=WHITE)

    # ── Panel B: Map deviation ──────────────────────────────
    ax_b = fig.add_subplot(gs[0, 1])
    ax_b.plot(lons, lats, color="#30363d", linewidth=1, zorder=1)
    vmax = max(abs(dev.min()), abs(dev.max()), 1)
    norm_d = mcolors.TwoSlopeNorm(vmin=-vmax, vcenter=0, vmax=vmax)
    sc_d   = ax_b.scatter(lons, lats, c=dev, cmap="RdYlGn_r", norm=norm_d,
                          s=20, zorder=3, edgecolors="none")
    ax_b.scatter(lons[0], lats[0], s=80, color="#3fb950", zorder=5,
                 edgecolors="white", linewidths=0.6)
    ax_b.scatter(lons[-1], lats[-1], s=80, marker="^", color="#f85149",
                 zorder=5, edgecolors="white", linewidths=0.6)
    ax_b.set_aspect("equal")
    style(ax_b, "B  Deviation per Point (map)", "Lon", "Lat")
    cb_b = fig.colorbar(sc_d, ax=ax_b, pad=0.01, fraction=0.04)
    cb_b.set_label("°", color=WHITE, fontsize=7)
    cb_b.ax.yaxis.set_tick_params(color=WHITE, labelsize=6)
    plt.setp(cb_b.ax.yaxis.get_ticklabels(), color=WHITE)

    # ── Panel C: Bearing vs Point ───────────────────────────
    ax_c = fig.add_subplot(gs[1, 0])
    cmap_h = cm.get_cmap("hsv")
    for i in ids:
        ax_c.vlines(i, 0, bear[i], color=cmap_h(norm_b(bear[i])),
                    linewidth=0.7, alpha=0.8)
    ax_c.scatter(ids, bear, c=bear, cmap="hsv", norm=norm_b,
                 s=8, zorder=3, edgecolors="none")
    style(ax_c, "C  Bearing Angle — Every Point",
          "Point Index", "Bearing (°)")
    ax_c.set_ylim(0, 380)
    ax_c.set_xlim(ids[0]-1, ids[-1]+1)

    # ── Panel D: Deviation vs Point ─────────────────────────
    ax_d = fig.add_subplot(gs[1, 1])
    bar_colors = ["#3fb950" if d >= 0 else "#f85149" for d in dev]
    ax_d.bar(ids, dev, color=bar_colors, width=0.85, alpha=0.9)
    ax_d.axhline(0, color=WHITE, linewidth=0.8, linestyle="--")
    style(ax_d, "D  Deviation Angle — Every Point",
          "Point Index", "Deviation (°)")
    ax_d.set_xlim(ids[0]-1, ids[-1]+1)

    fig.suptitle("Route Analysis — Per-Point Bearing & Deviation",
                 color=WHITE, fontsize=15, fontweight="bold", y=1.01)
    plt.savefig("fig5_dashboard.png", dpi=DPI, bbox_inches="tight",
                facecolor=BG)
    plt.close()
    print("  ✔ fig5_dashboard.png")


# ═══════════════════════════════════════════════════════════
# FIGURE 6 — Compass Rose per point (polar scatter)
# ═══════════════════════════════════════════════════════════
def fig6_compass(df):
    fig = plt.figure(figsize=(12, 5), dpi=DPI)
    fig.patch.set_facecolor(BG)
    gs = gridspec.GridSpec(1, 2, figure=fig, wspace=0.35)

    bear = df["bearing"].values
    dev  = df["deviation"].values
    ids  = df["point_id"].values

    # ── Left: Bearing polar scatter ─────────────────────────
    ax1 = fig.add_subplot(gs[0], polar=True)
    ax1.set_facecolor("#161b22")
    norm_b = mcolors.Normalize(0, 360)
    sc1 = ax1.scatter(np.radians(bear), np.ones(len(bear)),
                      c=bear, cmap="hsv", norm=norm_b,
                      s=18, alpha=0.8, edgecolors="none")
    ax1.set_theta_zero_location("N")
    ax1.set_theta_direction(-1)
    ax1.set_ylim(0, 1.4)
    ax1.set_yticks([])
    ax1.set_title("Bearing Rose\n(each dot = one point)",
                  color=WHITE, fontsize=10, fontweight="bold", pad=14)
    ax1.tick_params(colors=WHITE, labelsize=8)
    ax1.set_facecolor(PANEL)
    for lbl in ax1.get_xticklabels():
        lbl.set_color(WHITE)
    cb1 = fig.colorbar(sc1, ax=ax1, pad=0.1, fraction=0.04,
                       orientation="vertical")
    cb1.set_label("Bearing (°)", color=WHITE, fontsize=8)
    cb1.ax.yaxis.set_tick_params(color=WHITE, labelsize=7)
    plt.setp(cb1.ax.yaxis.get_ticklabels(), color=WHITE)

    # ── Right: Deviation polar scatter ──────────────────────
    ax2 = fig.add_subplot(gs[1], polar=True)
    ax2.set_facecolor(PANEL)
    vmax = max(abs(dev).max(), 1)
    norm_d = mcolors.TwoSlopeNorm(vmin=-vmax, vcenter=0, vmax=vmax)
    # Use cumulative distance as radius for spacing
    r = df["cum_dist"].values / df["cum_dist"].values.max()
    sc2 = ax2.scatter(np.radians(dev), r + 0.1,
                      c=dev, cmap="RdYlGn_r", norm=norm_d,
                      s=18, alpha=0.85, edgecolors="none")
    ax2.set_theta_zero_location("N")
    ax2.set_theta_direction(-1)
    ax2.set_yticks([])
    ax2.set_title("Deviation Polar Plot\n(angle=deviation  radius=distance)",
                  color=WHITE, fontsize=10, fontweight="bold", pad=14)
    for lbl in ax2.get_xticklabels():
        lbl.set_color(WHITE)
    ax2.tick_params(colors=WHITE, labelsize=8)
    cb2 = fig.colorbar(sc2, ax=ax2, pad=0.1, fraction=0.04,
                       orientation="vertical")
    cb2.set_label("Deviation (°)", color=WHITE, fontsize=8)
    cb2.ax.yaxis.set_tick_params(color=WHITE, labelsize=7)
    plt.setp(cb2.ax.yaxis.get_ticklabels(), color=WHITE)

    fig.suptitle("Compass Views — Per-Point Bearing & Deviation",
                 color=WHITE, fontsize=13, fontweight="bold")
    plt.savefig("fig6_compass.png", dpi=DPI, bbox_inches="tight",
                facecolor=BG)
    plt.close()
    print("  ✔ fig6_compass.png")


# ═══════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════
if __name__ == "__main__":
    print(f"\n📂 Loading {CSV_FILE} …")
    df = load_data(CSV_FILE)

    print("\n📊 Generating per-point figures …")
    fig1_map_bearing(df)
    fig2_map_deviation(df)
    fig3_bearing_per_point(df)
    fig4_deviation_per_point(df)
    fig5_dashboard(df)
    fig6_compass(df)

    print("\n✅  All 6 figures saved.")
    print("   fig1_map_bearing.png    — map coloured by bearing + direction arrows")
    print("   fig2_map_deviation.png  — map coloured by deviation + labels on turns")
    print("   fig3_bearing_per_point.png — stem chart, one bar per point")
    print("   fig4_deviation_per_point.png — bar chart per point (green/red)")
    print("   fig5_dashboard.png      — 4-panel summary dashboard")
    print("   fig6_compass.png        — polar/compass view of both metrics")
>>>>>>> e9323a13843326f1fdfd7bb4801c81967b0c2b9e
    plt.show()