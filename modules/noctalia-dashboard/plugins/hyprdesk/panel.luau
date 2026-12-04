--!strict
-- Lightweight Noctalia dashboard. The manager remains on-demand; no service or polling loop.

local modules = {}
local loading = false
local message = "Manage optional desktop tools from one place."

local function render()
    local rows = {}

    table.insert(rows, ui.row({ align = "center", gap = 10 }, {
        ui.label({ text = "HyprDesk", fontSize = 18, flexGrow = 1 }),
        ui.button({ text = "Refresh", variant = "secondary", onClick = function()
            refreshModules()
        end }),
        ui.button({ glyph = "settings", tooltip = "Open detailed settings", onClick = function()
            noctalia.runAsync({ "hyprdesk", "settings" })
        end }),
    }))

    table.insert(rows, ui.label({ text = message, color = "on_surface_variant" }))

    if loading then
        table.insert(rows, ui.label({ text = "Loading modules…" }))
    elseif #modules == 0 then
        table.insert(rows, ui.label({ text = "No modules were returned. Check that the hyprdesk command is available." }))
    else
        local moduleRows = {}
        for _, item in ipairs(modules) do
            local module = item
            local state = module.enabled and "Enabled" or "Disabled"
            local action = module.enabled and "Disable" or "Enable"
            table.insert(moduleRows, ui.row({ align = "center", gap = 10 }, {
                ui.column({ flexGrow = 1, gap = 3 }, {
                    ui.label({ text = module.name, fontSize = 14 }),
                    ui.label({ text = module.description, color = "on_surface_variant", fontSize = 11 }),
                }),
                ui.label({ text = state, color = module.enabled and "primary" or "secondary" }),
                ui.button({
                    text = action,
                    controlSize = "sm",
                    variant = module.enabled and "secondary" or "primary",
                    onClick = function()
                        setModuleEnabled(module.id, not module.enabled)
                    end,
                }),
            }))
        end
        table.insert(rows, ui.scroll({ flexGrow = 1, gap = 10 }, moduleRows))
    end

    table.insert(rows, ui.row({ align = "center", gap = 8 }, {
        ui.label({ text = "No background service is used.", color = "on_surface_variant", fontSize = 11, flexGrow = 1 }),
        ui.button({ text = "Close", variant = "ghost", onClick = function()
            panel.close()
        end }),
    }))

    panel.render(ui.column({ flexGrow = 1, gap = 14 }, rows))
end

function refreshModules()
    loading = true
    message = "Reading module status…"
    render()
    local accepted = noctalia.runAsync({ "hyprdesk", "module", "list", "--json" }, function(result)
        loading = false
        if result.exitCode ~= 0 then
            message = result.stderr ~= "" and result.stderr or "Could not read HyprDesk module status."
            modules = {}
            render()
            return
        end

        local decoded, decodeError = json.decode(result.stdout)
        if type(decoded) ~= "table" then
            message = "Invalid module status response: " .. tostring(decodeError)
            modules = {}
            render()
            return
        end
        modules = decoded
        message = "Enable, disable or configure each desktop tool."
        render()
    end, 5000)

    if not accepted then
        loading = false
        message = "Could not start the HyprDesk manager command."
        render()
    end
end

function setModuleEnabled(moduleId, enabled)
    local action = enabled and "enable" or "disable"
    message = (enabled and "Enabling " or "Disabling ") .. moduleId .. "…"
    render()
    local accepted = noctalia.runAsync({ "hyprdesk", "module", action, moduleId }, function(result)
        if result.exitCode ~= 0 then
            local detail = result.stderr ~= "" and result.stderr or "Module operation failed."
            noctalia.notifyError("HyprDesk", detail)
        end
        refreshModules()
    end, 60000)

    if not accepted then
        noctalia.notifyError("HyprDesk", "Could not start the module manager.")
        refreshModules()
    end
end

function onOpen(_context)
    refreshModules()
end

function onIpc(event, _payload)
    if event == "refresh" then
        refreshModules()
    end
end
