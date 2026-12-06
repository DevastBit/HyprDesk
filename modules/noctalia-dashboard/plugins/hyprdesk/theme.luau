-- Shared Noctalia palette bridge for every HyprDesk GTK tool.
local M = {}
local roles = {
    "surface",
    "on_surface",
    "on_surface_variant",
    "surface_container_low",
    "surface_container",
    "surface_container_high",
    "surface_container_highest",
    "primary",
    "on_primary",
    "primary_container",
    "on_primary_container",
    "secondary",
    "on_secondary",
    "secondary_container",
    "on_secondary_container",
    "tertiary",
    "on_tertiary",
    "tertiary_container",
    "on_tertiary_container",
    "error",
    "on_error",
    "error_container",
    "on_error_container",
    "outline_variant",
    "shadow",
    "scrim",
    "hover",
    "on_hover",
}
function M.palette()
    local palette = { dark = noctalia.isDarkMode() }
    for _, role in ipairs(roles) do
        palette[role] = noctalia.getColor(role)
    end
    return palette
end
function M.encode()
    return noctalia.json.encode(M.palette())
end
function M.sync(callback, encoded)
    local payload = encoded or M.encode()
    local accepted = noctalia.runAsync({
        "hyprdesk", "theme", "sync", "--palette-json", payload
    }, function(result)
        if result.exitCode ~= 0 then
            if callback then callback(false, result.stderr ~= "" and result.stderr or "Noctalia palette sync failed.") end
            return
        end
        if callback then callback(true) end
    end, 5000)
    if not accepted and callback then callback(false, "Could not start Noctalia palette synchronization.") end
    return accepted
end
return M
