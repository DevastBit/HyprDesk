-- Open the standalone HyprDesk System Settings window.
-- This shortcut is intentionally a launcher, not a Noctalia panel.
local function render()
    shortcut.setLabel("HyprDesk")
    shortcut.setIcon("settings")
    shortcut.setActive(false)
    shortcut.setEnabled(noctalia.commandExists("hyprdesk"))
end

render()

local function syncNoctaliaTheme(callback)
    local palette = {
        dark = noctalia.isDarkMode(),
        surface = noctalia.getColor("surface") or "#202124",
        surface_container = noctalia.getColor("surface_container") or "#303134",
        on_surface = noctalia.getColor("on_surface") or "#f1f3f4",
        on_surface_variant = noctalia.getColor("on_surface_variant") or "#c4c7c5",
        primary = noctalia.getColor("primary") or "#a8c7fa",
        on_primary = noctalia.getColor("on_primary") or "#202124",
        outline_variant = noctalia.getColor("outline_variant") or "#5f6368",
        hover = noctalia.getColor("hover") or "#3c4043",
        on_hover = noctalia.getColor("on_hover") or "#f1f3f4",
        error = noctalia.getColor("error") or "#f2b8b5",
    }
    local accepted = noctalia.runAsync({
        "hyprdesk", "theme", "sync", "--palette-json", noctalia.json.encode(palette)
    }, function(result)
        if result.exitCode ~= 0 then
            noctalia.notifyError("HyprDesk", result.stderr ~= "" and result.stderr or "Could not sync the Noctalia theme.")
            return
        end
        callback()
    end, 5000)

    if not accepted then
        noctalia.notifyError("HyprDesk", "Could not start Noctalia theme synchronization.")
    end
end

function onClick()
    syncNoctaliaTheme(function()
        local launched = noctalia.runAsync({ "hyprdesk", "settings" })
        if not launched then
            noctalia.notifyError("HyprDesk could not be opened", "Make sure the HyprDesk manager is installed and available on PATH.")
        end
    end)
end
