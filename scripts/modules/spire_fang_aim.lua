-- 世界坐标预瞄。沿用杀生丸的本地预选回调，所有模型与计时器在同步流程一次分配。
-- 本地分支只移动、显隐已有句柄。既不发送命令，也不把鼠标或地形高度写回战斗状态。
local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local Skills = require "modules.spire_skills"
local Balance = require "config.spire_balance_cfg"
local Match = require "core.match_state"
local Rain = require "modules.spire_tinglan"

local Aim = {}
local pool, models, order = {}, {}, {}
local timer, unsubscribe, active
local HIDDEN_Z = -4096

local function model(key, path)
    models[key] = path
    order[#order+1] = key
end
for _, key in ipairs(Balance.fangAimOrder) do
    model(key, "wave\\vfx\\H015_Aim_" .. key .. ".mdx")
end
-- 共用直线母版，三线觉醒才同时显示三条。胶囊的两枚端盖独立缩放，短位移不压扁端盖。
model("left", models.r)
model("right", models.r)
for _, key in ipairs({"Area","Point","Trail","Cap","Breath","Wing"}) do
    model(key, "common\\models\\Aim" .. key .. ".mdx")
end
model("endCap", models.Cap)

local function hide(fx)
    Bridge.Effect.setVisible(fx, false)
    Bridge.Effect.move(fx, 0, 0, HIDDEN_Z)
end

local function finishFrame()
    for i = 1, #order do
        local item = pool[order[i]]
        if item then
            if item.visible and not item.draw then hide(item.fx) end
            item.visible, item.draw = item.draw, false
        end
    end
end

function Aim.cancel(unit)
    if unit ~= nil and (not active or unit ~= active.unit) then return end
    active = nil
    finishFrame()
end

local function place(key, x, y, yaw, sx, sy, reach)
    local item = pool[key]
    if not item then return end
    local z, pitch = Bridge.Effect.getTerrainZ(x,y), 0
    if reach and reach > 0 then
        local a = math.rad(yaw)
        local dz = z - Bridge.Effect.getTerrainZ(x + reach*math.cos(a), y + reach*math.sin(a))
        pitch = math.deg(math.atan(dz,reach))
        sx = sx * math.sqrt(reach*reach + dz*dz)/reach
    end
    Bridge.Effect.move(item.fx, x, y, z)
    Bridge.Effect.setTransform(item.fx, yaw, pitch, sx, sy, 1)
    if not item.visible then Bridge.Effect.setVisible(item.fx,true) end
    item.draw = true
end

local function circle(x, y, radius)
    if radius > 0 then
        place("Area",x,y,0,radius/320,radius/320)
    else
        -- 未学会落地伤害的瞬步，只示意脚下落点。
        place("Point",x,y,0,.125,.125)
    end
end

local function capsule(x, y, tx, ty, width, endCovered)
    local dx, dy = tx-x, ty-y
    local len = math.sqrt(dx*dx + dy*dy)
    if len < .001 then
        if not endCovered then circle(x,y,width) end
        return
    end
    local yaw, scale = math.deg(math.atan(dy,dx)), width/320
    place("Trail",x,y,yaw,len/400,width/100,len)
    place("Cap",x,y,yaw+180,scale,scale)
    if not endCovered then place("endCap",tx,ty,yaw,scale,scale) end
end

local function draw(st, slot, shape, mx, my)
    local cfg = Balance.heroes[st.heroId].skills[slot]
    local x, y = Bridge.Unit.getXY(st.unit)
    local tx, ty, reach, radius = Skills.previewTarget(st,slot,shape,x,y,mx,my)
    local yaw = Skills.previewCastYaw(st.unit,x,y,mx,my)
    if shape == "fang" then
        local key, length = Balance.fangAim(slot,st.heroId == "H015" and st.flags.frost_claw)
        local scale = reach / length
        place(key,x,y,yaw,scale,scale,reach)
    elseif shape == "wing" then
        place("Wing",x,y,yaw,1,1,reach)
        if st.wing then capsule(st.wing.x,st.wing.y,x,y,cfg.halfWidth) end
    elseif shape == "dash" then
        capsule(x,y,tx,ty,cfg.halfWidth)
    elseif shape == "breath" then
        place("Breath",x,y,yaw,1,1,reach)
    elseif shape == "pierce" or shape == "lane" then
        local _, base, _, width = Balance.fangAim("r")
        local sx, sy = reach/base, cfg.halfWidth/width
        place("r",x,y,yaw,sx,sy,reach)
        if shape == "pierce" then circle(tx,ty,radius) end
        if st.heroId=="H020" and slot=="q" and st.rainMirror then
            local m=st.rainMirror
            local angle,len=Rain.echoPath(cfg,m,tx,ty,math.rad(yaw))
            place("left",m.x,m.y,math.deg(angle),len/base,sy,len)
        elseif cfg.parallelAngle and st.flags.dafeiyu_q_parallel then
            place("left",x,y,yaw+cfg.parallelAngle,sx,sy,reach)
            place("right",x,y,yaw-cfg.parallelAngle,sx,sy,reach)
        end
    else
        if shape == "field" and (st.heroId == "H011" or st.mindRealm) then
            capsule(x,y,tx,ty,cfg.flightWidth,true)
        end
        circle(tx,ty,radius)
    end
end

local function update()
    if not active then return end
    local u, pid, slot = active.unit, active.pid, active.slot
    local st = Skills.getState(u)
    if Match.isOver() or Entity.getHero(pid) ~= u or st ~= active.state
        or st.dragonForm ~= active.dragon or not Bridge.Unit.isAlive(u)
        or not Skills.isUnlocked(u,slot) or not Bridge.UI.isWindowActive() then
        Aim.cancel()
        return
    end
    local mx, my = Bridge.UI.getMouseTerrainXY()
    if mx and my then draw(st,slot,active.shape,mx,my) end
    finishFrame()
end

function Aim.stop()
    if unsubscribe then unsubscribe(); unsubscribe = nil end
    if timer then timer.cancel(); timer = nil end
    Aim.cancel()
    for _, key in ipairs(order) do
        if pool[key] then Bridge.Effect.destroy(pool[key].fx); pool[key] = nil end
    end
end

function Aim.init(abilityMap)
    if timer or not (Bridge.Event and Bridge.Event.onLocalSpellTarget) then return end
    local ui = require "ui_core.ui_pool"
    Bridge.Effect.getTerrainZ(0,0)
    local ready = 0
    for _, key in ipairs(order) do
        local fx = Bridge.Effect.create(models[key],0,0,{z=HIDDEN_Z,core=true})
        if fx then
            hide(fx)
            pool[key] = {fx=fx}
            ready = ready+1
        end
    end
    timer = Bridge.Timer.every(.03, function()
        if active and ui.topModal() then Aim.cancel() else update() end
    end)
    unsubscribe = Bridge.Event.onLocalSpellTarget(function(abilityId)
        Aim.cancel()
        local info = abilityMap[abilityId]
        if not info or Match.isOver() or ui.topModal() then return end
        local pid = Bridge.Player.localId()
        if not pid or pid < 0 then return end
        local u = Entity.getHero(pid)
        local st = u and Skills.getState(u)
        if not st or st.isAI or st.heroId ~= info.heroId or st.dragonForm ~= (info.dragon == true) then return end
        local shape = Balance.aimShape(Balance.heroes[st.heroId].skills[info.slot],st.dragonForm)
        if not shape then return end
        active = {pid=pid,unit=u,state=st,slot=info.slot,shape=shape,dragon=st.dragonForm}
        update()
    end)
    if Bridge.Log then
        if unsubscribe and ready == #order then
            Bridge.Log.info("[Spire] 已注册本地预瞄，指示器句柄",ready)
        else
            Bridge.Log.warn("[Spire] 本地预瞄不可用或模型不完整",unsubscribe ~= nil,ready)
        end
    end
end

return Aim
