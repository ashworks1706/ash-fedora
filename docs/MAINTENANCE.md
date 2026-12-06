# Maintenance

A routine for keeping the laptop healthy and the repo in step with it. To find a part,
see [MAP.md](MAP.md). For a problem, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Every month (about 20 minutes)

```bash
sudo dnf upgrade --refresh        # system packages
flatpak update                    # Flatpak apps
reboot                            # load the new kernel and drivers
./scripts/doctor.sh               # after the reboot: everything up?
```

Then check what the update may have broken (next section), and save any changes to the
repo (see "Keep the repo in step" below).

## After a system update, check these

| Part | Why it can break | Check |
|---|---|---|
| NVIDIA driver | The kernel module is built after a kernel update (akmods) | `nvidia-smi` shows the GPU. If not, wait 5 minutes after boot, then `sudo akmods --force && reboot` |
| Hyprland | A new version can drop config options or dispatchers (0.57 dropped `.conf` and `hyprctl keyword`) | `hyprctl configerrors` is empty; the bar and keybinds work. See TROUBLESHOOTING.md, "After a Hyprland update" |
| Quickshell `ii` bar | The config needs `quickshell-git` from COPR, not Fedora's `quickshell` | `rpm -qf $(command -v qs)` |
| Sunshine | Capture uses `wlr` and VAAPI on the AMD GPU | Moonlight connects; else `~/.config/sunshine/sunshine.log` |
| ASU VPN | Needs WebKitGTK 4.0, kept by a versionlock | `dnf versionlock list` shows `webkit2gtk4.0`; see TROUBLESHOOTING.md |
| Dashboard API | Needs `python3-psutil` | `systemctl --user status dashboard-api` |

## Keep the repo in step

When you change something on the laptop (a config, a script, a service):

```bash
cd ~/projects/ash-fedora
./scripts/sync-from-system.sh     # copies it in, replaces personal values, scans for secrets
git diff                          # read what changed
git commit -am "Describe the change" && git push
```

A new file is copied only if `scripts/sync-from-system.sh` lists it. To add one, add a
`copy` line there and a line to the `FILES` list in `scripts/install.sh`.

The dashboard page is built from `dashboard/`. After you change it, run
`./scripts/build-dashboard.sh` to deploy it.

## Free disk space

`./scripts/doctor.sh` warns at 90%. These are safe: each one only removes things that are
downloaded again when needed.

```bash
du -sh ~/.cache/* | sort -h | tail       # what is big
uv cache prune                           # Python packages that no project uses
pnpm store prune                         # same, for pnpm
podman image prune -a                    # container images that no container uses
flatpak uninstall --unused               # old Flatpak runtimes
sudo dnf clean all                       # downloaded package files
sudo journalctl --vacuum-size=300M       # old system logs
```

Larger, but think first:

- `~/.cache/huggingface` (about 25 GB): models that Python projects downloaded.
  `du -sh ~/.cache/huggingface/hub/*` lists them; `hf cache rm` removes one, and
  `hf cache prune` removes only old revisions and broken downloads.
- `~/.cache/ms-playwright`, `~/.cache/puppeteer`: browsers for test tools. They are
  downloaded again the next time a project's tests need them.

## Update single parts

| Part | How |
|---|---|
| ExcaliDash | Change the version in **both** `excalidash-backend.container` and `excalidash-frontend.container` (same number), then `systemctl --user daemon-reload && systemctl --user restart excalidash-pod && systemctl --user start excalidash-frontend`. Read the release notes first: it is beta software. |
| code-server | Download the newest `.rpm` from github.com/coder/code-server/releases, `sudo dnf install ./code-server-*.rpm`, then restart it from the dashboard (`scripts/setup-remote.sh` step 2 does the same on a new machine) |
| Local AI (llama.cpp, llama-swap) | `./scripts/setup-ai.sh` builds the latest; see [AI.md](AI.md) |
| Dashboard packages | `cd dashboard && npm update && cd .. && ./scripts/build-dashboard.sh` |
| box sandbox image | `podman pull mirror.gcr.io/library/python:3.13-slim` (new sandboxes use it; the box-egress proxy too: `systemctl --user restart box-egress`) |
| box apps | `box update NAME` for each app in `box apps` (downloads the newest image for its tag, restarts) |
| Hermes agent | In `~/.hermes`. An update replaces the Discord patch, so apply it again after updating |

## Undo a bad install

`./scripts/install.sh` backs up every file it replaces to
`~/.local/state/hypr-fedora-oss/backups/DATE/`. To put the last backup back:

```bash
./scripts/uninstall.sh --restore-latest
```

If Hyprland does not start, do this from a text console (`Ctrl+Alt+F2`).
