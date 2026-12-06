"""Home apps: `box run NAME IMAGE PORT` runs a container image as a service on the laptop.

Each app is one quadlet file, ~/.config/containers/systemd/box-app-NAME.container, which
systemd turns into box-app-NAME.service (starts at boot, restarts after a crash). The app
listens on 127.0.0.1:LOCAL (a free port from 8200-8299), and tailnet-ports makes that
https://<host>.ts.net:LOCAL on your tailnet within a few seconds. The dashboard lists
every box app on its Services page (dashboard-api/services.py reads the same files).

Data: with --data PATH, PATH in the container is kept in the podman volume box-app-NAME.
`box rm NAME` keeps that volume; `box rm NAME --data` deletes it too.

The files are not copied to the ash-fedora repo (they can hold passwords in --env).
"""
import datetime
import os
import re
import socket

from common import log_event, run

QUADLETS = os.path.expanduser("~/.config/containers/systemd")
PREFIX = "box-app-"
PORTS = range(8200, 8300)


class AppError(Exception):
    pass


def check_name(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,29}", name or ""):
        raise AppError("an app name is 1-30 characters: a-z, 0-9 and -")
    return name


def path(name):
    return os.path.join(QUADLETS, f"{PREFIX}{name}.container")


def unit(name):
    return f"{PREFIX}{name}.service"


def read(name):
    """An app's settings from its quadlet file: image, local port, description."""
    app = {"name": name, "image": None, "local": None, "desc": ""}
    with open(path(name)) as f:
        for line in f:
            key, _, value = line.strip().partition("=")
            if key == "Image":
                app["image"] = value
            elif key == "Description":
                app["desc"] = value
            elif key == "PublishPort":          # 127.0.0.1:LOCAL:PORT
                app["local"] = int(value.split(":")[1])
    return app


def list_all():
    names = sorted(f[len(PREFIX):-len(".container")] for f in os.listdir(QUADLETS)
                   if f.startswith(PREFIX) and f.endswith(".container"))
    apps = []
    for name in names:
        app = read(name)
        app["active"] = run("systemctl", "--user", "is-active", unit(name)).stdout.strip() == "active"
        apps.append(app)
    return apps


def free_port():
    used = {a["local"] for a in list_all()}
    for port in PORTS:
        if port in used:
            continue
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise AppError(f"no free port in {PORTS.start}-{PORTS.stop - 1}")


def create(name, image, port, env=(), data=None, desc=""):
    """Write the quadlet, download the image, start the app. Returns the app."""
    check_name(name)
    if os.path.exists(path(name)):
        raise AppError(f"an app named {name} exists already (box rm {name} first)")
    port = int(port)
    local = free_port()
    print(f"Downloading {image} ...", flush=True)
    pulled = run("podman", "pull", "--quiet", image, timeout=900)
    if pulled.returncode != 0:
        raise AppError(f"cannot download {image}: {pulled.stderr.strip()[-300:]}")

    lines = [
        f"# box app {name}: made by `box run` on {datetime.date.today()}. Remove with `box rm {name}`.",
        f"# Tailnet address: https://<host>.ts.net:{local} (made by tailnet-ports).",
        "[Unit]",
        f"Description={desc or name}",
        "",
        "[Container]",
        f"ContainerName={PREFIX}{name}",
        f"Image={image}",
        f"PublishPort=127.0.0.1:{local}:{port}",
        f"Label=box.app={name}",
    ]
    lines += [f"Environment={e}" for e in env]
    if data:
        lines.append(f"Volume={PREFIX}{name}:{data}")
    lines += ["", "[Service]", "Restart=always", "RestartSec=10", "",
              "[Install]", "WantedBy=default.target", ""]
    with open(path(name), "w") as f:
        f.write("\n".join(lines))
    os.chmod(path(name), 0o600)   # --env values may be passwords

    run("systemctl", "--user", "daemon-reload")
    started = run("systemctl", "--user", "start", unit(name), timeout=180)
    log_event("cli", "app-create", name, image=image, local=local, port=port)
    if started.returncode != 0:
        raise AppError(f"made {path(name)}, but it does not start. See: box logs {name}")
    return read(name)


def remove(name, delete_data=False):
    check_name(name)
    if not os.path.exists(path(name)):
        raise AppError(f"no app named {name} (box apps lists them)")
    run("systemctl", "--user", "stop", unit(name), timeout=60)
    os.remove(path(name))
    run("systemctl", "--user", "daemon-reload")
    if delete_data:
        run("podman", "volume", "rm", f"{PREFIX}{name}")
    log_event("cli", "app-remove", name, data_deleted=delete_data)


def action(name, what):
    """start, stop or restart."""
    check_name(name)
    if not os.path.exists(path(name)):
        raise AppError(f"no app named {name}")
    return run("systemctl", "--user", what, unit(name), timeout=180).returncode == 0


def update(name):
    """Download the newest image for the app's tag and restart it."""
    app = read(check_name(name))
    pulled = run("podman", "pull", "--quiet", app["image"], timeout=900)
    if pulled.returncode != 0:
        raise AppError(pulled.stderr.strip()[-300:])
    log_event("cli", "app-update", name, image=app["image"])
    return action(name, "restart")
