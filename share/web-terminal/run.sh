#!/usr/bin/env bash
# Launch ttyd for the web terminal (started by web-terminal.service).
# Loopback only: `tailscale serve` exposes it on :8445 and sets Tailscale-User-Login,
# which ttyd requires (--auth-header). --check-origin rejects other sites' websockets.
dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Colors follow the laptop's light/dark setting (gsettings color-scheme), like kitty.
# web-terminal-theme.service restarts this service when the setting changes.
if [[ "$(gsettings get org.gnome.desktop.interface color-scheme 2>/dev/null)" == "'prefer-light'" ]]; then
theme='{"background":"#fef7ff","foreground":"#1d1b20","cursor":"#6750a4","cursorAccent":"#fef7ff",
"selectionBackground":"#6750a4","selectionForeground":"#fef7ff",
"black":"#1d1b20","red":"#ba1a1a","green":"#4f8a2e","yellow":"#a07a00","blue":"#6750a4",
"magenta":"#8c4a60","cyan":"#1a8f9c","white":"#5f5a66","brightBlack":"#79747e","brightRed":"#c4362f",
"brightGreen":"#5c9a38","brightYellow":"#b08800","brightBlue":"#7c67c7","brightMagenta":"#a35a73",
"brightCyan":"#2a9fac","brightWhite":"#3a3640"}'
else
theme='{"background":"#141318","foreground":"#e6e1e8","cursor":"#d0bcff","cursorAccent":"#141318",
"selectionBackground":"#d0bcff","selectionForeground":"#141318",
"black":"#1d1b20","red":"#ffb4ab","green":"#b7f397","yellow":"#e7c872","blue":"#cbbdff",
"magenta":"#efb8c8","cyan":"#a5eeff","white":"#e6e1e8","brightBlack":"#49454f","brightRed":"#ffdad6",
"brightGreen":"#d1ffc0","brightYellow":"#ffe08a","brightBlue":"#e9ddff","brightMagenta":"#ffd8e4",
"brightCyan":"#c2f3ff","brightWhite":"#ffffff"}'
fi
exec /usr/bin/ttyd --interface lo --port 7681 --writable --check-origin --debug 3 \
  --auth-header Tailscale-User-Login \
  --index "$dir/index.html" \
  -t titleFixed=ash-fedora \
  -t fontSize=14 \
  -t 'fontFamily="JBM NF", monospace' \
  -t "theme=${theme//$'\n'/}" \
  -t macOptionIsMeta=true \
  -t macOptionClickForcesSelection=true \
  -t cursorBlink=true \
  -t scrollback=10000 \
  -t disableLeaveAlert=true \
  "$HOME/.local/bin/t"
