-- Screens. List them with:  hyprctl monitors all
-- Change the refresh rate with Super+Shift+0 (~/.config/hypr/scripts/monitor-refresh-rate.sh).

-- Laptop screen: its best mode, 125% scale
hl.monitor({ output = "eDP-1", mode = "preferred", position = "auto", scale = 1.25, vrr = 0 })
-- External screen on the HDMI port
hl.monitor({ output = "HDMI-A-1", mode = "1920x1080@60", position = "0x0", scale = 1, vrr = 0 })
