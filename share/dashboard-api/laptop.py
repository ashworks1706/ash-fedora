"""The laptop's own hardware, for the Laptop panel: camera, microphone, speakers, screen.

  Camera      stream the webcam (MJPEG); "night" mode brightens a dark room (v4l2-ctl)
  Microphone  stream the mic (MP3)
  Speakers    play a recorded clip, a file or a link (ffplay); speak text (espeak-ng); volume (wpctl)
  Screen      brightness and the white "light" screen, through local-bin/laptop-screen

Safeguards: a stream runs only while a page reads it and stops after MAX_STREAM_SECONDS.
While the camera or mic is live, Hyprland shows a red notice on the laptop screen.
Every use is written to USE_LOG (one JSON line each).
"""
import glob
import json
import os
import re
import subprocess
import threading
import time

from common import hypr_env, read, run

USE_LOG = os.path.expanduser("~/.local/state/dashboard/laptop.log")
UPLOAD_DIR = os.path.expanduser("~/.cache/dashboard-laptop")
MAX_STREAM_SECONDS = 600
MAX_UPLOAD = 50 * 1024 * 1024
MAX_SAY = 500

# ---------------------------------------------------------------- camera

CAMERA = "/dev/video0"
CAMERA_STREAM_CMD = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "v4l2", "-input_format", "mjpeg",
                     "-video_size", "1280x720", "-framerate", "15", "-i", CAMERA,
                     "-c:v", "copy", "-bsf:v", "mjpeg2jpeg", "-f", "mpjpeg", "-"]
CAMERA_STREAM_TYPE = "multipart/x-mixed-replace; boundary=ffmpeg"
# "night" makes a dim room visible: more gain and a higher gamma. The camera keeps the
# setting until it is set back or powered off.
CAMERA_MODES = {"normal": "gain=0,gamma=100", "night": "gain=100,gamma=400"}


def camera_mode():
    out = run("v4l2-ctl", "-d", CAMERA, "-C", "gain", timeout=3).stdout
    return "night" if re.search(r"gain:\s*[1-9]", out) else "normal"


def set_camera_mode(mode):
    return run("v4l2-ctl", "-d", CAMERA, "-c", CAMERA_MODES[mode], timeout=3).returncode == 0


def lid():
    for f in glob.glob("/proc/acpi/button/lid/*/state"):
        words = read(f).split()
        return words[-1] if words else "unknown"   # "open" or "closed"
    return "unknown"

# ---------------------------------------------------------------- microphone

MIC_STREAM_CMD = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-fflags", "nobuffer", "-f", "pulse",
                  "-i", "default", "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "96k",
                  "-flush_packets", "1", "-f", "mp3", "-"]
MIC_STREAM_TYPE = "audio/mpeg"

# ---------------------------------------------------------------- live streams (camera and mic)

_live = {"camera": 0, "mic": 0}   # open streams of each kind
_lock = threading.Lock()


def stream_begin(kind):
    """Count a new stream; False if it can't start (only one camera viewer at a time)."""
    with _lock:
        if kind == "camera" and _live["camera"]:
            return False
        _live[kind] += 1
    show_live_notice()
    return True


def stream_end(kind):
    with _lock:
        _live[kind] -= 1
    show_live_notice()


def show_live_notice():
    """A red Hyprland notice on the laptop while the camera or mic is live; cleared after."""
    live = [name for name in ("camera", "mic") if _live[name]]
    env = hypr_env()
    run("hyprctl", "dismissnotify", env=env, timeout=3)
    if live:
        what = " and ".join(live)
        run("hyprctl", "notify", "0", str((MAX_STREAM_SECONDS + 5) * 1000), "rgb(e5484d)",
            f"{what[0].upper() + what[1:]} live from the dashboard", env=env, timeout=3)

# ---------------------------------------------------------------- speakers

SINK = "@DEFAULT_AUDIO_SINK@"
PLAY_CMD = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "error"]
_players = []   # ffplay processes that may still play


def volume():
    out = run("wpctl", "get-volume", SINK, timeout=3).stdout   # "Volume: 0.30 [MUTED]"
    m = re.search(r"Volume:\s*([\d.]+)", out)
    return {"volume": float(m.group(1)) if m else None, "muted": "MUTED" in out}


def set_volume(level):
    """Set the speaker volume (0.0-1.0) and unmute."""
    run("wpctl", "set-mute", SINK, "0", timeout=3)
    run("wpctl", "set-volume", SINK, f"{min(max(level, 0.0), 1.0):.2f}", timeout=3)


def playing():
    with _lock:
        _players[:] = [p for p in _players if p.poll() is None]
        return bool(_players)


def play(source, delete_after=True):
    """Play a sound file, or an http(s) stream, in the background."""
    args = PLAY_CMD + (["-protocol_whitelist", "http,https,tls,tcp,crypto"] if "://" in source else [])
    p = subprocess.Popen(args + ["-i", source],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with _lock:
        _players.append(p)
    if delete_after:
        def delete_when_done():
            p.wait()
            try:
                os.remove(source)
            except OSError:
                pass
        threading.Thread(target=delete_when_done, daemon=True).start()


def stop_sound():
    with _lock:
        for p in _players:
            if p.poll() is None:
                p.terminate()
        _players.clear()


def say(text):
    """Speak text on the speakers (espeak-ng)."""
    os.makedirs(UPLOAD_DIR, mode=0o700, exist_ok=True)
    path = os.path.join(UPLOAD_DIR, f"say-{os.urandom(3).hex()}.wav")
    subprocess.run(["espeak-ng", "-s", "155", "-w", path, "--stdin"], input=text.encode(),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    play(path)


def save_upload(rfile, size):
    """Copy an uploaded clip or file to UPLOAD_DIR (private) and return its path."""
    os.makedirs(UPLOAD_DIR, mode=0o700, exist_ok=True)
    path = os.path.join(UPLOAD_DIR, f"{time.strftime('%Y%m%d-%H%M%S')}-{os.urandom(3).hex()}.clip")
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

# ---------------------------------------------------------------- screen (local-bin/laptop-screen)


def screen():
    """Brightness, display on/off, locked, white light on/off, from `laptop-screen status`."""
    out = run("laptop-screen", "status", timeout=5).stdout   # brightness=40 display=on locked=yes light=off
    fields = dict(pair.split("=", 1) for pair in out.split() if "=" in pair)
    return {"brightness": int(fields["brightness"]) if fields.get("brightness", "").isdigit() else None,
            "display": fields.get("display") == "on", "locked": fields.get("locked") == "yes",
            "light": fields.get("light") == "on"}


def set_brightness(percent):
    return run("laptop-screen", "brightness", str(min(max(percent, 0), 100)), timeout=5).returncode == 0


def set_light(on):
    return run("laptop-screen", "light", "on" if on else "off", timeout=10).returncode == 0

# ---------------------------------------------------------------- use log


def log_use(who, what, detail="", seconds=None):
    os.makedirs(os.path.dirname(USE_LOG), mode=0o700, exist_ok=True)
    entry = {"t": time.time(), "who": who, "what": what}
    if detail:
        entry["detail"] = detail[:80]
    if seconds is not None:
        entry["seconds"] = round(seconds)
    with open(USE_LOG, "a") as f:
        f.write(json.dumps(entry) + "\n")


def recent_uses(limit=12):
    try:
        with open(USE_LOG) as f:
            lines = f.readlines()[-limit:]
    except OSError:
        return []
    return [json.loads(line) for line in reversed(lines) if line.strip()]

# ---------------------------------------------------------------- status (GET /laptop)


def status():
    has_camera = os.path.exists(CAMERA)
    return {
        "camera": {"present": has_camera, "mode": camera_mode() if has_camera else None,
                   "lid": lid(), "live": _live["camera"] > 0},
        "mic": {"live": _live["mic"] > 0},
        "speakers": {**volume(), "playing": playing()},
        "screen": screen(),
        "max_stream_seconds": MAX_STREAM_SECONDS,
        "log": recent_uses(),
    }
