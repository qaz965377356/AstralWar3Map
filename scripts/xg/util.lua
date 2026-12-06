---基础工具模块
---提供四字符ID转换、安全表遍历、轻量面向对象及数学辅助函数

---@class CoreUtil
local Util = {}

---将四字符ID或整数统一转换为整数类型ID
---@param id integer|string 四字符ID(如 "Hblm") 或 整数ID
---@return integer 整数类型ID
function Util.s2id(id)
    if type(id) ~= "string" then
        return id
    end
    if #id ~= 4 then
        error("无效的四字符ID: " .. tostring(id))
    end
    return string.unpack(">I4", id)
end

---将整数类型ID转换为四字符字符串
---@param id integer|string 整数类型ID
---@return string 四字符ID
function Util.id2s(id)
    if type(id) ~= "number" then
        return id
    end
    return string.pack(">I4", id)
end

---安全遍历表（先快照键列表，避免遍历期间增删键导致异常）
---@generic K, V
---@param tbl table<K, V>|nil 目标表
---@return fun():K, V 迭代器函数
function Util.safePairs(tbl)
    if type(tbl) ~= "table" then
        return function()
            return nil
        end
    end
    local keys = {}
    local count = 0
    local allNum, allStr = true, true
    for k in pairs(tbl) do
        count = count + 1
        keys[count] = k
        local tk = type(k)
        if tk ~= "number" then allNum = false end
        if tk ~= "string" then allStr = false end
    end
    if count > 1 and (allNum or allStr) then
        table.sort(keys)
    end
    local index = 0
    return function()
        while index < count do
            index = index + 1
            local k = keys[index]
            local v = tbl[k]
            if v ~= nil then
                return k, v
            end
        end
        return nil
    end
end

---定义轻量级类（支持单继承与 .new(...) 实例化）
---@param name string 类名
---@param super table|nil 父类
---@return table 类定义表
function Util.class(name, super)
    local cls = {}
    cls.__cname = name
    cls.__index = cls
    if super ~= nil then
        cls.super = super
        setmetatable(cls, { __index = super })
    end
    function cls.new(...)
        local instance = setmetatable({}, cls)
        if type(instance.ctor) == "function" then
            instance:ctor(...)
        end
        return instance
    end
    return cls
end

---将数值限制在 [minVal, maxVal] 区间内
---@param val number 原始值
---@param minVal number 最小值
---@param maxVal number 最大值
---@return number 限制后的值
function Util.clamp(val, minVal, maxVal)
    if val < minVal then
        return minVal
    end
    if val > maxVal then
        return maxVal
    end
    return val
end

---计算两点间欧几里得距离
---@param x1 number 点1 X坐标
---@param y1 number 点1 Y坐标
---@param x2 number 点2 X坐标
---@param y2 number 点2 Y坐标
---@return number 距离
function Util.distance(x1, y1, x2, y2)
    local dx = x2 - x1
    local dy = y2 - y1
    return math.sqrt(dx * dx + dy * dy)
end

---计算起点到终点的单位方向与距离
---@param x1 number 起点X
---@param y1 number 起点Y
---@param x2 number 终点X
---@param y2 number 终点Y
---@param epsilon number|nil 零方向判定长度，默认1e-6
---@return number, number, number 单位方向X、Y及原始距离；零方向返回0,0,distance
function Util.directionTo(x1, y1, x2, y2, epsilon)
    local dx, dy = x2 - x1, y2 - y1
    local distance = math.sqrt(dx * dx + dy * dy)
    if distance < (epsilon or 1e-6) then
        return 0, 0, distance
    end
    return dx / distance, dy / distance, distance
end

---计算点在以原点及单位方向定义的走廊坐标系中的投影
---@param originX number 原点X
---@param originY number 原点Y
---@param dirX number 单位方向X
---@param dirY number 单位方向Y
---@param x number 目标点X
---@param y number 目标点Y
---@return number, number 轴向距离、横向距离
function Util.corridorProjection(originX, originY, dirX, dirY, x, y)
    local rx, ry = x - originX, y - originY
    return rx * dirX + ry * dirY, rx * dirY - ry * dirX
end

---计算从点1指向点2的角度（角度制）
---@param x1 number 起点X
---@param y1 number 起点Y
---@param x2 number 终点X
---@param y2 number 终点Y
---@return number 角度（度）
function Util.angleBetween(x1, y1, x2, y2)
    return math.deg(math.atan(y2 - y1, x2 - x1))
end

---按距离和角度（角度制）计算极坐标偏移点
---@param x number 基准X
---@param y number 基准Y
---@param dist number 偏移距离
---@param deg number 方向角度（度）
---@return number, number 偏移后的 X, Y 坐标
function Util.polarOffset(x, y, dist, deg)
    local rad = math.rad(deg)
    return x + math.cos(rad) * dist, y + math.sin(rad) * dist
end

---为文本包裹 War3 颜色代码
---@param hex string 6位RGB或8位ARGB十六进制字符串（如 "ffcc00"）
---@param text any 文本内容
---@return string 带颜色代码的文本
function Util.colorText(hex, text)
    local code = tostring(hex or "ffffff")
    if #code == 6 then
        code = "ff" .. code
    end
    return "|c" .. code .. tostring(text) .. "|r"
end

-- 导出常用全局辅助函数
_G.s2id = Util.s2id
_G.id2s = Util.id2s
_G.SafePairs = Util.safePairs
_G.Class = Util.class

return Util
