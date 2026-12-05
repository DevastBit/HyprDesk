-- Open the standalone HyprDesk System Settings window.
-- This shortcut is intentionally a launcher, not a Noctalia panel.
local function render()
    shortcut.setLabel("HyprDesk")
    shortcut.setIcon("settings")
    shortcut.setActive(false)
    shortcut.setEnabled(noctalia.commandExists("hyprdesk"))
end

render()

function onClick()
    local launched = noctalia.runAsync({ "hyprdesk", "settings" })
    if not launched then
        noctalia.notifyError("HyprDesk could not be opened", "Make sure the HyprDesk manager is installed and available on PATH.")
    end
end
