-- Your programs started once, when Hyprland starts.
hl.on("hyprland.start", function()
    -- Sunshine (remote desktop). sunshine-run restarts it after a crash; remote-off stops it.
    hl.exec_cmd("sunshine-run")
    -- After an automatic login, lock the screen at once
    hl.exec_cmd("sh -c '[ \"$HYPR_AUTOLOGIN\" = 1 ] && sleep 1 && (pidof hyprlock || hyprlock)'")
end)
