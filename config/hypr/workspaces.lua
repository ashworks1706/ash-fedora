-- Which workspaces belong to which screen.
-- Laptop screen (eDP-1): 1-6. External HDMI screen: 7-12. Alt+[ and Alt+] switch between the two groups.
for ws = 1, 6 do
    hl.workspace_rule({ workspace = tostring(ws), monitor = "eDP-1", default = (ws == 1) })
end
for ws = 7, 12 do
    hl.workspace_rule({ workspace = tostring(ws), monitor = "HDMI-A-1", default = (ws == 7) })
end
