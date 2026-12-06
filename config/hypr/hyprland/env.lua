-- Environment variables for Hyprland and every app it starts.

-- Which quickshell config is the bar ($qsConfig in commands: qs -c $qsConfig)
hl.env("qsConfig", "ii")

-- Wayland for Electron and Qt apps
hl.env("ELECTRON_OZONE_PLATFORM_HINT", "auto")
hl.env("QT_QPA_PLATFORM", "wayland")

-- Python packages for the bar's scripts
hl.env("ILLOGICAL_IMPULSE_VIRTUAL_ENV", HOME .. "/.local/state/quickshell/.venv")

hl.env("TERMINAL", "kitty")
