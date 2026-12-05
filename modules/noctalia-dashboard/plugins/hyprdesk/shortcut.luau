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
        surface_container_low = noctalia.getColor("surface_container_low") or "#292a2d",
        surface_container = noctalia.getColor("surface_container") or "#303134",
        surface_container_high = noctalia.getColor("surface_container_high") or "#3a3b3e",
        surface_container_highest = noctalia.getColor("surface_container_highest") or "#45464a",
        on_surface = noctalia.getColor("on_surface") or "#f1f3f4",
        on_surface_variant = noctalia.getColor("on_surface_variant") or "#c4c7c5",
        primary = noctalia.getColor("primary") or "#a8c7fa",
        on_primary = noctalia.getColor("on_primary") or "#202124",
        primary_container = noctalia.getColor("primary_container") or "#334968",
        on_primary_container = noctalia.getColor("on_primary_container") or "#d7e3ff",
        secondary = noctalia.getColor("secondary") or "#bfc6dc",
        secondary_container = noctalia.getColor("secondary_container") or "#3a3b40",
        on_secondary_container = noctalia.getColor("on_secondary_container") or "#e1e2ec",
        tertiary_container = noctalia.getColor("tertiary_container") or "#4a3b50",
        on_tertiary_container = noctalia.getColor("on_tertiary_container") or "#f3daff",
        scrim = noctalia.getColor("scrim") or "#000000",
        on_secondary = noctalia.getColor("on_secondary") or "#293042",
        tertiary = noctalia.getColor("tertiary") or "#dfc0e8",
        on_tertiary = noctalia.getColor("on_tertiary") or "#3e2848",
        outline_variant = noctalia.getColor("outline_variant") or "#5f6368",
        hover = noctalia.getColor("hover") or "#3c4043",
        on_hover = noctalia.getColor("on_hover") or "#f1f3f4",
        error = noctalia.getColor("error") or "#f2b8b5",
        on_error = noctalia.getColor("on_error") or "#601410",
        error_container = noctalia.getColor("error_container") or "#8c1d18",
        on_error_container = noctalia.getColor("on_error_container") or "#f9dedc",
        shadow = noctalia.getColor("shadow") or "#000000",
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
