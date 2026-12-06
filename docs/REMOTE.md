# Remote access (Mac / iPhone → this laptop)

Everything runs on the laptop and is reachable only from your own Tailscale
devices, except a public `demo` link, which exists only while you run it.

## Setup

```bash
./scripts/install.sh          # configs, units, scripts (no root)
./scripts/setup-remote.sh     # packages, Tailscale, firewall, services (sudo)
./scripts/install-system.sh   # optional: lid awake on AC, auto-login to a locked desktop
```

In the Tailscale admin console, allow Serve/Funnel and HTTPS certificates if prompted.
Pair Moonlight (iPhone app) and Moonlight Web once via Sunshine's web UI at
`https://localhost:47990` (PIN tab) on the laptop.

## What you get

| Address (tailnet only) | What |
|---|---|
| `https://<host>.ts.net` | [Dashboard](../dashboard/README.md): services with start/stop, live graphs, processes, sessions, devices, commands, docs |
| `https://<host>.ts.net:8444` | VS Code in the browser (code-server) |
| `https://<host>.ts.net:10000` | Full desktop in the browser (Moonlight Web) |
| `https://<host>.ts.net:8445` | Terminal in the browser (ttyd → your tmux sessions) |
| `https://<host>.ts.net:8449` | [ExcaliDash](#excalidash): Excalidraw, the same drawings on every device |
| `https://<host>.ts.net:8448` | The old [Excalidraw](#excalidraw-old) (drawings stay in each browser) |
| `https://<host>.ts.net:PORT` | Any server you run on the laptop on localhost (`npm run dev`, a Python app), forwarded automatically |
| Moonlight app → `<host>` | Full desktop, lowest latency |
| `ssh -t <user>@<host> t` | Pick a tmux session (same ones as on the laptop) |
| Claude app / `claude.ai/code` → `<host>` | Claude Code on the laptop ([Remote Control](#claude-code-from-anywhere)) |
| `https://<host>.ts.net:8443` | **Public** link while `demo PORT` runs |

## Commands (installed to `~/.local/bin`)

| Command | Does |
|---|---|
| `t [NAME]` | Attach to a tmux session picker, or session NAME |
| `demo PORT` | Share `localhost:PORT` publicly over HTTPS until Ctrl+C |
| `remote-off` / `remote-on` | Turn all remote access off (stays off) / back on |
| `asu-vpn [on\|off\|status]` | ASU VPN from any terminal: `on` opens Cisco Secure Client on the laptop; sign in + Duo through Desktop (ASU SSO only works in that window) |
| `open-url URL` | The default browser: Brave at the laptop; when it's locked (or on SSH) puts the link in **Links** on the dashboard instead |
| `kitty-tmux` | kitty's shell: reattach to a free tmux session |

## Web terminal

`https://<host>.ts.net:8445` runs `t`, so it opens the same tmux sessions as kitty and SSH.

- Font and colors match kitty (JetBrains Mono Nerd Font, served by the page). Colors follow the
  desktop's light/dark setting: `web-terminal-theme.service` restarts ttyd when it changes, and the
  page reconnects to the same tmux session.
- **Images:** paste (Cmd+V) or drop an image; it is saved on the laptop and its path is
  typed in. Claude Code attaches an image when you paste its path. Saved under
  `~/.cache/web-paste/`, private, deleted after 7 days.
- **Copy:** select with the mouse or tmux copy mode and it lands in your local clipboard
  (OSC 52). Option+drag makes a plain browser selection.
- Option works as Alt (tmux prefix `Option+A`).

Over plain SSH from a Mac, add this to `~/.zshrc` to send a clipboard image:

```bash
limg() {  # send the clipboard image to the laptop; copies its path for Cmd+V
  local f="/tmp/clip-$(date +%s).png"
  osascript -e "set f to open for access POSIX file \"$f\" with write permission" \
            -e 'write (the clipboard as «class PNGf») to f' -e 'close access f' || return
  scp -q "$f" <user>@<host>:.cache/web-paste/ && rm "$f" &&
  printf '/home/<user>/.cache/web-paste/%s' "$(basename "$f")" | pbcopy &&
  echo "Image sent: Cmd+V pastes its path"
}
```

## VS Code in the browser: closing the tab

A browser tab *is* the VS Code window, so a closed tab can't be reattached; reopening it
starts a new window in about a second, on the last folder. What carries over:

- **Terminals** keep running and reconnect with their processes and recent output.
- **Open editors, layout and unsaved edits** are restored.
- **Extensions restart.** Anything running inside one stops, including Claude Code or
  Codex *panel* chats (their history stays; resume it). Run long agent work in a terminal
  (`claude` in tmux, or [Remote Control](#claude-code-from-anywhere)) instead.

Closing the tab asks first ("Leave site?"), so it doesn't happen by accident. A window
that only *disconnects* (the Mac sleeps, Wi-Fi drops) resumes exactly as it was, extensions
included, for up to 7 days (`reconnection-grace-time` in `~/.config/code-server/config.yaml`).
code-server-only settings live in `~/.local/share/code-server/Machine/settings.json`.

## Your own servers

Anything you start on the laptop on localhost (the default for Vite, Next.js, uvicorn,
Flask, Jupyter) is at `https://<host>.ts.net:PORT` on your Tailscale devices within ~10 s,
fully, not just read-only. `tailnet-ports.service` runs Caddy on the laptop's Tailscale
addresses, same port, with Tailscale's HTTPS certificate like the other services, until
the server stops. Caddy hands requests to the app as `localhost:PORT` (Host and Origin
rewritten, redirects mapped back), so apps that only trust localhost (loupe, Vite,
Django, Jupyter) work without changes.

- Covers ports 1024-32767 opened by your own processes; skips ports the remote setup
  already serves, VS Code's and Cisco's internals, and anything listed (one per line)
  in `~/.config/tailnet-ports/skip`.
- A server on `0.0.0.0` isn't proxied: it's reachable directly at `http://<host>:PORT`
  (`tailscale0` is a trusted firewall zone).
- Log: `journalctl --user -u tailnet-ports`. Tailnet only; for a public link use `demo PORT`.

## Logins while you're away

Anything on the laptop that opens a web page (`gh auth login`, `gcloud auth login`, OAuth in
your projects) goes through `open-url`. When the screen is locked, which happens after 5
idle minutes, or the command runs over SSH, the page isn't opened on the laptop. Instead it
appears in **Links** on the dashboard; open it on your Mac and sign in.

If the login then ends on a `http://localhost:PORT/...` page that won't load (on the Mac,
localhost is the Mac), copy that address into **Links → Finish**: the laptop opens it and
the login completes. Tools with a code-on-a-web-page option (`gh`, `gcloud --no-browser`)
don't need this step.

Not covered: apps that sign in inside their own window, like the ASU VPN (Cisco). Use
`asu-vpn on` and finish in Desktop.

## Claude Code from anywhere

`claude-remote.service` keeps Claude Code's Remote Control running on the laptop. In the
Claude iPhone app or at `claude.ai/code` on the Mac, pick the **`<host>`** environment and
start a session: it runs on the laptop with your files, shell, `tailscale`, `systemctl`,
projects and local models, the same as Claude Code in kitty.

- **Nothing is exposed:** the laptop connects out to Anthropic; no port, no Funnel, no
  Tailscale needed on the phone. Access is your Claude account.
- **You approve risky actions** from the app (default permission mode). Change it with
  `--permission-mode` in the unit if you want fewer prompts.
- Sessions start in `~/projects` (Claude Code never trusts `~` itself) and can work anywhere.
- Turn on once: `systemctl --user enable --now claude-remote` (or the dashboard's
  **Claude Code** card). `remote-off` stops it with the rest; logs:
  `journalctl --user -u claude-remote`.

A Tailscale MCP server isn't used: those manage the tailnet (devices, ACLs) rather than the
machine, and the Claude app calls connectors from Anthropic's servers, which can't reach
tailnet-only addresses. Claude Code on the laptop already has the `tailscale` CLI.

## How it fits together

- **Tailscale** (system service) carries everything: SSH, Taildrop, `serve` for HTTPS.
- **tmux** runs as `tmux.service`, not inside a login, so SSH disconnects and closing
  kitty never kill sessions; tmux-continuum restores them at boot.
- **Sunshine** starts with Hyprland and encodes on the **AMD iGPU (VAAPI)**: on this
  hybrid G14 the screen is drawn there, and NVENC can't import those frames.
- **Firewall:** `tailscale0` is trusted; Sunshine's ports are rejected on other networks.
- **Dashboard API** (`share/dashboard-api/server.py`) only accepts the tailnet owner's
  identity (from `tailscale serve`) and only whitelisted start/stop actions.
- **Power:** lid closed on AC stays awake; on battery it suspends as usual.

## ExcaliDash

`https://<host>.ts.net:8449` is [ExcaliDash](https://github.com/ZimengXiong/ExcaliDash):
the Excalidraw editor with a drawing list. Drawings are saved **on the laptop**, so every
device opens the same drawings. There is no sign-in (`AUTH_MODE=disabled`): the tailnet is
the only way in.

- **Files:** `~/.config/containers/systemd/excalidash.pod`, `excalidash-backend.container`
  (the API and the SQLite database) and `excalidash-frontend.container` (nginx and the
  editor). They share the pod's localhost. Starting the frontend starts the rest.
- **Address:** the pod listens on `127.0.0.1:8449`; `tailnet-ports` serves it as
  `https://<host>.ts.net:8449`. tailnet-ports rewrites the `Origin` header to
  `http://localhost:8449`, so `FRONTEND_URL` lists both origins (else saving fails with
  "CSRF origin mismatch").
- **Data:** podman volume `excalidash-data` (`dev.db` and its secrets). Version history
  is kept 30 days (`SNAPSHOT_RETENTION_DAYS`).
- **Backups:** every day at 04:00 into volume `excalidash-backups`, kept 14 days.
  Copy them off the laptop: `podman volume export excalidash-backups > excalidash-backups.tar`.
  A whole-workspace export is in the app: **Settings → Export backup** (`.excalidash` file).
- **Move a drawing in:** in the old app, **Menu → Save to… / Export** as `.excalidraw`,
  then in ExcaliDash **Import drawings**.

## Excalidraw (old)

`https://<host>.ts.net:8448` is the official Excalidraw app, run by podman from
`~/.config/containers/systemd/excalidraw.container` (a quadlet: systemd generates
`excalidraw.service`, which starts at boot). The open drawing is kept in each browser.
To keep drawings, use **Save to…** to save `.excalidraw` files; in Chrome or Edge, **Open**
a file and later saves go back into it. Put the files in a synced folder to use them on
other devices. The image comes from `mirror.gcr.io`; update it with
`podman pull mirror.gcr.io/excalidraw/excalidraw:latest && systemctl --user restart excalidraw`.

## Laptop panel: camera, microphone, speakers and screen

The **Laptop** panel on the dashboard uses the laptop's own hardware:

- **Watch** shows the webcam. **Low light** brightens it in a dark room (with more grain).
  **Listen** plays the mic (a few seconds behind).
- **Hold to talk** records your phone's or Mac's mic and plays it on the speakers when
  you let go. **Say** speaks typed text. **Play** plays a sound file or an http(s) link.
- **Screen**: **Low** / **High** brightness, or a slider. **Light** turns the whole screen
  white at full brightness to light a dark room for the camera; a locked laptop stays
  locked (it swaps in a white lock screen). The same from a terminal: `laptop-screen`.
- Nothing streams until you press a button. Closing the page stops it, and every stream
  stops after 10 minutes. While the camera or mic is live, the laptop shows a red notice
  at the top of the screen, and the webcam light is on.
- Every use is listed under the panel and in `~/.local/state/dashboard/laptop.log`.

It is `laptop.py` in the dashboard API (routes in `server.py`), which runs ffmpeg
for the camera and mic, and ffplay and espeak-ng for sound. The camera is in the lid: with
the lid closed it sees nothing. Only one page can watch the camera at a time.

## iPad as a second screen

The iPad can be a second monitor for Hyprland, over Moonlight:

1. In Moonlight on the iPad, add the host `ash-fedora:48089` (the second Sunshine).
2. Moonlight shows a PIN. On the laptop, run `ipad-display pair PIN`.
3. Open **Second screen**. A virtual monitor appears to the right of the laptop screen;
   move windows or workspaces to it. When you quit, it goes away and its windows move back.

The parts: `ipad-display` (local-bin) adds and removes the virtual monitor (`IPAD`).
A second Sunshine instance, configured in `~/.config/sunshine-ipad/`, streams only that
monitor; `sunshine-run` starts it with the main one. Its size is in
`~/.config/ipad-display.conf` (`IPAD_SIZE=2360x1640`, `IPAD_SCALE=2`; a 13-inch iPad Pro
is `2752x2064`). Its log is `~/.config/sunshine-ipad/sunshine.log`.

## Ports

| Port | Bound to | Exposed as |
|---|---|---|
| 8080 | code-server | `:8444` (tailnet) |
| 8090 | Moonlight Web | `:10000` (tailnet) |
| 7681 | ttyd | `:8445` (tailnet) |
| 8097 | Excalidraw (podman) | `:8448` (tailnet) |
| 8100 | llama-swap (local AI) | `:8100` (tailnet, API key required) |
| 8095 | dashboard API | `/api` on `:443` and `:8445` (tailnet) |
| 47984–48010 | Sunshine | Tailscale interface only (firewall) |
| 48084–48110 | Sunshine for the iPad screen | Tailscale interface only (firewall) |
| 40000–40100/udp | Moonlight Web WebRTC | Tailscale interface only |
| 1024–32767 | your localhost-only servers | same port, HTTPS (tailnet), via `tailnet-ports` (Caddy) |
| any | `demo PORT` | `:8443` (**public**, while running) |

## Performance

The remote stack is built to cost almost nothing when you aren't using it:

- **Dashboard API:** samples every 2 s (with a process scan) only while a dashboard is
  open; otherwise every 30 s without one (~0.05% of a core).
- **NVIDIA GPU** is only queried when already awake and watched, so it can stay in
  runtime suspend (`nvidia-smi` would wake it).
- **Priorities:** background services run with lower CPU/IO weight and soft memory caps
  (`MemoryHigh`), so they yield to the desktop. tmux and Sunshine keep normal priority.
- **Logs:** ttyd and Moonlight Web log warnings only; the journal is capped at 500 MB.
- Everything stays running until you stop it; **stop what you don't use** from the
  dashboard, or `remote-off` to stop everything.

## Keeping the repo in sync

```bash
./scripts/sync-from-system.sh   # copy live setup into the repo, template personal values
git diff && git commit -am "..." && git push
```

`sync-from-system.sh` replaces personal values with `__HOME__`, `__TS_HOST__`,
`__TS_IP__`, `__TS_USER__` and `__MAC_HOST__` (rendered back by `install.sh`), never
copies credentials, and runs `scripts/check-secrets.sh` on the result. Put your real
secret strings in `local.secrets` (gitignored) so the check can catch them exactly.
