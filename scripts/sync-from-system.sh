#!/usr/bin/env bash
# Copy the live setup from this machine into the repo, so it can be committed.
# Personal values are replaced with placeholders (rendered back by install.sh),
# secrets are never copied, and the result is scanned before you commit.
#
#   ./scripts/sync-from-system.sh        then review `git diff` and commit
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CFG="${XDG_CONFIG_HOME:-$HOME/.config}"
cd "$REPO_ROOT"

# Values to template. Taken from Tailscale when it's running; local.env overrides.
TS_HOST="" TS_IP="" TS_USER="" MAC_HOST=""
if command -v tailscale >/dev/null && tailscale status --json >/dev/null 2>&1; then
  ts="$(tailscale status --json)"
  TS_HOST="$(jq -r '.Self.DNSName | rtrimstr(".")' <<<"$ts")"
  TS_IP="$(jq -r '.Self.TailscaleIPs[0]' <<<"$ts")"
  TS_USER="$(jq -r '.User[(.Self.UserID|tostring)].LoginName' <<<"$ts")"
fi
# shellcheck disable=SC1091
[[ -f local.env ]] && source local.env

copy() {  # copy SRC DEST (file or directory), creating parents
  local src="$1" dest="$2"
  [[ -e "$src" ]] || { echo "  skip (missing): ${src/#$HOME/\~}"; return; }
  mkdir -p "$(dirname "$dest")"
  if [[ -d "$src" ]]; then
    rsync -a --delete \
      --exclude '.venv/' --exclude '__pycache__/' --exclude 'node_modules/' \
      --exclude 'secrets/' --exclude '*.old' --exclude '*backup*' \
      --exclude '.initial_startup_done' \
      "$src/" "$dest/"
  else
    cp -p "$src" "$dest"
  fi
}

echo "[1/4] Desktop configs"
copy "$CFG/hypr"                         config/hypr
copy "$CFG/matugen"                      config/matugen   # wallpaper colours -> hypr/hyprland/colors.lua and others
copy "$CFG/quickshell"                   config/quickshell
copy "$CFG/illogical-impulse/config.json" config/illogical-impulse/config.json  # never google-calendar/
copy "$CFG/kitty/kitty.conf"             config/kitty/kitty.conf
for theme in current-theme dark-theme.auto light-theme.auto no-preference-theme.auto; do  # light/dark follow the desktop
  copy "$CFG/kitty/$theme.conf"         "config/kitty/$theme.conf"
done
copy "$CFG/fish/conf.d/hyprland-autostart.fish" config/fish/conf.d/hyprland-autostart.fish
copy "$CFG/fish/conf.d/llm-keys.fish"          config/fish/conf.d/llm-keys.fish
copy "$CFG/opencode/opencode.json"         config/opencode/opencode.json   # key comes from ~/.config/llm/asu-air.env
copy "$HOME/.tmux.conf"                  home/.tmux.conf
copy "$HOME/.claude/CLAUDE.md"           home/.claude/CLAUDE.md
for skill in home/.claude/skills/*/; do   # only skills the repo already ships
  copy "$HOME/.claude/skills/$(basename "$skill")" "home/.claude/skills/$(basename "$skill")"
done

echo "[2/4] Remote access (Tailscale, Sunshine, code-server, dashboard)"
for unit in tmux moonlight-web dashboard-api taildrop-receive internal-mic-quality web-terminal web-terminal-theme llama-swap gdrive-mount tailnet-ports claude-remote box-reap; do
  copy "$CFG/systemd/user/$unit.service" "config/systemd/user/$unit.service"
done
copy "$CFG/systemd/user/code-server.service.d/priority.conf" config/systemd/user/code-server.service.d/priority.conf
copy "$CFG/systemd/user/code-server.service.d/python-tools.conf" config/systemd/user/code-server.service.d/python-tools.conf
copy "$CFG/containers/systemd/excalidash.pod" config/containers/systemd/excalidash.pod
copy "$CFG/containers/systemd/excalidash-backend.container" config/containers/systemd/excalidash-backend.container
copy "$CFG/containers/systemd/excalidash-frontend.container" config/containers/systemd/excalidash-frontend.container
# box (sandboxes and apps): the proxy, its network and the expiry timer. Not box-app-*.container:
# those are per-machine apps and can hold passwords in Environment= lines.
copy "$CFG/containers/systemd/box-egress.container"  config/containers/systemd/box-egress.container
copy "$CFG/containers/systemd/box-sandbox.network"   config/containers/systemd/box-sandbox.network
copy "$CFG/systemd/user/box-reap.timer"              config/systemd/user/box-reap.timer
copy "$CFG/llm/llama-swap.yaml"           config/llm/llama-swap.yaml      # not llm/env (API key)
copy "$CFG/sunshine/sunshine.conf"       config/sunshine/sunshine.conf   # not sunshine_state.json (credentials, pairings)
copy "$CFG/sunshine/apps.json"           config/sunshine/apps.json
# The second Sunshine instance, for the iPad screen (ipad-display). Not webui.env (its
# web login) or sunshine_state.json (pairings).
copy "$CFG/sunshine-ipad/sunshine.conf"  config/sunshine-ipad/sunshine.conf
copy "$CFG/sunshine-ipad/apps.json"      config/sunshine-ipad/apps.json
copy "$HOME/.local/share/dashboard-api"   share/dashboard-api            # server.py and its modules
for f in "$HOME"/.local/share/box/*.py "$HOME/.local/share/box/README.md"; do   # box: sandboxes and apps
  copy "$f" "share/box/$(basename "$f")"
done
for f in inject.html make-index.sh run.sh; do   # not index.html (built) or fonts (downloaded)
  copy "$HOME/.local/share/web-terminal/$f" "share/web-terminal/$f"
done
copy "$HOME/.local/share/applications/open-url.desktop" share/applications/open-url.desktop
copy "$HOME/.local/share/code-server/Machine/settings.json" share/code-server/Machine/settings.json
# code-server's config.yaml holds the password: only a template lives in the repo.
for bin in start-hyprland kitty-tmux t tmux-server-start demo remote-off remote-on internal-mic-quality \
           sunshine-run ipad-display laptop-screen asu-vpn open-url tailnet-ports code-server-python-tools box; do
  copy "$HOME/.local/bin/$bin" "local-bin/$bin"
done

echo "[3/4] System files (installed with scripts/install-system.sh)"
copy /etc/systemd/journald.conf.d/size.conf             system/etc/systemd/journald.conf.d/size.conf
copy /etc/systemd/logind.conf.d/fix-lid.conf              system/etc/systemd/logind.conf.d/fix-lid.conf
copy /etc/systemd/system/getty@tty1.service.d/autologin.conf system/etc/systemd/system/getty@tty1.service.d/autologin.conf
copy /etc/systemd/system/fix-backlight.service            system/etc/systemd/system/fix-backlight.service
copy /usr/local/bin/fix-backlight-permissions             system/usr/local/bin/fix-backlight-permissions
copy /etc/udev/rules.d/90-gpu-links.rules                 system/etc/udev/rules.d/90-gpu-links.rules

echo "[4/4] Templating personal values"
mapfile -t files < <(git ls-files -co --exclude-standard -- config home local-bin share system)
for f in "${files[@]}"; do
  [[ -L "$f" ]] && continue   # sed -i would replace symlinks with copies
  [[ -f "$f" ]] && grep -Iq . "$f" 2>/dev/null || continue
  sed -i \
    -e "s|$HOME|__HOME__|g" \
    ${TS_HOST:+-e "s|$TS_HOST|__TS_HOST__|g"} \
    ${TS_IP:+-e "s|$TS_IP|__TS_IP__|g"} \
    ${TS_USER:+-e "s|$TS_USER|__TS_USER__|g"} \
    ${MAC_HOST:+-e "s|\\b$MAC_HOST\\b|__MAC_HOST__|g"} \
    "$f"
done

echo
"$REPO_ROOT/scripts/check-secrets.sh"
echo "Synced. Review with: git status && git diff"
