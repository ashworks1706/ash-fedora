# Map: what runs where

Use this page to find a part of the setup when something is wrong. It lists each
running part, how it starts, its files, its log and how to restart it. Fixes for known
problems are in [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

`<host>` is the laptop's Tailscale name, `ash-fedora.tail15e2eb.ts.net`.

## Start here when something is wrong

```bash
./scripts/doctor.sh                       # health check: tools, services, placeholders
systemctl --user --failed                 # user services that failed
systemctl --failed                        # system services that failed
journalctl --user -u NAME -n 50           # the last 50 log lines of user service NAME
journalctl --user -u NAME -f              # follow its log live
systemctl --user restart NAME             # restart it
tailscale serve status                    # which https://<host>:PORT goes to which local port
remote-on                                 # put all remote access back as it should be
```

## How it starts

```
power on
└─ auto-login on tty1 (system/etc/systemd/system/getty@tty1.service.d/autologin.conf)
   └─ fish login shell → config/fish/conf.d/hyprland-autostart.fish
      └─ start-hyprland (local-bin) → Hyprland
         ├─ hyprlock (locks the screen at once; config/hypr/custom/execs.lua)
         ├─ Quickshell "ii" (bar, sidebars, cheatsheet)
         └─ sunshine-run (local-bin): Sunshine for Moonlight and, if configured, the iPad screen

systemd --user (starts at boot, because "linger" is on; no login needed)
├─ tmux, dashboard-api, web-terminal, web-terminal-theme, tailnet-ports, taildrop-receive,
│  moonlight-web, code-server, claude-remote, internal-mic-quality, gdrive-mount, llama-swap
├─ excalidash-pod, excalidash-backend, excalidash-frontend (ExcaliDash: one podman pod,
│  from config/containers/systemd/excalidash.pod and excalidash-*.container)
├─ box-egress (podman container: the web proxy for box sandboxes), box-reap.timer
├─ box-app-NAME (one podman container per app made with `box run`)
└─ hermes-gateway (Hermes agent; lives in ~/.hermes, not in this repo)

tailscaled (system service) publishes the local ports on the tailnet (tailscale serve)
```

## Desktop: Hyprland config (Lua)

Hyprland 0.57 and newer read **only** `~/.config/hypr/hyprland.lua` (repo: `config/hypr/`).
A `hyprland.conf` is ignored without any error. The layout follows end-4's dots-hyprland:

| File | What is in it |
|---|---|
| `hyprland.lua` | The entry point: loads the files below in order |
| `hyprland/env.lua`, `custom/env.lua` | Environment variables; `AQ_DRM_DEVICES` keeps the desktop on the AMD iGPU |
| `hyprland/execs.lua`, `custom/execs.lua` | Programs started at login: the bar (`qs -c ii`), hypridle, clipboard history, Sunshine |
| `hyprland/general.lua`, `custom/general.lua` | Gaps, borders, blur, animations, input, the touchpad |
| `hyprland/rules.lua`, `custom/rules.lua` | Window rules (every window floats: `custom/rules.lua`) |
| `hyprland/colors.lua` | Border colours; written by matugen from the wallpaper, do not edit |
| `hyprland/keybinds.lua`, `custom/keybinds.lua` | Keybinds. A `description = "Section: text"` puts a bind on the cheatsheet (Super+/) |
| `monitors.lua`, `workspaces.lua` | Screens; workspaces 1-6 on the laptop, 7-12 on HDMI |
| `hypridle.conf`, `hyprlock.conf` | Idle lock and lock screen (these tools still use the old format) |

- Check for mistakes: `Hyprland --verify-config`. Errors in the running session: `hyprctl configerrors`.
- From a script, dispatchers are Lua: `hyprctl dispatch 'hl.dsp.focus({ workspace = 2 })'`.
  Options: `hyprctl eval 'hl.config({ cursor = { zoom_factor = 1.5 } })'`. `hyprctl keyword` is gone.
- The bar (`config/quickshell/ii`) uses the same Lua calls in `Hyprland.dispatch(...)`. Its
  cheatsheet reads `hyprctl binds -j` (`scripts/hyprland/get_keybinds_lua.py`).

## Services

User services: their unit files are in `~/.config/systemd/user/` (repo: `config/systemd/user/`).
To see the log, run `journalctl --user -u NAME`. To restart, run `systemctl --user restart NAME`.

| Service (NAME) | What it does | Local port | Tailnet address | Main file |
|---|---|---|---|---|
| `dashboard-api` | The dashboard's backend: service start/stop, metrics, AI models, links, Laptop panel | 8095 | `https://<host>/api` | `~/.local/share/dashboard-api/server.py` |
| (static files) | The dashboard page itself | – | `https://<host>` | `~/.local/share/dashboard/` (built from `dashboard/`) |
| `web-terminal` | ttyd: a terminal in the browser, attached to tmux | 7681 | `https://<host>:8445` | `~/.local/share/web-terminal/run.sh` |
| `web-terminal-theme` | Restarts `web-terminal` when light/dark mode changes | – | – | the unit file |
| `code-server` | VS Code in the browser | 8080 | `https://<host>:8444` | `~/.config/code-server/config.yaml` |
| `moonlight-web` | The full desktop in a browser (a Moonlight client) | 8090 | `https://<host>:10000` | the unit file |
| `excalidash-*` | ExcaliDash: Excalidraw with drawings saved on the laptop (podman pod) | 8449 | `https://<host>:8449` (tailnet-ports) | `~/.config/containers/systemd/excalidash*` |
| `llama-swap` | Local AI models behind one OpenAI-style API | 8100 | `https://<host>:8100` | `~/.config/llm/llama-swap.yaml` |
| `tailnet-ports` | Makes any localhost server reachable at `https://<host>:PORT` | 1024–32767 | same port | `~/.local/bin/tailnet-ports` |
| `tmux` | The tmux server that kitty, SSH and the web terminal share | – | – | `~/.tmux.conf` |
| `taildrop-receive` | Saves files sent with Taildrop to `~/Downloads` | – | – | the unit file |
| `claude-remote` | Claude Code Remote Control | – | – | the unit file |
| `gdrive-mount` | Google Drive at `~/GoogleDrive` (rclone) | – | – | the unit file |
| `internal-mic-quality` | Sets the internal mic's hardware gain at boot | – | – | `~/.local/bin/internal-mic-quality` |
| `hermes-gateway` | Hermes agent (Discord bot) | – | – | `~/.hermes/config.yaml` (not in this repo) |
| `box-egress` | The only way out to the internet for `box sandbox new --internet` sandboxes: public websites only | 3128 on the closed `box-sandbox` network | – | `~/.local/share/box/egress_proxy.py` |
| `box-reap.timer` | Removes expired box sandboxes every 15 minutes | – | – | `box sandbox reap` |
| `box-app-NAME` | An app made with `box run NAME IMAGE PORT` | 8200–8299 | same port (tailnet-ports) | `~/.config/containers/systemd/box-app-NAME.container` |

Started by Hyprland, not by systemd. Their logs are files, not the journal:

| Program | What it does | Ports | Config | Log |
|---|---|---|---|---|
| Sunshine (main) | Streams the laptop screen to Moonlight | 47984–48010 | `~/.config/sunshine/` | `~/.config/sunshine/sunshine.log` |
| Sunshine (iPad) | Streams the virtual iPad screen | 48084–48110 | `~/.config/sunshine-ipad/` | `~/.config/sunshine-ipad/sunshine.log` |
| Quickshell `ii` | Bar, sidebars, cheatsheet | – | `~/.config/quickshell/ii/` | `qs -c ii` output; `coredumpctl list quickshell` |

## Commands (local-bin → `~/.local/bin`)

Each script starts with a comment that tells what it does and how to use it.

| Command | Does |
|---|---|
| `t [NAME]` | Attach to a tmux session (from SSH: `ssh -t ash@ash-fedora t`) |
| `kitty-tmux` | kitty's shell: reattaches to a free tmux session |
| `tmux-server-start` | Starts the tmux server (run by `tmux.service`) |
| `start-hyprland` | Starts Hyprland from the tty1 login |
| `sunshine-run` | Runs Sunshine (and the iPad instance) and restarts it after a crash |
| `laptop-screen status\|brightness N\|light on\|off` | The laptop display: brightness, and the white light for the camera |
| `ipad-display on\|off\|status\|pair PIN` | The virtual iPad monitor; `pair` enters Moonlight's PIN |
| `remote-on` / `remote-off` | Turn all remote access on / off (off stays off after reboots) |
| `demo PORT` | Share `localhost:PORT` publicly until Ctrl+C |
| `tailnet-ports` | Run by `tailnet-ports.service` (see above) |
| `open-url URL` | Default browser; when the laptop is locked, the link goes to Links on the dashboard |
| `asu-vpn on\|off\|status` | ASU VPN (Cisco Secure Client) |
| `box sandbox ...`, `box run ...`, `box apps`, `box log` | Sandboxes for agents, and home apps in one command. See `~/.local/share/box/README.md` |
| `internal-mic-quality` | Run by `internal-mic-quality.service` |
| `code-server-python-tools` | Run before code-server starts: Python tools for its Python extension |

## The dashboard API (server.py)

`~/.local/share/dashboard-api/` holds one Python file per topic. `server.py` lists them
and holds every route, in the tables `GET_ROUTES`, `STREAM_ROUTES` and `POST_ROUTES`:

| File | Topic |
|---|---|
| `server.py` | Routes and the HTTP server (start here) |
| `identity.py` | Who may use the API, and from which pages |
| `services.py` | The service cards and their start/stop (add a service here) |
| `metrics.py` | The live graphs (a background sampler) |
| `info.py` | Host facts, Tailscale devices, tmux sessions |
| `ai.py` | Local AI models (llama-swap) |
| `links.py` | Links from `open-url`, finishing a login |
| `paste.py` | Images pasted into the web terminal |
| `laptop.py` | Camera, microphone, speakers, screen (the Laptop panel) |
| `common.py` | Helpers: run a command, read a file, find Hyprland |

The dashboard page has the same split: `dashboard/components/panels/` holds one file per
panel, named like the panel. Requests come only through `tailscale serve`, which adds the
`Tailscale-User-Login` header. The API answers only the laptop's owner. It accepts
changes (POST) only from the dashboard and web terminal pages.

## box: sandboxes and apps

`box` is one command with two jobs. Its code and full guide are in `~/.local/share/box/` (repo: `share/box/`, start with
`README.md`). What it did, with who asked (you, an agent through `box mcp`, or the expiry timer): `box log`.

- **Sandboxes** (`box sandbox ...`, and the `box` MCP server in Claude Code): throwaway machines for agents.
  No network by default; `--internet` allows public websites only, through `box-egress`.
- **Apps** (`box run NAME IMAGE PORT`): a container image as a service, on the tailnet, on the dashboard.

## Laptop panel log

The Laptop panel's log of who watched, listened, played sound or turned on the light is
`~/.local/state/dashboard/laptop.log` (one JSON line per use).

## Files that are not in the repo, on purpose

| File | Holds |
|---|---|
| `~/.config/sunshine/sunshine_state.json`, `~/.config/sunshine-ipad/sunshine_state.json` | Sunshine web login and paired devices |
| `~/.config/sunshine-ipad/webui.env` | The iPad instance's web login (used by `ipad-display pair`) |
| `~/.config/code-server/config.yaml` | code-server password |
| `~/.config/llm/env` | llama-swap API key |
| `~/.config/quickshell/ii/secrets/` | GitHub token for the bar widget |
| `~/.hermes/` | Hermes agent: config, tokens, Discord patch |
| `~/.config/containers/systemd/box-app-*.container` | Apps made with `box run` (can hold passwords in `Environment=`) |

## Ports at a glance

| Port | Who |
|---|---|
| 443 | Dashboard (`tailscale serve` → static files and 8095) |
| 7681 → 8445 | Web terminal |
| 8080 → 8444 | VS Code |
| 8090 → 10000 | Moonlight Web |
| 8095 | Dashboard API |
| 8449 | ExcaliDash (tailnet-ports) |
| 8100 | Local AI (llama-swap) |
| 8200–8299 | Apps made with `box run` (same port on the tailnet) |
| 8443 | `demo PORT` (public, only while it runs) |
| 47984–48010 | Sunshine (main) |
| 48084–48110 | Sunshine (iPad) |
| 40000–40100/udp | Moonlight Web video |
