# Troubleshooting

First run `./scripts/doctor.sh`. [MAP.md](MAP.md) shows where each part's file and
log is. The general steps for any service:

```bash
systemctl --user status NAME          # running? last log lines
journalctl --user -u NAME -n 50       # more of its log
systemctl --user restart NAME
```

## Desktop

### Hyprland does not load after config changes

1. Switch to a TTY (`Ctrl+Alt+F2`) and log in.
2. `cd <repo> && ./scripts/uninstall.sh --restore-latest`
3. `start-hyprland`

If auto-login keeps relaunching a broken Hyprland, `touch ~/.no-hypr-autostart` from a
TTY pauses it; delete the file to re-enable.

### The bar (`ii`) is missing or crashes at login

- Check the shell runs: `pgrep -af 'qs -c ii'`; start it with `qs -c ii &`.
- A crash in `FcCharSetHasChar` (see `coredumpctl list quickshell`) is a stale font
  cache: `rm -rf ~/.cache/fontconfig && fc-cache -r`.
- After a Fedora upgrade, check `quickshell` wasn't replaced by a fork
  (`rpm -qf $(command -v qs)`); the `ii` config expects `quickshell-git`.

### Keyring asks for a password

Expected once after a reboot with auto-login (there's no login password to unlock it).
Otherwise make sure the login keyring password matches your user password
(`seahorse` → Login → Change Password).

### A user service fails with "start operation timed out" after ~5 s

`/etc/systemd/user.conf` on this machine sets `DefaultTimeoutStartSec=5s`. Services that
report readiness (`Type=notify` or `forking`, e.g. `gdrive-mount`, `tmux`) can need longer;
give them `TimeoutStartSec=90` in their unit (both already have it).

### `nvidia-powerd.service` failed

nvidia-powerd adjusts the NVIDIA GPU's power on laptops that support Dynamic Boost.
When it fails at boot ("start-limit-hit"), the GPU still works, without that boost.
If `journalctl -b -u nvidia-powerd` shows it is not supported, turn it off:
`sudo systemctl disable --now nvidia-powerd`.

### Log full of `plasma-browser-integration-host` crashes

Chrome's "Plasma Integration" extension (a KDE extension, synced from another machine)
starts that program, and it can't run outside KDE Plasma. Remove the extension in
`chrome://extensions`, or remove the program: `sudo dnf remove plasma-browser-integration`.

### `nvidia-smi`: "Driver/library version mismatch"; `nvidia-cdi-refresh` or `nvidia-powerd` failed

An update installed a new NVIDIA driver, but the old one is still loaded. Reboot.
`cat /sys/module/nvidia/version` (loaded) should match `rpm -q xorg-x11-drv-nvidia` (installed).

### Google Drive folder is empty

`systemctl --user status gdrive-mount`. If rclone's sign-in expired: `rclone config reconnect gdrive:`.
If `ls ~/GoogleDrive` hangs (and the file manager or the disk monitor `gvfs-udisks2-volume-monitor`
hang with it), the mount is stuck while Google Drive itself works (`rclone lsd gdrive:` answers):
`systemctl --user restart gdrive-mount`. rclone warns at start that its shared Google client ID
is being retired; if Drive stops answering, make your own client ID
(https://rclone.org/drive/#making-your-own-client-id) and `rclone config reconnect gdrive:`.

## Terminal and tmux

### Sessions disappear when SSH disconnects

The tmux server must run as `tmux.service`, not inside a login:
`systemctl --user enable --now tmux.service`. `t` and `kitty-tmux` start it through
systemd; a server started any other way dies with the login that started it.

### Option+A types `å` on the Mac

Make Option act as Meta: Terminal → Settings → Profiles → Keyboard → *Use Option as
Meta key* (iTerm2: Profiles → Keys → Left Option: Esc+). The web terminal does this
already.

## Remote access

### Moonlight: "check your firewall… UDP 47998, 48000"

Usually not the firewall: Sunshine sent no video. On hybrid graphics the screen is drawn
on the AMD iGPU, and NVENC can't import those frames (`Couldn't import RGB Image` in
`~/.config/sunshine/sunshine.log`). Use VAAPI on the iGPU (`config/sunshine/sunshine.conf`)
with `mesa-va-drivers-freeworld` installed.

### Moonlight shows a controller UI instead of the desktop

That's Steam Big Picture. `config/sunshine/apps.json` keeps only *Desktop*.

### Web terminal flashes "Reconnecting…"

The command ttyd runs is failing. Check `journalctl --user -u web-terminal` for
`execvp failed`; the launcher is `~/.local/share/web-terminal/run.sh`.

### A dev server isn't reachable at `https://<host>.ts.net:PORT`

Localhost-only servers are forwarded within ~10 s; check `journalctl --user -u tailnet-ports`
(ports above 32767 and those in `~/.config/tailnet-ports/skip` are left out). Use the full
`.ts.net` name with `https://`: plain `http://` gets "Client sent an HTTP request to an
HTTPS server". A server on `0.0.0.0` isn't proxied (it's at `http://<host>:PORT`), so apps
with host checks (Vite `allowedHosts`, Django `ALLOWED_HOSTS`) reject it there: run them
on localhost instead.

### VS Code's "Open in Browser" gives a 404

The tab is on an old address; code-server lives at `https://<host>.ts.net:8444`.
Its `/proxy/PORT/` also breaks apps that load assets from `/`; open
`https://<host>.ts.net:PORT` instead.

### Python in VS Code (browser): "Select Python Interpreter", no completions

code-server installs extensions from Open VSX, whose `ms-python.python` lacks the
interpreter finder (`pet`: `spawn …/pet ENOENT` in the Python Environments log), and
Pylance only runs in Microsoft's VS Code. `code-server-python-tools` (run before every
code-server start) copies `pet` from desktop VS Code's Python extension, and code-server
uses basedpyright for completions (`~/.local/share/code-server/Machine/settings.json`).
After a Python extension update, restart code-server from the dashboard.

### `demo PORT` link doesn't load for others

A first-time Funnel name can take up to ~10 minutes to appear in public DNS. Test from
a phone with Wi-Fi and Tailscale off.

### Laptop panel: no picture or no sound

- **Black picture:** the room is dark; turn on the screen **Light**, or press **Low light**. It sets the camera's gain and
  gamma with `v4l2-ctl` (package `v4l-utils`); `v4l2-ctl -d /dev/video0 -C gain,gamma` shows them.
- **No picture:** the lid is closed, or another app uses the camera (a video call), or
  another page already watches it. `ffmpeg -f v4l2 -list_formats all -i /dev/video0`
  shows whether the camera answers.
- **No sound from Listen:** the mic is the default PipeWire source; `wpctl status` shows
  it under Sources, and the dashboard needs HTTPS (it has it) for the browser to play.
- **Hold to talk does nothing:** the browser must allow the microphone for the dashboard
  page (Safari: aA → Website Settings → Microphone).
- **Speakers silent:** check the volume in the panel, and `wpctl status` for the default sink.
- The red notice stays on the laptop screen: it goes when the stream ends, or after 10
  minutes; `hyprctl dismissnotify` clears it.
- The log of every use: `~/.local/state/dashboard/laptop.log`.

### After a Hyprland update: no bar, keybinds missing, or the default look

- `hyprctl configerrors` lists mistakes in the Lua config; `Hyprland --verify-config` checks it
  without restarting. Fix the file and line it names.
- A new Hyprland version can rename options or dispatchers. Compare with end-4's current files
  (github.com/end-4/dots-hyprland, `dots/.config/hypr/`) and the wiki (wiki.hypr.land).
- A script fails with "unknown request" or "invalid dispatcher": it uses the pre-0.57 syntax.
  Use `hyprctl dispatch 'hl.dsp.…'` and `hyprctl eval 'hl.config({…})'` (see docs/MAP.md, "Desktop").
- If Hyprland finds no `hyprland.lua`, it writes a default one and starts with it.
  `config/hypr/hyprland.lua` in the repo is the real one: `./scripts/install.sh` puts it back.
- The NVIDIA GPU never sleeps (`cat /sys/bus/pci/devices/0000:01:00.0/power/runtime_status`
  says `active` with nothing on it in `nvidia-smi`): `AQ_DRM_DEVICES` (custom/env.lua) is not
  set. It only takes effect when Hyprland starts, so log out and in after changing it.

### The screen stays white

Turn **Light** off in the Laptop panel, or run `laptop-screen light off`. If the white lock
screen is still there, `pkill -KILL hyprlock; hyprctl dispatch 'hl.dsp.exec_cmd("hyprlock")'` brings back
the normal one (the laptop stays locked).

### iPad screen: Moonlight can't find or pair the iPad host

- Both Sunshine instances must run: `pgrep -af sunshine` shows `sunshine` and
  `sunshine …/sunshine-ipad/sunshine.conf`. If not, restart them with
  `pkill sunshine; hyprctl dispatch 'hl.dsp.exec_cmd("sunshine-run")'`.
- Add the host as `ash-fedora:48089` (or the Tailscale IP with `:48089`).
- `ipad-display pair PIN` says "No pairing is waiting": run it while Moonlight still
  shows the PIN.
- The virtual monitor stayed after a disconnect: `ipad-display off`.
- The log: `~/.config/sunshine-ipad/sunshine.log`.

### ExcaliDash does not load or does not save

- `systemctl --user status excalidash-backend excalidash-frontend`, then
  `journalctl --user -u excalidash-backend -n 40`.
- Health: `curl http://127.0.0.1:8449/api/health` should say `"database":"ok"`.
- Start it all again: `systemctl --user restart excalidash-pod && systemctl --user start excalidash-frontend`.
  (Restarting one container stops the whole pod.)
- "CSRF origin mismatch" when saving: `FRONTEND_URL` in `excalidash-backend.container`
  must list `https://<host>.ts.net:8449` and `http://localhost:8449`.
- The frontend log says `bind() to 0.0.0.0:80 failed`: `excalidash.pod` lost its
  `PodmanArgs=--sysctl=net.ipv4.ip_unprivileged_port_start=0` line.
- The backend log says `mkdir: not found`: an unquoted `Environment=` value with spaces or
  `*`. Quote the whole line, as `"BACKUP_SCHEDULE=0 0 4 * * *"` is.

### box: a sandbox or a box app does not work

`~/.local/share/box/README.md` has a table of problems and checks. The two most common:
an `--internet` sandbox can't reach a site (`journalctl --user -u box-egress -n 20` says why: only
ports 80 and 443 to public addresses are allowed), and an app does not start (`box logs NAME`).
`box log` shows what was done, and by whom (`mcp` = an agent).

### Dashboard says it can't reach the API

`systemctl --user status dashboard-api`; it needs `python3-psutil` and a logged-in
Tailscale (it reads the owner and hostname from `tailscale status` at start).

### ASU VPN: "You are missing the required libraries for the authentication method"

Cisco Secure Client 5.1.0.136 signs in through WebKitGTK **4.0**
(`ldd /opt/cisco/secureclient/bin/acwebhelper | grep 'not found'`), which Fedora no
longer ships. Install Fedora 42's build and lock it so `dnf update` can't drop it again:

```bash
sudo dnf install -y --disablerepo='*nvidia*' ~/Downloads/cisco-fix/*.rpm   # javascriptcoregtk4.0 + webkit2gtk4.0 2.47.2 fc42
sudo dnf versionlock add webkit2gtk4.0 javascriptcoregtk4.0
```

If an update reports a conflict with them, that's the lock working: hold that update or
move to a Cisco client that supports WebKitGTK 4.1. The CLI and openconnect can't do
ASU's SSO; use `asu-vpn on` and sign in through Desktop.

### Everything stopped answering

Check the laptop is awake: on battery, closing the lid suspends it. Plugged in, it stays
reachable. `remote-on` restores all services and addresses.
