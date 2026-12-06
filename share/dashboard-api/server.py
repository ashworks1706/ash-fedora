#!/usr/bin/env python3
"""API for the remote dashboard: service control, live metrics, local AI, links, Room.

Listens on 127.0.0.1:8095 only. `tailscale serve` exposes it at /api on the dashboard
(https://<host>) and on the web terminal (:8445), and adds a Tailscale-User-Login header.
Only this machine's Tailscale owner is answered (Handler._authorized), and changes (POST)
are only accepted from those two pages (Origin and X-Dashboard checks in do_POST).

Log:      journalctl --user -u dashboard-api
Restart:  systemctl --user restart dashboard-api

Sections (search for "# ---" to jump between them):
  Tailscale identity   who the owner is, the page origins
  services             SERVICES: the start/stop cards on the dashboard
  metrics sampler      CPU/GPU/memory/network/thermal history (a background thread)
  info                 host facts, Tailscale peers, tmux sessions
  AI (llama-swap)      models, load/unload, token rates
  links (open-url)     links the laptop opened while locked; finish a login callback
  room                 camera, mic, speakers (the Room panel)
  HTTP                 Handler: the routes below

Routes (all under /api):
  GET  /status                  each service: running or not
  GET  /info                    host, services, peers, sessions
  GET  /metrics                 live numbers and 10 minutes of history
  GET  /ai/models, /ai/status   local AI models and what runs now
  GET  /links                   recent links from open-url
  GET  /room                    Room status, volume and use log
  GET  /room/camera             webcam stream (MJPEG), /room/listen: mic stream (MP3)
  POST /<service>/start|stop    start or stop a service from SERVICES
  POST /ai/load/<id>, /ai/unload
  POST /links/finish            open a localhost login callback on the laptop
  POST /paste-image             save an image pasted into the web terminal
  POST /room/talk, /room/play-file      play an uploaded clip or file
  POST /room/say, /room/play-url        speak text, play a link
  POST /room/stop, /room/volume         stop sound, set the volume
  POST /room/camera-mode                normal or night (low light) picture
"""
import collections
import glob
import json
import os
import platform
import re
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psutil

BIND = ("127.0.0.1", 8095)
PASTE_DIR = os.path.expanduser("~/.cache/web-paste")
IMAGE_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp"}
MAX_IMAGE = 25 * 1024 * 1024
SAMPLE_EVERY = 2          # seconds, while the dashboard is open
IDLE_EVERY = 30           # seconds, when nobody has looked for WATCH_WINDOW
WATCH_WINDOW = 60
HISTORY_SECONDS = 600     # graphs show the last 10 minutes
NVIDIA_PCI = "/sys/bus/pci/devices/0000:01:00.0"


def run(*cmd, env=None, timeout=20):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)


def read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


# ---------------------------------------------------------------- Tailscale identity

def tailscale_status():
    try:
        return json.loads(run("tailscale", "status", "--json", timeout=5).stdout or "{}")
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        return {}


_ts = tailscale_status()
HOST = os.environ.get("DASHBOARD_HOST") or (_ts.get("Self", {}).get("DNSName") or "").rstrip(".")
OWNER = os.environ.get("DASHBOARD_OWNER") or \
    _ts.get("User", {}).get(str(_ts.get("Self", {}).get("UserID")), {}).get("LoginName", "")
ORIGIN = f"https://{HOST}"
ORIGINS = {ORIGIN, ORIGIN + ":8445"}  # dashboard and web terminal


# ---------------------------------------------------------------- services

def unit_active(unit):
    return run("systemctl", "--user", "is-active", unit).stdout.strip() == "active"


def unit_action(unit, action):
    return run("systemctl", "--user", action, unit).returncode == 0


def sunshine_active():
    return run("pgrep", "-x", "sunshine").returncode == 0


def sunshine_action(action):
    if action == "stop":
        run("pkill", "-x", "sunshine")
        return True
    # Sunshine must run inside the Hyprland session to capture the screen.
    sockets = sorted(glob.glob(f"/run/user/{os.getuid()}/hypr/*/.socket.sock"), key=os.path.getmtime)
    if not sockets:
        return False
    env = dict(os.environ, HYPRLAND_INSTANCE_SIGNATURE=os.path.basename(os.path.dirname(sockets[-1])))
    return run("hyprctl", "dispatch", "exec", "sunshine-run", env=env).returncode == 0


def demo_active():
    # `demo` runs Funnel in the foreground; those sessions only appear under "Foreground"
    # in the JSON status, not in the plain-text `tailscale funnel status`.
    try:
        st = json.loads(run("tailscale", "serve", "status", "--json").stdout or "{}")
    except ValueError:
        return False
    return ":8443" in json.dumps(st.get("Foreground", {})) + json.dumps(st.get("AllowFunnel", {}))


def demo_action(action):
    if action != "stop":
        return False  # starting a public demo needs a port: `demo PORT` on the laptop
    run("pkill", "-f", "^tailscale funnel --https=8443 ")  # only the session `demo` runs (anchored)
    run("tailscale", "funnel", "--https=8443", "off")
    time.sleep(1)
    return not demo_active()


def unit(name):
    return {"status": lambda: unit_active(name), "act": lambda a: unit_action(name, a)}


SERVICES = {
    "vscode":   {**unit("code-server.service"), "name": "VS Code", "port": 8444, "local": 8080,
                 "desc": "code-server: projects, terminal and GPU in the browser"},
    "desktop":  {**unit("moonlight-web.service"), "name": "Desktop", "port": 10000, "local": 8090,
                 "desc": "Full Hyprland desktop in the browser (Moonlight Web)"},
    "terminal": {**unit("web-terminal.service"), "name": "Terminal", "port": 8445, "local": 7681,
                 "desc": "Shell in the browser, attached to your tmux sessions"},
    "models":   {**unit("llama-swap.service"), "name": "Model server", "port": 8100, "local": 8100,
                 "desc": "llama-swap: one OpenAI-compatible endpoint for every local model"},
    "hermes":   {**unit("hermes-gateway.service"), "name": "Hermes", "port": None, "local": None,
                 "desc": "Hermes agent (Discord bot); local fallback runs on the model server"},
    "excalidraw": {**unit("excalidraw.service"), "name": "Excalidraw", "port": 8448, "local": 8097,
                 "desc": "Whiteboard; drawings stay in your browser, save .excalidraw files to keep them"},
    "drive":    {**unit("gdrive-mount.service"), "name": "Google Drive", "port": None, "local": None,
                 "desc": "rclone mount of your Google Drive at ~/GoogleDrive"},
    "claude":   {**unit("claude-remote.service"), "name": "Claude Code", "port": None, "local": None,
                 "url": "https://claude.ai/code",
                 "desc": "Remote Control: Claude Code sessions on the laptop from the Claude app or claude.ai/code"},
    "sunshine": {"status": sunshine_active, "act": sunshine_action, "name": "Sunshine",
                 "port": None, "local": 47989,
                 "desc": "Streams the screen to Moonlight apps and Desktop (AMD VAAPI)"},
    "demo":     {"status": demo_active, "act": demo_action, "name": "Public demo",
                 "port": 8443, "local": None, "public": True,
                 "desc": "Public HTTPS link while demo PORT runs on the laptop"},
}


def services_view():
    return [{"id": k, "name": v["name"], "desc": v["desc"], "port": v["port"], "local": v["local"],
             "url": v.get("url"), "public": v.get("public", False), "active": v["status"]()} for k, v in SERVICES.items()]


# ---------------------------------------------------------------- metrics sampler

def amd_gpu_dir():
    for card in glob.glob("/sys/class/drm/card*/device"):
        if read(f"{card}/vendor") == "0x1002" and os.path.exists(f"{card}/gpu_busy_percent"):
            return card
    return None


AMD = amd_gpu_dir()
_lock = threading.Lock()
_history = collections.deque()
_wake = threading.Event()  # set by /metrics so an idle sampler speeds up immediately
_latest = {}
_procs = []
_last_view = 0.0          # when a client last asked for metrics
_nvidia = {"state": "unknown"}


def sample_nvidia():
    """Only query the dGPU when it's already awake and someone is watching:
    nvidia-smi wakes a runtime-suspended GPU and keeps it awake (battery)."""
    state = read(f"{NVIDIA_PCI}/power/runtime_status", "unknown")
    if state != "active":
        return {"state": state}
    if time.time() - _last_view > 30:
        return {**_nvidia, "state": "active"}
    try:
        out = run("nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,"
                  "temperature.gpu,power.draw", "--format=csv,noheader,nounits", timeout=3).stdout
        name, util, used, total, temp, power = [x.strip() for x in out.split(",")]
        return {"state": "active", "name": name, "util": float(util), "mem_used": float(used),
                "mem_total": float(total), "temp": float(temp),
                "power": float(power) if power.replace(".", "").isdigit() else None}
    except (ValueError, subprocess.TimeoutExpired):
        return {"state": "active"}


def sensors():
    temps = {}
    for name, entries in psutil.sensors_temperatures().items():
        if entries:
            temps[name] = round(entries[0].current, 1)
    fans = []
    for f in sorted(glob.glob("/sys/class/hwmon/hwmon*/fan*_input")):
        if read(f).isdigit():
            label = read(f.replace("_input", "_label")) or os.path.basename(f).replace("_input", "")
            fans.append({"name": label.replace("_fan", "").upper(), "rpm": int(read(f))})
    bat = psutil.sensors_battery()
    ac = [read(f) == "1" for f in glob.glob("/sys/class/power_supply/*/online")
          if read(os.path.join(os.path.dirname(f), "type")) == "Mains"]
    plugged = any(ac) if ac else bat.power_plugged if bat else None
    return temps, fans, ({"percent": round(bat.percent), "plugged": plugged,
                          "secs_left": bat.secsleft if bat.secsleft > 0 else None} if bat else None)


def sampler():
    global _latest, _procs, _nvidia
    psutil.cpu_percent(percpu=True)
    prev_net = psutil.net_io_counters(pernic=True)
    prev_disk = psutil.disk_io_counters()
    prev_t = time.time()
    procs = {}
    while True:
        watched = time.time() - _last_view < WATCH_WINDOW
        _wake.wait(SAMPLE_EVERY if watched else IDLE_EVERY)
        _wake.clear()
        now = time.time()
        watched = now - _last_view < WATCH_WINDOW
        dt = now - prev_t
        prev_t = now

        cores = psutil.cpu_percent(percpu=True)
        vm, sw = psutil.virtual_memory(), psutil.swap_memory()
        net = psutil.net_io_counters(pernic=True)
        rx = sum(n.bytes_recv - prev_net[k].bytes_recv for k, n in net.items() if k != "lo" and k in prev_net)
        tx = sum(n.bytes_sent - prev_net[k].bytes_sent for k, n in net.items() if k != "lo" and k in prev_net)
        prev_net = net
        disk = psutil.disk_io_counters()
        rd = (disk.read_bytes - prev_disk.read_bytes) / dt
        wr = (disk.write_bytes - prev_disk.write_bytes) / dt
        prev_disk = disk
        temps, fans, battery = sensors()
        igpu = None
        if AMD:
            igpu = {"util": int(read(f"{AMD}/gpu_busy_percent", "0") or 0),
                    "mem_used": int(read(f"{AMD}/mem_info_vram_used", "0")) / 2**20,
                    "mem_total": int(read(f"{AMD}/mem_info_vram_total", "0")) / 2**20}
        _nvidia = sample_nvidia()
        gen_tps, pp_tps = ai_rates() if watched else (None, None)

        # Process table (htop-like), only while someone is looking: scanning every
        # process is the sampler's main cost. CPU% needs two readings per process.
        current = {}
        for p in (psutil.process_iter(["pid", "name", "username", "memory_info"]) if watched else ()):
            proc = procs.get(p.pid, p)
            try:
                cpu = proc.cpu_percent(None)
                current[p.pid] = proc
                rss = p.info["memory_info"].rss if p.info["memory_info"] else 0
                current_row = (cpu, p.pid, p.info["name"], p.info["username"], rss)
                proc._row = current_row
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        procs = current
        rows = sorted((p._row for p in procs.values() if hasattr(p, "_row")), reverse=True)[:12]

        point = {
            "t": round(now), "cpu": round(sum(cores) / len(cores), 1), "mem": vm.percent,
            "swap": sw.percent, "rx": round(rx / dt), "tx": round(tx / dt),
            "disk_r": round(rd), "disk_w": round(wr),
            "igpu": igpu["util"] if igpu else None, "dgpu": _nvidia.get("util"),
            "temp_cpu": temps.get("k10temp"), "temp_gpu": temps.get("amdgpu"),
            "gen_tps": gen_tps, "pp_tps": pp_tps,
            "fan_cpu": next((f["rpm"] for f in fans if f["name"] == "CPU"), None),
            "fan_gpu": next((f["rpm"] for f in fans if f["name"] == "GPU"), None),
        }
        with _lock:
            _history.append(point)
            while _history and _history[0]["t"] < now - HISTORY_SECONDS:
                _history.popleft()
            _latest = {
                **point, "cores": cores, "load": os.getloadavg(),
                "mem_used": vm.used, "mem_total": vm.total, "swap_used": sw.used, "swap_total": sw.total,
                "disk": psutil.disk_usage("/")._asdict(), "temps": temps, "fans": fans,
                "battery": battery, "igpu_detail": igpu, "nvidia": _nvidia,
                # ACPI platform profile (set by asusctl / power-profiles): drives the fan curve
                "power_profile": read("/sys/firmware/acpi/platform_profile") or None,
            }
            if watched:
                _procs = [{"cpu": round(c, 1), "pid": pid, "name": n, "user": u, "rss": r}
                          for c, pid, n, u, r in rows]


# ---------------------------------------------------------------- info

def cpu_model():
    for line in read("/proc/cpuinfo").splitlines():
        if line.startswith("model name"):
            return line.split(":", 1)[1].strip()
    return platform.processor()


def os_name():
    for line in read("/etc/os-release").splitlines():
        if line.startswith("PRETTY_NAME="):
            return line.split("=", 1)[1].strip('"')
    return platform.system()


def tmux_sessions():
    out = run("tmux", "list-sessions", "-F",
              "#{session_name}\t#{session_windows}\t#{session_attached}\t#{session_activity}").stdout
    rows = []
    for line in out.splitlines():
        name, windows, attached, activity = line.split("\t")
        rows.append({"name": name, "windows": int(windows), "attached": int(attached),
                     "activity": int(activity)})
    return rows


def info():
    ts = tailscale_status()
    me = ts.get("Self", {})
    peers = [{"name": (p.get("DNSName") or p.get("HostName", "")).split(".")[0], "os": p.get("OS"),
              "online": p.get("Online", False), "ip": (p.get("TailscaleIPs") or [""])[0],
              "last_seen": p.get("LastSeen")}
             for p in ts.get("Peer", {}).values()]
    return {
        "hostname": socket.gethostname(), "user": os.environ.get("USER", ""),
        "os": os_name(), "kernel": platform.release(), "cpu": cpu_model(),
        "cores": psutil.cpu_count(), "mem_total": psutil.virtual_memory().total,
        "boot_time": psutil.boot_time(),
        "gpus": {"amd": bool(AMD), "nvidia": os.path.exists(NVIDIA_PCI)},
        "tailscale": {"host": HOST, "ip": (me.get("TailscaleIPs") or [""])[0], "user": OWNER,
                      "peers": sorted(peers, key=lambda p: (not p["online"], p["name"]))},
        "tmux": tmux_sessions(),
        "services": services_view(),
    }


# ---------------------------------------------------------------- AI (llama-swap)

LLM_URL = os.environ.get("LLM_URL", "http://127.0.0.1:8100")      # llama-swap


def env_value(path, key):
    """Read KEY=value from an env file (keys stay server-side, never sent to the browser)."""
    for line in read(os.path.expanduser(path)).splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def llm_key():
    return env_value("~/.config/llm/env", "LLM_API_KEY")


def upstream(url, key, data=None, timeout=10):
    req = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET")
    req.add_header("Authorization", f"Bearer {key}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    return urllib.request.urlopen(req, timeout=timeout)


def ai_models():
    """Local models from llama-swap, and which are loaded."""
    out = {"models": [], "running": [], "llm": False}
    try:
        with upstream(f"{LLM_URL}/v1/models", llm_key()) as r:
            out["models"] = [{"id": m["id"], "name": m.get("name") or m["id"],
                              "description": m.get("description", ""), "kind": "local"}
                             for m in json.load(r).get("data", [])]
        out["llm"] = True
        with upstream(f"{LLM_URL}/running", llm_key()) as r:
            out["running"] = [m.get("model") for m in json.load(r).get("running", [])
                              if m.get("state") in ("ready", "starting")]
    except (urllib.error.URLError, OSError, ValueError, KeyError):
        pass
    return out


def llm_json(path, timeout=5):
    with upstream(f"{LLM_URL}{path}", llm_key(), timeout=timeout) as r:
        return json.load(r)


# llama-server Prometheus counters (enabled with --metrics) -> short names
METRICS = {
    "llamacpp:prompt_tokens_total": "prompt_tokens",
    "llamacpp:prompt_seconds_total": "prompt_seconds",
    "llamacpp:tokens_predicted_total": "gen_tokens",
    "llamacpp:tokens_predicted_seconds_total": "gen_seconds",
    "llamacpp:n_decode_total": "decodes",
    "llamacpp:requests_processing": "processing",
    "llamacpp:requests_deferred": "deferred",
}


def model_metrics(model_id):
    out = {}
    with upstream(f"{LLM_URL}/upstream/{model_id}/metrics", llm_key(), timeout=3) as r:
        for line in r.read().decode().splitlines():
            if line and not line.startswith("#"):
                name, _, value = line.partition(" ")
                if name in METRICS:
                    out[METRICS[name]] = float(value)
    return out


def running_models():
    try:
        return [m for m in llm_json("/running", 3).get("running", []) if m.get("state") == "ready"]
    except (urllib.error.URLError, OSError, ValueError):
        return []


_ai_prev = {}  # model -> (time, gen_tokens, prompt_tokens) for live rates


def ai_rates():
    """Tokens per second across loaded models since the last call (sampler, while watched)."""
    now, gen, pp = time.time(), 0.0, 0.0
    for m in running_models():
        mid = m["model"]
        try:
            c = model_metrics(mid)
            slots = llm_json(f"/upstream/{mid}/slots", 3)
        except (urllib.error.URLError, OSError, ValueError):
            continue
        # Counters only grow when a request finishes; add in-progress tokens from the
        # slots so long replies show up live. A finished request moves from one to the
        # other, so the total stays continuous.
        busy = [x for x in slots if x.get("is_processing")]
        gen_total = c.get("gen_tokens", 0) + sum((x.get("next_token") or [{}])[0].get("n_decoded", 0) for x in busy)
        pp_total = c.get("prompt_tokens", 0) + sum(x.get("n_prompt_tokens_processed", 0) for x in busy)
        prev = _ai_prev.get(mid)
        _ai_prev[mid] = (now, gen_total, pp_total)
        if prev and now > prev[0]:
            gen += max(0, gen_total - prev[1]) / (now - prev[0])
            pp += max(0, pp_total - prev[2]) / (now - prev[0])
    return round(gen, 1), round(pp, 1)


def ai_status():
    """Models, which are loaded, and per-loaded-model details and inference stats."""
    out = ai_models()
    details = []
    for m in running_models():
        mid = m["model"]
        d = {"id": mid, "slots": [], "ctx_per_slot": None, "busy": 0}
        try:
            slots = llm_json(f"/upstream/{mid}/slots", 3)
            d["slots"] = [{"id": x.get("id"), "processing": x.get("is_processing", False)} for x in slots]
            d["ctx_per_slot"] = slots[0].get("n_ctx") if slots else None
            d["busy"] = sum(1 for x in slots if x.get("is_processing"))
        except (urllib.error.URLError, OSError, ValueError, IndexError):
            pass
        try:
            props = llm_json(f"/upstream/{mid}/props", 3)
            d["file"] = os.path.basename(props.get("model_path", ""))
            d["modalities"] = [k for k, v in (props.get("modalities") or {}).items() if v]
            d["build"] = props.get("build_info", "")
        except (urllib.error.URLError, OSError, ValueError):
            pass
        try:
            c = model_metrics(mid)
            d["stats"] = {
                "gen_tokens": int(c.get("gen_tokens", 0)),
                "prompt_tokens": int(c.get("prompt_tokens", 0)),
                "gen_tps": round(c["gen_tokens"] / c["gen_seconds"], 1) if c.get("gen_seconds") else None,
                "prompt_tps": round(c["prompt_tokens"] / c["prompt_seconds"], 1) if c.get("prompt_seconds") else None,
                "processing": int(c.get("processing", 0)),
                "deferred": int(c.get("deferred", 0)),
            }
        except (urllib.error.URLError, OSError, ValueError):
            pass
        cmd = m.get("cmd", "")
        d["gpu"] = "-ngl 0" not in cmd
        details.append(d)
    out["loaded"] = details
    return out


def ai_load(model_id):
    """Start a model by touching its upstream (llama-swap loads on first request)."""
    if model_id not in {m["id"] for m in ai_models()["models"]}:
        return False
    with upstream(f"{LLM_URL}/upstream/{model_id}/health", llm_key(), timeout=240):
        return True


# ---------------------------------------------------------------- links (open-url)

LINKS_FILE = os.path.expanduser("~/.cache/open-url/links.tsv")
LOOPBACK = {"localhost", "127.0.0.1", "::1"}


def recent_links(limit=8):
    """Links open-url sent here while you were away, newest first."""
    rows = []
    for line in read(LINKS_FILE).splitlines()[-limit:]:
        t, _, url = line.partition("\t")
        if t.isdigit() and url:
            rows.append({"t": int(t), "url": url})
    return rows[::-1]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def finish_callback(url):
    """Open a login's http://localhost:PORT/... callback from the laptop itself: on the
    Mac, localhost is the Mac. Loopback only, and redirects aren't followed."""
    parsed = urllib.parse.urlsplit(url.strip())
    if parsed.scheme != "http" or parsed.hostname not in LOOPBACK:
        return 400, {"error": "only http://localhost:PORT/... addresses"}
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(url.strip(), timeout=15) as r:
            code, body = r.status, r.read(2000)
    except urllib.error.HTTPError as e:
        code, body = e.code, e.read(2000)
    except (urllib.error.URLError, OSError) as e:
        return 502, {"error": f"nothing answered there ({getattr(e, 'reason', e)}); the login may have timed out"}
    html = re.sub(r"(?is)<(head|style|script)\b.*?</\1>", " ", body.decode(errors="replace"))
    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
    return 200, {"ok": code < 400, "status": code, "text": text[:300]}


# ---------------------------------------------------------------- room (camera, mic, speakers)
# The Room panel: watch the webcam, listen to the mic, talk or play sound on the speakers.
# A stream runs only while a page reads it, and stops after ROOM_MAX_SECONDS. While the
# camera or mic is live, Hyprland shows a red notice on the laptop screen. Each use is
# written to ROOM_LOG.

ROOM_LOG = os.path.expanduser("~/.local/state/dashboard/room.log")
ROOM_DIR = os.path.expanduser("~/.cache/dashboard-room")
ROOM_MAX_SECONDS = 600
CAMERA = "/dev/video0"
MAX_SOUND = 50 * 1024 * 1024
MAX_SAY = 500
SINK = "@DEFAULT_AUDIO_SINK@"
CAMERA_CMD = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "v4l2", "-input_format", "mjpeg",
              "-video_size", "1280x720", "-framerate", "15", "-i", CAMERA,
              "-c:v", "copy", "-bsf:v", "mjpeg2jpeg", "-f", "mpjpeg", "-"]
LISTEN_CMD = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-fflags", "nobuffer", "-f", "pulse",
              "-i", "default", "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "96k",
              "-flush_packets", "1", "-f", "mp3", "-"]
# Camera picture settings (v4l2-ctl, from v4l-utils). "night" makes a dim room visible:
# more gain and a higher gamma. The camera keeps them until it is set back or powered off.
CAMERA_MODES = {"normal": "gain=0,gamma=100", "night": "gain=100,gamma=400"}
PLAY_CMD = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "error"]
_live = {"camera": 0, "mic": 0}
_players = []
_room_lock = threading.Lock()


def room_log(who, what, detail="", seconds=None):
    os.makedirs(os.path.dirname(ROOM_LOG), mode=0o700, exist_ok=True)
    entry = {"t": time.time(), "who": who, "what": what}
    if detail:
        entry["detail"] = detail[:80]
    if seconds is not None:
        entry["seconds"] = round(seconds)
    with open(ROOM_LOG, "a") as f:
        f.write(json.dumps(entry) + "\n")


def room_history(limit=12):
    try:
        with open(ROOM_LOG) as f:
            lines = f.readlines()[-limit:]
    except OSError:
        return []
    return [json.loads(line) for line in reversed(lines) if line.strip()]


def hypr_env():
    env = dict(os.environ)
    if not env.get("HYPRLAND_INSTANCE_SIGNATURE"):
        runs = sorted(glob.glob(f"/run/user/{os.getuid()}/hypr/*/"), key=os.path.getmtime)
        if runs:
            env["HYPRLAND_INSTANCE_SIGNATURE"] = os.path.basename(runs[-1].rstrip("/"))
    return env


def room_indicator():
    """Show which of camera and mic are live as a red Hyprland notice, or clear it."""
    live = [k for k in ("camera", "mic") if _live[k]]
    env = hypr_env()
    run("hyprctl", "dismissnotify", env=env, timeout=3)
    if live:
        what = " and ".join(live)
        run("hyprctl", "notify", "0", str((ROOM_MAX_SECONDS + 5) * 1000), "rgb(e5484d)",
            f"{what[0].upper() + what[1:]} live from the dashboard", env=env, timeout=3)


def camera_mode():
    out = run("v4l2-ctl", "-d", CAMERA, "-C", "gain", timeout=3).stdout
    return "night" if re.search(r"gain:\s*[1-9]", out) else "normal"


def set_camera_mode(mode):
    return run("v4l2-ctl", "-d", CAMERA, "-c", CAMERA_MODES[mode], timeout=3).returncode == 0


def lid_state():
    for f in glob.glob("/proc/acpi/button/lid/*/state"):
        return read(f).split()[-1] if read(f).split() else "unknown"
    return "unknown"


def volume():
    out = run("wpctl", "get-volume", SINK, timeout=3).stdout
    m = re.search(r"Volume:\s*([\d.]+)", out)
    return {"volume": float(m.group(1)) if m else None, "muted": "MUTED" in out}


def players_alive():
    with _room_lock:
        _players[:] = [p for p in _players if p.poll() is None]
        return len(_players)


def room_status():
    has_camera = os.path.exists(CAMERA)
    return {"camera": has_camera, "camera_mode": camera_mode() if has_camera else None,
            "lid": lid_state(), "live": dict(_live),
            "playing": players_alive() > 0, "max_seconds": ROOM_MAX_SECONDS,
            **volume(), "log": room_history()}


def play_file(path, cleanup=True):
    """Play a sound file (or http(s) stream) on the speakers in the background."""
    args = PLAY_CMD + (["-protocol_whitelist", "http,https,tls,tcp,crypto"] if "://" in path else []) + ["-i", path]
    p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with _room_lock:
        _players.append(p)
    if cleanup:
        def remove():
            p.wait()
            try:
                os.remove(path)
            except OSError:
                pass
        threading.Thread(target=remove, daemon=True).start()


def stop_players():
    with _room_lock:
        for p in _players:
            if p.poll() is None:
                p.terminate()
        _players.clear()


def save_upload(rfile, size, suffix):
    os.makedirs(ROOM_DIR, mode=0o700, exist_ok=True)
    path = os.path.join(ROOM_DIR, f"{time.strftime('%Y%m%d-%H%M%S')}-{os.urandom(3).hex()}{suffix}")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        left = size
        while left:
            chunk = rfile.read(min(left, 1 << 16))
            if not chunk:
                break
            f.write(chunk)
            left -= len(chunk)
    return path


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _authorized(self):
        return bool(OWNER) and self.headers.get("Tailscale-User-Login") == OWNER

    def _route(self):
        path = self.path.split("?", 1)[0].rstrip("/")
        return path[4:] if path.startswith("/api") else path

    def do_GET(self):
        global _last_view
        if not self._authorized():
            return self._send(403, {"error": "forbidden"})
        route = self._route()
        if route in ("", "/status"):
            return self._send(200, {k: v["status"]() for k, v in SERVICES.items()})
        if route == "/info":
            return self._send(200, info())
        if route == "/ai/models":
            return self._send(200, ai_models())
        if route == "/ai/status":
            return self._send(200, ai_status())
        if route == "/links":
            return self._send(200, recent_links())
        if route == "/room":
            return self._send(200, room_status())
        if route in ("/room/camera", "/room/listen"):
            # Only the dashboard page itself may start a stream (not an <img> on another site).
            if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
                return self._send(403, {"error": "forbidden"})
            if route == "/room/camera":
                return self._room_stream("camera", CAMERA_CMD, "multipart/x-mixed-replace; boundary=ffmpeg")
            return self._room_stream("mic", LISTEN_CMD, "audio/mpeg")
        if route == "/metrics":
            if time.time() - _last_view >= WATCH_WINDOW:
                _wake.set()  # was idle: sample at full speed from now on
            _last_view = time.time()
            with _lock:
                return self._send(200, {"now": _latest, "history": list(_history), "procs": _procs})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        # Only the dashboard and web terminal pages may change things.
        if not self._authorized() or self.headers.get("Origin") not in ORIGINS \
                or self.headers.get("X-Dashboard") != "1":
            return self._send(403, {"error": "forbidden"})
        route = self._route()
        if route == "/paste-image":
            return self._paste_image()
        if route.startswith("/room/"):
            return self._room_post(route[len("/room/"):])
        if route == "/links/finish":
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            except ValueError:
                return self._send(400, {"error": "invalid JSON"})
            return self._send(*finish_callback(str(body.get("url", ""))))
        if route.startswith("/ai/load/"):
            try:
                return self._send(200 if ai_load(route[len("/ai/load/"):]) else 404, {"ok": True})
            except (urllib.error.URLError, OSError) as e:
                return self._send(502, {"error": str(e)})
        if route == "/ai/unload":
            try:
                with upstream(f"{LLM_URL}/unload", llm_key()):
                    return self._send(200, {"ok": True})
            except (urllib.error.URLError, OSError) as e:
                return self._send(502, {"error": str(e)})
        parts = [p for p in route.split("/") if p]
        if len(parts) != 2 or parts[0] not in SERVICES or parts[1] not in ("start", "stop"):
            return self._send(404, {"error": "not found"})
        name, action = parts
        ok = SERVICES[name]["act"](action)
        self._send(200 if ok else 500, {"ok": ok, name: SERVICES[name]["status"]()})

    def _room_stream(self, kind, cmd, ctype):
        """Stream ffmpeg's output (camera or mic) until the page closes it or the time cap."""
        who = self.headers.get("Tailscale-User-Login", "?")
        with _room_lock:
            if kind == "camera" and _live["camera"]:
                return self._send(409, {"error": "the camera is already being watched"})
            _live[kind] += 1
        start = time.time()
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        room_indicator()
        try:
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            while time.time() - start < ROOM_MAX_SECONDS:
                chunk = proc.stdout.read1(1 << 16)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except OSError:
            pass  # the page closed the stream
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
            with _room_lock:
                _live[kind] -= 1
            room_indicator()
            room_log(who, "watched" if kind == "camera" else "listened", seconds=time.time() - start)

    def _room_post(self, action):
        who = self.headers.get("Tailscale-User-Login", "?")
        size = int(self.headers.get("Content-Length") or 0)
        ctype = self.headers.get("Content-Type", "").split(";")[0].strip()
        if action in ("talk", "play-file"):
            if not ctype.startswith(("audio/", "video/")) or not 0 < size <= MAX_SOUND:
                return self._send(400, {"error": "send an audio file up to 50 MB"})
            play_file(save_upload(self.rfile, size, ".clip"))
            room_log(who, "talked" if action == "talk" else "played a file",
                     urllib.parse.unquote(self.headers.get("X-File-Name", "")) if action == "play-file" else "")
            return self._send(200, {"ok": True})
        try:
            body = json.loads(self.rfile.read(min(size, 10_000)) or b"{}")
        except ValueError:
            return self._send(400, {"error": "invalid JSON"})
        if action == "say":
            text = str(body.get("text", "")).strip()[:MAX_SAY]
            if not text:
                return self._send(400, {"error": "no text"})
            os.makedirs(ROOM_DIR, mode=0o700, exist_ok=True)
            path = os.path.join(ROOM_DIR, f"say-{os.urandom(3).hex()}.wav")
            subprocess.run(["espeak-ng", "-s", "155", "-w", path, "--stdin"], input=text.encode(),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            play_file(path)
            room_log(who, "said", text)
            return self._send(200, {"ok": True})
        if action == "play-url":
            url = str(body.get("url", "")).strip()
            if not re.match(r"^https?://[^\s]+$", url):
                return self._send(400, {"error": "give an http(s) address of a sound file or stream"})
            play_file(url, cleanup=False)
            room_log(who, "played a link", url)
            return self._send(200, {"ok": True})
        if action == "camera-mode":
            mode = body.get("mode")
            if mode not in CAMERA_MODES:
                return self._send(400, {"error": "mode is normal or night"})
            return self._send(200 if set_camera_mode(mode) else 500, {"camera_mode": camera_mode()})
        if action == "stop":
            stop_players()
            return self._send(200, {"ok": True})
        if action == "volume":
            try:
                v = min(max(float(body.get("volume")), 0.0), 1.0)
            except (TypeError, ValueError):
                return self._send(400, {"error": "volume is 0 to 1"})
            run("wpctl", "set-mute", SINK, "0", timeout=3)
            run("wpctl", "set-volume", SINK, f"{v:.2f}", timeout=3)
            return self._send(200, volume())
        return self._send(404, {"error": "not found"})

    def _paste_image(self):
        """Save an image pasted into the web terminal; reply with its path so the
        page can type it (Claude Code and most CLIs accept image file paths)."""
        ext = IMAGE_TYPES.get(self.headers.get("Content-Type", "").split(";")[0].strip())
        size = int(self.headers.get("Content-Length") or 0)
        if not ext or not 0 < size <= MAX_IMAGE:
            return self._send(400, {"error": "unsupported image"})
        os.makedirs(PASTE_DIR, mode=0o700, exist_ok=True)
        for old in glob.glob(os.path.join(PASTE_DIR, "paste-*")):  # keep a week
            if time.time() - os.path.getmtime(old) > 7 * 86400:
                os.remove(old)
        path = os.path.join(PASTE_DIR, f"paste-{time.strftime('%Y%m%d-%H%M%S')}-{os.urandom(2).hex()}.{ext}")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(self.rfile.read(size))
        self._send(200, {"path": path})

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    threading.Thread(target=sampler, daemon=True).start()
    ThreadingHTTPServer(BIND, Handler).serve_forever()
