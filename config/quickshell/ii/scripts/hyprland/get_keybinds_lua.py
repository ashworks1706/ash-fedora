#!/usr/bin/env python3
"""Keybinds for the cheatsheet (Super+/), from `hyprctl binds -j`.

Hyprland 0.57+ keeps keybinds in Lua (~/.config/hypr/hyprland/keybinds.lua and
custom/keybinds.lua). Only binds with a description are shown. A description is
"Section: text"; the section becomes a heading. Binds without one stay hidden.
Prints the JSON shape the old get_keybinds.py made: root -> columns -> sections.
"""
import json
import subprocess

# Which sections go in which column of the cheatsheet; unknown sections go last.
COLUMNS = [["Shell", "Utilities", "User"], ["Window", "Workspace"], ["Session", "Screen", "Media", "Apps"]]
MODS = [(64, "Super"), (4, "Ctrl"), (8, "Alt"), (1, "Shift")]   # Hyprland modmask bits
KEYCODES = {10: "1", 11: "2", 12: "3", 13: "4", 14: "5", 15: "6", 16: "7", 17: "8", 18: "9", 19: "0",
            20: "-", 21: "=", 82: "KP_Subtract", 86: "KP_Add"}

binds = json.loads(subprocess.run(["hyprctl", "binds", "-j"], capture_output=True, text=True).stdout or "[]")
sections = {}
for b in binds:
    description = b.get("description") or ""
    if ":" not in description:
        continue
    section, text = (part.strip() for part in description.split(":", 1))
    key = b.get("key") or KEYCODES.get(b.get("keycode"), f"code:{b.get('keycode')}")
    sections.setdefault(section, []).append({
        "mods": [name for bit, name in MODS if b.get("modmask", 0) & bit],
        "key": key,
        "dispatcher": b.get("dispatcher", ""),
        "params": b.get("arg", ""),
        "comment": text,
    })

columns = [[s for s in col if s in sections] for col in COLUMNS]
known = {s for col in COLUMNS for s in col}
columns[-1] += [s for s in sections if s not in known]
print(json.dumps({"children": [
    {"name": "", "keybinds": [], "children": [{"name": s, "keybinds": sections[s], "children": []} for s in col]}
    for col in columns if col
]}))
