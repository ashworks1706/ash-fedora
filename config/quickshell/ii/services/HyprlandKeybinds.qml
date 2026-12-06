pragma Singleton
pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland

/**
 * A service that provides access to Hyprland keybinds.
 * Reads them with scripts/hyprland/get_keybinds_lua.py (from `hyprctl binds -j`).
 */
Singleton {
    id: root
    // Hyprland 0.57+: keybinds live in Lua, so they are read from `hyprctl binds -j`
    // (scripts/hyprland/get_keybinds_lua.py). Only binds with a "Section: text" description show.
    property string keybindParserPath: FileUtils.trimFileProtocol(`${Directories.scriptPath}/hyprland/get_keybinds_lua.py`)
    property var keybinds: {"children": []}

    Connections {
        target: Hyprland

        function onRawEvent(event) {
            if (event.name == "configreloaded") {
                getKeybinds.running = true
            }
        }
    }

    Process {
        id: getKeybinds
        running: true
        command: [root.keybindParserPath]

        stdout: SplitParser {
            onRead: data => {
                try {
                    root.keybinds = JSON.parse(data)
                } catch (e) {
                    console.error("[CheatsheetKeybinds] Error parsing keybinds:", e)
                }
            }
        }
    }
}
