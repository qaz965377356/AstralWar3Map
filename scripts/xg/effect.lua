---特效与漂浮文字模块
---提供自动回收的坐标/绑定特效、持久可移动特效与非永久漂浮字，防止句柄泄露

local jass = require "jass.common"
local japi = require "jass.japi"
local Timer = require "xg.timer"

---@class CoreEffect
local Effect = {}
local _scaleOf = setmetatable({}, { __mode = "k" })
local _zProbeLoc = nil

---安全查询指定坐标的地形高度（仅用于特效绝对世界 Z 坐标补正，严禁喂入伤害/判定逻辑）。
---复用单个 Location 句柄，零句柄泄漏。
---@param x number
---@param y number
---@return number
function Effect.getTerrainZ(x, y)
    if jass == nil or type(jass.GetLocationZ) ~= "function" then
        return 0
    end
    if _zProbeLoc == nil and type(jass.Location) == "function" then
        local ok, loc = pcall(jass.Location, 0, 0)
        if ok then _zProbeLoc = loc end
    end
    if _zProbeLoc == nil or type(jass.MoveLocation) ~= "function" then
        return 0
    end
    pcall(jass.MoveLocation, _zProbeLoc, x or 0, y or 0)
    local ok, z = pcall(jass.GetLocationZ, _zProbeLoc)
    return (ok and type(z) == "number") and z or 0
end

---方向特效模型基准朝向修正（度）。
---War3 原版方向模型与本项目全部自定义定向模型（DragonLanceThrust/DragonBreathCone/
---WarlordChargePreview/WarlordCleaveArc/VfxShockwaveCone/VfxSlash* 等）均沿 +X 轴建模，
---KKWE/YDWE 的 AddSpecialEffect 初始变换矩阵与 EXEffectMatReset 一致（0°=+X 正东），
---与世界角（0°=正东、逆时针增大）对齐，默认偏移为 0°。
Effect.YAW_OFFSET_DEG = 0

---应用 yd_jass_api 特效变换参数（不支持时安全跳过）。
---KKWE/YDWE C33Matrix 采用左乘叠加（M = T_call * M），因此必须严格按
---Scale -> RotateY(pitch, +值向下俯冲) -> RotateZ(yaw, 世界水平角) 顺序调用，
---确保最终矩阵 M = R_z(yaw) * R_y(pitch) * S 在任意 360° 朝向下准确俯冲命中目标！
---@param e effect 特效句柄
---@param opts { scale:number|nil, scaleX:number|nil, scaleY:number|nil, scaleZ:number|nil, z:number|nil, localZ:number|nil, speed:number|nil, yawDeg:number|nil, pitchDeg:number|nil }|nil
---@param x number|nil
---@param y number|nil
local function applyEffectOpts(e, opts, x, y)
    if e == nil or opts == nil or japi == nil then
        return
    end
    local hasMatScale = (opts.scaleX ~= nil or opts.scaleY ~= nil or opts.scaleZ ~= nil)
        and type(japi.EXEffectMatScale) == "function"
    if hasMatScale then
        -- 使用 EXEffectMatScale 非等比缩放时将 EXSetEffectSize 归 1.0，防止双倍叠加缩放
        if type(japi.EXSetEffectSize) == "function" then
            _scaleOf[e] = 1.0
            pcall(japi.EXSetEffectSize, e, 1.0)
        end
        local sx = opts.scaleX or opts.scale or 1.0
        local sy = opts.scaleY or opts.scale or sx
        local sz = opts.scaleZ or sy
        pcall(japi.EXEffectMatScale, e, sx, sy, sz)
    elseif opts.scale ~= nil and type(japi.EXSetEffectSize) == "function" then
        _scaleOf[e] = opts.scale
        pcall(japi.EXSetEffectSize, e, opts.scale)
    end
    local worldZ = opts.z
    if worldZ == nil and opts.localZ ~= nil then
        worldZ = Effect.getTerrainZ(x or 0, y or 0) + opts.localZ
    end
    if worldZ ~= nil and type(japi.EXSetEffectZ) == "function" then
        pcall(japi.EXSetEffectZ, e, worldZ)
    end
    if opts.speed ~= nil and type(japi.EXSetEffectSpeed) == "function" then
        pcall(japi.EXSetEffectSpeed, e, opts.speed)
    end
    if opts.pitchDeg ~= nil and type(japi.EXEffectMatRotateY) == "function" then
        pcall(japi.EXEffectMatRotateY, e, opts.pitchDeg)
    end
    if opts.yawDeg ~= nil and type(japi.EXEffectMatRotateZ) == "function" then
        -- YDWE/KKWE EXEffectMatRotateZ 接收角度制（度，0..360，非弧度）
        local deg = (opts.yawDeg + Effect.YAW_OFFSET_DEG) % 360
        pcall(japi.EXEffectMatRotateZ, e, deg)
    end
end

---动态调整已有特效的缩放倍数并记录当前缩放
---@param e effect|nil
---@param scale number|nil
function Effect.setScale(e, scale)
    if e == nil or scale == nil or japi == nil or type(japi.EXSetEffectSize) ~= "function" then
        return
    end
    _scaleOf[e] = scale
    pcall(japi.EXSetEffectSize, e, scale)
end

---动态刷新已有特效的 3D 姿态（Reset -> Scale(单轴或三轴) -> RotateY(pitch) -> RotateZ(yaw)）。
---支持非等比缩放 (scaleX, scaleY, scaleZ) 以精确拉伸光束长度同时保持光柱粗细恒定。
---@param e effect|nil
---@param yawDeg number|nil
---@param pitchDeg number|nil
---@param scaleX number|nil
---@param scaleY number|nil
---@param scaleZ number|nil
function Effect.setTransform(e, yawDeg, pitchDeg, scaleX, scaleY, scaleZ)
    if e == nil or japi == nil then
        return
    end
    if type(japi.EXEffectMatReset) == "function" then
        pcall(japi.EXEffectMatReset, e)
    end
    local useNonUniform = (scaleY ~= nil or scaleZ ~= nil) and type(japi.EXEffectMatScale) == "function"
    if useNonUniform then
        if type(japi.EXSetEffectSize) == "function" then
            _scaleOf[e] = 1.0
            pcall(japi.EXSetEffectSize, e, 1.0)
        end
        local sx = scaleX or 1.0
        local sy = scaleY or sx
        local sz = scaleZ or sy
        pcall(japi.EXEffectMatScale, e, sx, sy, sz)
    else
        local sc = scaleX or _scaleOf[e]
        if sc ~= nil and type(japi.EXSetEffectSize) == "function" then
            _scaleOf[e] = sc
            pcall(japi.EXSetEffectSize, e, sc)
        end
    end
    if pitchDeg ~= nil and type(japi.EXEffectMatRotateY) == "function" then
        pcall(japi.EXEffectMatRotateY, e, pitchDeg)
    end
    if yawDeg ~= nil and type(japi.EXEffectMatRotateZ) == "function" then
        local deg = (yawDeg + Effect.YAW_OFFSET_DEG) % 360
        pcall(japi.EXEffectMatRotateZ, e, deg)
    end
end

---动态刷新已有特效的水平朝向角（重置矩阵 -> 恢复缩放 -> 按世界角度旋转 Z 轴）
---@param e effect|nil
---@param yawDeg number|nil
---@param scaleOverride number|nil
function Effect.setYaw(e, yawDeg, scaleOverride)
    if e == nil or yawDeg == nil or japi == nil then
        return
    end
    if type(japi.EXEffectMatReset) == "function" then
        pcall(japi.EXEffectMatReset, e)
    end
    local sc = scaleOverride or _scaleOf[e]
    if sc ~= nil and type(japi.EXSetEffectSize) == "function" then
        _scaleOf[e] = sc
        pcall(japi.EXSetEffectSize, e, sc)
    end
    if type(japi.EXEffectMatRotateZ) == "function" then
        local deg = (yawDeg + Effect.YAW_OFFSET_DEG) % 360
        pcall(japi.EXEffectMatRotateZ, e, deg)
    end
end

---创建持久可移动特效（调用方需负责适时调用 Effect.destroy 销毁）
---@param modelPath string 模型路径
---@param x number X坐标
---@param y number Y坐标
---@param opts { scale:number|nil, z:number|nil, speed:number|nil, yawDeg:number|nil }|nil
---@return effect|nil 特效句柄
function Effect.create(modelPath, x, y, opts)
    local e = jass.AddSpecialEffect(modelPath, x, y)
    if e ~= nil then
        applyEffectOpts(e, opts, x, y)
    end
    return e
end

---移动已有特效位置与高度（依赖 yd_jass_api EXSetEffectXY / EXSetEffectZ）
---@param e effect|nil 特效句柄
---@param x number 目标X坐标
---@param y number 目标Y坐标
---@param z number|nil 目标Z高度（可选）
function Effect.move(e, x, y, z)
    if e == nil or japi == nil then
        return
    end
    if type(japi.EXSetEffectXY) == "function" then
        pcall(japi.EXSetEffectXY, e, x, y)
    end
    if z ~= nil and type(japi.EXSetEffectZ) == "function" then
        pcall(japi.EXSetEffectZ, e, z)
    end
end

---销毁持久特效句柄
---@param e effect|nil 特效句柄
function Effect.destroy(e)
    if e ~= nil then
        _scaleOf[e] = nil
        pcall(jass.DestroyEffect, e)
    end
end

---在指定坐标播放一次性特效（创建后立即销毁，播放出生/死亡动画）
---@param modelPath string 模型路径
---@param x number X坐标
---@param y number Y坐标
function Effect.burst(modelPath, x, y)
    local e = jass.AddSpecialEffect(modelPath, x, y)
    if e ~= nil then
        jass.DestroyEffect(e)
    end
end

---在指定坐标播放限时特效（到期自动销毁）
---@param modelPath string 模型路径
---@param x number X坐标
---@param y number Y坐标
---@param duration number 持续秒数
---@param optsScale number|table|nil 缩放倍数（number，兼容旧调用）或变换表
---   { scale:number|nil, z:number|nil, speed:number|nil, yawDeg:number|nil }
---   yawDeg 为世界朝向角（度，0=东、逆时针增大，与 polarOffset/angleBetween 一致）
function Effect.timed(modelPath, x, y, duration, optsScale)
    local opts
    if type(optsScale) == "table" then
        opts = optsScale
    elseif optsScale ~= nil then
        opts = { scale = optsScale }
    end
    local e = Effect.create(modelPath, x, y, opts)
    if e == nil then
        return
    end
    Timer.after(duration or 1.0, function()
        Effect.destroy(e)
    end)
end

---在单位附加点播放限时或一次性特效
---@param modelPath string 模型路径
---@param unit unit 目标单位
---@param attachPoint string|nil 附加点（如 "overhead"、"origin"，默认 "origin"）
---@param duration number|nil 持续秒数（nil 或 <= 0 时立即销毁播一次性动画）
function Effect.onUnit(modelPath, unit, attachPoint, duration)
    if unit == nil then
        return
    end
    local e = jass.AddSpecialEffectTarget(modelPath, unit, attachPoint or "origin")
    if e == nil then
        return
    end
    if duration == nil or duration <= 0 then
        jass.DestroyEffect(e)
    else
        Timer.after(duration, function()
            jass.DestroyEffect(e)
        end)
    end
end

---在单位附加点创建持久绑定特效（调用方需通过 Effect.destroy 回收）
---@param modelPath string 模型路径
---@param unit unit 目标单位
---@param attachPoint string|nil 附加点（默认 "origin"）
---@return effect|nil
function Effect.attach(modelPath, unit, attachPoint)
    if unit == nil or unit == 0 or modelPath == nil or modelPath == "" then
        return nil
    end
    return jass.AddSpecialEffectTarget(modelPath, unit, attachPoint or "origin")
end

---在指定坐标显示自动消逝的漂浮文字
---@param text string 文本内容
---@param x number X坐标
---@param y number Y坐标
---@param opts { r:integer|nil, g:integer|nil, b:integer|nil, a:integer|nil, z:number|nil, size:number|nil, lifespan:number|nil, fadepoint:number|nil, speedY:number|nil, vx:number|nil, vy:number|nil, visibleTo:any }|nil
function Effect.floatText(text, x, y, opts)
    local tt = jass.CreateTextTag()
    if tt == nil then
        return
    end
    local cfg = opts or {}
    local size = cfg.size or 0.023
    jass.SetTextTagText(tt, tostring(text), size)
    jass.SetTextTagPos(tt, x, y, cfg.z or 25)
    jass.SetTextTagColor(tt, cfg.r or 255, cfg.g or 220, cfg.b or 80, cfg.a or 255)
    -- 漂移速度：vx/vy 为完整二维速度；仅传 speedY 时保持旧版竖直上浮行为
    if cfg.vx ~= nil or cfg.vy ~= nil then
        jass.SetTextTagVelocity(tt, cfg.vx or 0, cfg.vy or 0)
    else
        jass.SetTextTagVelocity(tt, 0, cfg.speedY or 0.03)
    end
    jass.SetTextTagPermanent(tt, false)
    jass.SetTextTagLifespan(tt, cfg.lifespan or 1.6)
    jass.SetTextTagFadepoint(tt, cfg.fadepoint or 0.9)
    -- 所有客户端创建相同的句柄，只有可见性由本地玩家决定。
    if cfg.visibleTo ~= nil then
        jass.SetTextTagVisibility(tt, jass.GetLocalPlayer() == cfg.visibleTo)
    end
end

---创建常驻静态铭牌（不自动消失，不漂移；调用方须通过 Effect.destroyLabel 回收）
---@param text string
---@param x number
---@param y number
---@param opts { r:integer|nil, g:integer|nil, b:integer|nil, a:integer|nil, z:number|nil, size:number|nil }|nil
---@return texttag|nil
function Effect.staticLabel(text, x, y, opts)
    local tt = jass.CreateTextTag()
    if tt == nil then
        return nil
    end
    local cfg = opts or {}
    jass.SetTextTagText(tt, tostring(text), cfg.size or 0.022)
    jass.SetTextTagPos(tt, x, y, cfg.z or 95)
    jass.SetTextTagColor(tt, cfg.r or 255, cfg.g or 220, cfg.b or 90, cfg.a or 255)
    jass.SetTextTagVelocity(tt, 0, 0)
    jass.SetTextTagPermanent(tt, true)
    return tt
end

---销毁静态铭牌
---@param tt texttag|nil
function Effect.destroyLabel(tt)
    if tt ~= nil and type(jass.DestroyTextTag) == "function" then
        pcall(jass.DestroyTextTag, tt)
    end
end

return Effect
