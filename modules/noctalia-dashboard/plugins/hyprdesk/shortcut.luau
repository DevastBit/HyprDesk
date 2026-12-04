--!strict
-- Opens the HyprDesk dashboard from Noctalia's control center.

local function render()
    shortcut.setLabel("HyprDesk")
    shortcut.setIcon("settings")
    shortcut.setActive(false)
    shortcut.setEnabled(true)
end

render()

function onClick()
    noctalia.togglePanel("devastbit/hyprdesk:dashboard")
end
