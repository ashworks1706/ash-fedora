-- Colors from the wallpaper. matugen rewrites this file when the wallpaper changes
-- (template: ~/.config/matugen/templates/hyprland/colors.lua). Edits here are lost.
hl.config({
    general = {
        col = {
            active_border = "rgba({{colors.outline.default.hex_stripped}}AA)",
            inactive_border = "rgba({{colors.outline_variant.default.hex_stripped}}AA)",
        },
    },
    misc = {
        background_color = "rgba({{colors.surface.dark.hex_stripped}}FF)",
    },
})
