---[L2] 可插拔元素附着与反应系统开关
---无元素反应的模式（如纯物理生存或 PvP 对抗）只需不启用本插件，不会受到任何元素克制或反应挂载影响。

local Elements = require "core.element_system"

---@class ElementPlugin
local ElementPlugin = {}

function ElementPlugin.enable(opts)
    return Elements.enable(opts)
end

function ElementPlugin.disable()
    return Elements.disable()
end

function ElementPlugin.isEnabled()
    return Elements.isEnabled()
end

ElementPlugin.Elements = Elements

return ElementPlugin
