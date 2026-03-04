<<<<<<< HEAD
"""
Navigation Servo Server
========================
- Reads a route CSV (segment, from_index, to_index, ..., distance_m, bearing_deg, deviation_deg)
- Tracks elapsed distance using  D = speed × time
- When cumulative distance crosses a segment boundary → sends servo angle to ESP32
- Serves a slick web UI accessible from your phone on the same network

Run:
    pip install flask requests
    python server.py --csv route.csv --esp32 192.168.x.x

Then open  http://<your-laptop-ip>:5000  on your phone.
"""

import argparse
import csv
import threading
import time
import math
import requests
from datetime import datetime
from flask import Flask, jsonify, request, render_template_string

# ── Args ──────────────────────────────────────────────────────────
parser = argparse.ArgumentParser()
parser.add_argument("--csv",    default="C://Users//nayan//Desktop//HolyTrails//Navigation//route.csv",      help="Path to route CSV file")
parser.add_argument("--esp32",  default="192.168.1.100",  help="ESP32 IP address")
parser.add_argument("--port",   default=5000, type=int,   help="Flask server port")
args = parser.parse_args()

ESP32_URL    = f"http://{args.esp32}/servo"
CENTER_ANGLE = 90   # servo center = 0 deviation

# ── State (thread-safe via lock) ──────────────────────────────────
lock = threading.Lock()
state = {
    "running":          False,
    "speed_ms":         1.0,       # m/s
    "elapsed_dist":     0.0,       # metres travelled so far
    "current_segment":  0,
    "current_deviation":0.0,
    "current_angle":    CENTER_ANGLE,
    "start_time":       None,
    "last_tick":        None,
    "segments":         [],        # list of dicts from CSV
    "total_dist":       0.0,
    "esp32_status":     "unknown", # ok | error | unknown
    "log":              [],
}

# ── CSV Loading ───────────────────────────────────────────────────
def load_csv(path):
    segments = []
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            cumulative = 0.0
            for row in reader:
                seg = {
                    "segment":      int(row["segment"]),
                    "distance_m":   float(row["distance_m"]),
                    "deviation_deg":float(row["deviation_deg"]),
                    "cumulative_m": cumulative,   # distance at START of this segment
                }
                cumulative += float(row["distance_m"])
                seg["end_m"] = cumulative         # distance at END of this segment
                segments.append(seg)
        add_log(f"Loaded {len(segments)} segments, total {cumulative:.1f} m")
        return segments, cumulative
    except Exception as e:
        add_log(f"ERROR loading CSV: {e}")
        return [], 0.0

def add_log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    entry = f"[{ts}] {msg}"
    print(entry)
    with lock:
        state["log"].insert(0, entry)
        if len(state["log"]) > 50:
            state["log"].pop()

# ── Servo Sender ──────────────────────────────────────────────────
def send_servo(angle):
    angle = max(0, min(180, angle))
    try:
        r = requests.post(ESP32_URL, json={"angle": angle}, timeout=2)
        if r.status_code == 200:
            state["esp32_status"] = "ok"
        else:
            state["esp32_status"] = "error"
            add_log(f"ESP32 returned HTTP {r.status_code}")
    except Exception as e:
        state["esp32_status"] = "error"
        add_log(f"ESP32 unreachable: {e}")

# ── Navigation Thread ─────────────────────────────────────────────
def nav_thread():
    add_log("Navigation thread started")
    last_segment = -1

    while True:
        time.sleep(0.1)   # 100 ms tick

        with lock:
            if not state["running"]:
                continue
            if not state["segments"]:
                continue

            now       = time.time()
            dt        = now - state["last_tick"]
            state["last_tick"] = now

            speed     = state["speed_ms"]
            dist_inc  = speed * dt
            state["elapsed_dist"] += dist_inc

            # Find which segment we're in
            elapsed    = state["elapsed_dist"]
            segments   = state["segments"]
            total_dist = state["total_dist"]

            if elapsed >= total_dist:
                # Route complete
                state["running"] = False
                state["current_segment"] = len(segments) - 1
                add_log("✅ Route complete!")
                continue

            seg_idx = 0
            for i, seg in enumerate(segments):
                if elapsed >= seg["cumulative_m"]:
                    seg_idx = i
                else:
                    break

            state["current_segment"] = seg_idx
            seg = segments[seg_idx]

            # Fire servo only when segment changes
            if seg_idx != last_segment:
                dev   = seg["deviation_deg"]
                angle = CENTER_ANGLE + int(round(dev))
                angle = max(0, min(180, angle))

                direction = "STRAIGHT"
                if dev > 0.5:
                    direction = f"RIGHT +{dev:.1f}°"
                elif dev < -0.5:
                    direction = f"LEFT {dev:.1f}°"

                add_log(f"Segment {seg_idx} → {direction} → servo {angle}°")

                state["current_deviation"] = dev
                state["current_angle"]     = angle
                last_segment               = seg_idx

                # Send in background so lock isn't held during network call
                threading.Thread(target=send_servo, args=(angle,), daemon=True).start()

nav = threading.Thread(target=nav_thread, daemon=True)
nav.start()

# ── Flask App ─────────────────────────────────────────────────────
app = Flask(__name__)

@app.route("/")
def index():
    return render_template_string(HTML_UI)

@app.route("/api/state")
def api_state():
    with lock:
        segs = state["segments"]
        seg_idx = state["current_segment"]
        seg = segs[seg_idx] if segs else {}
        progress = 0.0
        if state["total_dist"] > 0:
            progress = min(100.0, state["elapsed_dist"] / state["total_dist"] * 100)
        return jsonify({
            "running":           state["running"],
            "speed_ms":          state["speed_ms"],
            "speed_kmh":         round(state["speed_ms"] * 3.6, 2),
            "elapsed_dist":      round(state["elapsed_dist"], 2),
            "total_dist":        round(state["total_dist"], 2),
            "progress_pct":      round(progress, 1),
            "current_segment":   state["current_segment"],
            "total_segments":    len(segs),
            "current_deviation": state["current_deviation"],
            "current_angle":     state["current_angle"],
            "esp32_status":      state["esp32_status"],
            "log":               state["log"][:10],
        })

@app.route("/api/control", methods=["POST"])
def api_control():
    data = request.json or {}
    action = data.get("action")
    with lock:
        if action == "start":
            if not state["segments"]:
                return jsonify({"ok": False, "msg": "No CSV loaded"})
            state["running"]      = True
            state["last_tick"]    = time.time()
            add_log("▶ Started")
        elif action == "pause":
            state["running"] = False
            add_log("⏸ Paused")
        elif action == "reset":
            state["running"]          = False
            state["elapsed_dist"]     = 0.0
            state["current_segment"]  = 0
            state["current_deviation"]= 0.0
            state["current_angle"]    = CENTER_ANGLE
            add_log("⏹ Reset")
            threading.Thread(target=send_servo, args=(CENTER_ANGLE,), daemon=True).start()
        elif action == "set_speed":
            kmh = float(data.get("kmh", 3.6))
            state["speed_ms"] = kmh / 3.6
            add_log(f"Speed → {kmh:.1f} km/h ({state['speed_ms']:.2f} m/s)")
        elif action == "load_csv":
            csv_path = data.get("path", args.csv)
            segs, total = load_csv(csv_path)
            state["segments"]         = segs
            state["total_dist"]       = total
            state["elapsed_dist"]     = 0.0
            state["current_segment"]  = 0
            state["running"]          = False
    return jsonify({"ok": True})

# Load CSV on startup
with lock:
    segs, total = load_csv(args.csv)
    state["segments"]   = segs
    state["total_dist"] = total

# ── HTML UI ───────────────────────────────────────────────────────
HTML_UI = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0">
<title>NavServo</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Syne:wght@400;700;800&display=swap');

  :root {
    --bg:     #0a0c10;
    --panel:  #111318;
    --border: #1e2330;
    --accent: #00e5ff;
    --warn:   #ff6b35;
    --ok:     #39ff14;
    --text:   #c8d0e0;
    --dim:    #4a5268;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }

  body {
    background: var(--bg);
    color: var(--text);
    font-family: 'Syne', sans-serif;
    min-height: 100vh;
    padding: 16px;
  }

  header {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 20px;
    padding-bottom: 16px;
    border-bottom: 1px solid var(--border);
  }
  header h1 {
    font-size: 1.6rem;
    font-weight: 800;
    letter-spacing: -0.5px;
    color: #fff;
  }
  header h1 span { color: var(--accent); }
  .esp-dot {
    width: 10px; height: 10px;
    border-radius: 50%;
    background: var(--dim);
    margin-left: auto;
    transition: background 0.3s;
    box-shadow: 0 0 8px transparent;
  }
  .esp-dot.ok    { background: var(--ok);   box-shadow: 0 0 10px var(--ok); }
  .esp-dot.error { background: var(--warn); box-shadow: 0 0 10px var(--warn); }

  .grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    margin-bottom: 12px;
  }

  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px;
  }
  .card.wide { grid-column: 1 / -1; }

  .label {
    font-size: 0.65rem;
    text-transform: uppercase;
    letter-spacing: 2px;
    color: var(--dim);
    margin-bottom: 6px;
    font-family: 'Space Mono', monospace;
  }

  .big-num {
    font-family: 'Space Mono', monospace;
    font-size: 2rem;
    font-weight: 700;
    color: #fff;
    line-height: 1;
  }
  .big-num .unit {
    font-size: 0.8rem;
    color: var(--dim);
    margin-left: 4px;
  }

  /* Compass arrow */
  .compass-wrap {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
  }
  .compass {
    width: 80px; height: 80px;
    position: relative;
  }
  .compass svg { width: 100%; height: 100%; }
  #arrow { transition: transform 0.4s cubic-bezier(.34,1.56,.64,1); transform-origin: 50% 65%; }
  .direction-label {
    font-family: 'Space Mono', monospace;
    font-size: 0.75rem;
    color: var(--accent);
    letter-spacing: 1px;
  }

  /* Progress bar */
  .prog-wrap { margin-top: 8px; }
  .prog-track {
    height: 6px;
    background: var(--border);
    border-radius: 99px;
    overflow: hidden;
  }
  .prog-fill {
    height: 100%;
    background: linear-gradient(90deg, var(--accent), #7c5cfc);
    border-radius: 99px;
    transition: width 0.5s ease;
    width: 0%;
  }
  .prog-text {
    display: flex;
    justify-content: space-between;
    font-family: 'Space Mono', monospace;
    font-size: 0.65rem;
    color: var(--dim);
    margin-top: 6px;
  }

  /* Speed slider */
  .speed-row {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-top: 8px;
  }
  input[type=range] {
    flex: 1;
    -webkit-appearance: none;
    background: var(--border);
    height: 4px;
    border-radius: 99px;
    outline: none;
  }
  input[type=range]::-webkit-slider-thumb {
    -webkit-appearance: none;
    width: 18px; height: 18px;
    border-radius: 50%;
    background: var(--accent);
    cursor: pointer;
    box-shadow: 0 0 8px var(--accent);
  }
  .speed-val {
    font-family: 'Space Mono', monospace;
    font-size: 0.85rem;
    color: var(--accent);
    min-width: 56px;
    text-align: right;
  }

  /* Buttons */
  .btn-row {
    display: flex;
    gap: 10px;
    margin-top: 4px;
  }
  .btn {
    flex: 1;
    padding: 14px 8px;
    border: none;
    border-radius: 10px;
    font-family: 'Space Mono', monospace;
    font-size: 0.75rem;
    font-weight: 700;
    letter-spacing: 1px;
    cursor: pointer;
    transition: all 0.15s;
    text-transform: uppercase;
  }
  .btn:active { transform: scale(0.96); }
  .btn-start  { background: var(--ok);   color: #000; }
  .btn-pause  { background: var(--warn); color: #000; }
  .btn-reset  { background: var(--border); color: var(--text); border: 1px solid var(--dim); }

  /* Log */
  .log-box {
    font-family: 'Space Mono', monospace;
    font-size: 0.65rem;
    color: var(--dim);
    max-height: 120px;
    overflow-y: auto;
    line-height: 1.8;
    margin-top: 8px;
  }
  .log-box div { border-bottom: 1px solid var(--border); padding: 2px 0; }
  .log-box div:first-child { color: var(--accent); }

  /* Segment badge */
  .seg-badge {
    display: inline-block;
    background: var(--accent);
    color: #000;
    font-family: 'Space Mono', monospace;
    font-size: 0.7rem;
    padding: 2px 8px;
    border-radius: 99px;
    margin-top: 4px;
  }
</style>
</head>
<body>

<header>
  <h1>Nav<span>Servo</span></h1>
  <div style="font-family:'Space Mono',monospace;font-size:0.65rem;color:var(--dim);">ESP32</div>
  <div class="esp-dot" id="espDot"></div>
</header>

<div class="grid">

  <!-- Distance -->
  <div class="card">
    <div class="label">Distance</div>
    <div class="big-num" id="distVal">0.0<span class="unit">m</span></div>
    <div class="prog-wrap">
      <div class="prog-track"><div class="prog-fill" id="progFill"></div></div>
      <div class="prog-text">
        <span id="progPct">0%</span>
        <span id="totalDist">— m</span>
      </div>
    </div>
  </div>

  <!-- Direction compass -->
  <div class="card compass-wrap">
    <div class="label">Steering</div>
    <div class="compass">
      <svg viewBox="0 0 80 80" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="40" cy="40" r="38" stroke="#1e2330" stroke-width="2"/>
        <circle cx="40" cy="40" r="28" stroke="#1e2330" stroke-width="1" stroke-dasharray="3 4"/>
        <!-- Arrow -->
        <g id="arrow">
          <polygon points="40,12 46,50 40,46 34,50" fill="#00e5ff" opacity="0.9"/>
          <polygon points="40,68 34,50 40,54 46,50" fill="#1e2330"/>
        </g>
      </svg>
    </div>
    <div class="direction-label" id="dirLabel">STRAIGHT</div>
  </div>

  <!-- Speed -->
  <div class="card wide">
    <div class="label">Speed</div>
    <div class="speed-row">
      <input type="range" id="speedSlider" min="1" max="120" step="1" value="10">
      <div class="speed-val" id="speedLabel">10 km/h</div>
    </div>
    <div style="font-family:'Space Mono',monospace;font-size:0.65rem;color:var(--dim);margin-top:6px;">
      ≈ <span id="speedMs">2.78</span> m/s
    </div>
  </div>

  <!-- Controls -->
  <div class="card wide">
    <div class="btn-row">
      <button class="btn btn-start" onclick="ctrl('start')">▶ Start</button>
      <button class="btn btn-pause" onclick="ctrl('pause')">⏸ Pause</button>
      <button class="btn btn-reset" onclick="ctrl('reset')">⏹ Reset</button>
    </div>
  </div>

  <!-- Segment info -->
  <div class="card">
    <div class="label">Segment</div>
    <div class="big-num" id="segNum">—</div>
    <div><span class="seg-badge" id="totalSegs">— total</span></div>
  </div>

  <!-- Angle -->
  <div class="card">
    <div class="label">Servo Angle</div>
    <div class="big-num" id="angleVal">90<span class="unit">°</span></div>
    <div style="font-family:'Space Mono',monospace;font-size:0.65rem;color:var(--dim);margin-top:4px;">
      dev: <span id="devVal">0.0°</span>
    </div>
  </div>

  <!-- Log -->
  <div class="card wide">
    <div class="label">Log</div>
    <div class="log-box" id="logBox"></div>
  </div>

</div>

<script>
const slider = document.getElementById('speedSlider');
const speedLabel = document.getElementById('speedLabel');
const speedMs = document.getElementById('speedMs');

slider.addEventListener('input', () => {
  const kmh = parseInt(slider.value);
  speedLabel.textContent = kmh + ' km/h';
  speedMs.textContent = (kmh / 3.6).toFixed(2);
});

slider.addEventListener('change', () => {
  fetch('/api/control', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({action:'set_speed', kmh: parseInt(slider.value)})
  });
});

function ctrl(action) {
  fetch('/api/control', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({action})
  });
}

// Arrow rotation: deviation_deg maps directly to arrow rotation
// positive = right = clockwise, negative = left = counter-clockwise
function setArrow(dev) {
  const arrow = document.getElementById('arrow');
  const rot = Math.max(-60, Math.min(60, dev));
  arrow.style.transform = `rotate(${rot}deg)`;

  const lbl = document.getElementById('dirLabel');
  if (Math.abs(dev) < 1)      lbl.textContent = 'STRAIGHT';
  else if (dev > 0)            lbl.textContent = `RIGHT +${dev.toFixed(1)}°`;
  else                         lbl.textContent = `LEFT ${dev.toFixed(1)}°`;
}

async function poll() {
  try {
    const r = await fetch('/api/state');
    const d = await r.json();

    document.getElementById('distVal').innerHTML =
      d.elapsed_dist.toFixed(1) + '<span class="unit">m</span>';
    document.getElementById('progFill').style.width = d.progress_pct + '%';
    document.getElementById('progPct').textContent  = d.progress_pct.toFixed(1) + '%';
    document.getElementById('totalDist').textContent = d.total_dist + ' m';

    document.getElementById('segNum').textContent   = d.current_segment;
    document.getElementById('totalSegs').textContent = d.total_segments + ' total';

    document.getElementById('angleVal').innerHTML =
      d.current_angle + '<span class="unit">°</span>';
    document.getElementById('devVal').textContent   = d.current_deviation.toFixed(2) + '°';

    setArrow(d.current_deviation);

    const dot = document.getElementById('espDot');
    dot.className = 'esp-dot ' + (d.esp32_status === 'ok' ? 'ok' : d.esp32_status === 'error' ? 'error' : '');

    const logBox = document.getElementById('logBox');
    logBox.innerHTML = d.log.map(l => `<div>${l}</div>`).join('');
  } catch(e) {}
}

setInterval(poll, 500);
poll();
</script>
</body>
</html>"""

if __name__ == "__main__":
    add_log(f"ESP32 target: {ESP32_URL}")
    add_log(f"Open http://<your-laptop-ip>:{args.port} on your phone")
=======
"""
Navigation Servo Server
========================
- Reads a route CSV (segment, from_index, to_index, ..., distance_m, bearing_deg, deviation_deg)
- Tracks elapsed distance using  D = speed × time
- When cumulative distance crosses a segment boundary → sends servo angle to ESP32
- Serves a slick web UI accessible from your phone on the same network

Run:
    pip install flask requests
    python server.py --csv route.csv --esp32 192.168.x.x

Then open  http://<your-laptop-ip>:5000  on your phone.
"""

import argparse
import csv
import threading
import time
import math
import requests
from datetime import datetime
from flask import Flask, jsonify, request, render_template_string

# ── Args ──────────────────────────────────────────────────────────
parser = argparse.ArgumentParser()
parser.add_argument("--csv",    default="C://Users//nayan//Desktop//HolyTrails//Navigation//route.csv",      help="Path to route CSV file")
parser.add_argument("--esp32",  default="192.168.1.100",  help="ESP32 IP address")
parser.add_argument("--port",   default=5000, type=int,   help="Flask server port")
args = parser.parse_args()

ESP32_URL    = f"http://{args.esp32}/servo"
CENTER_ANGLE = 90   # servo center = 0 deviation

# ── State (thread-safe via lock) ──────────────────────────────────
lock = threading.Lock()
state = {
    "running":          False,
    "speed_ms":         1.0,       # m/s
    "elapsed_dist":     0.0,       # metres travelled so far
    "current_segment":  0,
    "current_deviation":0.0,
    "current_angle":    CENTER_ANGLE,
    "start_time":       None,
    "last_tick":        None,
    "segments":         [],        # list of dicts from CSV
    "total_dist":       0.0,
    "esp32_status":     "unknown", # ok | error | unknown
    "log":              [],
}

# ── CSV Loading ───────────────────────────────────────────────────
def load_csv(path):
    segments = []
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            cumulative = 0.0
            for row in reader:
                seg = {
                    "segment":      int(row["segment"]),
                    "distance_m":   float(row["distance_m"]),
                    "deviation_deg":float(row["deviation_deg"]),
                    "cumulative_m": cumulative,   # distance at START of this segment
                }
                cumulative += float(row["distance_m"])
                seg["end_m"] = cumulative         # distance at END of this segment
                segments.append(seg)
        add_log(f"Loaded {len(segments)} segments, total {cumulative:.1f} m")
        return segments, cumulative
    except Exception as e:
        add_log(f"ERROR loading CSV: {e}")
        return [], 0.0

def add_log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    entry = f"[{ts}] {msg}"
    print(entry)
    with lock:
        state["log"].insert(0, entry)
        if len(state["log"]) > 50:
            state["log"].pop()

# ── Servo Sender ──────────────────────────────────────────────────
def send_servo(angle):
    angle = max(0, min(180, angle))
    try:
        r = requests.post(ESP32_URL, json={"angle": angle}, timeout=2)
        if r.status_code == 200:
            state["esp32_status"] = "ok"
        else:
            state["esp32_status"] = "error"
            add_log(f"ESP32 returned HTTP {r.status_code}")
    except Exception as e:
        state["esp32_status"] = "error"
        add_log(f"ESP32 unreachable: {e}")

# ── Navigation Thread ─────────────────────────────────────────────
def nav_thread():
    add_log("Navigation thread started")
    last_segment = -1

    while True:
        time.sleep(0.1)   # 100 ms tick

        with lock:
            if not state["running"]:
                continue
            if not state["segments"]:
                continue

            now       = time.time()
            dt        = now - state["last_tick"]
            state["last_tick"] = now

            speed     = state["speed_ms"]
            dist_inc  = speed * dt
            state["elapsed_dist"] += dist_inc

            # Find which segment we're in
            elapsed    = state["elapsed_dist"]
            segments   = state["segments"]
            total_dist = state["total_dist"]

            if elapsed >= total_dist:
                # Route complete
                state["running"] = False
                state["current_segment"] = len(segments) - 1
                add_log("✅ Route complete!")
                continue

            seg_idx = 0
            for i, seg in enumerate(segments):
                if elapsed >= seg["cumulative_m"]:
                    seg_idx = i
                else:
                    break

            state["current_segment"] = seg_idx
            seg = segments[seg_idx]

            # Fire servo only when segment changes
            if seg_idx != last_segment:
                dev   = seg["deviation_deg"]
                angle = CENTER_ANGLE + int(round(dev))
                angle = max(0, min(180, angle))

                direction = "STRAIGHT"
                if dev > 0.5:
                    direction = f"RIGHT +{dev:.1f}°"
                elif dev < -0.5:
                    direction = f"LEFT {dev:.1f}°"

                add_log(f"Segment {seg_idx} → {direction} → servo {angle}°")

                state["current_deviation"] = dev
                state["current_angle"]     = angle
                last_segment               = seg_idx

                # Send in background so lock isn't held during network call
                threading.Thread(target=send_servo, args=(angle,), daemon=True).start()

nav = threading.Thread(target=nav_thread, daemon=True)
nav.start()

# ── Flask App ─────────────────────────────────────────────────────
app = Flask(__name__)

@app.route("/")
def index():
    return render_template_string(HTML_UI)

@app.route("/api/state")
def api_state():
    with lock:
        segs = state["segments"]
        seg_idx = state["current_segment"]
        seg = segs[seg_idx] if segs else {}
        progress = 0.0
        if state["total_dist"] > 0:
            progress = min(100.0, state["elapsed_dist"] / state["total_dist"] * 100)
        return jsonify({
            "running":           state["running"],
            "speed_ms":          state["speed_ms"],
            "speed_kmh":         round(state["speed_ms"] * 3.6, 2),
            "elapsed_dist":      round(state["elapsed_dist"], 2),
            "total_dist":        round(state["total_dist"], 2),
            "progress_pct":      round(progress, 1),
            "current_segment":   state["current_segment"],
            "total_segments":    len(segs),
            "current_deviation": state["current_deviation"],
            "current_angle":     state["current_angle"],
            "esp32_status":      state["esp32_status"],
            "log":               state["log"][:10],
        })

@app.route("/api/control", methods=["POST"])
def api_control():
    data = request.json or {}
    action = data.get("action")
    with lock:
        if action == "start":
            if not state["segments"]:
                return jsonify({"ok": False, "msg": "No CSV loaded"})
            state["running"]      = True
            state["last_tick"]    = time.time()
            add_log("▶ Started")
        elif action == "pause":
            state["running"] = False
            add_log("⏸ Paused")
        elif action == "reset":
            state["running"]          = False
            state["elapsed_dist"]     = 0.0
            state["current_segment"]  = 0
            state["current_deviation"]= 0.0
            state["current_angle"]    = CENTER_ANGLE
            add_log("⏹ Reset")
            threading.Thread(target=send_servo, args=(CENTER_ANGLE,), daemon=True).start()
        elif action == "set_speed":
            kmh = float(data.get("kmh", 3.6))
            state["speed_ms"] = kmh / 3.6
            add_log(f"Speed → {kmh:.1f} km/h ({state['speed_ms']:.2f} m/s)")
        elif action == "load_csv":
            csv_path = data.get("path", args.csv)
            segs, total = load_csv(csv_path)
            state["segments"]         = segs
            state["total_dist"]       = total
            state["elapsed_dist"]     = 0.0
            state["current_segment"]  = 0
            state["running"]          = False
    return jsonify({"ok": True})

# Load CSV on startup
with lock:
    segs, total = load_csv(args.csv)
    state["segments"]   = segs
    state["total_dist"] = total

# ── HTML UI ───────────────────────────────────────────────────────
HTML_UI = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0">
<title>NavServo</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Syne:wght@400;700;800&display=swap');

  :root {
    --bg:     #0a0c10;
    --panel:  #111318;
    --border: #1e2330;
    --accent: #00e5ff;
    --warn:   #ff6b35;
    --ok:     #39ff14;
    --text:   #c8d0e0;
    --dim:    #4a5268;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }

  body {
    background: var(--bg);
    color: var(--text);
    font-family: 'Syne', sans-serif;
    min-height: 100vh;
    padding: 16px;
  }

  header {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 20px;
    padding-bottom: 16px;
    border-bottom: 1px solid var(--border);
  }
  header h1 {
    font-size: 1.6rem;
    font-weight: 800;
    letter-spacing: -0.5px;
    color: #fff;
  }
  header h1 span { color: var(--accent); }
  .esp-dot {
    width: 10px; height: 10px;
    border-radius: 50%;
    background: var(--dim);
    margin-left: auto;
    transition: background 0.3s;
    box-shadow: 0 0 8px transparent;
  }
  .esp-dot.ok    { background: var(--ok);   box-shadow: 0 0 10px var(--ok); }
  .esp-dot.error { background: var(--warn); box-shadow: 0 0 10px var(--warn); }

  .grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    margin-bottom: 12px;
  }

  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px;
  }
  .card.wide { grid-column: 1 / -1; }

  .label {
    font-size: 0.65rem;
    text-transform: uppercase;
    letter-spacing: 2px;
    color: var(--dim);
    margin-bottom: 6px;
    font-family: 'Space Mono', monospace;
  }

  .big-num {
    font-family: 'Space Mono', monospace;
    font-size: 2rem;
    font-weight: 700;
    color: #fff;
    line-height: 1;
  }
  .big-num .unit {
    font-size: 0.8rem;
    color: var(--dim);
    margin-left: 4px;
  }

  /* Compass arrow */
  .compass-wrap {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
  }
  .compass {
    width: 80px; height: 80px;
    position: relative;
  }
  .compass svg { width: 100%; height: 100%; }
  #arrow { transition: transform 0.4s cubic-bezier(.34,1.56,.64,1); transform-origin: 50% 65%; }
  .direction-label {
    font-family: 'Space Mono', monospace;
    font-size: 0.75rem;
    color: var(--accent);
    letter-spacing: 1px;
  }

  /* Progress bar */
  .prog-wrap { margin-top: 8px; }
  .prog-track {
    height: 6px;
    background: var(--border);
    border-radius: 99px;
    overflow: hidden;
  }
  .prog-fill {
    height: 100%;
    background: linear-gradient(90deg, var(--accent), #7c5cfc);
    border-radius: 99px;
    transition: width 0.5s ease;
    width: 0%;
  }
  .prog-text {
    display: flex;
    justify-content: space-between;
    font-family: 'Space Mono', monospace;
    font-size: 0.65rem;
    color: var(--dim);
    margin-top: 6px;
  }

  /* Speed slider */
  .speed-row {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-top: 8px;
  }
  input[type=range] {
    flex: 1;
    -webkit-appearance: none;
    background: var(--border);
    height: 4px;
    border-radius: 99px;
    outline: none;
  }
  input[type=range]::-webkit-slider-thumb {
    -webkit-appearance: none;
    width: 18px; height: 18px;
    border-radius: 50%;
    background: var(--accent);
    cursor: pointer;
    box-shadow: 0 0 8px var(--accent);
  }
  .speed-val {
    font-family: 'Space Mono', monospace;
    font-size: 0.85rem;
    color: var(--accent);
    min-width: 56px;
    text-align: right;
  }

  /* Buttons */
  .btn-row {
    display: flex;
    gap: 10px;
    margin-top: 4px;
  }
  .btn {
    flex: 1;
    padding: 14px 8px;
    border: none;
    border-radius: 10px;
    font-family: 'Space Mono', monospace;
    font-size: 0.75rem;
    font-weight: 700;
    letter-spacing: 1px;
    cursor: pointer;
    transition: all 0.15s;
    text-transform: uppercase;
  }
  .btn:active { transform: scale(0.96); }
  .btn-start  { background: var(--ok);   color: #000; }
  .btn-pause  { background: var(--warn); color: #000; }
  .btn-reset  { background: var(--border); color: var(--text); border: 1px solid var(--dim); }

  /* Log */
  .log-box {
    font-family: 'Space Mono', monospace;
    font-size: 0.65rem;
    color: var(--dim);
    max-height: 120px;
    overflow-y: auto;
    line-height: 1.8;
    margin-top: 8px;
  }
  .log-box div { border-bottom: 1px solid var(--border); padding: 2px 0; }
  .log-box div:first-child { color: var(--accent); }

  /* Segment badge */
  .seg-badge {
    display: inline-block;
    background: var(--accent);
    color: #000;
    font-family: 'Space Mono', monospace;
    font-size: 0.7rem;
    padding: 2px 8px;
    border-radius: 99px;
    margin-top: 4px;
  }
</style>
</head>
<body>

<header>
  <h1>Nav<span>Servo</span></h1>
  <div style="font-family:'Space Mono',monospace;font-size:0.65rem;color:var(--dim);">ESP32</div>
  <div class="esp-dot" id="espDot"></div>
</header>

<div class="grid">

  <!-- Distance -->
  <div class="card">
    <div class="label">Distance</div>
    <div class="big-num" id="distVal">0.0<span class="unit">m</span></div>
    <div class="prog-wrap">
      <div class="prog-track"><div class="prog-fill" id="progFill"></div></div>
      <div class="prog-text">
        <span id="progPct">0%</span>
        <span id="totalDist">— m</span>
      </div>
    </div>
  </div>

  <!-- Direction compass -->
  <div class="card compass-wrap">
    <div class="label">Steering</div>
    <div class="compass">
      <svg viewBox="0 0 80 80" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="40" cy="40" r="38" stroke="#1e2330" stroke-width="2"/>
        <circle cx="40" cy="40" r="28" stroke="#1e2330" stroke-width="1" stroke-dasharray="3 4"/>
        <!-- Arrow -->
        <g id="arrow">
          <polygon points="40,12 46,50 40,46 34,50" fill="#00e5ff" opacity="0.9"/>
          <polygon points="40,68 34,50 40,54 46,50" fill="#1e2330"/>
        </g>
      </svg>
    </div>
    <div class="direction-label" id="dirLabel">STRAIGHT</div>
  </div>

  <!-- Speed -->
  <div class="card wide">
    <div class="label">Speed</div>
    <div class="speed-row">
      <input type="range" id="speedSlider" min="1" max="120" step="1" value="10">
      <div class="speed-val" id="speedLabel">10 km/h</div>
    </div>
    <div style="font-family:'Space Mono',monospace;font-size:0.65rem;color:var(--dim);margin-top:6px;">
      ≈ <span id="speedMs">2.78</span> m/s
    </div>
  </div>

  <!-- Controls -->
  <div class="card wide">
    <div class="btn-row">
      <button class="btn btn-start" onclick="ctrl('start')">▶ Start</button>
      <button class="btn btn-pause" onclick="ctrl('pause')">⏸ Pause</button>
      <button class="btn btn-reset" onclick="ctrl('reset')">⏹ Reset</button>
    </div>
  </div>

  <!-- Segment info -->
  <div class="card">
    <div class="label">Segment</div>
    <div class="big-num" id="segNum">—</div>
    <div><span class="seg-badge" id="totalSegs">— total</span></div>
  </div>

  <!-- Angle -->
  <div class="card">
    <div class="label">Servo Angle</div>
    <div class="big-num" id="angleVal">90<span class="unit">°</span></div>
    <div style="font-family:'Space Mono',monospace;font-size:0.65rem;color:var(--dim);margin-top:4px;">
      dev: <span id="devVal">0.0°</span>
    </div>
  </div>

  <!-- Log -->
  <div class="card wide">
    <div class="label">Log</div>
    <div class="log-box" id="logBox"></div>
  </div>

</div>

<script>
const slider = document.getElementById('speedSlider');
const speedLabel = document.getElementById('speedLabel');
const speedMs = document.getElementById('speedMs');

slider.addEventListener('input', () => {
  const kmh = parseInt(slider.value);
  speedLabel.textContent = kmh + ' km/h';
  speedMs.textContent = (kmh / 3.6).toFixed(2);
});

slider.addEventListener('change', () => {
  fetch('/api/control', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({action:'set_speed', kmh: parseInt(slider.value)})
  });
});

function ctrl(action) {
  fetch('/api/control', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({action})
  });
}

// Arrow rotation: deviation_deg maps directly to arrow rotation
// positive = right = clockwise, negative = left = counter-clockwise
function setArrow(dev) {
  const arrow = document.getElementById('arrow');
  const rot = Math.max(-60, Math.min(60, dev));
  arrow.style.transform = `rotate(${rot}deg)`;

  const lbl = document.getElementById('dirLabel');
  if (Math.abs(dev) < 1)      lbl.textContent = 'STRAIGHT';
  else if (dev > 0)            lbl.textContent = `RIGHT +${dev.toFixed(1)}°`;
  else                         lbl.textContent = `LEFT ${dev.toFixed(1)}°`;
}

async function poll() {
  try {
    const r = await fetch('/api/state');
    const d = await r.json();

    document.getElementById('distVal').innerHTML =
      d.elapsed_dist.toFixed(1) + '<span class="unit">m</span>';
    document.getElementById('progFill').style.width = d.progress_pct + '%';
    document.getElementById('progPct').textContent  = d.progress_pct.toFixed(1) + '%';
    document.getElementById('totalDist').textContent = d.total_dist + ' m';

    document.getElementById('segNum').textContent   = d.current_segment;
    document.getElementById('totalSegs').textContent = d.total_segments + ' total';

    document.getElementById('angleVal').innerHTML =
      d.current_angle + '<span class="unit">°</span>';
    document.getElementById('devVal').textContent   = d.current_deviation.toFixed(2) + '°';

    setArrow(d.current_deviation);

    const dot = document.getElementById('espDot');
    dot.className = 'esp-dot ' + (d.esp32_status === 'ok' ? 'ok' : d.esp32_status === 'error' ? 'error' : '');

    const logBox = document.getElementById('logBox');
    logBox.innerHTML = d.log.map(l => `<div>${l}</div>`).join('');
  } catch(e) {}
}

setInterval(poll, 500);
poll();
</script>
</body>
</html>"""

if __name__ == "__main__":
    add_log(f"ESP32 target: {ESP32_URL}")
    add_log(f"Open http://<your-laptop-ip>:{args.port} on your phone")
>>>>>>> e9323a13843326f1fdfd7bb4801c81967b0c2b9e
    app.run(host="0.0.0.0", port=args.port, debug=False)