---[L1] 单位事件视觉标记器（头顶常驻模型标记 + 顶点染色 + 周期性浮字标签 + 死亡/清除自动释放）
---用于让“绑定到具体单位的事件/身份”（突袭怪、精英词缀、挑战首领、试炼碑与靶怪、秘境哥布林、波次BOSS/敌方英雄/传送门恶魔）
---在战场上无需猜测即可一眼识别。全程有序遍历（防异步），节流控制每周期最多 12 个漂浮标签防 TextTag 上限溢出。

local Bridge = require "bridge.engine_bridge"

---@class CoreUnitMarker
local UnitMarker = {}

---@type table[] 有序标记记录列表
local _list = {}
---@type table<unit, table> unit -> marker rec
local _byUnit = {}
local _inited = false

local MAX_LABELS_PER_TICK = 12
local LABEL_REFRESH_INTERVAL = 2.4

local function showMarkerLabel(rec)
    local text = rec.label
    if type(rec.labelFn) == "function" then
        text = rec.labelFn(rec.unit)
    end
    if text == nil or text == "" then
        return
    end
    if not Bridge.Unit.isAlive(rec.unit) then
        return
    end
    local x, y = Bridge.Unit.getXY(rec.unit)
    local c = rec.color
    Bridge.Effect.floatText(text, x, y, {
        r = c[1],
        g = c[2],
        b = c[3],
        z = rec.z,
        size = rec.size,
        lifespan = 2.1,
        fadepoint = 1.2,
        vy = 0.020,
    })
end

---清理并释放指定单位上的事件标记（销毁绑定特效，还原顶点染色）
---@param unit unit|nil
function UnitMarker.clear(unit)
    if unit == nil or unit == 0 then
        return
    end
    local rec = _byUnit[unit]
    if rec == nil then
        return
    end
    _byUnit[unit] = nil
    for i = #_list, 1, -1 do
        if _list[i] == rec then
            table.remove(_list, i)
            break
        end
    end
    for i = 1, #rec.fx do
        Bridge.Effect.destroy(rec.fx[i])
        rec.fx[i] = nil
    end
    if rec.tinted and Bridge.Unit.isAlive(unit) then
        Bridge.Unit.setVertexColor(unit, 255, 255, 255, 255)
    end
end

---为单位挂载可见事件标记
---@param unit unit|nil
---@param opts { overheadFx:string|nil, originFx:string|nil, extraFx:table[]|nil, tint:integer[]|nil, scale:number|nil, label:string|nil, labelFn:fun(u:unit):string|nil, color:integer[]|nil, size:number|nil, z:number|nil }
---extraFx = { { model = 路径, point = 附加点名 }, ... }：身份标记之外再挂多组常驻特效（如精英词缀光环），随标记一起回收
function UnitMarker.attach(unit, opts)
    if unit == nil or unit == 0 or opts == nil then
        return
    end
    UnitMarker.clear(unit)

    local fx = {}
    if opts.overheadFx ~= nil and opts.overheadFx ~= "" then
        local e = Bridge.Effect.attach(opts.overheadFx, unit, "overhead")
        if e ~= nil then
            fx[#fx + 1] = e
        end
    end
    if opts.originFx ~= nil and opts.originFx ~= "" then
        local e = Bridge.Effect.attach(opts.originFx, unit, "origin")
        if e ~= nil then
            fx[#fx + 1] = e
        end
    end
    if type(opts.extraFx) == "table" then
        for i = 1, #opts.extraFx do
            local item = opts.extraFx[i]
            if type(item) == "table" and item.model ~= nil and item.model ~= "" then
                local e = Bridge.Effect.attach(item.model, unit, item.point or "origin")
                if e ~= nil then
                    fx[#fx + 1] = e
                end
            end
        end
    end

    local tinted = false
    if type(opts.tint) == "table" then
        Bridge.Unit.setVertexColor(unit, opts.tint[1] or 255, opts.tint[2] or 255, opts.tint[3] or 255, opts.tint[4] or 255)
        tinted = true
    end
    if opts.scale ~= nil and opts.scale > 0 then
        Bridge.Unit.setScale(unit, opts.scale, opts.scale, opts.scale)
    end

    local color = opts.color or { 255, 220, 80 }
    local rec = {
        unit = unit,
        fx = fx,
        tinted = tinted,
        label = opts.label,
        labelFn = opts.labelFn,
        color = { color[1] or 255, color[2] or 220, color[3] or 80 },
        size = opts.size or 0.022,
        z = opts.z or 65,
    }
    _byUnit[unit] = rec
    _list[#_list + 1] = rec

    -- 确保模块若先于 init 被调用也已就绪
    if not _inited then
        UnitMarker.init()
    end

    showMarkerLabel(rec)
end

---查询单位是否带有事件标记（调试/测试用）
---@param unit unit|nil
---@return table|nil
function UnitMarker.get(unit)
    return unit ~= nil and _byUnit[unit] or nil
end

---初始化单位事件标记生命周期监听与周期刷新（幂等）
function UnitMarker.init()
    if _inited then
        return
    end
    _inited = true

    Bridge.Event.onUnitDeath(function(dyingUnit)
        UnitMarker.clear(dyingUnit)
    end)

    Bridge.Timer.every(LABEL_REFRESH_INTERVAL, function()
        -- 先从后向前清理已死亡或已移除的单位
        for i = #_list, 1, -1 do
            local rec = _list[i]
            if not Bridge.Unit.isAlive(rec.unit) then
                UnitMarker.clear(rec.unit)
            end
        end
        -- 有序刷新前 MAX_LABELS_PER_TICK 个存活标记单位的头顶标签
        local shown = 0
        for i = 1, #_list do
            if shown >= MAX_LABELS_PER_TICK then
                break
            end
            local rec = _list[i]
            if Bridge.Unit.isAlive(rec.unit) and (rec.label ~= nil or rec.labelFn ~= nil) then
                showMarkerLabel(rec)
                shown = shown + 1
            end
        end
    end)

    Bridge.Log.info("[UnitMarker] 单位事件视觉标记器就绪")
end

return UnitMarker
