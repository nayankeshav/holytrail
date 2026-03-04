# road_analyzer_cv.py
# Run on Windows:  python road_analyzer_cv.py image1.jpg image2.jpg
# Interactive:     python road_analyzer_cv.py   (then type paths one by one)

import cv2
import numpy as np
import sys
import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


# ─────────────────────────────────────────────────────────────────
#  Tuning  (adjust to match your camera angle / road type)
# ─────────────────────────────────────────────────────────────────
class Config:
    ROI_TOP_FRACTION   = 0.40   # top of road region (fraction from image top)

    CANNY_LOW          = 30
    CANNY_HIGH         = 120

    HOUGH_THRESHOLD    = 25
    HOUGH_MIN_LEN      = 30
    HOUGH_MAX_GAP      = 120

    MIN_SLOPE          = 0.2    # steeper than this to count as a lane line
    MAX_SLOPE          = 15.0

    ROAD_WIDTH_M       = 7.0    # real-world reference width (2 lanes = 7 m)
    OUTPUT_SUFFIX      = "_analyzed"


# ─────────────────────────────────────────────────────────────────
#  Data
# ─────────────────────────────────────────────────────────────────
@dataclass
class LaneLine:
    x_bottom:  float
    x_top:     float
    slope:     float
    intercept: float
    side:      str


@dataclass
class RoadAnalysis:
    position:       str  = "UNKNOWN"
    confidence:     int  = 0
    description:    str  = ""
    left_line:      Optional[LaneLine] = None
    right_line:     Optional[LaneLine] = None
    image_width:    int  = 0
    image_height:   int  = 0
    roi_top:        int  = 0
    camera_x_px:    float = 0.0
    road_left_px:   float = 0.0
    road_right_px:  float = 0.0
    road_center_px: float = 0.0
    dist_left_m:    str  = "unknown"
    dist_right_m:   str  = "unknown"
    dist_center_m:  str  = "unknown"
    road_width_m:   str  = "unknown"
    warnings:       list = field(default_factory=list)


# ─────────────────────────────────────────────────────────────────
#  Preprocessing
# ─────────────────────────────────────────────────────────────────
def preprocess(image: np.ndarray) -> np.ndarray:
    gray  = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    gray  = clahe.apply(gray)
    blur  = cv2.GaussianBlur(gray, (9, 9), 0)
    edges = cv2.Canny(blur, Config.CANNY_LOW, Config.CANNY_HIGH)

    # Combine with saturation edges to catch coloured road markings
    hsv       = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    sat_blur  = cv2.GaussianBlur(hsv[:, :, 1], (9, 9), 0)
    sat_edges = cv2.Canny(sat_blur, Config.CANNY_LOW, Config.CANNY_HIGH)

    return cv2.bitwise_or(edges, sat_edges)


def apply_roi(edges: np.ndarray, roi_top: int) -> np.ndarray:
    h, w = edges.shape
    mask = np.zeros_like(edges)
    pts  = np.array([[0, h], [0, roi_top], [w, roi_top], [w, h]], dtype=np.int32)
    cv2.fillPoly(mask, [pts], 255)
    return cv2.bitwise_and(edges, mask)


# ─────────────────────────────────────────────────────────────────
#  Lane line detection via Hough
# ─────────────────────────────────────────────────────────────────
def build_lane(pts, image_height, roi_top, side) -> Optional[LaneLine]:
    if not pts:
        return None
    slopes, intercepts = zip(*pts)
    m = float(np.median(slopes))
    b = float(np.median(intercepts))
    if m == 0:
        return None
    return LaneLine(
        x_bottom  = (image_height - b) / m,
        x_top     = (roi_top - b) / m,
        slope     = m,
        intercept = b,
        side      = side,
    )


def detect_hough_lanes(edges_roi, w, h, roi_top):
    lines = cv2.HoughLinesP(
        edges_roi, 1, np.pi / 180,
        threshold   = Config.HOUGH_THRESHOLD,
        minLineLength = Config.HOUGH_MIN_LEN,
        maxLineGap    = Config.HOUGH_MAX_GAP,
    )
    if lines is None:
        return None, None

    cx = w / 2
    left_pts, right_pts = [], []

    for line in lines:
        x1, y1, x2, y2 = line[0]
        if x2 == x1:
            continue
        slope = (y2 - y1) / (x2 - x1)
        if abs(slope) < Config.MIN_SLOPE or abs(slope) > Config.MAX_SLOPE:
            continue
        intercept = y1 - slope * x1
        x_bot = (h - intercept) / slope

        if slope < 0 and x_bot < cx:
            left_pts.append((slope, intercept))
        elif slope > 0 and x_bot > cx:
            right_pts.append((slope, intercept))

    return (
        build_lane(left_pts,  h, roi_top, "left"),
        build_lane(right_pts, h, roi_top, "right"),
    )


# ─────────────────────────────────────────────────────────────────
#  Fallback: road-surface edge from horizontal brightness gradient
#  (works even with no painted markings)
# ─────────────────────────────────────────────────────────────────
def fallback_road_edges(image: np.ndarray, h, w) -> tuple:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    scan_rows = [int(h * f) for f in (0.70, 0.80, 0.90)]
    l_list, r_list = [], []

    for row in scan_rows:
        if row >= h:
            continue
        line  = gray[row, :].astype(np.float32)
        smooth = cv2.GaussianBlur(line.reshape(1, -1), (1, 41), 0).flatten()
        grad  = np.gradient(smooth)

        # Left edge: biggest positive gradient left of centre
        lh = grad[:w // 2]
        rh = grad[w // 2:]

        if lh.max() > 4:
            l_list.append(int(np.argmax(lh)))
        if rh.min() < -4:
            r_list.append(int(w // 2 + np.argmin(rh)))

    left_x  = int(np.mean(l_list)) if l_list else int(w * 0.15)
    right_x = int(np.mean(r_list)) if r_list else int(w * 0.85)
    return left_x, right_x


# ─────────────────────────────────────────────────────────────────
#  Distance helper
# ─────────────────────────────────────────────────────────────────
def px_to_m(px: float, road_px_w: float) -> str:
    if road_px_w <= 0:
        return "unknown"
    return f"{abs(px) * Config.ROAD_WIDTH_M / road_px_w:.2f} m"


# ─────────────────────────────────────────────────────────────────
#  Master analysis
# ─────────────────────────────────────────────────────────────────
def analyse(image: np.ndarray) -> RoadAnalysis:
    h, w    = image.shape[:2]
    roi_top = int(h * Config.ROI_TOP_FRACTION)
    cam_x   = w / 2.0

    edges  = preprocess(image)
    masked = apply_roi(edges, roi_top)
    left, right = detect_hough_lanes(masked, w, h, roi_top)

    a = RoadAnalysis(
        image_width=w, image_height=h,
        roi_top=roi_top, camera_x_px=cam_x,
        left_line=left, right_line=right,
    )

    used_fallback = not (left or right)

    if left and right:
        road_l = left.x_bottom
        road_r = right.x_bottom
    else:
        road_l, road_r = fallback_road_edges(image, h, w)
        if used_fallback:
            a.warnings.append(
                "No lane markings detected -- using road-surface edge estimate (less precise)."
            )
        elif not left:
            a.warnings.append("Left marking not found -- estimate may be off.")
        else:
            a.warnings.append("Right marking not found -- estimate may be off.")

    road_px_w   = road_r - road_l
    road_centre = (road_l + road_r) / 2.0

    a.road_left_px   = road_l
    a.road_right_px  = road_r
    a.road_center_px = road_centre

    if road_px_w < 20:
        a.position    = "UNKNOWN"
        a.confidence  = 0
        a.description = "Road boundaries could not be identified."
        a.warnings.append("Make sure the road surface is visible in the lower half of the image.")
        return a

    offset = cam_x - road_centre
    third  = road_px_w / 3.0

    if   offset < -third: a.position = "LEFT"
    elif offset >  third: a.position = "RIGHT"
    else:                 a.position = "CENTER"

    a.dist_left_m   = px_to_m(cam_x - road_l,   road_px_w)
    a.dist_right_m  = px_to_m(road_r - cam_x,   road_px_w)
    a.dist_center_m = px_to_m(abs(offset),       road_px_w)
    a.road_width_m  = f"{Config.ROAD_WIDTH_M:.1f} m (reference)"

    base  = 42 if used_fallback else 75
    a.confidence = min(95, int(base + min(road_px_w / w, 1.0) * 25))

    side_word = {"LEFT": "left side", "CENTER": "centre", "RIGHT": "right side"}[a.position]
    a.description = (
        f"Camera is on the {side_word} of the road.  "
        f"~{a.dist_left_m} from left edge,  ~{a.dist_right_m} from right edge."
    )
    return a


# ─────────────────────────────────────────────────────────────────
#  Visualisation
# ─────────────────────────────────────────────────────────────────
COLOURS = {
    "LEFT":    (0,  100, 255),
    "CENTER":  (0,  210,   0),
    "RIGHT":   (0,   0,  255),
    "UNKNOWN": (150, 150, 150),
}


def draw_hough_line(vis, lane: LaneLine, colour, thickness=4):
    h = vis.shape[0]
    roi_top = int(h * Config.ROI_TOP_FRACTION)
    cv2.line(vis,
             (int(lane.x_bottom), h),
             (int(lane.x_top),    roi_top),
             colour, thickness, cv2.LINE_AA)


def draw_dashed_vertical(vis, x, colour, thickness=2):
    h, w = vis.shape[:2]
    roi_top = int(h * Config.ROI_TOP_FRACTION)
    seg = 14
    for y in range(h, roi_top, -(seg * 2)):
        y1 = min(y, h)
        y2 = max(y - seg, roi_top)
        cv2.line(vis, (x, y1), (x, y2), colour, thickness, cv2.LINE_AA)


def annotate(image: np.ndarray, a: RoadAnalysis) -> np.ndarray:
    vis = image.copy()
    h, w = vis.shape[:2]
    col  = COLOURS[a.position]

    # Semi-transparent lane fill
    overlay = vis.copy()
    roi_top = a.roi_top
    road_cx = int((a.road_left_px + a.road_right_px) / 2)
    pts = np.array([
        [int(a.road_left_px),  h],
        [road_cx - 30,         roi_top],
        [road_cx + 30,         roi_top],
        [int(a.road_right_px), h],
    ], dtype=np.int32)
    cv2.fillPoly(overlay, [pts], col)
    cv2.addWeighted(overlay, 0.22, vis, 0.78, 0, vis)

    # Lane lines
    if a.left_line:
        draw_hough_line(vis, a.left_line,  (255, 230, 0))
    else:
        draw_dashed_vertical(vis, int(a.road_left_px), (255, 180, 0))

    if a.right_line:
        draw_hough_line(vis, a.right_line, (0, 230, 255))
    else:
        draw_dashed_vertical(vis, int(a.road_right_px), (0, 180, 255))

    # Road centre line
    cx = int(a.road_center_px)
    cv2.line(vis, (cx, h), (cx, roi_top), (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(vis, "road centre", (cx + 5, roi_top + 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)

    # Camera arrow
    cam_x = int(a.camera_x_px)
    cv2.arrowedLine(vis, (cam_x, h - 5), (cam_x, h - 50),
                    (200, 200, 200), 2, cv2.LINE_AA, tipLength=0.3)
    cv2.putText(vis, "camera", (cam_x + 5, h - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1, cv2.LINE_AA)

    # Distance labels
    mid_y = int(h * 0.80)
    cv2.putText(vis, a.dist_left_m,  (int(a.road_left_px)  + 5,  mid_y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 220, 0), 1, cv2.LINE_AA)
    cv2.putText(vis, a.dist_right_m, (max(int(a.road_right_px) - 75, 0), mid_y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 255), 1, cv2.LINE_AA)

    # ── Info panel ───────────────────────────────────────────────────────────
    panel_h = 118
    panel   = np.zeros((panel_h, w, 3), dtype=np.uint8)

    labels  = {"LEFT": "<< LEFT", "CENTER": "CENTER", "RIGHT": "RIGHT >>", "UNKNOWN": "?? UNKNOWN"}
    conf_w  = int((a.confidence / 100) * (w - 40))

    cv2.putText(panel, labels[a.position], (20, 50),
                cv2.FONT_HERSHEY_DUPLEX, 1.4, col, 2, cv2.LINE_AA)

    cv2.putText(panel, f"Confidence: {a.confidence}%", (22, 68),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1, cv2.LINE_AA)
    cv2.rectangle(panel, (20, 74), (w - 20, 92), (55, 55, 55), -1)
    cv2.rectangle(panel, (20, 74), (20 + conf_w, 92), col, -1)

    info = (f"Left: {a.dist_left_m}    Right: {a.dist_right_m}"
            f"    Centre offset: {a.dist_center_m}")
    cv2.putText(panel, info, (20, 112),
                cv2.FONT_HERSHEY_SIMPLEX, 0.43, (185, 185, 185), 1, cv2.LINE_AA)

    combined = np.vstack([panel, vis])

    # Warning strip
    if a.warnings:
        strip = np.full((28, w, 3), (10, 65, 120), dtype=np.uint8)
        text  = "  ! " + "  |  ".join(a.warnings)
        cv2.putText(strip, text[:115], (10, 19),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 240, 150), 1, cv2.LINE_AA)
        combined = np.vstack([combined, strip])

    return combined


# ─────────────────────────────────────────────────────────────────
#  Console report  (ASCII only -- safe on all Windows terminals)
# ─────────────────────────────────────────────────────────────────
def print_result(image_path: str, a: RoadAnalysis):
    BAR    = 24
    filled = int((a.confidence / 100) * BAR)
    bar    = "#" * filled + "-" * (BAR - filled)
    label  = {"LEFT": "[<< LEFT ]", "CENTER": "[ CENTER ]",
               "RIGHT": "[ RIGHT>>]", "UNKNOWN": "[  ???   ]"}

    print()
    print("=" * 62)
    print(f"  Image     : {os.path.basename(image_path)}")
    print("=" * 62)
    print(f"  Position  : {label[a.position]}")
    print(f"  Confidence: [{bar}] {a.confidence}%")
    print(f"  Summary   : {a.description}")
    print()
    print("  Distance Estimates:")
    print(f"    Left edge    : {a.dist_left_m}")
    print(f"    Right edge   : {a.dist_right_m}")
    print(f"    Road centre  : {a.dist_center_m}")
    print(f"    Width ref.   : {a.road_width_m}")
    print()
    print("  Lane Detection:")
    print(f"    Left line  : {'detected' if a.left_line  else 'not found (fallback used)'}")
    print(f"    Right line : {'detected' if a.right_line else 'not found (fallback used)'}")
    if a.warnings:
        print()
        print("  Warnings:")
        for w in a.warnings:
            print(f"    * {w}")
    print("=" * 62)


# ─────────────────────────────────────────────────────────────────
#  Entry
# ─────────────────────────────────────────────────────────────────
def process(path_str: str):
    path = Path(path_str)
    if not path.exists():
        print(f"[ERROR] File not found: {path_str}")
        return
    img = cv2.imread(str(path))
    if img is None:
        print(f"[ERROR] Could not read image: {path_str}")
        return

    result    = analyse(img)
    annotated = annotate(img, result)

    out = path.parent / f"{path.stem}{Config.OUTPUT_SUFFIX}{path.suffix}"
    cv2.imwrite(str(out), annotated)

    print_result(path_str, result)
    print(f"  Annotated image saved -> {out}")


def main():
    print("=" * 62)
    print("  Road Position Analyzer  --  OpenCV Edition")
    print("=" * 62)

    if len(sys.argv) > 1:
        paths = sys.argv[1:]
    else:
        print("\nEnter image path(s). Press Enter on a blank line when done.\n")
        paths = []
        while True:
            p = input("  Path: ").strip().strip('"').strip("'")
            if not p:
                break
            paths.append(p)

    if not paths:
        print("[!] No images provided. Exiting.")
        sys.exit(1)

    for p in paths:
        process(p)

    print(f"\nDone -- {len(paths)} image(s) processed.")


main()