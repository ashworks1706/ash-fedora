-- Programs started once, when Hyprland starts.
hl.on("hyprland.start", function()
    -- Bar and widgets (quickshell), location for night light
    hl.exec_cmd("~/.config/hypr/hyprland/scripts/start_geoclue_agent.sh")
    hl.exec_cmd("qs -c $qsConfig")
    hl.exec_cmd("~/.config/hypr/hyprland/scripts/monitor-switch.sh")
    hl.exec_cmd("~/.config/hypr/hyprland/scripts/monitor-daemon.sh")

    -- Idle lock (hypridle.conf). The keyring is unlocked by PAM at login.
    hl.exec_cmd("hypridle")
    hl.exec_cmd("dbus-update-activation-environment --all")
    hl.exec_cmd("sleep 1 && dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP")
    hl.exec_cmd("sleep 1 && systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE XDG_SESSION_DESKTOP")

    -- Audio effects
    hl.exec_cmd("easyeffects --gapplication-service")

    -- Clipboard history
    hl.exec_cmd("wl-paste --type text --watch bash -c 'cliphist store && qs -c $qsConfig ipc call cliphistService update'")
    hl.exec_cmd("wl-paste --type image --watch bash -c 'cliphist store && qs -c $qsConfig ipc call cliphistService update'")

    -- Cursor, night light
    hl.exec_cmd("hyprctl setcursor Adwaita 24")
    hl.exec_cmd("~/.config/hypr/scripts/Hyprsunset.sh init")
end)
