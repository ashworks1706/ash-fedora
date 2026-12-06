-- Look and behaviour: gestures, gaps, borders, blur, animations, input.
-- Your overrides are in custom/general.lua (it wins).

-- Touchpad gestures
hl.gesture({ fingers = 3, direction = "swipe", action = "move" })
hl.gesture({ fingers = 4, direction = "horizontal", action = "workspace" })
hl.gesture({ fingers = 4, direction = "pinch", action = "float" })
hl.gesture({ fingers = 4, direction = "up",
    action = function() hl.dispatch(hl.dsp.global("quickshell:overviewToggle")) end })
hl.gesture({ fingers = 4, direction = "down",
    action = function() hl.dispatch(hl.dsp.global("quickshell:overviewClose")) end })

hl.config({
    gestures = {
        workspace_swipe_distance = 700,
        workspace_swipe_cancel_ratio = 0.2,
        workspace_swipe_min_speed_to_force = 5,
        workspace_swipe_direction_lock = true,
        workspace_swipe_direction_lock_threshold = 10,
        workspace_swipe_create_new = true,
    },
    general = {
        gaps_in = 4,
        gaps_out = 5,
        gaps_workspaces = 50,
        border_size = 1,
        col = { active_border = "rgba(0DB7D4FF)", inactive_border = "rgba(31313600)" },
        resize_on_border = true,
        no_focus_fallback = true,
        allow_tearing = false,
        snap = { enabled = true, window_gap = 4, monitor_gap = 5, respect_gaps = true },
    },
    dwindle = {
        preserve_split = true,
        smart_split = false,
        smart_resizing = false,
    },
    decoration = {
        rounding = 18,
        blur = {
            enabled = true,
            xray = true,
            special = false,
            new_optimizations = true,
            size = 14,
            passes = 3,
            brightness = 1,
            noise = 0.04,
            contrast = 1,
            popups = true,
            popups_ignorealpha = 0.6,
            input_methods = true,
            input_methods_ignorealpha = 0.8,
        },
        shadow = {
            enabled = true,
            range = 30,
            offset = { 0, 2 },
            render_power = 4,
            color = "rgba(00000010)",
        },
        dim_inactive = true,
        dim_strength = 0.025,
        dim_special = 0.07,
    },
    animations = { enabled = true },
    input = {
        kb_layout = "us",
        numlock_by_default = true,
        repeat_delay = 250,
        repeat_rate = 35,
        follow_mouse = 1,
        off_window_axis_events = 2,
        touchpad = {
            natural_scroll = true,
            disable_while_typing = true,
            clickfinger_behavior = true,
            scroll_factor = 0.5,
        },
    },
    misc = {
        disable_hyprland_logo = true,
        disable_splash_rendering = true,
        vrr = 0,
        mouse_move_enables_dpms = true,
        key_press_enables_dpms = true,
        animate_manual_resizes = false,
        animate_mouse_windowdragging = false,
        enable_swallow = false,
        swallow_regex = "(foot|allacritty|Alacritty)",
        -- Lets laptop-screen swap the lock screen without unlocking (the dashboard's room light)
        allow_session_lock_restore = true,
        session_lock_xray = true,
        initial_workspace_tracking = false,
        focus_on_activate = true,
    },
    binds = {
        scroll_event_delay = 0,
        hide_special_on_workspace_change = true,
    },
    cursor = {
        zoom_factor = 1,
        zoom_rigid = false,
        hotspot_padding = 1,
    },
})

-- Animation curves (bezier) and which animation uses which curve
local curves = {
    expressiveFastSpatial    = { { 0.42, 1.67 }, { 0.21, 0.90 } },
    expressiveSlowSpatial    = { { 0.39, 1.29 }, { 0.35, 0.98 } },
    expressiveDefaultSpatial = { { 0.38, 1.21 }, { 0.22, 1.00 } },
    emphasizedDecel          = { { 0.05, 0.7 }, { 0.1, 1 } },
    emphasizedAccel          = { { 0.3, 0 }, { 0.8, 0.15 } },
    standardDecel            = { { 0, 0 }, { 0, 1 } },
    menu_decel               = { { 0.1, 1 }, { 0, 1 } },
    menu_accel               = { { 0.52, 0.03 }, { 0.72, 0.08 } },
}
for name, points in pairs(curves) do
    hl.curve(name, { type = "bezier", points = points })
end

-- { animation, speed, curve, style }
local animations = {
    { "windowsIn", 3, "emphasizedDecel", "popin 80%" },
    { "windowsOut", 2, "emphasizedDecel", "popin 90%" },
    { "windowsMove", 3, "emphasizedDecel", "slide" },
    { "border", 10, "emphasizedDecel" },
    { "layersIn", 2.7, "emphasizedDecel", "popin 93%" },
    { "layersOut", 2.4, "menu_accel", "popin 94%" },
    { "fadeLayersIn", 0.5, "menu_decel" },
    { "fadeLayersOut", 2.7, "menu_accel" },
    { "workspaces", 7, "menu_decel", "slide" },
    { "specialWorkspaceIn", 2.8, "emphasizedDecel", "slidevert" },
    { "specialWorkspaceOut", 1.2, "emphasizedAccel", "slidevert" },
}
for _, a in ipairs(animations) do
    hl.animation({ leaf = a[1], enabled = true, speed = a[2], bezier = a[3], style = a[4] })
end
