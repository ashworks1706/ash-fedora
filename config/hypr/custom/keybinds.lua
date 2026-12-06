-- Your extra keybinds (after hyprland/keybinds.lua). Same format as there.

hl.bind("CTRL + SUPER + Slash", hl.dsp.exec_cmd("xdg-open ~/.config/illogical-impulse/config.json"),
    { description = "User: Edit shell config" })
hl.bind("CTRL + SUPER + ALT + Slash", hl.dsp.exec_cmd("xdg-open ~/.config/hypr/custom/keybinds.lua"),
    { description = "User: Edit extra keybinds" })
hl.bind("SUPER + SHIFT + Slash", hl.dsp.exec_cmd("zeal"), { description = "User: Offline docs (Zeal)" })

-- Effects presets; they last until the config reloads.
local function effects(animations, blur, shadow)
    return function()
        hl.config({
            animations = { enabled = animations },
            decoration = { blur = { enabled = blur }, shadow = { enabled = shadow } },
        })
    end
end
hl.bind("CTRL + SUPER + ALT + 1", effects(false, false, false), { description = "User: Effects off" })
hl.bind("CTRL + SUPER + ALT + 2", effects(true, false, true), { description = "User: Light effects" })
hl.bind("CTRL + SUPER + ALT + 3", effects(true, true, true), { description = "User: Full effects" })

-- Move every window of this workspace to the previous/next one, and go with them
hl.bind("SUPER + ALT + Left", hl.dsp.exec_cmd("~/.config/hypr/hyprland/scripts/workspace_shift_all.sh r-1"),
    { description = "User: Move all windows to the previous workspace" })
hl.bind("SUPER + ALT + Right", hl.dsp.exec_cmd("~/.config/hypr/hyprland/scripts/workspace_shift_all.sh r+1"),
    { description = "User: Move all windows to the next workspace" })
