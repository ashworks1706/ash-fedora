"""Facts about the machine for the dashboard header and side panels (GET /info)."""
import os
import platform
import socket

import psutil

import metrics
import services
from common import read, run, tailscale_status
from identity import HOST, OWNER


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
        "gpus": {"amd": bool(metrics.AMD), "nvidia": os.path.exists(metrics.NVIDIA_PCI)},
        "tailscale": {"host": HOST, "ip": (me.get("TailscaleIPs") or [""])[0], "user": OWNER,
                      "peers": sorted(peers, key=lambda p: (not p["online"], p["name"]))},
        "tmux": tmux_sessions(),
        "services": services.view(),
    }
