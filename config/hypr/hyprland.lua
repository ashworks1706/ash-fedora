-- Hyprland config, entry point. Hyprland 0.57+ reads only this Lua file (hyprland.conf is ignored).
--
-- Layout (based on end-4's dots-hyprland, converted from .conf to Lua on 2026-12-05):
--   hyprland/*.lua   the defaults: environment, autostart, look, rules, colors, keybinds
--   custom/*.lua     your own changes; loaded after the defaults, so they win
--   monitors.lua     screens;  workspaces.lua  which workspace is on which screen
-- Check for mistakes without restarting:  Hyprland --verify-config
-- After a change Hyprland reloads by itself; errors show in:  hyprctl configerrors
-- Lua calls used here (hl.bind, hl.dsp.*, hl.window_rule...): https://wiki.hypr.land/configuring/

HOME = os.getenv("HOME")

-- Environment (must come first: some variables only work before the screens start)
require("hyprland.env")
require("custom.env")

-- Defaults
require("hyprland.execs")
require("hyprland.general")
require("hyprland.rules")
require("hyprland.colors")      -- written by matugen when the wallpaper changes
require("hyprland.keybinds")

-- Your changes
require("custom.execs")
require("custom.general")
require("custom.rules")
require("custom.keybinds")

-- Screens and workspaces
require("monitors")
require("workspaces")
