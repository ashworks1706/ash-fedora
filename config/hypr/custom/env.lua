-- Your environment variables.

-- Links open through open-url (it sends login pages to the Mac when you are away)
hl.env("BROWSER", HOME .. "/.local/bin/open-url")
hl.env("XDG_DEFAULT_BROWSER", "open-url.desktop")

-- Draw the desktop on the AMD iGPU; the NVIDIA GPU is only used for outputs wired to it.
-- Without this Hyprland keeps the NVIDIA GPU awake all the time (more heat, less battery).
-- The /dev/dri/amd-igpu and nvidia-dgpu names come from /etc/udev/rules.d/90-gpu-links.rules.
hl.env("AQ_DRM_DEVICES", "/dev/dri/amd-igpu:/dev/dri/nvidia-dgpu")
