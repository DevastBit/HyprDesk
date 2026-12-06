-- Synchronize the live Noctalia palette without a separate system daemon.
local theme = require("./theme.luau")
local lastApplied = nil
local pending = false
noctalia.setUpdateInterval(2000)
function update()
    if pending then return end
    local encoded = theme.encode()
    if encoded == lastApplied then return end
    pending = true
    theme.sync(function(ok, detail)
        pending = false
        if ok then
            lastApplied = encoded
        else
            noctalia.log("HyprDesk palette sync failed: " .. tostring(detail))
        end
    end, encoded)
end
