-- Keybinds. Your extra ones are in custom/keybinds.lua.
--
--   hl.bind("SUPER + SHIFT + S", what, { flags })
--   what:  hl.dsp.exec_cmd("command"), hl.dsp.global("quickshell:name") (a bar action),
--          another hl.dsp.* dispatcher, or a Lua function
--   flags: description = "Section: text" shows the bind in the cheatsheet (Super+/);
--          binds without a description are hidden there.
--          locked = works on the lock screen, repeating = repeats while held,
--          release = fires when the key is let go, mouse = a mouse drag bind
-- Keys "code:10".."code:19" are the number row 1..0 by keycode (works on every layout; check with wev).
-- See every bind that is active now:  hyprctl binds

local qs = "qs -c $qsConfig ipc call"         -- run a bar command
local qsAlive = qs .. " TEST_ALIVE"            -- fails when the bar is not running: then a fallback runs
local qsScripts = "~/.config/quickshell/$qsConfig/scripts"
local hyprScripts = "~/.config/hypr/hyprland/scripts"

local function bind(keys, what, flags)
    hl.bind(keys, what, flags)
end
local function run(command) return hl.dsp.exec_cmd(command) end
local function bar(name) return hl.dsp.global("quickshell:" .. name) end

-- Number keys by keycode: number row 1..0, and the keypad 1..0
local numberRow = { 10, 11, 12, 13, 14, 15, 16, 17, 18, 19 }
local keypad = { 87, 88, 89, 83, 84, 85, 79, 80, 81, 90 }

-- Workspace N inside the current group of 10 (on workspace 13, "2" means 12)
local function inGroupOf10(n)
    local current = hl.get_active_workspace().id
    return math.floor((current - 1) / 10) * 10 + n
end

---------------------------------------------------------------- Shell (the quickshell bar)

-- Tap Super alone: overview and app search. Fuzzel if the bar is not running.
local overview = run(qs .. " overview toggle || pkill fuzzel || fuzzel")
bind("SUPER + SUPER_L", overview, { release = true, description = "Shell: Overview and app search (tap Super)" })
bind("SUPER + SUPER_R", overview, { release = true })
-- Hold Super: workspace numbers on the bar
for _, key in ipairs({ "SUPER_L", "SUPER_R" }) do
    bind(key, bar("workspaceNumber"), { ignore_mods = true, transparent = true })
    bind(key, bar("workspaceNumber"), { ignore_mods = true, transparent = true, release = true })
end

bind("SUPER + Tab", bar("overviewToggle"))
bind("SUPER + V", bar("overviewClipboardToggle"), { description = "Shell: Clipboard history >> clipboard" })
bind("SUPER + V", run(qsAlive .. " || pkill fuzzel || cliphist list | fuzzel --match-mode fzf --dmenu | cliphist decode | wl-copy"))
bind("SUPER + Period", bar("overviewEmojiToggle"), { description = "Shell: Emoji >> clipboard" })
bind("SUPER + Period", run(qsAlive .. " || pkill fuzzel || " .. hyprScripts .. "/fuzzel-emoji.sh copy"))
bind("SUPER + N", bar("sidebarRightToggle"), { description = "Shell: Toggle right sidebar" })
bind("SUPER + Slash", bar("cheatsheetToggle"), { description = "Shell: Toggle cheatsheet" })
bind("SUPER + K", bar("oskToggle"), { description = "Shell: Toggle on-screen keyboard" })
bind("SUPER + M", bar("mediaControlsToggle"), { description = "Shell: Toggle media controls" })
bind("SUPER + G", bar("crosshairToggle"), { description = "Shell: Toggle crosshair" })
bind("SUPER + J", bar("barToggle"), { description = "Shell: Toggle bar" })
bind("CTRL + ALT + Delete", bar("sessionToggle"), { description = "Shell: Toggle session menu" })
bind("CTRL + ALT + Delete", run(qsAlive .. " || pkill wlogout || wlogout -p layer-shell"))
bind("SHIFT + SUPER + ALT + Slash", run("qs -p ~/.config/quickshell/$qsConfig/welcome.qml"))
bind("CTRL + SUPER + T", bar("wallpaperSelectorToggle"), { description = "Shell: Wallpaper selector" })
bind("CTRL + SUPER + T", run(qsAlive .. " || " .. qsScripts .. "/colors/switchwall.sh"))
bind("CTRL + SUPER + ALT + T", bar("wallpaperSelectorRandom"), { description = "Shell: Random wallpaper" })
bind("CTRL + SUPER + R", run("killall ags agsv1 gjs ydotool qs quickshell; qs -c $qsConfig &"),
    { description = "Shell: Restart widgets" })

-- Brightness and volume keys (also on the lock screen)
bind("XF86MonBrightnessUp", run(qs .. " brightness increment || brightnessctl s 5%+"), { locked = true, repeating = true })
bind("XF86MonBrightnessDown", run(qs .. " brightness decrement || brightnessctl s 5%-"), { locked = true, repeating = true })
bind("XF86AudioRaiseVolume", run("wpctl set-volume @DEFAULT_AUDIO_SINK@ 2%+ -l 1.5"), { locked = true, repeating = true })
bind("XF86AudioLowerVolume", run("wpctl set-volume @DEFAULT_AUDIO_SINK@ 2%-"), { locked = true, repeating = true })
bind("XF86AudioMute", run("wpctl set-mute @DEFAULT_SINK@ toggle"), { locked = true })
bind("SUPER + SHIFT + M", run("wpctl set-mute @DEFAULT_SINK@ toggle"), { locked = true, description = "Media: Toggle mute" })
bind("ALT + XF86AudioMute", run("wpctl set-mute @DEFAULT_SOURCE@ toggle"), { locked = true })
bind("XF86AudioMicMute", run("wpctl set-mute @DEFAULT_SOURCE@ toggle"), { locked = true })
bind("SUPER + ALT + M", run("wpctl set-mute @DEFAULT_SOURCE@ toggle"), { locked = true, description = "Media: Toggle mic" })

---------------------------------------------------------------- Utilities

bind("SUPER + SHIFT + S", bar("regionScreenshot"), { description = "Utilities: Screen snip" })
bind("SUPER + SHIFT + S", run(qsAlive .. " || pidof slurp || hyprshot --freeze --clipboard-only --mode region --silent"))
bind("SUPER + SHIFT + A", bar("regionSearch"), { description = "Utilities: Google Lens" })
bind("SUPER + SHIFT + A", run(qsAlive .. " || pidof slurp || " .. hyprScripts .. "/snip_to_search.sh"))

-- Text from a screen region >> clipboard (OCR)
local ocr = [[grim -g "$(slurp $SLURP_ARGS)" "/tmp/ocr_image.png" && tesseract "/tmp/ocr_image.png" stdout -l $(tesseract --list-langs | awk 'NR>1{print $1}' | tr '\n' '+' | sed 's/\+$/\n/') | wl-copy && rm "/tmp/ocr_image.png"]]
for _, keys in ipairs({ "SUPER + SHIFT + X", "SUPER + SHIFT + T" }) do
    bind(keys, bar("regionOcr"), keys == "SUPER + SHIFT + X" and { description = "Utilities: Text recognition >> clipboard" } or nil)
    bind(keys, run(qsAlive .. " || pidof slurp || " .. ocr))
end

bind("SUPER + SHIFT + C", run("hyprpicker -a"), { description = "Utilities: Pick color (hex) >> clipboard" })
bind("Print", run("grim - | wl-copy"), { locked = true, description = "Utilities: Screenshot >> clipboard" })
bind("CTRL + Print",
    run([[mkdir -p $(xdg-user-dir PICTURES)/Screenshots && grim $(xdg-user-dir PICTURES)/Screenshots/Screenshot_"$(date '+%Y-%m-%d_%H.%M.%S')".png]]),
    { locked = true, non_consuming = true, description = "Utilities: Screenshot >> clipboard and file" })
bind("CTRL + Print", run("grim - | wl-copy"), { locked = true, non_consuming = true })

-- Screen recording
bind("SUPER + SHIFT + R", bar("regionRecord"), { locked = true, description = "Utilities: Record region (no sound)" })
bind("SUPER + SHIFT + R", run(qsAlive .. " || " .. qsScripts .. "/videos/record.sh"), { locked = true })
bind("SUPER + ALT + R", bar("regionRecord"), { locked = true })
bind("SUPER + ALT + R", run(qsAlive .. " || " .. qsScripts .. "/videos/record.sh"), { locked = true })
bind("CTRL + ALT + R", run(qsScripts .. "/videos/record.sh --fullscreen"), { locked = true })
bind("SUPER + SHIFT + ALT + R", run(qsScripts .. "/videos/record.sh --fullscreen --sound"),
    { locked = true, description = "Utilities: Record screen (with sound)" })

---------------------------------------------------------------- Window

bind("SUPER + mouse:272", hl.dsp.window.drag(), { mouse = true, description = "Window: Move (drag)" })
bind("SUPER + mouse:274", hl.dsp.window.drag(), { mouse = true })
bind("SUPER + mouse:273", hl.dsp.window.resize(), { mouse = true, description = "Window: Resize (drag)" })

local arrows = { Left = "l", Right = "r", Up = "u", Down = "d" }
for key, dir in pairs(arrows) do
    bind("SUPER + " .. key, hl.dsp.focus({ direction = dir }))
    bind("SUPER + SHIFT + " .. key, hl.dsp.window.move({ direction = dir }))
end
bind("SUPER + BracketLeft", hl.dsp.focus({ direction = "l" }))
bind("SUPER + BracketRight", hl.dsp.focus({ direction = "r" }))

bind("ALT + F4", hl.dsp.window.close())
bind("SUPER + Q", hl.dsp.window.close(), { description = "Window: Close" })
bind("SUPER + SHIFT + ALT + Q", run("hyprctl kill"), { description = "Window: Kill (click a window)" })
bind("SUPER + Semicolon", hl.dsp.layout("splitratio -0.1"), { repeating = true })
bind("SUPER + Apostrophe", hl.dsp.layout("splitratio +0.1"), { repeating = true })
bind("SUPER + ALT + Space", hl.dsp.window.float({ action = "toggle" }), { description = "Window: Float/tile" })
bind("SUPER + D", hl.dsp.window.fullscreen({ mode = "maximized", action = "toggle" }), { description = "Window: Maximize" })
bind("SUPER + F", hl.dsp.window.fullscreen({ mode = "fullscreen", action = "toggle" }), { description = "Window: Fullscreen" })
bind("SUPER + ALT + F", hl.dsp.window.fullscreen_state({ internal = 0, client = 3, action = "toggle" }),
    { description = "Window: Fullscreen spoof" })
bind("SUPER + P", hl.dsp.window.pin(), { description = "Window: Pin (on every workspace)" })
bind("CTRL + SUPER + Backslash", hl.dsp.window.resize({ x = 640, y = 480, relative = false }))

-- Super+Alt+number: send the window to that workspace (in the current group of 10), stay here
for i = 1, 10 do
    local send = function()
        hl.dispatch(hl.dsp.window.move({ workspace = inGroupOf10(i), follow = false }))
    end
    bind("SUPER + ALT + code:" .. numberRow[i], send)
    bind("SUPER + ALT + code:" .. keypad[i], send)
end

-- Send the window to the next/previous workspace
bind("SUPER + SHIFT + mouse_down", hl.dsp.window.move({ workspace = "r-1" }))
bind("SUPER + SHIFT + mouse_up", hl.dsp.window.move({ workspace = "r+1" }))
bind("SUPER + ALT + mouse_down", hl.dsp.window.move({ workspace = "-1" }))
bind("SUPER + ALT + mouse_up", hl.dsp.window.move({ workspace = "+1" }))
bind("SUPER + ALT + Page_Down", hl.dsp.window.move({ workspace = "+1" }))
bind("SUPER + ALT + Page_Up", hl.dsp.window.move({ workspace = "-1" }))
bind("SUPER + SHIFT + Page_Down", hl.dsp.window.move({ workspace = "r+1" }))
bind("SUPER + SHIFT + Page_Up", hl.dsp.window.move({ workspace = "r-1" }))
bind("CTRL + SUPER + SHIFT + Right", hl.dsp.window.move({ workspace = "r+1" }))
bind("CTRL + SUPER + SHIFT + Left", hl.dsp.window.move({ workspace = "r-1" }))

-- Scratchpad (a hidden workspace)
bind("SUPER + ALT + S", hl.dsp.window.move({ workspace = "special:special", follow = false }),
    { description = "Window: Send to scratchpad" })
bind("CTRL + SUPER + S", hl.dsp.workspace.toggle_special("special"))

---------------------------------------------------------------- Workspace

-- Super+number: move the window to that workspace and go with it
for i = 1, 10 do
    local flags = (i == 1) and { description = "Workspace: Super+1..0 move the window to workspace 1..10" } or nil
    bind("SUPER + code:" .. numberRow[i], hl.dsp.window.move({ workspace = i }), flags)
    bind("SUPER + code:" .. keypad[i], hl.dsp.window.move({ workspace = i }), { dont_inhibit = true })
end
bind("SUPER + code:20", hl.dsp.window.move({ workspace = "r-1" }), { description = "Workspace: Super+- move the window left" })
bind("SUPER + code:21", hl.dsp.window.move({ workspace = "r+1" }), { description = "Workspace: Super+= move the window right" })

-- Alt+1..6: go to that slot in the current group (1-6 laptop, 7-12 external screen)
-- Alt+[ / Alt+]: switch between the groups, keeping the slot
local function currentWorkspace() return hl.get_active_workspace().id end
for slot = 1, 6 do
    bind("ALT + code:" .. numberRow[slot], function()
        local ws = currentWorkspace()
        hl.dispatch(hl.dsp.focus({ workspace = (ws <= 6) and slot or slot + 6 }))
    end, (slot == 1) and { description = "Workspace: Alt+1..6 go to slot in this group" } or nil)
end
bind("ALT + bracketleft", function()
    local ws = currentWorkspace()
    if ws > 6 then hl.dispatch(hl.dsp.focus({ workspace = ws - 6 })) end
end, { description = "Workspace: Alt+[ workspaces 1-6" })
bind("ALT + bracketright", function()
    local ws = currentWorkspace()
    if ws >= 1 and ws <= 6 then hl.dispatch(hl.dsp.focus({ workspace = ws + 6 })) end
end, { description = "Workspace: Alt+] workspaces 7-12" })

-- Go left/right. "r+1" counts workspaces, "+1" goes to the next number, "m+1" skips empty ones.
bind("CTRL + SUPER + Right", hl.dsp.focus({ workspace = "r+1" }), { description = "Workspace: Ctrl+Super+arrows go left/right" })
bind("CTRL + SUPER + Left", hl.dsp.focus({ workspace = "r-1" }))
bind("CTRL + SUPER + ALT + Right", hl.dsp.focus({ workspace = "m+1" }))
bind("CTRL + SUPER + ALT + Left", hl.dsp.focus({ workspace = "m-1" }))
bind("SUPER + Page_Down", hl.dsp.focus({ workspace = "+1" }))
bind("SUPER + Page_Up", hl.dsp.focus({ workspace = "-1" }))
bind("CTRL + SUPER + Page_Down", hl.dsp.focus({ workspace = "r+1" }))
bind("CTRL + SUPER + Page_Up", hl.dsp.focus({ workspace = "r-1" }))
bind("SUPER + mouse_up", hl.dsp.focus({ workspace = "+1" }))
bind("SUPER + mouse_down", hl.dsp.focus({ workspace = "-1" }))
bind("CTRL + SUPER + mouse_up", hl.dsp.focus({ workspace = "r+1" }))
bind("CTRL + SUPER + mouse_down", hl.dsp.focus({ workspace = "r-1" }))
bind("CTRL + SUPER + BracketLeft", hl.dsp.focus({ workspace = "-1" }))
bind("CTRL + SUPER + BracketRight", hl.dsp.focus({ workspace = "+1" }))
bind("CTRL + SUPER + Up", hl.dsp.focus({ workspace = "r-5" }))
bind("CTRL + SUPER + Down", hl.dsp.focus({ workspace = "r+5" }))

bind("SUPER + S", hl.dsp.workspace.toggle_special("special"), { description = "Workspace: Toggle scratchpad" })
bind("SUPER + mouse:275", hl.dsp.workspace.toggle_special("special"))

---------------------------------------------------------------- Virtual machines

-- Super+Alt+F1 turns every other keybind off (for a VM window), and on again.
hl.define_submap("virtual-machine", function()
    bind("SUPER + ALT + F1", function()
        if hl.get_current_submap() == "virtual-machine" then
            hl.exec_cmd("notify-send 'Exited Virtual Machine submap' 'Keybinds re-enabled' -a 'Hyprland'")
            hl.dispatch(hl.dsp.submap("reset"))
        else
            hl.exec_cmd("notify-send 'Entered Virtual Machine submap' 'Keybinds disabled. Hit Super+Alt+F1 to escape' -a 'Hyprland'")
            hl.dispatch(hl.dsp.submap("virtual-machine"))
        end
    end, { submap_universal = true, description = "Session: Super+Alt+F1 keybinds off/on (for VMs)" })
end)

-- Test notifications
bind("SUPER + ALT + F11", run([=[bash -c 'RANDOM_IMAGE=$(find ~/Pictures -type f | grep -v -i "nipple" | grep -v -i "pussy" | shuf -n 1); ACTION=$(notify-send "Test notification with body image" "This notification should contain your user account <b>image</b> and <a href=\"https://discord.com/app\">Discord</a> <b>icon</b>. Oh and here is a random image in your Pictures folder: <img src=\"$RANDOM_IMAGE\" alt=\"Testing image\"/>" -a "Hyprland keybind" -p -h "string:image-path:/var/lib/AccountsService/icons/$USER" -t 6000 -i "discord" -A "openImage=Open profile image" -A "action2=Open the random image" -A "action3=Useless button"); [[ $ACTION == *openImage ]] && xdg-open "/var/lib/AccountsService/icons/$USER"; [[ $ACTION == *action2 ]] && xdg-open "$RANDOM_IMAGE"']=]))
bind("SUPER + ALT + F12", run([=[bash -c 'RANDOM_IMAGE=$(find ~/Pictures -type f | grep -v -i "nipple" | grep -v -i "pussy" | shuf -n 1); ACTION=$(notify-send "Test notification" "This notification should contain a random image in your <b>Pictures</b> folder and <a href=\"https://discord.com/app\">Discord</a> <b>icon</b>.\n<i>Flick right to dismiss!</i>" -a "Discord (fake)" -p -h "string:image-path:$RANDOM_IMAGE" -t 6000 -i "discord" -A "openImage=Open profile image" -A "action2=Useless button" -A "action3=Cry more"); [[ $ACTION == *openImage ]] && xdg-open "/var/lib/AccountsService/icons/$USER"']=]))
bind("SUPER + ALT + Equal", run("notify-send 'Urgent notification' 'Ah hell no' -u critical -a 'Hyprland keybind'"))

---------------------------------------------------------------- Session

bind("SUPER + L", run("loginctl lock-session"), { description = "Session: Lock" })
bind("SUPER + SHIFT + L", run("systemctl suspend || loginctl suspend"), { locked = true, description = "Session: Sleep" })
bind("CTRL + SHIFT + ALT + SUPER + Delete", run("systemctl poweroff || loginctl poweroff"))

---------------------------------------------------------------- Screen zoom

bind("SUPER + Minus", run(qs .. " zoom zoomOut || " .. hyprScripts .. "/zoom.sh decrease 0.1"),
    { repeating = true, description = "Screen: Zoom out" })
bind("SUPER + Equal", run(qs .. " zoom zoomIn || " .. hyprScripts .. "/zoom.sh increase 0.1"),
    { repeating = true, description = "Screen: Zoom in" })
bind("SUPER + code:82", run(qs .. " zoom zoomOut || " .. hyprScripts .. "/zoom.sh decrease 0.1"), { repeating = true })
bind("SUPER + code:86", run(qs .. " zoom zoomIn || " .. hyprScripts .. "/zoom.sh increase 0.1"), { repeating = true })

---------------------------------------------------------------- Media

local nextTrack = [[playerctl next || playerctl position `bc <<< "100 * $(playerctl metadata mpris:length) / 1000000 / 100"`]]
bind("SUPER + SHIFT + N", run(nextTrack), { locked = true, description = "Media: Next track" })
bind("XF86AudioNext", run(nextTrack), { locked = true })
bind("SUPER + SHIFT + ALT + mouse:276", run(nextTrack))
bind("SUPER + SHIFT + B", run("playerctl previous"), { locked = true, description = "Media: Previous track" })
bind("XF86AudioPrev", run("playerctl previous"), { locked = true })
bind("SUPER + SHIFT + ALT + mouse:275", run("playerctl previous"))
bind("SUPER + SHIFT + P", run("playerctl play-pause"), { locked = true, description = "Media: Play/pause" })
bind("XF86AudioPlay", run("playerctl play-pause"), { locked = true })
bind("XF86AudioPause", run("playerctl play-pause"), { locked = true })

---------------------------------------------------------------- Apps

local first = hyprScripts .. "/launch_first_available.sh "
local terminal = first .. [["${TERMINAL}" "foot" "alacritty" "wezterm" "konsole" "kgx" "uxterm" "xterm"]]
bind("SUPER + Return", run(terminal), { description = "Apps: Terminal" })
bind("SUPER + T", run(terminal))
bind("CTRL + ALT + T", run(terminal))
bind("SUPER + E", run(first .. [["dolphin" "nautilus" "nemo" "thunar" "${TERMINAL}" "yazi"]]), { description = "Apps: File manager" })
bind("SUPER + W", run(first .. [["/var/lib/flatpak/exports/bin/com.brave.Browser" "flatpak run com.brave.Browser" "brave-browser" "brave" "google-chrome-stable" "firefox" "chromium" "microsoft-edge-stable" "opera" "librewolf"]]),
    { description = "Apps: Browser" })
bind("SUPER + C", run(first .. [["code" "codium" "cursor" "zed" "zedit" "zeditor" "kate" "gnome-text-editor" "emacs" "command -v nvim && nvim" "command -v micro && micro"]]),
    { description = "Apps: Code editor" })
bind("CTRL + SUPER + SHIFT + ALT + W", run(first .. [["wps" "onlyoffice-desktopeditors" "libreoffice"]]), { description = "Apps: Office" })
bind("SUPER + X", run(first .. [["kate" "gnome-text-editor" "emacs"]]), { description = "Apps: Text editor" })
bind("CTRL + SUPER + V", run(first .. [["pavucontrol-qt" "pavucontrol"]]), { description = "Apps: Volume mixer" })
bind("SUPER + I", run("XDG_CURRENT_DESKTOP=gnome " .. first .. [["qs -p ~/.config/quickshell/$qsConfig/settings.qml" "systemsettings" "gnome-control-center" "better-control"]]),
    { description = "Apps: Settings" })
bind("CTRL + SHIFT + Escape", run(first .. [["gnome-system-monitor" "plasma-systemmonitor --page-name Processes" "command -v btop && ${TERMINAL:-bash} -lc btop"]]),
    { description = "Apps: Task manager" })
bind("SUPER + SHIFT + 0", run("~/.config/hypr/scripts/monitor-refresh-rate.sh"), { description = "Screen: Toggle laptop refresh rate" })
