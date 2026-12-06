#!/usr/bin/env python3
"""box: throwaway sandboxes for agents, and home apps in one command.

  box sandbox new [NAME] [--internet] [--image IMG] [--hours N]
  box sandbox run NAME -- COMMAND...      run a command in /work
  box sandbox shell NAME                  type commands one at a time (each one boots the sandbox)
  box sandbox put NAME LOCAL [DEST]       copy into the sandbox (DEST defaults to /work/)
  box sandbox get NAME PATH [LOCAL]       copy out of the sandbox
  box sandbox ls | rm NAME | reap

  box run NAME IMAGE PORT [-e K=V]... [--data PATH] [--desc TEXT]
  box apps | start NAME | stop NAME | restart NAME | update NAME | logs NAME | rm NAME [--data]

  box mcp                                 the sandbox tools for agents (MCP on stdin/stdout)
  box log [N]                             the last N actions (default 20)

Files: ~/.local/share/box/ (this folder; README.md explains how it works).
Run by: you, agents (through `box mcp`), and box-reap.timer (removes expired sandboxes).
"""
import argparse
import datetime
import json
import os
import shlex
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

import apps  # noqa: E402
import sandbox  # noqa: E402
from common import LOG  # noqa: E402


def when(unix):
    return datetime.datetime.fromtimestamp(unix).strftime("%a %H:%M")


def tailnet_host():
    out = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True).stdout
    try:
        return json.loads(out)["Self"]["DNSName"].rstrip(".")
    except (ValueError, KeyError):
        return "<host>.ts.net"


# ---------------------------------------------------------------- sandbox commands

def sandbox_main(a):
    if a.what == "new":
        s = sandbox.create(a.name, a.image, a.internet, a.hours)
        kind = "a virtual machine (krun)" if s["runtime"] == "krun" else "a container (install crun-krun for a VM)"
        print(f"Made sandbox {s['name']}: {kind}, {'public websites only' if s['internet'] else 'no network'}, "
              f"removed {when(s['expires'])}.")
        print(f"  box sandbox run {s['name']} -- python3 --version")
    elif a.what == "run":
        command = a.command
        if not command:
            sys.exit("give a command: box sandbox run NAME -- COMMAND")
        done = sandbox.run_command(a.name, shlex.join(command) if len(command) > 1 else command[0], a.timeout)
        sys.stdout.write(done["output"])
        sys.exit(done["exit_code"])
    elif a.what == "shell":
        sandbox.require(a.name)
        print(f"Commands run in {a.name}:/work, one at a time. Ctrl+D to leave.")
        while True:
            try:
                line = input(f"{a.name}$ ")
            except EOFError:
                print()
                return
            if line.strip():
                done = sandbox.run_command(a.name, line)
                sys.stdout.write(done["output"])
                if done["exit_code"]:
                    print(f"[exit {done['exit_code']}]")
    elif a.what == "put":
        sandbox.put(a.name, a.local, a.dest or "/work/")
    elif a.what == "get":
        sandbox.get(a.name, a.path, a.local or ".")
    elif a.what == "ls":
        rows = sandbox.list_all()
        if not rows:
            print("No sandboxes.  box sandbox new  makes one.")
        for s in rows:
            net = "internet" if s["internet"] else "no network"
            print(f"{s['name']:<14} {s['runtime']:<5} {net:<10} made {when(s['created'])}  "
                  f"removed {when(s['expires'])}  {s['image']}")
    elif a.what == "rm":
        sandbox.remove(a.name)
        print(f"Removed {a.name}.")
    elif a.what == "reap":
        gone = sandbox.reap()
        if gone:
            print("Removed expired:", " ".join(gone))


# ---------------------------------------------------------------- app commands

def app_main(a):
    if a.cmd == "run":
        app = apps.create(a.name, a.image, a.port, a.env, a.data, a.desc)
        print(f"{a.name} is running: https://{tailnet_host()}:{app['local']}  (local: http://127.0.0.1:{app['local']})")
        print("The tailnet address appears within about 5 seconds. It is also on the dashboard.")
    elif a.cmd == "apps":
        rows = apps.list_all()
        if not rows:
            print("No apps.  box run NAME IMAGE PORT  makes one.")
        host = tailnet_host()
        for app in rows:
            state = "running" if app["active"] else "stopped"
            print(f"{app['name']:<16} {state:<8} https://{host}:{app['local']:<6} {app['image']}")
    elif a.cmd in ("start", "stop", "restart"):
        if not apps.action(a.name, a.cmd):
            sys.exit(f"{a.cmd} failed. See: box logs {a.name}")
    elif a.cmd == "update":
        if not apps.update(a.name):
            sys.exit(f"restart failed. See: box logs {a.name}")
    elif a.cmd == "logs":
        os.execvp("journalctl", ["journalctl", "--user", "-u", apps.unit(a.name), "-n", "80", "--no-pager"])
    elif a.cmd == "rm":
        apps.remove(a.name, a.data)
        print(f"Removed {a.name}." + ("" if a.data else f" Its data volume {apps.PREFIX}{a.name} is kept, if any."))


# ---------------------------------------------------------------- arguments

def parser():
    p = argparse.ArgumentParser(prog="box", description="Sandboxes for agents, and home apps.")
    sub = p.add_subparsers(dest="cmd", required=True)

    sb = sub.add_parser("sandbox", help="throwaway sandboxes").add_subparsers(dest="what", required=True)
    new = sb.add_parser("new", help="make a sandbox")
    new.add_argument("name", nargs="?")
    new.add_argument("--internet", action="store_true", help="public websites only, through the egress proxy")
    new.add_argument("--image", default=sandbox.IMAGE)
    new.add_argument("--hours", type=float, default=sandbox.DEFAULT_HOURS)
    r = sb.add_parser("run", help="run a command")
    r.add_argument("name")
    r.add_argument("--timeout", type=int, default=sandbox.DEFAULT_TIMEOUT)
    r.add_argument("command", nargs="*", help="after --, so its own options are not read by box")
    sb.add_parser("shell", help="type commands").add_argument("name")
    put = sb.add_parser("put", help="copy into the sandbox")
    put.add_argument("name"), put.add_argument("local"), put.add_argument("dest", nargs="?")
    get = sb.add_parser("get", help="copy out of the sandbox")
    get.add_argument("name"), get.add_argument("path"), get.add_argument("local", nargs="?")
    sb.add_parser("ls", help="list sandboxes")
    sb.add_parser("rm", help="delete a sandbox").add_argument("name")
    sb.add_parser("reap", help="delete expired sandboxes")

    run = sub.add_parser("run", help="run an image as a home app")
    run.add_argument("name"), run.add_argument("image")
    run.add_argument("port", type=int, help="the port the app listens on inside its container")
    run.add_argument("-e", "--env", action="append", default=[], metavar="KEY=VALUE")
    run.add_argument("--data", metavar="PATH", help="keep this folder of the container in a volume")
    run.add_argument("--desc", default="", help="one line for the dashboard")
    sub.add_parser("apps", help="list apps")
    for name in ("start", "stop", "restart", "update", "logs"):
        sub.add_parser(name, help=f"{name} an app").add_argument("name")
    rm = sub.add_parser("rm", help="remove an app")
    rm.add_argument("name"), rm.add_argument("--data", action="store_true", help="delete its data volume too")

    sub.add_parser("mcp", help="MCP server for agents (stdin/stdout)")
    sub.add_parser("log", help="recent actions").add_argument("n", nargs="?", type=int, default=20)
    return p


def main():
    a = parser().parse_args()
    try:
        if a.cmd == "sandbox":
            sandbox_main(a)
        elif a.cmd == "mcp":
            import mcp_server
            mcp_server.serve()
        elif a.cmd == "log":
            if os.path.exists(LOG):
                with open(LOG) as f:
                    for line in f.readlines()[-a.n:]:
                        e = json.loads(line)
                        rest = {k: v for k, v in e.items() if k not in ("t", "who", "action", "target")}
                        print(when(e["t"]), f"{e['who']:<7} {e['action']:<12} {e['target']:<14}", json.dumps(rest))
        else:
            app_main(a)
    except (sandbox.SandboxError, apps.AppError) as e:
        sys.exit(f"box: {e}")


if __name__ == "__main__":
    main()
