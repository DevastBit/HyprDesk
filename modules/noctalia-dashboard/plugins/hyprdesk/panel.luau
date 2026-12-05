--!strict
-- Noctalia-native HyprDesk dashboard. Commands run only after user interaction or panel open.

local modules = {}
local selectedSettings = nil
local pendingSettings = {}
local loading = false
local message = "Manage desktop tools and their settings from one place."

local render

local function runNoctaliaAction(commandParts, label)
    local argv = { "noctalia", "msg" }
    for _, part in ipairs(commandParts) do
        table.insert(argv, part)
    end
    local accepted = noctalia.runAsync(argv, function(result)
        if result.exitCode ~= 0 then
            noctalia.notifyError("HyprDesk", result.stderr ~= "" and result.stderr or (label .. " failed."))
            return
        end
        message = label .. " completed."
        render()
    end, 8000)

    if not accepted then
        noctalia.notifyError("HyprDesk", "Could not start " .. label .. ".")
    end
end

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
        if callback then
            callback()
        end
    end, 5000)

    if not accepted then
        noctalia.notifyError("HyprDesk", "Could not start Noctalia theme synchronization.")
    end
end

local function launchTool(argv, label)
    syncNoctaliaTheme(function()
        local accepted = noctalia.runAsync(argv)
        if not accepted then
            noctalia.notifyError("HyprDesk", "Could not open " .. label .. ".")
        end
    end)
end

local function quickButton(label, ...)
    local commandParts = { ... }
    return ui.button({
        text = label,
        controlSize = "sm",
        variant = "secondary",
        onClick = function()
            runNoctaliaAction(commandParts, label)
        end,
    })
end

render = function()
    local body = {}

    table.insert(body, ui.label({ text = message, color = "on_surface_variant" }))
    table.insert(body, ui.column({ gap = 8 }, {
        ui.label({ text = "Quick controls", fontSize = 14 }),
        ui.row({ gap = 6 }, {
            quickButton("Volume −", "volume-down"),
            quickButton("Volume +", "volume-up"),
            quickButton("Mute", "volume-mute"),
        }),
        ui.row({ gap = 6 }, {
            quickButton("Brightness −", "brightness-down"),
            quickButton("Brightness +", "brightness-up"),
            quickButton("Wi-Fi", "wifi-toggle"),
        }),
        ui.row({ gap = 6 }, {
            quickButton("Bluetooth", "bluetooth-toggle"),
            quickButton("Night light", "nightlight-toggle"),
        }),
        ui.row({ gap = 6 }, {
            quickButton("Caffeine", "caffeine-toggle"),
            quickButton("Do not disturb", "notification-dnd-toggle"),
        }),
        ui.row({ gap = 6 }, {
            quickButton("Theme mode", "theme-mode-toggle"),
            quickButton("Appearance", "settings-open", "theme"),
            quickButton("Control Center", "panel-toggle", "control-center"),
        }),
        ui.row({ gap = 6 }, {
            quickButton("Clipboard history", "panel-toggle", "clipboard"),
            quickButton("Screenshot region", "screenshot-region"),
        }),
        ui.label({ text = "Desktop tools", fontSize = 14 }),
        ui.row({ gap = 6 }, {
            ui.button({ text = "Keybinds", variant = "secondary", onClick = function()
                launchTool({ "hyprdesk", "keybinds" }, "Visual Keybind Manager")
            end }),
            ui.button({ text = "Windows", variant = "secondary", onClick = function()
                launchTool({ "hyprdesk", "windows" }, "Window and Workspace Manager")
            end }),
            ui.button({ text = "Utilities", variant = "secondary", onClick = function()
                launchTool({ "hyprdesk", "utilities" }, "Desktop Utilities")
            end }),
            ui.button({ text = "Settings", variant = "secondary", onClick = function()
                launchTool({ "hyprdesk", "settings" }, "HyprDesk Settings")
            end }),
        }),
    }))

    if loading then
        table.insert(body, ui.label({ text = "Loading…" }))
    elseif #modules == 0 then
        table.insert(body, ui.label({
            text = "No modules were returned. Check that hyprdesk is available in PATH.",
            color = "on_surface_variant",
        }))
    else
        for _, item in ipairs(modules) do
            local module = item
            local state = module.enabled and "Enabled" or "Disabled"
            local action = module.enabled and "Disable" or "Enable"
            table.insert(body, ui.row({ align = "center", gap = 10 }, {
                ui.column({ flexGrow = 1, gap = 3 }, {
                    ui.label({ text = module.name, fontSize = 14 }),
                    ui.label({ text = module.description, color = "on_surface_variant", fontSize = 11 }),
                }),
                ui.label({ text = state, color = module.enabled and "primary" or "on_surface_variant" }),
                module.has_settings and ui.button({
                    glyph = "settings-2",
                    tooltip = "Configure " .. module.name,
                    variant = "ghost",
                    onClick = function()
                        loadModuleSettings(module.id)
                    end,
                }) or ui.box({ width = 1, height = 1, opacity = 0 }),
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
    end

    if selectedSettings ~= nil then
        table.insert(body, ui.row({ align = "center", gap = 8 }, {
            ui.label({ text = selectedSettings.id .. " settings", fontSize = 15, flexGrow = 1 }),
            ui.button({ text = "Back", variant = "ghost", onClick = function()
                selectedSettings = nil
                message = "Manage desktop tools and their settings from one place."
                render()
            end }),
        }))

        for _, item in ipairs(selectedSettings.settings) do
            local setting = item
            table.insert(body, ui.column({ gap = 6 }, {
                ui.label({ text = setting.label or setting.key, fontSize = 13 }),
                setting.description and ui.label({
                    text = setting.description,
                    color = "on_surface_variant",
                    fontSize = 11,
                }) or ui.box({ width = 1, height = 1, opacity = 0 }),
                setting.type == "boolean" and ui.toggle({
                    checked = setting.value == true or setting.value == "true",
                    onChange = function(value)
                        setModuleSetting(selectedSettings.id, setting.key, value == true or value == "true")
                    end,
                }) or setting.type == "integer" and ui.slider({
                    min = setting.min or 0,
                    max = setting.max or 100,
                    step = setting.step or 1,
                    value = setting.value,
                    onChange = function(value)
                        pendingSettings[setting.key] = value
                    end,
                    onDragEnd = function()
                        local value = pendingSettings[setting.key]
                        if value ~= nil then
                            pendingSettings[setting.key] = nil
                            setModuleSetting(selectedSettings.id, setting.key, value)
                        end
                    end,
                }) or setting.type == "choice" and ui.select({
                    options = setting.choices,
                    selectedIndex = (table.find(setting.choices, setting.value) or 1) - 1,
                    onChange = function(index)
                        local selectedIndex = tonumber(index)
                        local value = selectedIndex and setting.choices[selectedIndex + 1] or nil
                        if value ~= nil then
                            setModuleSetting(selectedSettings.id, setting.key, value)
                        end
                    end,
                }) or setting.type == "string" and ui.input({
                    value = setting.value,
                    placeholder = setting.label or setting.key,
                    onSubmit = function(value)
                        setModuleSetting(selectedSettings.id, setting.key, value)
                    end,
                }) or ui.label({ text = "Unsupported setting type: " .. tostring(setting.type) }),
            }))
        end
    end

    table.insert(body, ui.label({
        text = "No background service is used. Status refreshes only when this panel is opened or refreshed.",
        color = "on_surface_variant",
        fontSize = 10,
    }))

    panel.render(ui.column({ flexGrow = 1, gap = 12 }, {
        ui.row({ align = "center", gap = 8 }, {
            ui.label({ text = "HyprDesk", fontSize = 18, flexGrow = 1 }),
            ui.button({ text = "Refresh", variant = "secondary", onClick = function()
                refreshModules()
            end }),
        }),
        ui.scroll({ flexGrow = 1, gap = 12 }, body),
        ui.row({ justify = "end" }, {
            ui.button({ text = "Close", variant = "ghost", onClick = function()
                panel.close()
            end }),
        }),
    }))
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

        local decoded, decodeError = noctalia.json.decode(result.stdout)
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

function loadModuleSettings(moduleId)
    message = "Loading settings for " .. moduleId .. "…"
    render()
    local accepted = noctalia.runAsync({ "hyprdesk", "module", "configure", moduleId, "--json" }, function(result)
        if result.exitCode ~= 0 then
            noctalia.notifyError("HyprDesk", result.stderr ~= "" and result.stderr or "Could not read module settings.")
            return
        end
        local decoded, decodeError = noctalia.json.decode(result.stdout)
        if type(decoded) ~= "table" or type(decoded.settings) ~= "table" then
            noctalia.notifyError("HyprDesk", "Invalid module settings response: " .. tostring(decodeError))
            return
        end
        selectedSettings = decoded
        pendingSettings = {}
        message = "Settings are applied when a control is committed. Failed changes are rolled back."
        render()
    end, 5000)

    if not accepted then
        noctalia.notifyError("HyprDesk", "Could not start the settings command.")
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

function setModuleSetting(moduleId, key, value)
    local accepted = noctalia.runAsync({ "hyprdesk", "module", "set", moduleId, key, tostring(value) }, function(result)
        if result.exitCode ~= 0 then
            noctalia.notifyError("HyprDesk", result.stderr ~= "" and result.stderr or "Could not apply the setting.")
            loadModuleSettings(moduleId)
            return
        end
        loadModuleSettings(moduleId)
        refreshModules()
    end, 60000)

    if not accepted then
        noctalia.notifyError("HyprDesk", "Could not start the settings update.")
    end
end

function onOpen(_context)
    selectedSettings = nil
    refreshModules()
end

function onIpc(event, _payload)
    if event == "refresh" then
        refreshModules()
    end
end
