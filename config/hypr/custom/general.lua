-- Your look and behaviour changes (they override hyprland/general.lua).
-- The bar's "game mode" toggle and Ctrl+Super+Alt+1/2/3 change some of these until the next reload.

hl.config({
    general = { gaps_workspaces = 16 },
    decoration = {
        rounding = 10,
        blur = { enabled = false, size = 6, passes = 1, brightness = 1, noise = 0.01, contrast = 1 },
        shadow = { enabled = true, range = 8, offset = { 0, 2 }, render_power = 2, color = "rgba(00000030)" },
        dim_inactive = false,
        dim_special = 0.0,
    },
    animations = { enabled = false },
    misc = {
        vrr = 0,
        animate_manual_resizes = false,
        animate_mouse_windowdragging = false,
    },
})

-- Animations used when you turn them on (Ctrl+Super+Alt+2 or 3)
hl.curve("snappy", { type = "bezier", points = { { 0.08, 0.86 }, { 0.18, 1.0 } } })
local animations = {
    { "windows", 4, "snappy", "popin 92%" },
    { "windowsOut", 3, "snappy", "popin 90%" },
    { "windowsMove", 4, "snappy", "slide" },
    { "border", 2, "snappy" },
    { "fade", 3, "default" },
    { "layers", 3, "snappy", "popin 95%" },
    { "workspaces", 5, "snappy", "slide" },
}
for _, a in ipairs(animations) do
    hl.animation({ leaf = a[1], enabled = true, speed = a[2], bezier = a[3], style = a[4] })
end

-- The laptop touchpad (name from: hyprctl devices)
hl.device({
    name = "asuf1204:00-2808:0201-touchpad",
    clickfinger_behavior = true,
    tap_to_click = true,
    middle_button_emulation = false,
    disable_while_typing = true,
    natural_scroll = true,
})
