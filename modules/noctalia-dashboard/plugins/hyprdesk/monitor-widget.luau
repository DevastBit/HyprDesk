--!strict
-- Noctalia desktop widget backed by HyprDesk's read-only telemetry snapshot.
local previous = nil
local pending = false
local lastPoll = 0
local config = {
    show_cpu = true, show_gpu = true, show_memory = true, show_swap = true, show_storage = true,
    show_network = true, show_cpu_temperature = true, show_cpu_frequency = true,
    show_gpu_edge = true, show_gpu_hotspot = true, show_disk_temperature = true,
    show_cores = false, show_vram = true, show_gpu_clocks = true,
    show_gpu_fans = true, show_per_disk = true, show_graphs = true,
    density = "balanced", layout = "stacked", refresh_seconds = 2, graph_height = 56, background_opacity = 88,
}
local history = {
    cpu = {}, cpuTemp = {}, gpu = {}, gpuEdge = {}, gpuHotspot = {},
    memory = {}, storage = {}, diskTemp = {}, rx = {}, tx = {},
}
local last = nil
local lastError = nil
local coreUsage = {}

local function clamp(value, low, high)
    return math.max(low, math.min(high, value))
end

local function append(values, value)
    table.insert(values, value or 0)
    while #values > 60 do
        table.remove(values, 1)
    end
end

local function rate(current, old, field, elapsed, multiplier)
    local before = old and old[field] or current[field]
    return math.max(0, (current[field] - before) * (multiplier or 1) / math.max(0.001, elapsed))
end

local function calculate(snapshot)
    local cpu = snapshot.cpu or {}
    local memory = snapshot.memory or {}
    local gpu = snapshot.gpu or {}
    local dt = previous and (snapshot.timestamp - previous.timestamp) or 0
    local cpuLoad = nil
    if previous and previous.cpu then
        local total = (cpu.total_ticks or 0) - (previous.cpu.total_ticks or 0)
        local idle = (cpu.idle_ticks or 0) - (previous.cpu.idle_ticks or 0)
        if total > 0 then cpuLoad = clamp(100 * (total - idle) / total, 0, 100) end
        local oldCores = {}
        for _, item in ipairs(previous.cpu.cores or {}) do oldCores[item.core] = item end
        coreUsage = {}
        for _, item in ipairs(cpu.cores or {}) do
            local old = oldCores[item.core]
            local totalDelta = old and item.total_ticks - old.total_ticks or 0
            local idleDelta = old and item.idle_ticks - old.idle_ticks or 0
            local usage = totalDelta > 0 and clamp(100 * (totalDelta - idleDelta) / totalDelta, 0, 100) or 0
            table.insert(coreUsage, { name = item.core, usage = usage })
        end
    end
    local gpuLoad, gpuEdge, gpuHotspot, gpuItem = nil, nil, nil, nil
    for _, item in ipairs(gpu) do
        if item.busy_percent ~= nil and (gpuLoad == nil or item.busy_percent > gpuLoad) then
            gpuLoad = item.busy_percent
            gpuItem = item
        end
        if item.temperature_c ~= nil then gpuEdge = math.max(gpuEdge or 0, item.temperature_c) end
        if item.hotspot_c ~= nil then gpuHotspot = math.max(gpuHotspot or 0, item.hotspot_c) end
    end
    local rx, tx = 0, 0
    local oldNet = {}
    for _, item in ipairs(previous and previous.network or {}) do oldNet[item.interface] = item end
    for _, item in ipairs(snapshot.network or {}) do
        local old = oldNet[item.interface]
        rx = rx + rate(item, old, "rx_bytes", dt)
        tx = tx + rate(item, old, "tx_bytes", dt)
    end
    local readRate, writeRate, diskTemperature = 0, 0, nil
    local oldDisks, diskStats = {}, {}
    for _, item in ipairs(previous and previous.disk_io or {}) do oldDisks[item.device] = item end
    for _, item in ipairs(snapshot.disk_io or {}) do
        local old = oldDisks[item.device]
        local diskRead = rate(item, old, "read_sectors", dt, 512)
        local diskWrite = rate(item, old, "write_sectors", dt, 512)
        readRate = readRate + diskRead
        writeRate = writeRate + diskWrite
        if item.temperature_c ~= nil then
            diskTemperature = math.max(diskTemperature or 0, item.temperature_c)
        end
        table.insert(diskStats, {
            device = item.device, read = diskRead, write = diskWrite,
            temperature_c = item.temperature_c,
        })
    end
    local diskUsed = memory.used or 0
    local memPercent = (memory.total or 0) > 0 and 100 * diskUsed / memory.total or 0
    local cpuTemp = cpu.temperature_c
    local cpuFrequency = nil
    local frequencyTotal, frequencyCount = 0, 0
    for _, frequency in ipairs(cpu.frequencies_mhz or {}) do
        frequencyTotal = frequencyTotal + frequency
        frequencyCount = frequencyCount + 1
    end
    if frequencyCount > 0 then cpuFrequency = frequencyTotal / frequencyCount end
    local storageRate = readRate + writeRate
    append(history.cpu, cpuLoad and cpuLoad / 100 or nil)
    append(history.cpuTemp, cpuTemp and cpuTemp / 110 or nil)
    append(history.gpu, gpuLoad and gpuLoad / 100 or nil)
    append(history.gpuEdge, gpuEdge and gpuEdge / 110 or nil)
    append(history.gpuHotspot, gpuHotspot and gpuHotspot / 110 or nil)
    append(history.memory, memPercent / 100)
    append(history.storage, storageRate / (128 * 1024 * 1024))
    append(history.diskTemp, diskTemperature and diskTemperature / 110 or nil)
    append(history.rx, rx / (128 * 1024 * 1024))
    append(history.tx, tx / (128 * 1024 * 1024))
    previous = snapshot
    return {
        cpu = cpuLoad, cpuTemp = cpuTemp, cpuFrequency = cpuFrequency, gpu = gpuLoad, gpuEdge = gpuEdge,
        gpuHotspot = gpuHotspot, gpuItem = gpuItem, memory = memPercent,
        rx = rx, tx = tx, read = readRate, write = writeRate,
        diskTemp = diskTemperature, disks = diskStats,
        swapUsed = memory.swap_used or 0, swapTotal = memory.swap_total or 0,
    }
end

local function fmtBytes(value)
    local units = { "B/s", "KiB/s", "MiB/s", "GiB/s" }
    local index = 1
    while value >= 1024 and index < #units do
        value = value / 1024
        index = index + 1
    end
    return string.format("%.1f %s", value, units[index])
end

local function fmtSize(value)
    local units = { "B", "KiB", "MiB", "GiB", "TiB" }
    local index = 1
    while value >= 1024 and index < #units do
        value = value / 1024
        index = index + 1
    end
    return string.format("%.1f %s", value, units[index])
end

local function card(title, value, detail, values, values2, color, color2, showGraph)
    local children = {
        ui.row({ align = "center", justify = "space_between", gap = 8 }, {
            ui.label({ text = title, color = "on_surface_variant", fontSize = 10, fontWeight = "bold" }),
            ui.label({ text = value, fontSize = 19, fontWeight = "bold" }),
        }),
        ui.label({ text = detail, color = "on_surface_variant", fontSize = 10 }),
    }
    if config.show_graphs then
        local graphProps = {
            values = values or { 0 }, color = color or "#66c7a0",
            flexGrow = 1, height = config.graph_height,
            lineWidth = 2, fillOpacity = 0.12,
        }
        if values2 ~= nil then
            graphProps.values2 = values2
            graphProps.color2 = color2 or "#e8ad55"
        end
        table.insert(children, ui.graph(graphProps))
    else
        table.insert(children, ui.progress({
            progress = clamp(tonumber(value:match("[%d%.]+")) or 0, 0, 100) / 100,
            fill = color or "primary", track = "surface_container_high",
            flexGrow = 1, height = 6,
        }))
    end
    return ui.column({
        gap = config.density == "compact" and 3 or 6,
        padding = config.density == "compact" and 8 or 11,
        fill = "surface_container/0.86", radius = 10,
        border = "outline_variant", borderWidth = 1,
    }, children)
end

local function render(metrics)
    local gap = config.density == "compact" and 6 or 9
    local children = {
        ui.row({ align = "center", justify = "space_between" }, {
            ui.column({ gap = 1 }, {
                ui.label({ text = "HYPRDESK · SYSTEM", fontSize = 12, fontWeight = "bold" }),
                ui.label({ text = os.date("%H:%M:%S") .. " · LIVE", color = "on_surface_variant", fontSize = 9 }),
            }),
            ui.button({
                glyph = "settings", tooltip = "Open Activity Center",
                variant = "ghost", onClick = function()
                    noctalia.runAsync({ "hyprdesk", "settings", "--page", "system-monitor" })
                end,
            }),
        }),
    }
    local cards = {}
    if lastError then
        table.insert(children, ui.label({ text = lastError, color = "error", fontSize = 10 }))
    end
    if config.show_cpu then
        local tempText = config.show_cpu_temperature and metrics.cpuTemp and string.format(" · %.1f°C", metrics.cpuTemp) or ""
        local frequencyText = config.show_cpu_frequency and metrics.cpuFrequency and string.format(" · %.0f MHz", metrics.cpuFrequency) or ""
        table.insert(cards, card("CPU", metrics.cpu and string.format("%.1f%%%s", metrics.cpu, tempText) or "—",
            "Processor load" .. frequencyText .. (metrics.cpuTemp and config.show_cpu_temperature and " · package temperature" or ""),
            history.cpu, config.show_cpu_temperature and metrics.cpuTemp and history.cpuTemp or nil,
            "#65c99b", "#e8ad55"))
        if config.show_cores and #coreUsage > 0 then
            local coreRows = {}
            for _, core in ipairs(coreUsage) do
                table.insert(coreRows, ui.row({ align = "center", gap = 6 }, {
                    ui.label({ text = core.name, fontSize = 9, width = 38 }),
                    ui.progress({ progress = core.usage / 100, fill = "#65c99b", track = "surface_container_high", height = 5, flexGrow = 1 }),
                    ui.label({ text = string.format("%.0f%%", core.usage), fontSize = 9, width = 36, textAlign = "end" }),
                }))
            end
            table.insert(cards, ui.column({ gap = 4, padding = 7, fill = "surface_container/0.6", radius = 8 }, coreRows))
        end
    end
    if config.show_gpu then
        local details = {}
        if config.show_gpu_edge and metrics.gpuEdge then table.insert(details, string.format("Edge %.1f°C", metrics.gpuEdge)) end
        if config.show_gpu_hotspot and metrics.gpuHotspot then table.insert(details, string.format("Hotspot %.1f°C", metrics.gpuHotspot)) end
        local gpuItem = metrics.gpuItem or {}
        if config.show_vram and gpuItem.vram_used_mb and gpuItem.vram_total_mb then
            table.insert(details, string.format("VRAM %d / %d MiB", gpuItem.vram_used_mb, gpuItem.vram_total_mb))
        end
        if config.show_gpu_clocks then
            if gpuItem.sclk_mhz then table.insert(details, string.format("SCLK %d MHz", gpuItem.sclk_mhz)) end
            if gpuItem.mclk_mhz then table.insert(details, string.format("MCLK %d MHz", gpuItem.mclk_mhz)) end
        end
        if config.show_gpu_fans then
            for _, fan in ipairs(gpuItem.fans or {}) do
                table.insert(details, string.format("%s %d RPM", fan.label, fan.rpm))
            end
        end
        local overlay = config.show_gpu_hotspot and metrics.gpuHotspot or (config.show_gpu_edge and metrics.gpuEdge or nil)
        table.insert(cards, card("GPU", metrics.gpu and string.format("%.0f%%", metrics.gpu) or "—",
            #details > 0 and table.concat(details, " · ") or "Graphics utilization",
            history.gpu, overlay and (config.show_gpu_hotspot and history.gpuHotspot or history.gpuEdge) or nil,
            "#9a8cf2", config.show_gpu_hotspot and "#ef7669" or "#e8ad55"))
    end
    if config.show_memory then
        local memoryDetail = "Physical memory pressure"
        if config.show_swap then
            memoryDetail = memoryDetail .. string.format(" · Swap %s / %s",
                fmtSize(metrics.swapUsed), fmtSize(metrics.swapTotal))
        end
        table.insert(cards, card("MEMORY", string.format("%.1f%%", metrics.memory),
            memoryDetail, history.memory, nil, "#e0b85c"))
    elseif config.show_swap then
        table.insert(cards, card("SWAP", fmtSize(metrics.swapUsed),
            "of " .. fmtSize(metrics.swapTotal), nil, nil, "#e0b85c"))
    end
    if config.show_storage then
        local driveDetails = {}
        if config.show_per_disk and config.density == "detailed" then
            for _, disk in ipairs(metrics.disks) do
                local detail = string.format("%s ↓ %s · ↑ %s", disk.device, fmtBytes(disk.read), fmtBytes(disk.write))
                if disk.temperature_c ~= nil and config.show_disk_temperature then
                    detail = detail .. string.format(" · %.1f°C", disk.temperature_c)
                end
                table.insert(driveDetails, detail)
            end
        end
        local detail = string.format("Read %s · Write %s", fmtBytes(metrics.read), fmtBytes(metrics.write))
        if metrics.diskTemp and config.show_disk_temperature then
            detail = detail .. string.format(" · Max %.1f°C", metrics.diskTemp)
        end
        if #driveDetails > 0 then
            detail = detail .. " · " .. table.concat(driveDetails, ", ")
        end
        table.insert(cards, card("STORAGE", fmtBytes(metrics.read + metrics.write), detail,
            history.storage, config.show_disk_temperature and metrics.diskTemp and history.diskTemp or nil,
            "#bf9be6", "#e8ad55"))
    end
    if config.show_network then
        table.insert(cards, card("NETWORK", "↓ " .. fmtBytes(metrics.rx) .. "  ↑ " .. fmtBytes(metrics.tx),
            "Inbound / outbound throughput", history.rx, history.tx, "#55b8e5", "#54cdb8"))
    end
    if config.layout == "two-column" then
        for index = 1, #cards, 2 do
            local row = { cards[index] }
            if cards[index + 1] then table.insert(row, cards[index + 1]) end
            table.insert(children, ui.row({ gap = gap, align = "stretch" }, row))
        end
    else
        for _, item in ipairs(cards) do table.insert(children, item) end
    end
    table.insert(children, ui.label({
        text = "Resize and move this tile from Noctalia Desktop Widgets",
        color = "on_surface_variant", fontSize = 9,
    }))
    desktopWidget.render(ui.column({
        gap = gap, padding = 10, fill = string.format("surface/%.2f", clamp(config.background_opacity or 88, 35, 100) / 100),
        radius = 12, border = "outline_variant", borderWidth = 1,
    }, children))
end

function update()
    if pending then return end
    local now = os.time()
    if now - lastPoll < (config.refresh_seconds or 2) then return end
    lastPoll = now
    pending = true
    local accepted = noctalia.runAsync({ "hyprdesk", "monitor", "--json" }, function(result)
        pending = false
        if result.exitCode ~= 0 then
            lastError = result.stderr ~= "" and result.stderr or "Telemetry command failed"
            if last then render(last) end
            return
        end
        local payload, decodeError = noctalia.json.decode(result.stdout)
        if type(payload) ~= "table" or type(payload.snapshot) ~= "table" then
            lastError = "Invalid telemetry response: " .. tostring(decodeError)
            if last then render(last) end
            return
        end
        config = payload.widget_config or config
        lastError = nil
        last = calculate(payload.snapshot)
        render(last)
    end, 5000)
    if not accepted then
        pending = false
        lastError = "Could not start hyprdesk monitor --json"
        if last then render(last) end
    end
end

function onConfigChanged()
    lastPoll = 0
    update()
end

desktopWidget.setWantsSecondTicks(true)
desktopWidget.render(ui.column({ gap = 6, padding = 10, fill = "surface/0.88", radius = 12 }, {
    ui.label({ text = "HYPRDESK · SYSTEM", fontSize = 12, fontWeight = "bold" }),
    ui.label({ text = "Collecting live telemetry…", color = "on_surface_variant", fontSize = 10 }),
}))
update()
