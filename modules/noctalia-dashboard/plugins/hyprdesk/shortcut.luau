-- Open the standalone HyprDesk System Settings window.
local noctaliaTheme = require("./theme.luau")
-- This shortcut is intentionally a launcher, not a Noctalia panel.
local function render()
    shortcut.setLabel("HyprDesk")
    shortcut.setIcon("settings")
    shortcut.setActive(false)
    shortcut.setEnabled(noctalia.commandExists("hyprdesk"))
end

render()

local function syncNoctaliaTheme(callback)
    noctaliaTheme.sync(function(ok, detail)
        if not ok then
            noctalia.notifyError("HyprDesk", tostring(detail))
            return
        end
        callback()
    end)
end

function onClick()
    syncNoctaliaTheme(function()
        local launched = noctalia.runAsync({ "hyprdesk", "settings" })
        if not launched then
            noctalia.notifyError("HyprDesk could not be opened", "Make sure the HyprDesk manager is installed and available on PATH.")
        end
    end)
end
