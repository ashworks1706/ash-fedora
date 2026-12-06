"""Throwaway sandboxes for agents: `box sandbox ...` and the MCP tools.

A sandbox is a podman container named box-sbx-NAME. With crun-krun installed, each one is a
small virtual machine (libkrun); without it, a normal rootless container.

A krun virtual machine cannot take a second command once it runs (crun issue #1098), so a
sandbox is NOT kept running. Each command:
  1. is written to /.box/cmd.sh in the stopped container (podman cp),
  2. runs with `podman start --attach`: the machine boots, runs it in /work, and stops.
Files and installed packages stay between commands (the container's disk is kept).
Programs left running in the background do not.

Network: none by default. With internet=True, the sandbox is on the closed "box-sandbox"
network and reaches public websites only through the box-egress proxy (egress_proxy.py).

Every create, command and removal is written to ~/.local/state/box/box.log.
"""
import fcntl
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import time

from common import STATE, log_event, run

PREFIX = "box-sbx-"
IMAGE = "mirror.gcr.io/library/python:3.13-slim"   # python, pip and apt; change with --image
MEMORY = "1g"
CPUS = "2"
PIDS = "512"
DEFAULT_HOURS = 2          # a sandbox is removed this long after it was made...
MAX_HOURS = 24             # ...at most this long (box-reap.timer removes expired ones)
MAX_SANDBOXES = 4          # at once; the laptop has 14 GB of memory
DEFAULT_TIMEOUT = 120      # seconds a command may run
MAX_TIMEOUT = 600
MAX_OUTPUT = 50_000        # characters of output returned per command
MAX_READ = 1_000_000       # bytes read_file returns
PROXY = "http://10.89.50.2:3128"   # box-egress on the box-sandbox network
LOCKS = os.path.join(STATE, "locks")


class SandboxError(Exception):
    pass


# ---------------------------------------------------------------- helpers

def vm_runtime():
    """'krun' (a virtual machine per sandbox) when crun-krun is installed, else 'crun'."""
    return "krun" if shutil.which("krun") else "crun"


def container(name):
    return PREFIX + name


def check_name(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,29}", name or ""):
        raise SandboxError("a sandbox name is 1-30 characters: a-z, 0-9 and -")
    return name


def exists(name):
    return run("podman", "container", "exists", container(name)).returncode == 0


def require(name):
    check_name(name)
    if not exists(name):
        raise SandboxError(f"no sandbox named {name} (box sandbox ls lists them)")


class locked:
    """One command or file copy at a time per sandbox."""

    def __init__(self, name):
        os.makedirs(LOCKS, exist_ok=True)
        self.file = open(os.path.join(LOCKS, name + ".lock"), "w")

    def __enter__(self):
        fcntl.flock(self.file, fcntl.LOCK_EX)

    def __exit__(self, *exc):
        fcntl.flock(self.file, fcntl.LOCK_UN)
        self.file.close()


# ---------------------------------------------------------------- list, create, remove

def list_all():
    """Every sandbox: name, image, runtime, internet, made and expires (unix time), status."""
    out = run("podman", "ps", "-a", "--filter", "label=box.sandbox=1", "--format", "json").stdout
    sandboxes = []
    for c in json.loads(out or "[]"):
        labels = c.get("Labels") or {}
        sandboxes.append({
            "name": c["Names"][0].removeprefix(PREFIX),
            "image": c["Image"],
            "runtime": labels.get("box.runtime", "?"),
            "internet": labels.get("box.internet") == "1",
            "created": int(labels.get("box.created", "0")),
            "expires": int(labels.get("box.expires", "0")),
            "state": c.get("State", "?"),
        })
    return sorted(sandboxes, key=lambda s: s["created"])


def create(name=None, image=IMAGE, internet=False, hours=DEFAULT_HOURS, who="cli"):
    """Make a sandbox (stopped until its first command). Returns its description."""
    reap()
    name = check_name(name or "s-" + secrets.token_hex(2))
    if exists(name):
        raise SandboxError(f"a sandbox named {name} exists already")
    if len(list_all()) >= MAX_SANDBOXES:
        raise SandboxError(f"{MAX_SANDBOXES} sandboxes exist already; remove one first (box sandbox rm NAME)")
    hours = max(0.1, min(float(hours), MAX_HOURS))
    if run("podman", "image", "exists", image).returncode != 0:
        pulled = run("podman", "pull", "--quiet", image, timeout=600)
        if pulled.returncode != 0:
            raise SandboxError(f"cannot download the image {image}: {pulled.stderr.strip()[-300:]}")
    if internet and run("systemctl", "--user", "start", "box-egress").returncode != 0:
        raise SandboxError("the box-egress proxy does not start: journalctl --user -u box-egress")

    now = int(time.time())
    runtime = vm_runtime()
    cmd = ["podman", "create", "--name", container(name), "--runtime", runtime,
           "--label", "box.sandbox=1", "--label", f"box.runtime={runtime}",
           "--label", f"box.internet={int(internet)}",
           "--label", f"box.created={now}", "--label", f"box.expires={now + int(hours * 3600)}",
           "--memory", MEMORY, "--cpus", CPUS, "--pids-limit", PIDS,
           "--security-opt", "no-new-privileges", "--hostname", name]
    if internet:
        cmd += ["--network", "box-sandbox"]
        for var in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
            cmd += ["--env", f"{var}={PROXY}"]
        cmd += ["--env", "NO_PROXY=localhost,127.0.0.1", "--env", "no_proxy=localhost,127.0.0.1"]
    else:
        cmd += ["--network", "none"]
    # The command each start runs: the script `run_command` copies in, from /work.
    cmd += ["--entrypoint", "/bin/sh", image, "-c", "mkdir -p /work && cd /work && exec /bin/sh /.box/cmd.sh"]
    made = run(*cmd)
    if made.returncode != 0:
        raise SandboxError(f"podman create failed: {made.stderr.strip()[-300:]}")
    log_event(who, "create", name, image=image, internet=internet, runtime=runtime, hours=hours)
    return describe(name)


def describe(name):
    return next((s for s in list_all() if s["name"] == name), None)


def remove(name, who="cli"):
    require(name)
    run("podman", "rm", "--force", "--time", "0", container(name))
    log_event(who, "remove", name)


def reap(who="reaper"):
    """Remove sandboxes past their expiry time. Returns their names."""
    now = time.time()
    gone = []
    for s in list_all():
        if s["expires"] and s["expires"] < now:
            run("podman", "rm", "--force", "--time", "0", container(s["name"]))
            log_event(who, "expired", s["name"])
            gone.append(s["name"])
    return gone


# ---------------------------------------------------------------- commands and files

def run_command(name, command, timeout=DEFAULT_TIMEOUT, who="cli"):
    """Run a shell command in /work. Returns {exit_code, output, seconds, timed_out}."""
    require(name)
    timeout = max(1, min(int(timeout), MAX_TIMEOUT))
    with locked(name), tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "cmd.sh"), "w") as f:
            f.write(command + "\n")
        copied = run("podman", "cp", tmp + "/.", f"{container(name)}:/.box")
        if copied.returncode != 0:
            raise SandboxError(f"cannot copy the command in: {copied.stderr.strip()[-300:]}")
        start = time.time()
        timed_out = False
        try:
            # stderr goes into the same output, in order, like a terminal
            done = subprocess.run(["podman", "start", "--attach", container(name)], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
            output, code = done.stdout.decode(errors="replace"), done.returncode
        except subprocess.TimeoutExpired as e:
            run("podman", "stop", "--time", "0", container(name))
            output = (e.stdout or b"").decode(errors="replace") + f"\n[box: stopped after {timeout} s]\n"
            code, timed_out = 124, True
    seconds = round(time.time() - start, 2)
    if len(output) > MAX_OUTPUT:
        output = output[:MAX_OUTPUT // 2] + "\n[box: output shortened]\n" + output[-MAX_OUTPUT // 2:]
    log_event(who, "run", name, command=command[:500], exit_code=code, seconds=seconds)
    return {"exit_code": code, "output": output, "seconds": seconds, "timed_out": timed_out}


def inside(path):
    """A path in the sandbox; relative paths are under /work."""
    return path if path.startswith("/") else "/work/" + path


def put(name, local_path, dest="/work/", who="cli"):
    """Copy a file or folder from the laptop into the sandbox."""
    require(name)
    with locked(name):
        done = run("podman", "cp", local_path, f"{container(name)}:{inside(dest)}")
    if done.returncode != 0:
        raise SandboxError(done.stderr.strip()[-300:])
    log_event(who, "put", name, path=inside(dest))


def get(name, path, local_dest=".", who="cli"):
    """Copy a file or folder out of the sandbox onto the laptop."""
    require(name)
    with locked(name):
        done = run("podman", "cp", f"{container(name)}:{inside(path)}", local_dest)
    if done.returncode != 0:
        raise SandboxError(done.stderr.strip()[-300:])
    log_event(who, "get", name, path=inside(path))


def write_file(name, path, content, who="cli"):
    """Write text to a file in the sandbox (folders are made as needed)."""
    require(name)
    target = inside(path)
    with tempfile.TemporaryDirectory() as tmp:
        os.chmod(tmp, 0o755)  # its permissions could be applied to / in the sandbox
        # Copy a folder tree that mirrors the target's path into /, so missing folders are made.
        local = os.path.join(tmp, target.lstrip("/"))
        os.makedirs(os.path.dirname(local), exist_ok=True)
        with open(local, "w") as f:
            f.write(content)
        with locked(name):
            done = run("podman", "cp", tmp + "/.", f"{container(name)}:/")
    if done.returncode != 0:
        raise SandboxError(done.stderr.strip()[-300:])
    log_event(who, "write", name, path=target, size=len(content))
    return target


def read_file(name, path, who="cli"):
    """Read a text file from the sandbox (up to MAX_READ bytes)."""
    require(name)
    target = inside(path)
    with tempfile.TemporaryDirectory() as tmp:
        with locked(name):
            done = run("podman", "cp", f"{container(name)}:{target}", tmp + "/file")
        if done.returncode != 0:
            raise SandboxError(f"cannot read {target}: {done.stderr.strip()[-200:]}")
        local = tmp + "/file"
        if os.path.isdir(local):
            raise SandboxError(f"{target} is a folder; list it with a command such as: ls -la {target}")
        with open(local, "rb") as f:
            data = f.read(MAX_READ + 1)
    log_event(who, "read", name, path=target)
    text = data[:MAX_READ].decode(errors="replace")
    return text + ("\n[box: file shortened]" if len(data) > MAX_READ else "")
