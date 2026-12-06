"""The service cards on the dashboard: SERVICES, with how to check and start/stop each one.

To add a service: add an entry to SERVICES. A systemd user unit only needs unit("NAME.service").
Apps made with `box run` are added on their own (box_apps below reads their quadlet files).
"""
import glob
import json
import os
import time

from common import run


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
    # Hyprland 0.57+ (Lua): dispatch takes a Lua call, not "exec CMD".
    return run("hyprctl", "dispatch", 'hl.dsp.exec_cmd("sunshine-run")', env=env).returncode == 0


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


def excalidash_action(action):
    # ExcaliDash is a podman pod of two containers. Starting the frontend starts the
    # backend and the pod too; stopping the pod stops all of them.
    return unit_action("excalidash-frontend.service" if action == "start" else "excalidash-pod.service", action)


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
    "excalidash": {"status": lambda: unit_active("excalidash-frontend.service"), "act": excalidash_action,
                   "name": "ExcaliDash", "port": 8449, "local": 8449,
                   "desc": "Excalidraw with drawings saved on the laptop: the same drawings on every device"},
    "excalidraw": {**unit("excalidraw.service"), "name": "Excalidraw (old)", "port": 8448, "local": 8097,
                   "desc": "The old whiteboard: drawings stay in each browser. Export them, import into ExcaliDash"},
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


BOX_QUADLETS = os.path.expanduser("~/.config/containers/systemd")


def box_apps():
    """Apps made with `box run NAME IMAGE PORT`: one box-app-NAME.container file each.
    tailnet-ports serves each one on the tailnet at the same port as its local port."""
    apps = {}
    for path in sorted(glob.glob(os.path.join(BOX_QUADLETS, "box-app-*.container"))):
        name = os.path.basename(path)[len("box-app-"):-len(".container")]
        desc, local = "", None
        with open(path) as f:
            for line in f:
                key, _, value = line.strip().partition("=")
                if key == "Description":
                    desc = value
                elif key == "PublishPort":          # 127.0.0.1:LOCAL:PORT
                    local = int(value.split(":")[1])
        apps["box-" + name] = {**unit(f"box-app-{name}.service"), "name": name, "port": local, "local": local,
                               "desc": f"{desc} (box app; remove with: box rm {name})"}
    return apps


def all_services():
    """SERVICES plus the box apps."""
    return {**SERVICES, **box_apps()}


def view():
    return [{"id": k, "name": v["name"], "desc": v["desc"], "port": v["port"], "local": v["local"],
             "url": v.get("url"), "public": v.get("public", False), "active": v["status"]()}
            for k, v in all_services().items()]
