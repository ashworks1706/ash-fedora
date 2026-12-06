#!/usr/bin/env bash
curr_workspace="$(hyprctl activeworkspace -j | jq -r ".id")"
dispatcher="$1"
shift ## The target is now in $1, not $2

if [[ -z "${dispatcher}" || "${dispatcher}" == "--help" || "${dispatcher}" == "-h" || -z "$1" ]]; then
  echo "Usage: $0 <dispatcher> <target>"
  exit 1
fi
# Hyprland 0.57+ takes Lua: workspace -> hl.dsp.focus, movetoworkspace(silent) -> hl.dsp.window.move
dispatch() {  # dispatch TARGET (a number, or a string like r+1 / special:x)
  local target="\"$1\""
  [[ "$1" =~ ^[0-9]+$ ]] && target="$1"
  case "${dispatcher}" in
    workspace)              hyprctl dispatch "hl.dsp.focus({ workspace = $target })" ;;
    movetoworkspace)        hyprctl dispatch "hl.dsp.window.move({ workspace = $target })" ;;
    movetoworkspacesilent)  hyprctl dispatch "hl.dsp.window.move({ workspace = $target, follow = false })" ;;
    *) echo "unknown dispatcher: ${dispatcher}" >&2; exit 1 ;;
  esac
}
if [[ "$1" == *"+"* || "$1" == *"-"* ]]; then ## Is this something like r+1 or -1?
  dispatch "$1"
elif [[ "$1" =~ ^[0-9]+$ ]]; then ## Is this just a number?
  dispatch $((((curr_workspace - 1) / 10 ) * 10 + $1))
else
  dispatch "$1" ## In case the target in a string, required for special workspaces.
  exit 1
fi
