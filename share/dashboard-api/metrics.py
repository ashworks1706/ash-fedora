"""Live metrics for the dashboard graphs: CPU, memory, GPUs, network, disk, temperatures, fans.

A background thread (sampler) takes a sample every SAMPLE_EVERY seconds while the dashboard
is open, and every IDLE_EVERY seconds otherwise. It keeps HISTORY_SECONDS of samples.
"""
import collections
import glob
import os
import subprocess
import threading
import time

import psutil

import ai
from common import read, run

SAMPLE_EVERY = 2          # seconds, while the dashboard is open
IDLE_EVERY = 30           # seconds, when nobody has looked for WATCH_WINDOW
WATCH_WINDOW = 60
HISTORY_SECONDS = 600     # graphs show the last 10 minutes
NVIDIA_PCI = "/sys/bus/pci/devices/0000:01:00.0"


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
        gen_tps, pp_tps = ai.rates() if watched else (None, None)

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


def snapshot():
    """What GET /metrics returns. Asking for it also tells the sampler someone is watching."""
    global _last_view
    if time.time() - _last_view >= WATCH_WINDOW:
        _wake.set()  # was idle: sample at full speed from now on
    _last_view = time.time()
    with _lock:
        return {"now": _latest, "history": list(_history), "procs": _procs}


def start():
    threading.Thread(target=sampler, daemon=True).start()
