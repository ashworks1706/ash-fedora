#!/usr/bin/env python3
"""The dashboard's API: service control, live metrics, local AI, links, the laptop's hardware.

Listens on 127.0.0.1:8095 only. `tailscale serve` exposes it at /api on the dashboard
(https://<host>) and on the web terminal (:8445), and adds a Tailscale-User-Login header.
Only this machine's Tailscale owner is answered, and changes (POST) are only accepted
from those two pages (see `allowed` below).

Log:      journalctl --user -u dashboard-api
Restart:  systemctl --user restart dashboard-api

Files (one topic each):
  server.py     this file: the routes and the HTTP server
  identity.py   the owner and the page addresses that may make changes
  services.py   the service cards and their start/stop
  metrics.py    the live graphs (a background sampler)
  info.py       host facts, Tailscale devices, tmux sessions
  ai.py         local AI models (llama-swap)
  links.py      links open-url saved while the laptop was locked
  paste.py      images pasted into the web terminal
  laptop.py     camera, microphone, speakers, screen (the Laptop panel)
  common.py     helpers: run a command, read a file, find Hyprland
"""
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import ai
import info
import laptop
import links
import metrics
import paste
import services
from identity import ORIGINS, OWNER

BIND = ("127.0.0.1", int(os.environ.get("DASHBOARD_API_PORT", "8095")))


# ---------------------------------------------------------------- GET routes
# path -> function that returns the JSON answer

GET_ROUTES = {
    "/status":     lambda: {name: s["status"]() for name, s in services.all_services().items()},
    "/info":       info.info,
    "/metrics":    metrics.snapshot,
    "/ai/models":  ai.models,
    "/ai/status":  ai.status,
    "/links":      links.recent,
    "/laptop":     laptop.status,
}

# path -> (kind, command whose output is streamed, content type). Laptop camera and mic.
STREAM_ROUTES = {
    "/laptop/camera/stream": ("camera", laptop.CAMERA_STREAM_CMD, laptop.CAMERA_STREAM_TYPE),
    "/laptop/mic/stream":    ("mic", laptop.MIC_STREAM_CMD, laptop.MIC_STREAM_TYPE),
}


# ---------------------------------------------------------------- POST routes
# Each takes the request and returns (HTTP status, JSON answer).
# Also POST /<service>/start|stop for each entry of services.all_services() (see do_POST).

def post_links_finish(req):
    return links.finish_callback(str(req.json().get("url", "")))


def post_ai_unload(req):
    try:
        return 200, {"ok": ai.unload()}
    except (urllib.error.URLError, OSError) as e:
        return 502, {"error": str(e)}


def post_paste_image(req):
    size = int(req.headers.get("Content-Length") or 0)
    if not 0 < size <= paste.MAX_IMAGE:
        return 400, {"error": "unsupported image"}
    path = paste.save(req.rfile.read(size), req.content_type())
    return (200, {"path": path}) if path else (400, {"error": "unsupported image"})


def post_camera_mode(req):
    mode = req.json().get("mode")
    if mode not in laptop.CAMERA_MODES:
        return 400, {"error": "mode is normal or night"}
    ok = laptop.set_camera_mode(mode)
    return (200 if ok else 500), {"mode": laptop.camera_mode()}


def post_speakers_upload(req, what):
    """Play an uploaded clip (talk) or sound file (play-file)."""
    size = int(req.headers.get("Content-Length") or 0)
    if not req.content_type().startswith(("audio/", "video/")) or not 0 < size <= laptop.MAX_UPLOAD:
        return 400, {"error": "send an audio file up to 50 MB"}
    laptop.play(laptop.save_upload(req.rfile, size))
    laptop.log_use(req.who(), what, urllib.parse.unquote(req.headers.get("X-File-Name", "")))
    return 200, {"ok": True}


def post_speakers_say(req):
    text = str(req.json().get("text", "")).strip()[:laptop.MAX_SAY]
    if not text:
        return 400, {"error": "no text"}
    laptop.say(text)
    laptop.log_use(req.who(), "said", text)
    return 200, {"ok": True}


def post_speakers_play_url(req):
    url = str(req.json().get("url", "")).strip()
    if not re.match(r"^https?://\S+$", url):
        return 400, {"error": "give an http(s) address of a sound file or stream"}
    laptop.play(url, delete_after=False)
    laptop.log_use(req.who(), "played a link", url)
    return 200, {"ok": True}


def post_speakers_stop(req):
    laptop.stop_sound()
    return 200, {"ok": True}


def post_speakers_volume(req):
    try:
        laptop.set_volume(float(req.json().get("volume")))
    except (TypeError, ValueError):
        return 400, {"error": "volume is 0 to 1"}
    return 200, laptop.volume()


def post_screen_brightness(req):
    try:
        ok = laptop.set_brightness(int(req.json().get("percent")))
    except (TypeError, ValueError):
        return 400, {"error": "percent is 0 to 100"}
    return (200 if ok else 500), laptop.screen()


def post_screen_light(req):
    on = bool(req.json().get("on"))
    ok = laptop.set_light(on)
    laptop.log_use(req.who(), "turned the screen light " + ("on" if on else "off"))
    return (200 if ok else 500), laptop.screen()


POST_ROUTES = {
    "/links/finish":               post_links_finish,
    "/ai/unload":                  post_ai_unload,
    "/paste-image":                post_paste_image,
    "/laptop/camera/mode":         post_camera_mode,
    "/laptop/speakers/talk":       lambda req: post_speakers_upload(req, "talked"),
    "/laptop/speakers/play-file":  lambda req: post_speakers_upload(req, "played a file"),
    "/laptop/speakers/say":        post_speakers_say,
    "/laptop/speakers/play-url":   post_speakers_play_url,
    "/laptop/speakers/stop":       post_speakers_stop,
    "/laptop/speakers/volume":     post_speakers_volume,
    "/laptop/screen/brightness":   post_screen_brightness,
    "/laptop/screen/light":        post_screen_light,
}


# ---------------------------------------------------------------- HTTP server

class Handler(BaseHTTPRequestHandler):
    # --- helpers used by the routes

    def who(self):
        return self.headers.get("Tailscale-User-Login", "?")

    def content_type(self):
        return self.headers.get("Content-Type", "").split(";")[0].strip()

    def json(self):
        """The request body as a dict ({} if empty or not JSON)."""
        size = min(int(self.headers.get("Content-Length") or 0), 10_000)
        try:
            body = json.loads(self.rfile.read(size) or b"{}")
        except ValueError:
            return {}
        return body if isinstance(body, dict) else {}

    def send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def path_only(self):
        """/api/laptop?x=1 -> /laptop"""
        path = self.path.split("?", 1)[0].rstrip("/")
        return path[4:] if path.startswith("/api") else path

    # --- access rules

    def is_owner(self):
        return bool(OWNER) and self.headers.get("Tailscale-User-Login") == OWNER

    def from_our_pages(self):
        """A change must come from the dashboard or web terminal page itself."""
        return self.headers.get("Origin") in ORIGINS and self.headers.get("X-Dashboard") == "1"

    def same_site(self):
        """Streams may only be opened by our own pages (not an <img> on another site)."""
        return self.headers.get("Sec-Fetch-Site", "same-origin") in ("same-origin", "none")

    # --- requests

    def do_GET(self):
        if not self.is_owner():
            return self.send(403, {"error": "forbidden"})
        path = self.path_only()
        if path in GET_ROUTES:
            return self.send(200, GET_ROUTES[path]())
        if path in STREAM_ROUTES:
            if not self.same_site():
                return self.send(403, {"error": "forbidden"})
            return self.stream(*STREAM_ROUTES[path])
        self.send(404, {"error": "not found"})

    def do_POST(self):
        if not (self.is_owner() and self.from_our_pages()):
            return self.send(403, {"error": "forbidden"})
        path = self.path_only()
        if path in POST_ROUTES:
            return self.send(*POST_ROUTES[path](self))
        if path.startswith("/ai/load/"):
            try:
                return self.send(200 if ai.load(path[len("/ai/load/"):]) else 404, {"ok": True})
            except (urllib.error.URLError, OSError) as e:
                return self.send(502, {"error": str(e)})
        # /<service>/start or /<service>/stop
        parts = [p for p in path.split("/") if p]
        known = services.all_services()
        if len(parts) == 2 and parts[0] in known and parts[1] in ("start", "stop"):
            service = known[parts[0]]
            ok = service["act"](parts[1])
            return self.send(200 if ok else 500, {"ok": ok, parts[0]: service["status"]()})
        self.send(404, {"error": "not found"})

    def stream(self, kind, cmd, content_type):
        """Send a command's output (camera or mic) until the page closes it or the time cap."""
        if not laptop.stream_begin(kind):
            return self.send(409, {"error": f"the {kind} is already in use"})
        start = time.time()
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            while time.time() - start < laptop.MAX_STREAM_SECONDS:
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
            laptop.stream_end(kind)
            laptop.log_use(self.who(), "watched" if kind == "camera" else "listened",
                           seconds=time.time() - start)

    def log_message(self, fmt, *args):
        pass  # no access log; errors still go to the journal


if __name__ == "__main__":
    metrics.start()
    ThreadingHTTPServer(BIND, Handler).serve_forever()
