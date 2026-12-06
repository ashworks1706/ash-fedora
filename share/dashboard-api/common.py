"""Small helpers shared by every module: run a command, read a file, find Hyprland."""
import glob
import json
import os
import subprocess


def run(*cmd, env=None, timeout=20):
    """Run a command and return the CompletedProcess (stdout/stderr as text)."""
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)


def read(path, default=""):
    """A file's text, stripped, or `default` if it can't be read."""
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def hypr_env():
    """os.environ plus HYPRLAND_INSTANCE_SIGNATURE, so hyprctl works from this service."""
    env = dict(os.environ)
    if not env.get("HYPRLAND_INSTANCE_SIGNATURE"):
        runs = sorted(glob.glob(f"/run/user/{os.getuid()}/hypr/*/"), key=os.path.getmtime)
        if runs:
            env["HYPRLAND_INSTANCE_SIGNATURE"] = os.path.basename(runs[-1].rstrip("/"))
    return env


def tailscale_status():
    """`tailscale status --json` as a dict ({} if Tailscale doesn't answer)."""
    try:
        return json.loads(run("tailscale", "status", "--json", timeout=5).stdout or "{}")
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        return {}
