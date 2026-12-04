-- Noctalia Window Switcher Zoom
-- Hyprland-side integration: no Noctalia source patch, plugin, daemon or polling.

local SWITCHER_TIMEOUT_MS = 120000
local ESCAPE_XKB_KEYCODE = 9

local switcher_armed = false
local switcher_timer = nil
local switcher_start_address = nil
local zoomed_address = nil

local function address_of(window)
    if window == nil or window.address == nil then
        return nil
    end
    local address = tostring(window.address)
    if address:sub(1, 2) ~= "0x" then
        address = "0x" .. address
    end
    return address
end

local function selector_for_address(address)
    return address and ("address:" .. address) or nil
end

local function stop_switcher_timer()
    if switcher_timer ~= nil then
        switcher_timer:set_enabled(false)
        switcher_timer = nil
    end
end

local function disarm_switcher()
    switcher_armed = false
    switcher_start_address = nil
    stop_switcher_timer()
end

local function arm_switcher()
    disarm_switcher()
    local active = hl.get_active_window()
    switcher_start_address = address_of(active)
    switcher_armed = true
    switcher_timer = hl.timer(function()
        disarm_switcher()
    end, { timeout = SWITCHER_TIMEOUT_MS, type = "oneshot" })
end

local function set_maximized(window)
    local address = address_of(window)
    if address == nil then
        return
    end
    -- State 2 is real fullscreen; state 1 is already maximized.
    if window.fullscreen == 2 or window.fullscreen == 1 then
        return
    end
    zoomed_address = address
    hl.dispatch(hl.dsp.window.fullscreen({
        mode = "maximized",
        action = "set",
        window = selector_for_address(address)
    }))
end

local function restore_address(address)
    local selector = selector_for_address(address)
    if selector == nil then
        return
    end
    local window = hl.get_window(selector)
    if window ~= nil and window.fullscreen == 1 then
        hl.dispatch(hl.dsp.window.fullscreen({
            mode = "maximized",
            action = "unset",
            window = selector
        }))
    end
end

local function open_switcher(reverse)
    arm_switcher()
    local command = reverse
        and "noctalia msg window-switcher hold reverse current"
        or "noctalia msg window-switcher hold current"
    hl.dispatch(hl.dsp.exec_cmd(command))
end

-- Opening Noctalia's layer surface can emit window.active with a nil window.
-- Do not consume the pending selection for that transition. Wait until the
-- switcher commits a different real toplevel window.
hl.on("window.active", function(window)
    local new_address = address_of(window)

    if switcher_armed then
        if new_address == nil or new_address == switcher_start_address then
            return
        end
        disarm_switcher()
        set_maximized(window)
        return
    end

    if zoomed_address ~= nil and new_address ~= zoomed_address then
        local previous_address = zoomed_address
        zoomed_address = nil
        restore_address(previous_address)
    end
end)

-- Escape cancels the pending action so a later unrelated focus change is safe.
hl.on("input.keyboard.key", function(keycode, _, state)
    if switcher_armed and keycode == ESCAPE_XKB_KEYCODE and state == 1 then
        disarm_switcher()
    end
end)

hl.on("window.fullscreen", function(window)
    if window ~= nil and zoomed_address ~= nil
        and address_of(window) == zoomed_address
        and window.fullscreen ~= 1 then
        zoomed_address = nil
    end
end)

hl.on("window.close", function(window)
    if switcher_armed then
        disarm_switcher()
    end
    if window ~= nil and address_of(window) == zoomed_address then
        zoomed_address = nil
    end
end)

hl.on("window.destroy", function(window)
    if window ~= nil and address_of(window) == zoomed_address then
        zoomed_address = nil
    end
end)

local function restore_active_window()
    local window = hl.get_active_window()
    if window == nil or window.fullscreen ~= 1 then
        return
    end
    local address = address_of(window)
    if address == zoomed_address then
        zoomed_address = nil
    end
    hl.dispatch(hl.dsp.window.fullscreen({
        mode = "maximized",
        action = "unset",
        window = selector_for_address(address)
    }))
end

-- The managed import is loaded after the user's existing bindings. Uninstalling
-- removes this module and restores the previous bindings after a Hyprland reload.
hl.unbind("ALT + TAB")
hl.unbind("ALT + SHIFT + TAB")
hl.unbind("SUPER + M")

hl.bind("ALT + TAB", function()
    open_switcher(false)
end)

hl.bind("ALT + SHIFT + TAB", function()
    open_switcher(true)
end)

hl.bind("SUPER + M", function()
    restore_active_window()
end)
