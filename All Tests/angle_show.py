<<<<<<< HEAD
"""
============================================================
  bearing_visualizer.py

  Enter a START and END coordinate.
  The script computes the bearing & deviation from North
  and produces a clear visual representation.

  Requirements:  pip install matplotlib numpy
  Usage:         python bearing_visualizer.py
============================================================
"""

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.patches import FancyArrowPatch, Circle, FancyArrow
import matplotlib.patheffects as pe

# ── Colours ───────────────────────────────────────────────
BG      = "#0d1117"
PANEL   = "#161b22"
BORDER  = "#30363d"
WHITE   = "#e6edf3"
MUTED   = "#8b949e"
GREEN   = "#3fb950"
RED     = "#f85149"
BLUE    = "#58a6ff"
YELLOW  = "#e3b341"


# ═══════════════════════════════════════════════════════════
# MATHS
# ═══════════════════════════════════════════════════════════
def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlam = np.radians(lon2 - lon1)
    a = np.sin(dphi/2)**2 + np.cos(phi1)*np.cos(phi2)*np.sin(dlam/2)**2
    return 2 * R * np.arcsin(np.sqrt(a))

def forward_bearing(lat1, lon1, lat2, lon2):
    """Bearing in degrees clockwise from North [0, 360)."""
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dlam = np.radians(lon2 - lon1)
    x = np.sin(dlam) * np.cos(phi2)
    y = np.cos(phi1)*np.sin(phi2) - np.sin(phi1)*np.cos(phi2)*np.cos(dlam)
    return np.degrees(np.arctan2(x, y)) % 360

def back_bearing(bearing):
    """Reverse bearing (return direction)."""
    return (bearing + 180) % 360

def deviation_from_north(bearing):
    """Signed deviation from North. Positive = East, Negative = West."""
    dev = bearing if bearing <= 180 else bearing - 360
    return dev

def cardinal(bearing):
    dirs = ["N","NNE","NE","ENE","E","ESE","SE","SSE",
            "S","SSW","SW","WSW","W","WNW","NW","NNW"]
    return dirs[round(bearing / 22.5) % 16]


# ═══════════════════════════════════════════════════════════
# INPUT
# ═══════════════════════════════════════════════════════════
def get_input():
    print("\n" + "═"*50)
    print("  BEARING & DEVIATION CALCULATOR")
    print("═"*50)
    print("  Enter coordinates as decimal degrees.")
    print("  Example:  12.24338  75.23294\n")

    while True:
        try:
            raw = input("  START  (lat lon): ").strip().split()
            lat1, lon1 = float(raw[0]), float(raw[1])
            raw = input("  END    (lat lon): ").strip().split()
            lat2, lon2 = float(raw[0]), float(raw[1])
            break
        except (ValueError, IndexError):
            print("  ✗  Invalid input. Enter two numbers separated by a space.\n")

    bearing  = forward_bearing(lat1, lon1, lat2, lon2)
    back_b   = back_bearing(bearing)
    dev      = deviation_from_north(bearing)
    dist_km  = haversine_km(lat1, lon1, lat2, lon2)
    card     = cardinal(bearing)

    print(f"\n  ┌─ RESULTS {'─'*38}┐")
    print(f"  │  Distance       : {dist_km:.4f} km  ({dist_km*1000:.1f} m)")
    print(f"  │  Forward bearing: {bearing:.4f}°  ({card})")
    print(f"  │  Back bearing   : {back_b:.4f}°  ({cardinal(back_b)})")
    print(f"  │  Deviation (N)  : {dev:+.4f}°  ({'East' if dev>=0 else 'West'} of North)")
    print(f"  └{'─'*49}┘\n")

    return lat1, lon1, lat2, lon2, bearing, back_b, dev, dist_km, card


# ═══════════════════════════════════════════════════════════
# DRAW COMPASS
# ═══════════════════════════════════════════════════════════
def draw_compass(ax, bearing, dev, card):
    ax.set_facecolor(PANEL)
    ax.set_xlim(-1.5, 1.5)
    ax.set_ylim(-1.5, 1.5)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Compass View", color=WHITE, fontsize=11,
                 fontweight="bold", pad=8)

    # Outer ring
    for r, alpha in [(1.35, 0.15), (1.25, 0.25)]:
        ax.add_patch(Circle((0,0), r, fill=False, edgecolor=BLUE,
                            linewidth=1.2, alpha=alpha))

    # Tick marks
    for deg in range(0, 360, 10):
        rad = np.radians(90 - deg)
        r0  = 1.20 if deg % 90 == 0 else (1.22 if deg % 30 == 0 else 1.24)
        ax.plot([r0*np.cos(rad), 1.27*np.cos(rad)],
                [r0*np.sin(rad), 1.27*np.sin(rad)],
                color=MUTED, linewidth=0.6 if deg % 30 else 1.2)

    # Cardinal labels
    for label, deg in [("N",0),("E",90),("S",180),("W",270)]:
        rad = np.radians(90 - deg)
        color = RED if label == "N" else WHITE
        ax.text(1.42*np.cos(rad), 1.42*np.sin(rad), label,
                ha="center", va="center", color=color,
                fontsize=12, fontweight="bold")

    # North indicator (thin red line)
    ax.annotate("", xy=(0, 1.15), xytext=(0, 0),
                arrowprops=dict(arrowstyle="-|>", color=RED,
                                lw=1.2, mutation_scale=10))

    # Bearing arrow (main, blue)
    bear_rad = np.radians(90 - bearing)
    ax.annotate("",
                xy=(0.95*np.cos(bear_rad), 0.95*np.sin(bear_rad)),
                xytext=(0, 0),
                arrowprops=dict(arrowstyle="-|>", color=BLUE,
                                lw=3, mutation_scale=18))

    # Dashed deviation arc
    if abs(dev) > 0.5:
        angles = np.linspace(np.radians(90), np.radians(90 - bearing),
                             120 if bearing <= 180 else -120)
        angles = np.linspace(np.radians(90), np.radians(90 - bearing), 120)
        arc_r = 0.55
        ax.plot(arc_r*np.cos(angles), arc_r*np.sin(angles),
                color=YELLOW, linewidth=1.8, linestyle="--", alpha=0.9)

    # Centre dot
    ax.add_patch(Circle((0,0), 0.04, color=WHITE, zorder=5))

    # Bearing label on arrow tip
    tip_x = 1.05 * np.cos(bear_rad)
    tip_y = 1.05 * np.sin(bear_rad)
    ax.text(tip_x * 1.1, tip_y * 1.1,
            f"{bearing:.1f}°\n({card})",
            ha="center", va="center", color=BLUE,
            fontsize=9, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.3", fc=PANEL, ec=BLUE,
                      alpha=0.9, linewidth=1))


# ═══════════════════════════════════════════════════════════
# DRAW DEVIATION BAR
# ═══════════════════════════════════════════════════════════
def draw_deviation_bar(ax, dev):
    ax.set_facecolor(PANEL)
    ax.set_xlim(-185, 185)
    ax.set_ylim(-0.6, 1.5)
    ax.set_aspect("auto")
    ax.axis("off")
    ax.set_title("Deviation from North", color=WHITE, fontsize=11,
                 fontweight="bold", pad=8)

    # Background bar
    ax.barh(0, 360, left=-180, height=0.35,
            color=BORDER, align="center", zorder=1)

    # Filled deviation
    color = GREEN if dev >= 0 else RED
    ax.barh(0, dev, height=0.35, color=color,
            alpha=0.85, align="center", zorder=2)

    # Centre line (North)
    ax.axvline(0, color=WHITE, linewidth=1.5, linestyle="-", zorder=3)

    # Tick marks every 45°
    for t in range(-180, 181, 45):
        ax.axvline(t, color=MUTED, linewidth=0.5, alpha=0.5)
        ax.text(t, -0.45, f"{t}°", ha="center", va="top",
                color=MUTED, fontsize=7)

    # Deviation label
    side = "East of North" if dev >= 0 else "West of North"
    ax.text(dev, 0.28, f"  {dev:+.2f}°  ({side})",
            ha="left" if dev >= 0 else "right",
            va="bottom", color=color,
            fontsize=10, fontweight="bold")

    # Labels
    ax.text(-180, 0.9, "W  ←  North  →  E",
            ha="left", va="center", color=MUTED, fontsize=8)


# ═══════════════════════════════════════════════════════════
# DRAW MAP
# ═══════════════════════════════════════════════════════════
def draw_map(ax, lat1, lon1, lat2, lon2, bearing):
    ax.set_facecolor(PANEL)
    ax.set_title("Route Map", color=WHITE, fontsize=11,
                 fontweight="bold", pad=8)

    pad_lat = abs(lat2-lat1)*0.4 + 0.0003
    pad_lon = abs(lon2-lon1)*0.4 + 0.0003
    ax.set_xlim(min(lon1,lon2)-pad_lon, max(lon1,lon2)+pad_lon)
    ax.set_ylim(min(lat1,lat2)-pad_lat, max(lat1,lat2)+pad_lat)

    # Route line
    ax.annotate("", xy=(lon2, lat2), xytext=(lon1, lat1),
                arrowprops=dict(arrowstyle="-|>", color=BLUE,
                                lw=2.5, mutation_scale=20))

    # Points
    ax.scatter(lon1, lat1, s=120, color=GREEN, zorder=5,
               edgecolors="white", linewidths=0.8)
    ax.scatter(lon2, lat2, s=120, color=RED, marker="^", zorder=5,
               edgecolors="white", linewidths=0.8)

    # Labels
    ax.text(lon1, lat1, f"  START\n  ({lat1:.5f}, {lon1:.5f})",
            color=GREEN, fontsize=7.5, va="top",
            path_effects=[pe.withStroke(linewidth=2, foreground=PANEL)])
    ax.text(lon2, lat2, f"  END\n  ({lat2:.5f}, {lon2:.5f})",
            color=RED, fontsize=7.5, va="bottom",
            path_effects=[pe.withStroke(linewidth=2, foreground=PANEL)])

    # North arrow on map
    xlim = ax.get_xlim(); ylim = ax.get_ylim()
    nx = xlim[0] + (xlim[1]-xlim[0])*0.08
    ny = ylim[0] + (ylim[1]-ylim[0])*0.15
    arrow_len = (ylim[1]-ylim[0]) * 0.12
    ax.annotate("", xy=(nx, ny+arrow_len), xytext=(nx, ny),
                arrowprops=dict(arrowstyle="-|>", color=RED,
                                lw=1.5, mutation_scale=10))
    ax.text(nx, ny+arrow_len*1.3, "N", ha="center", va="bottom",
            color=RED, fontsize=8, fontweight="bold")

    for sp in ax.spines.values():
        sp.set_edgecolor(BORDER)
    ax.tick_params(colors=WHITE, labelsize=7)
    ax.set_xlabel("Longitude", color=MUTED, fontsize=8)
    ax.set_ylabel("Latitude",  color=MUTED, fontsize=8)
    ax.grid(color=BORDER, linestyle="--", linewidth=0.4)
    ax.set_aspect("equal")


# ═══════════════════════════════════════════════════════════
# STATS PANEL
# ═══════════════════════════════════════════════════════════
def draw_stats(ax, lat1, lon1, lat2, lon2,
               bearing, back_b, dev, dist_km, card):
    ax.set_facecolor(PANEL)
    ax.axis("off")
    ax.set_title("Summary", color=WHITE, fontsize=11,
                 fontweight="bold", pad=8)

    rows = [
        ("Start",           f"{lat1:.6f}°,  {lon1:.6f}°"),
        ("End",             f"{lat2:.6f}°,  {lon2:.6f}°"),
        ("Distance",        f"{dist_km:.4f} km  ({dist_km*1000:.1f} m)"),
        ("Forward Bearing", f"{bearing:.4f}°  →  {card}"),
        ("Back Bearing",    f"{back_b:.4f}°  →  {cardinal(back_b)}"),
        ("Deviation",       f"{dev:+.4f}°  ({'East' if dev>=0 else 'West'} of North)"),
    ]

    for i, (label, value) in enumerate(rows):
        y = 0.88 - i * 0.155
        ax.text(0.02, y, label + ":", transform=ax.transAxes,
                color=MUTED, fontsize=9, va="top")
        ax.text(0.02, y - 0.065, value, transform=ax.transAxes,
                color=WHITE, fontsize=10, fontweight="bold", va="top")
        if i < len(rows)-1:
            ax.axhline(y - 0.11, color=BORDER, linewidth=0.5,
                       xmin=0.02, xmax=0.98)


# ═══════════════════════════════════════════════════════════
# MAIN FIGURE
# ═══════════════════════════════════════════════════════════
def visualize(lat1, lon1, lat2, lon2, bearing, back_b, dev, dist_km, card):
    fig = plt.figure(figsize=(15, 8), facecolor=BG)
    fig.suptitle("Bearing & Deviation Analysis",
                 color=WHITE, fontsize=16, fontweight="bold", y=0.98)

    gs = gridspec.GridSpec(2, 3, figure=fig,
                           hspace=0.42, wspace=0.32,
                           left=0.05, right=0.97,
                           top=0.92, bottom=0.06)

    # Compass  (top-left, tall)
    ax_compass = fig.add_subplot(gs[0, 0])
    draw_compass(ax_compass, bearing, dev, card)

    # Map (top-centre + top-right merged)
    ax_map = fig.add_subplot(gs[0, 1:])
    draw_map(ax_map, lat1, lon1, lat2, lon2, bearing)

    # Deviation bar (bottom-left + bottom-centre merged)
    ax_dev = fig.add_subplot(gs[1, :2])
    draw_deviation_bar(ax_dev, dev)

    # Stats (bottom-right)
    ax_stats = fig.add_subplot(gs[1, 2])
    draw_stats(ax_stats, lat1, lon1, lat2, lon2,
               bearing, back_b, dev, dist_km, card)

    plt.savefig("bearing_result.png", dpi=140, bbox_inches="tight",
                facecolor=BG)
    print("  ✔  Saved: bearing_result.png")
    plt.show()


# ═══════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════
if __name__ == "__main__":
    lat1, lon1, lat2, lon2, bearing, back_b, dev, dist_km, card = get_input()
=======
"""
============================================================
  bearing_visualizer.py

  Enter a START and END coordinate.
  The script computes the bearing & deviation from North
  and produces a clear visual representation.

  Requirements:  pip install matplotlib numpy
  Usage:         python bearing_visualizer.py
============================================================
"""

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.patches import FancyArrowPatch, Circle, FancyArrow
import matplotlib.patheffects as pe

# ── Colours ───────────────────────────────────────────────
BG      = "#0d1117"
PANEL   = "#161b22"
BORDER  = "#30363d"
WHITE   = "#e6edf3"
MUTED   = "#8b949e"
GREEN   = "#3fb950"
RED     = "#f85149"
BLUE    = "#58a6ff"
YELLOW  = "#e3b341"


# ═══════════════════════════════════════════════════════════
# MATHS
# ═══════════════════════════════════════════════════════════
def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlam = np.radians(lon2 - lon1)
    a = np.sin(dphi/2)**2 + np.cos(phi1)*np.cos(phi2)*np.sin(dlam/2)**2
    return 2 * R * np.arcsin(np.sqrt(a))

def forward_bearing(lat1, lon1, lat2, lon2):
    """Bearing in degrees clockwise from North [0, 360)."""
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dlam = np.radians(lon2 - lon1)
    x = np.sin(dlam) * np.cos(phi2)
    y = np.cos(phi1)*np.sin(phi2) - np.sin(phi1)*np.cos(phi2)*np.cos(dlam)
    return np.degrees(np.arctan2(x, y)) % 360

def back_bearing(bearing):
    """Reverse bearing (return direction)."""
    return (bearing + 180) % 360

def deviation_from_north(bearing):
    """Signed deviation from North. Positive = East, Negative = West."""
    dev = bearing if bearing <= 180 else bearing - 360
    return dev

def cardinal(bearing):
    dirs = ["N","NNE","NE","ENE","E","ESE","SE","SSE",
            "S","SSW","SW","WSW","W","WNW","NW","NNW"]
    return dirs[round(bearing / 22.5) % 16]


# ═══════════════════════════════════════════════════════════
# INPUT
# ═══════════════════════════════════════════════════════════
def get_input():
    print("\n" + "═"*50)
    print("  BEARING & DEVIATION CALCULATOR")
    print("═"*50)
    print("  Enter coordinates as decimal degrees.")
    print("  Example:  12.24338  75.23294\n")

    while True:
        try:
            raw = input("  START  (lat lon): ").strip().split()
            lat1, lon1 = float(raw[0]), float(raw[1])
            raw = input("  END    (lat lon): ").strip().split()
            lat2, lon2 = float(raw[0]), float(raw[1])
            break
        except (ValueError, IndexError):
            print("  ✗  Invalid input. Enter two numbers separated by a space.\n")

    bearing  = forward_bearing(lat1, lon1, lat2, lon2)
    back_b   = back_bearing(bearing)
    dev      = deviation_from_north(bearing)
    dist_km  = haversine_km(lat1, lon1, lat2, lon2)
    card     = cardinal(bearing)

    print(f"\n  ┌─ RESULTS {'─'*38}┐")
    print(f"  │  Distance       : {dist_km:.4f} km  ({dist_km*1000:.1f} m)")
    print(f"  │  Forward bearing: {bearing:.4f}°  ({card})")
    print(f"  │  Back bearing   : {back_b:.4f}°  ({cardinal(back_b)})")
    print(f"  │  Deviation (N)  : {dev:+.4f}°  ({'East' if dev>=0 else 'West'} of North)")
    print(f"  └{'─'*49}┘\n")

    return lat1, lon1, lat2, lon2, bearing, back_b, dev, dist_km, card


# ═══════════════════════════════════════════════════════════
# DRAW COMPASS
# ═══════════════════════════════════════════════════════════
def draw_compass(ax, bearing, dev, card):
    ax.set_facecolor(PANEL)
    ax.set_xlim(-1.5, 1.5)
    ax.set_ylim(-1.5, 1.5)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Compass View", color=WHITE, fontsize=11,
                 fontweight="bold", pad=8)

    # Outer ring
    for r, alpha in [(1.35, 0.15), (1.25, 0.25)]:
        ax.add_patch(Circle((0,0), r, fill=False, edgecolor=BLUE,
                            linewidth=1.2, alpha=alpha))

    # Tick marks
    for deg in range(0, 360, 10):
        rad = np.radians(90 - deg)
        r0  = 1.20 if deg % 90 == 0 else (1.22 if deg % 30 == 0 else 1.24)
        ax.plot([r0*np.cos(rad), 1.27*np.cos(rad)],
                [r0*np.sin(rad), 1.27*np.sin(rad)],
                color=MUTED, linewidth=0.6 if deg % 30 else 1.2)

    # Cardinal labels
    for label, deg in [("N",0),("E",90),("S",180),("W",270)]:
        rad = np.radians(90 - deg)
        color = RED if label == "N" else WHITE
        ax.text(1.42*np.cos(rad), 1.42*np.sin(rad), label,
                ha="center", va="center", color=color,
                fontsize=12, fontweight="bold")

    # North indicator (thin red line)
    ax.annotate("", xy=(0, 1.15), xytext=(0, 0),
                arrowprops=dict(arrowstyle="-|>", color=RED,
                                lw=1.2, mutation_scale=10))

    # Bearing arrow (main, blue)
    bear_rad = np.radians(90 - bearing)
    ax.annotate("",
                xy=(0.95*np.cos(bear_rad), 0.95*np.sin(bear_rad)),
                xytext=(0, 0),
                arrowprops=dict(arrowstyle="-|>", color=BLUE,
                                lw=3, mutation_scale=18))

    # Dashed deviation arc
    if abs(dev) > 0.5:
        angles = np.linspace(np.radians(90), np.radians(90 - bearing),
                             120 if bearing <= 180 else -120)
        angles = np.linspace(np.radians(90), np.radians(90 - bearing), 120)
        arc_r = 0.55
        ax.plot(arc_r*np.cos(angles), arc_r*np.sin(angles),
                color=YELLOW, linewidth=1.8, linestyle="--", alpha=0.9)

    # Centre dot
    ax.add_patch(Circle((0,0), 0.04, color=WHITE, zorder=5))

    # Bearing label on arrow tip
    tip_x = 1.05 * np.cos(bear_rad)
    tip_y = 1.05 * np.sin(bear_rad)
    ax.text(tip_x * 1.1, tip_y * 1.1,
            f"{bearing:.1f}°\n({card})",
            ha="center", va="center", color=BLUE,
            fontsize=9, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.3", fc=PANEL, ec=BLUE,
                      alpha=0.9, linewidth=1))


# ═══════════════════════════════════════════════════════════
# DRAW DEVIATION BAR
# ═══════════════════════════════════════════════════════════
def draw_deviation_bar(ax, dev):
    ax.set_facecolor(PANEL)
    ax.set_xlim(-185, 185)
    ax.set_ylim(-0.6, 1.5)
    ax.set_aspect("auto")
    ax.axis("off")
    ax.set_title("Deviation from North", color=WHITE, fontsize=11,
                 fontweight="bold", pad=8)

    # Background bar
    ax.barh(0, 360, left=-180, height=0.35,
            color=BORDER, align="center", zorder=1)

    # Filled deviation
    color = GREEN if dev >= 0 else RED
    ax.barh(0, dev, height=0.35, color=color,
            alpha=0.85, align="center", zorder=2)

    # Centre line (North)
    ax.axvline(0, color=WHITE, linewidth=1.5, linestyle="-", zorder=3)

    # Tick marks every 45°
    for t in range(-180, 181, 45):
        ax.axvline(t, color=MUTED, linewidth=0.5, alpha=0.5)
        ax.text(t, -0.45, f"{t}°", ha="center", va="top",
                color=MUTED, fontsize=7)

    # Deviation label
    side = "East of North" if dev >= 0 else "West of North"
    ax.text(dev, 0.28, f"  {dev:+.2f}°  ({side})",
            ha="left" if dev >= 0 else "right",
            va="bottom", color=color,
            fontsize=10, fontweight="bold")

    # Labels
    ax.text(-180, 0.9, "W  ←  North  →  E",
            ha="left", va="center", color=MUTED, fontsize=8)


# ═══════════════════════════════════════════════════════════
# DRAW MAP
# ═══════════════════════════════════════════════════════════
def draw_map(ax, lat1, lon1, lat2, lon2, bearing):
    ax.set_facecolor(PANEL)
    ax.set_title("Route Map", color=WHITE, fontsize=11,
                 fontweight="bold", pad=8)

    pad_lat = abs(lat2-lat1)*0.4 + 0.0003
    pad_lon = abs(lon2-lon1)*0.4 + 0.0003
    ax.set_xlim(min(lon1,lon2)-pad_lon, max(lon1,lon2)+pad_lon)
    ax.set_ylim(min(lat1,lat2)-pad_lat, max(lat1,lat2)+pad_lat)

    # Route line
    ax.annotate("", xy=(lon2, lat2), xytext=(lon1, lat1),
                arrowprops=dict(arrowstyle="-|>", color=BLUE,
                                lw=2.5, mutation_scale=20))

    # Points
    ax.scatter(lon1, lat1, s=120, color=GREEN, zorder=5,
               edgecolors="white", linewidths=0.8)
    ax.scatter(lon2, lat2, s=120, color=RED, marker="^", zorder=5,
               edgecolors="white", linewidths=0.8)

    # Labels
    ax.text(lon1, lat1, f"  START\n  ({lat1:.5f}, {lon1:.5f})",
            color=GREEN, fontsize=7.5, va="top",
            path_effects=[pe.withStroke(linewidth=2, foreground=PANEL)])
    ax.text(lon2, lat2, f"  END\n  ({lat2:.5f}, {lon2:.5f})",
            color=RED, fontsize=7.5, va="bottom",
            path_effects=[pe.withStroke(linewidth=2, foreground=PANEL)])

    # North arrow on map
    xlim = ax.get_xlim(); ylim = ax.get_ylim()
    nx = xlim[0] + (xlim[1]-xlim[0])*0.08
    ny = ylim[0] + (ylim[1]-ylim[0])*0.15
    arrow_len = (ylim[1]-ylim[0]) * 0.12
    ax.annotate("", xy=(nx, ny+arrow_len), xytext=(nx, ny),
                arrowprops=dict(arrowstyle="-|>", color=RED,
                                lw=1.5, mutation_scale=10))
    ax.text(nx, ny+arrow_len*1.3, "N", ha="center", va="bottom",
            color=RED, fontsize=8, fontweight="bold")

    for sp in ax.spines.values():
        sp.set_edgecolor(BORDER)
    ax.tick_params(colors=WHITE, labelsize=7)
    ax.set_xlabel("Longitude", color=MUTED, fontsize=8)
    ax.set_ylabel("Latitude",  color=MUTED, fontsize=8)
    ax.grid(color=BORDER, linestyle="--", linewidth=0.4)
    ax.set_aspect("equal")


# ═══════════════════════════════════════════════════════════
# STATS PANEL
# ═══════════════════════════════════════════════════════════
def draw_stats(ax, lat1, lon1, lat2, lon2,
               bearing, back_b, dev, dist_km, card):
    ax.set_facecolor(PANEL)
    ax.axis("off")
    ax.set_title("Summary", color=WHITE, fontsize=11,
                 fontweight="bold", pad=8)

    rows = [
        ("Start",           f"{lat1:.6f}°,  {lon1:.6f}°"),
        ("End",             f"{lat2:.6f}°,  {lon2:.6f}°"),
        ("Distance",        f"{dist_km:.4f} km  ({dist_km*1000:.1f} m)"),
        ("Forward Bearing", f"{bearing:.4f}°  →  {card}"),
        ("Back Bearing",    f"{back_b:.4f}°  →  {cardinal(back_b)}"),
        ("Deviation",       f"{dev:+.4f}°  ({'East' if dev>=0 else 'West'} of North)"),
    ]

    for i, (label, value) in enumerate(rows):
        y = 0.88 - i * 0.155
        ax.text(0.02, y, label + ":", transform=ax.transAxes,
                color=MUTED, fontsize=9, va="top")
        ax.text(0.02, y - 0.065, value, transform=ax.transAxes,
                color=WHITE, fontsize=10, fontweight="bold", va="top")
        if i < len(rows)-1:
            ax.axhline(y - 0.11, color=BORDER, linewidth=0.5,
                       xmin=0.02, xmax=0.98)


# ═══════════════════════════════════════════════════════════
# MAIN FIGURE
# ═══════════════════════════════════════════════════════════
def visualize(lat1, lon1, lat2, lon2, bearing, back_b, dev, dist_km, card):
    fig = plt.figure(figsize=(15, 8), facecolor=BG)
    fig.suptitle("Bearing & Deviation Analysis",
                 color=WHITE, fontsize=16, fontweight="bold", y=0.98)

    gs = gridspec.GridSpec(2, 3, figure=fig,
                           hspace=0.42, wspace=0.32,
                           left=0.05, right=0.97,
                           top=0.92, bottom=0.06)

    # Compass  (top-left, tall)
    ax_compass = fig.add_subplot(gs[0, 0])
    draw_compass(ax_compass, bearing, dev, card)

    # Map (top-centre + top-right merged)
    ax_map = fig.add_subplot(gs[0, 1:])
    draw_map(ax_map, lat1, lon1, lat2, lon2, bearing)

    # Deviation bar (bottom-left + bottom-centre merged)
    ax_dev = fig.add_subplot(gs[1, :2])
    draw_deviation_bar(ax_dev, dev)

    # Stats (bottom-right)
    ax_stats = fig.add_subplot(gs[1, 2])
    draw_stats(ax_stats, lat1, lon1, lat2, lon2,
               bearing, back_b, dev, dist_km, card)

    plt.savefig("bearing_result.png", dpi=140, bbox_inches="tight",
                facecolor=BG)
    print("  ✔  Saved: bearing_result.png")
    plt.show()


# ═══════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════
if __name__ == "__main__":
    lat1, lon1, lat2, lon2, bearing, back_b, dev, dist_km, card = get_input()
>>>>>>> e9323a13843326f1fdfd7bb4801c81967b0c2b9e
    visualize(lat1, lon1, lat2, lon2, bearing, back_b, dev, dist_km, card)