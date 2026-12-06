-- Window rules: which windows float, where they go, how big they are.
-- Match fields are regular expressions. Sizes like "(monitor_w*0.45)" are a share of the screen.
-- Find a window's class and title with:  hyprctl clients

local function rule(match, effects)
    effects.match = match
    hl.window_rule(effects)
end

rule({ class = "^()$", title = "^()$" }, { no_blur = true })

-- File pickers and dialogs: float in the middle
for _, title in ipairs({
    "^(Open File)(.*)$", "^(Select a File)(.*)$", "^(Choose wallpaper)(.*)$", "^(Open Folder)(.*)$",
    "^(Save As)(.*)$", "^(Library)(.*)$", "^(File Upload)(.*)$", "^(.*)(wants to save)$", "^(.*)(wants to open)$",
}) do
    rule({ title = title }, { float = true, center = true })
end
rule({ title = "^(Choose wallpaper)(.*)$" }, { size = { "(monitor_w*0.60)", "(monitor_h*0.65)" } })

-- Small tools: float
for _, class in ipairs({ "^(blueberry\\.py)$", "^(guifetch)$", ".*plasmawindowed.*", "kcm_.*", ".*bluedevilwizard", "^(Zotero)$" }) do
    rule({ class = class }, { float = true })
end
for _, class in ipairs({ "^(pavucontrol)$", "^(org.pulseaudio.pavucontrol)$", "^(nm-connection-editor)$" }) do
    rule({ class = class }, { float = true, center = true, size = { "(monitor_w*0.45)", "(monitor_h*0.45)" } })
end
rule({ class = "org.freedesktop.impl.portal.desktop.kde" },
    { float = true, size = { "(monitor_w*0.60)", "(monitor_h*0.65)" } })
for _, title in ipairs({ ".*Welcome", "^(illogical-impulse Settings)$", ".*Shell conflicts.*" }) do
    rule({ title = title }, { float = true })
end

-- Apps that float at a fixed size
rule({ title = ".*[Dd]iscord.*" }, { float = true, size = { 1600, 900 } })
rule({ title = ".*[Ss]lack.*" }, { float = true, center = true, size = { 1400, 820 } })
rule({ initial_class = "^(spotify)$", initial_title = "^(Spotify Premium)$" }, { float = true, size = { 2000, 950 } })
rule({ title = ".*[Tt]hunderbird.*" }, { float = true, size = { 2000, 950 } })
rule({ class = "^(org\\.gnome\\.TextEditor)$" }, { float = true, center = true, size = { 1200, 900 } })
rule({ class = "^(kitty)$" }, { float = true, center = true, size = { 1400, 820 } })
rule({ class = "^dev\\.warp\\.Warp$" }, { tile = true })

-- Picture-in-picture: small, bottom right, on every workspace
rule({ title = "^([Pp]icture[-\\s]?[Ii]n[-\\s]?[Pp]icture)(.*)$" }, {
    float = true, pin = true, keep_aspect_ratio = true,
    move = { "(monitor_w*0.73)", "(monitor_h*0.72)" },
    size = { "(monitor_w*0.25)", "(monitor_h*0.25)" },
})

-- Games: allow tearing (only works with general.allow_tearing = true)
for _, m in ipairs({ { title = ".*\\.exe" }, { title = ".*minecraft.*" }, { class = "^(steam_app).*" } }) do
    rule(m, { immediate = true })
end

-- JetBrains popups must not steal focus
rule({ class = "^jetbrains-.*$", float = true, title = "^$|^\\s$|^win\\d+$" }, { no_initial_focus = true })

-- No shadow on tiled windows
rule({ float = false }, { no_shadow = true })

-- The scratchpad (Super+S) has wider gaps
hl.workspace_rule({ workspace = "special:special", gaps_out = 30 })
