#!/usr/bin/env bash
# Health check: dependencies, unresolved placeholders, secrets permissions, and (if set
# up) the remote-access services. Exits non-zero on problems; remote checks only warn.
set -uo pipefail

XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
errors=0
warnings=0

ok()   { echo "[ok] $*"; }
miss() { echo "[missing] $*"; errors=$((errors + 1)); }
warn() { echo "[warn] $*"; warnings=$((warnings + 1)); }

check_cmd() {
  if command -v "$1" >/dev/null 2>&1; then ok "$1"; else miss "$1${2:+ ($2)}"; fi
}

echo "Core tools"
check_cmd Hyprland
check_cmd hyprctl
check_cmd quickshell "quickshell-git COPR"
check_cmd kitty
check_cmd tmux
check_cmd fish
check_cmd jq
check_cmd rsync
check_cmd nmcli
check_cmd secret-tool

echo
echo "Fonts"
if fc-match -f '%{family}' 'JetBrains Mono Nerd Font' 2>/dev/null | grep -qi 'jetbrains'; then
  ok "JetBrains Mono Nerd Font"
else
  warn "JetBrains Mono Nerd Font not installed (kitty falls back; setup-remote.sh installs it)"
fi

echo
echo "Unresolved placeholders in installed files"
targets=("$XDG_CONFIG_HOME/hypr" "$XDG_CONFIG_HOME/illogical-impulse" "$XDG_CONFIG_HOME/systemd/user"
         "$XDG_CONFIG_HOME/kitty" "$HOME/.tmux.conf" "$HOME/.local/share/dashboard-api" "$HOME/.local/share/web-terminal")
for bin in "$(dirname "${BASH_SOURCE[0]}")"/../local-bin/*; do targets+=("$HOME/.local/bin/$(basename "$bin")"); done
if found=$(grep -rlIE '__(HOME|TS_HOST|TS_IP|TS_USER|MAC_HOST)__' "${targets[@]}" 2>/dev/null); [[ -n "$found" ]]; then
  warn "placeholders left (rerun install.sh after Tailscale is up / local.env is set):"
  echo "$found" | sed "s|$HOME|~|; s|^|       |"
else
  ok "none"
fi

echo
echo "Secrets"
token_file="$XDG_CONFIG_HOME/quickshell/ii/secrets/github_token"
if [[ -f "$token_file" ]]; then
  perms="$(stat -c '%a' "$token_file")"
  [[ "$perms" == "600" ]] && ok "GitHub token is chmod 600" || warn "$token_file should be chmod 600 (is $perms)"
else
  echo "[info] no GitHub token (fine unless the widget is enabled)"
fi
cs="$XDG_CONFIG_HOME/code-server/config.yaml"
if [[ -f "$cs" ]]; then
  [[ "$(stat -c '%a' "$cs")" == "600" ]] && ok "code-server config is chmod 600" || warn "$cs should be chmod 600"
fi

if command -v tailscale >/dev/null 2>&1; then
  echo
  echo "Remote access"
  state="$(tailscale status --json 2>/dev/null | jq -r .BackendState 2>/dev/null)"
  [[ "$state" == "Running" ]] && ok "Tailscale running" || warn "Tailscale is ${state:-not running} (remote-on)"
  [[ -e "$HOME/.config/remote-off" ]] && echo "[info] remote-off is active (remote-on to restore)"
  for unit in tmux dashboard-api web-terminal web-terminal-theme excalidash-backend excalidash-frontend taildrop-receive code-server moonlight-web llama-swap gdrive-mount claude-remote; do
    if systemctl --user is-active --quiet "$unit"; then
      ok "$unit"
    elif systemctl --user is-enabled --quiet "$unit" 2>/dev/null; then
      warn "$unit is enabled but not running (start it from the dashboard or systemctl --user start $unit)"
    else
      echo "[info] $unit not enabled"
    fi
  done
  pgrep -x sunshine >/dev/null && ok "sunshine" || echo "[info] sunshine not running (starts with Hyprland)"
  if [[ -f "$XDG_CONFIG_HOME/sunshine-ipad/sunshine.conf" ]]; then
    pgrep -f 'sunshine .*sunshine-ipad' >/dev/null && ok "sunshine (iPad screen)" \
      || warn "the iPad Sunshine instance is not running (it starts with sunshine-run)"
  fi
  for tool in ffmpeg ffplay espeak-ng wpctl v4l2-ctl brightnessctl; do   # the dashboard's Laptop panel
    command -v "$tool" >/dev/null 2>&1 || warn "$tool missing: the Laptop panel needs it"
  done
fi

if command -v box >/dev/null 2>&1; then
  echo
  echo "box (sandboxes and apps)"
  command -v krun >/dev/null 2>&1 && ok "sandboxes are virtual machines (crun-krun)" \
    || warn "sandboxes are plain containers: sudo dnf install crun-krun for virtual machines"
  systemctl --user is-active --quiet box-reap.timer && ok "box-reap.timer (removes expired sandboxes)" \
    || warn "box-reap.timer is not running: systemctl --user enable --now box-reap.timer"
  systemctl --user is-active --quiet box-egress && ok "box-egress (proxy for --internet sandboxes)" \
    || echo "[info] box-egress not running (box sandbox new --internet starts it)"
  for app in $(box apps 2>/dev/null | awk '$2=="stopped"{print $1}'); do
    warn "box app $app is stopped (box logs $app)"
  done
fi

echo
echo "Desktop and GPU"
# Read the GPU's sleep state first: nvidia-smi itself wakes the GPU up.
gpu_state="$(cat /sys/bus/pci/devices/0000:01:00.0/power/runtime_status 2>/dev/null)"
sig="$(ls -t "/run/user/$UID/hypr/" 2>/dev/null | head -1)"
if [[ -n "$sig" ]] && pgrep -x Hyprland >/dev/null; then
  export HYPRLAND_INSTANCE_SIGNATURE="$sig"
  cfg_errors="$(hyprctl configerrors 2>/dev/null | tr -d '[:space:]')"
  [[ -z "$cfg_errors" ]] && ok "Hyprland config has no errors" \
    || warn "Hyprland config errors: hyprctl configerrors (see TROUBLESHOOTING.md, 'After a Hyprland update')"
  pgrep -x qs >/dev/null && ok "bar (quickshell ii) running" || warn "bar not running: Ctrl+Super+R, or: qs -c ii &"
  pgrep -x hypridle >/dev/null && ok "hypridle running (idle lock)" || warn "hypridle not running: the screen will not lock when idle"
  if tr '\0' '\n' < "/proc/$(pgrep -xo Hyprland)/environ" | grep -q '^AQ_DRM_DEVICES=/dev/dri/amd-igpu'; then
    ok "Hyprland draws on the AMD iGPU (AQ_DRM_DEVICES)"
  else
    warn "Hyprland was started without AQ_DRM_DEVICES: the NVIDIA GPU cannot sleep. Log out and in (config/hypr/custom/env.lua)"
  fi
else
  echo "[info] Hyprland is not running here; desktop checks skipped"
fi
if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then
  ok "NVIDIA driver loaded ($(nvidia-smi --query-gpu=driver_version --format=csv,noheader))"
  [[ "$gpu_state" == "suspended" ]] && ok "NVIDIA GPU asleep when idle" \
    || echo "[info] NVIDIA GPU is $gpu_state (asleep only when nothing uses it: nvidia-smi lists users)"
else
  warn "NVIDIA driver not loaded: see docs/MAINTENANCE.md, 'After a system update'"
fi
if systemctl is-enabled --quiet thermald 2>/dev/null && grep -q AuthenticAMD /proc/cpuinfo; then
  warn "thermald is enabled but only supports Intel CPUs (it exits at boot): sudo systemctl disable thermald"
fi
if systemctl --user is-active --quiet gdrive-mount; then
  timeout 10 ls "$HOME/GoogleDrive" >/dev/null 2>&1 && ok "Google Drive mount answers" \
    || warn "Google Drive mount hangs: systemctl --user restart gdrive-mount"
fi

echo
echo "Machine"
used="$(df --output=pcent / | tail -1 | tr -dc '0-9')"
[[ "$used" -lt 90 ]] && ok "disk ${used}% used" || warn "disk ${used}% used: see docs/MAINTENANCE.md, 'Free disk space'"
failed="$(systemctl --user --failed --no-legend | awk '{print $2}' | tr '\n' ' ')"
[[ -z "${failed// }" ]] && ok "no failed user services" || warn "failed user services: $failed(journalctl --user -u NAME)"
failed="$(systemctl --failed --no-legend | awk '{print $2}' | tr '\n' ' ')"
[[ -z "${failed// }" ]] && ok "no failed system services" || warn "failed system services: $failed(journalctl -u NAME)"

echo
if [[ "$errors" -gt 0 ]]; then
  echo "Doctor finished with $errors problem(s) and $warnings warning(s)."
  exit 1
fi
[[ "$warnings" -gt 0 ]] && echo "Doctor finished clean ($warnings warning(s))." || echo "Doctor finished clean."
