"""Helpers shared by the box files: run a command, and the activity log."""
import json
import os
import subprocess
import time

STATE = os.path.expanduser("~/.local/state/box")
LOG = os.path.join(STATE, "box.log")   # one JSON line per action, newest last


def run(*cmd, timeout=120):
    """Run a command; return the CompletedProcess (text). Never raises for a non-zero exit."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, "", f"{cmd[0]}: timed out after {timeout} s")


def log_event(who, action, target, **details):
    """Add a line to the box log: who (cli, mcp, reaper), what, on which sandbox or app."""
    os.makedirs(STATE, exist_ok=True)
    line = {"t": int(time.time()), "who": who, "action": action, "target": target, **details}
    with open(LOG, "a") as f:
        f.write(json.dumps(line) + "\n")
