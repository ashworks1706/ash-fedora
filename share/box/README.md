# box

Two tools in one command:

- **Sandboxes**: throwaway Linux machines for agents (and you) to run code in.
- **Apps**: run a container image as a home app on your tailnet in one command.

Run `box --help` for every command. Every action is logged; `box log` shows the last ones.

## Files

| File | What it does |
|---|---|
| `~/.local/bin/box` | The command. Starts `box.py`. |
| `box.py` | The command line: reads the arguments, prints results. |
| `sandbox.py` | Sandboxes: make, run a command, copy files, list, remove, expire. |
| `apps.py` | Apps: write the container file, start, stop, update, remove. |
| `mcp_server.py` | `box mcp`: the sandbox tools for agents (MCP over stdin/stdout). |
| `egress_proxy.py` | The web proxy that `--internet` sandboxes use. Runs in the `box-egress` container. |
| `common.py` | Run a command; write the log. |
| `~/.config/containers/systemd/box-sandbox.network` | The closed network for `--internet` sandboxes. |
| `~/.config/containers/systemd/box-egress.container` | The proxy container. |
| `~/.config/systemd/user/box-reap.timer` and `.service` | Remove expired sandboxes every 15 minutes. |
| `~/.config/containers/systemd/box-app-NAME.container` | One per app made by `box run`. Not in the repo (may hold passwords). |
| `~/.local/state/box/box.log` | The log: one JSON line per action, with who did it (cli, mcp, reaper). |

## Sandboxes

```bash
box sandbox new demo --internet        # public websites allowed (pip, apt, git over https)
box sandbox run demo -- pip install requests
box sandbox put demo ./script.py       # copied to /work/script.py
box sandbox run demo -- python3 script.py
box sandbox get demo /work/out.csv .
box sandbox rm demo
```

### How a sandbox works

- A sandbox is a podman container named `box-sbx-NAME`.
- With the `crun-krun` package installed, each sandbox is a small virtual machine (libkrun) with its own kernel. Without it, it is a normal rootless container. `box sandbox ls` shows which (`krun` or `crun`).
- A krun virtual machine cannot take a new command once it runs. So a sandbox stays **stopped**. Each command is copied in as `/.box/cmd.sh`, then `podman start --attach` boots the sandbox, runs the command in `/work`, and the sandbox stops again.
- Files and installed packages stay between commands. Programs left running in the background do not.
- Limits (in `sandbox.py`): 1 GB of memory, 2 CPUs, 4 sandboxes at once, commands stop after 120 s (`--timeout`, at most 600), sandboxes are removed after 2 hours (`--hours`, at most 24).

### Network

- **Default: no network at all.**
- **`--internet`:** the sandbox is on the `box-sandbox` network, which has no route out and no DNS. Its only way out is the `box-egress` proxy at `10.89.50.2:3128` (set as `HTTP_PROXY` and `HTTPS_PROXY` in the sandbox).
- The proxy passes on ports 80 and 443 to public addresses only. It refuses this laptop, Tailscale addresses and `*.ts.net` names, and home-network addresses.
- Why: a container with normal network access can reach the dashboard through the laptop's own tailnet address, and the dashboard treats that as you. That includes the camera and the microphone.
- The proxy log shows every request and whether it was allowed: `journalctl --user -u box-egress`.

### Agents

`box mcp` offers six tools: `sandbox_create`, `sandbox_exec`, `sandbox_write_file`, `sandbox_read_file`, `sandbox_list`, `sandbox_destroy`. Agents get sandboxes only, never apps or anything else on the laptop.

Claude Code has it already (`claude mcp add --scope user box -- box mcp`). Check it with `claude mcp get box`.

## Apps

```bash
box run notes ghcr.io/example/notes:1.2 3000 --data /app/data --desc "My notes"
box apps                    # name, running or stopped, tailnet address, image
box logs notes
box update notes            # download the newest image for the same tag, restart
box rm notes                # the data volume box-app-notes is kept
box rm notes --data         # ...or deleted too
```

How an app works:

- `box run` picks a free local port from 8200 to 8299.
- It writes `~/.config/containers/systemd/box-app-NAME.container`. systemd turns that into `box-app-NAME.service`, which starts at boot and restarts after a crash.
- The app listens on `127.0.0.1:PORT`. `tailnet-ports` then makes it `https://<host>.ts.net:PORT` on your tailnet, within about 5 seconds.
- The dashboard's Services page lists every box app, with Start and Stop buttons. `dashboard-api/services.py` reads the same files.
- Prefer an image tag with a version (`:1.2`) over `:latest`, so `box update` does not jump to a new major version.

## When something is wrong

| Problem | Check |
|---|---|
| `box sandbox new --internet` says the proxy does not start | `systemctl --user status box-egress`, then `journalctl --user -u box-egress` |
| A site is refused in an `--internet` sandbox | `journalctl --user -u box-egress -n 20` says why. Only ports 80 and 443 to public addresses are allowed. |
| `pip` or `apt` hangs in an `--internet` sandbox | They must use the proxy. In the sandbox: `env \| grep -i proxy`. |
| A sandbox shows `crun`, not `krun` | Install the VM runtime: `sudo dnf install crun-krun`. Then make new sandboxes; old ones keep their runtime. |
| An app does not start | `box logs NAME`. The container file: `~/.config/containers/systemd/box-app-NAME.container`. |
| An app has no tailnet address | `systemctl --user status tailnet-ports`. A port in `~/.config/tailnet-ports/skip` is not served. |
| What did an agent do? | `box log 50`. Lines with `mcp` came from an agent. |
