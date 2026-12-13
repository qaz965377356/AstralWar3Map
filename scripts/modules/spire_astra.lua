-- 群星大人是全队共享的巡游客星，不占英雄位、救援名额或刷怪预算。
local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local Match = require "core.match_state"
local Partner = require "modules.spire_ai_partner"
local Coop = require "modules.spire_coop"
local Skills = require "modules.spire_skills"

local Astra = {}
local U, FX = Bridge.Unit, Bridge.Effect
local active
local DT = 0.05
local PATH = "astra\\models\\"
local intervals = { 18, 22, 20 }
local miracles = {
    dawn = { title = "星露回春", heal = 0.14, shield = 0, model = "StarDew" },
    veil = { title = "白龙庇佑", heal = 0, shield = 0.12, model = "ScaleWard" },
    sky = { title = "群星降临", heal = 0.08, shield = 0.08, model = "Starfall" },
}

-- 每次重新从有序队伍读句柄，转生、离开、倒地时不沿用旧目标。
local function party(s)
    local list = {}
    for _, pid in ipairs(s.pids) do
        local u = Entity.getHero(pid)
        if u and not Coop.hasDowned(pid) and U.isAlive(u) then list[#list+1] = u end
    end
    local ai = Partner.getUnit()
    if ai and U.isAlive(ai) then list[#list+1] = ai end
    return list
end

local function choose(s, list)
    local best, ratio, index = nil, math.huge, 0
    for n = 0, #list-1 do
        local i = (s.cursor+n) % #list + 1
        local u = list[i]
        local r = U.getHp(u) / math.max(1, U.getMaxHp(u))
        if r < ratio then best, ratio, index = u, r, i end
    end
    return best, ratio, index
end

local function waypoint(s, x, y)
    local b = s.bounds
    s.tx = math.max(b.minX+160, math.min(b.maxX-160, x))
    s.ty = math.max(b.minY+160, math.min(b.maxY-160, y))
end

local function animate(s, name)
    if s.anim ~= name then
        U.setAnimation(s.unit, name)
        s.anim = name
    end
end

local function fly(s)
    local dx, dy = s.tx-s.x, s.ty-s.y
    local d = math.sqrt(dx*dx+dy*dy)
    if d < 10 then
        animate(s, "stand")
        s.rest = s.rest + 1
        if s.rest >= 32 and s.wait > 100 then
            s.angle = s.angle + 2.4
            local r = 1250 + 790 * math.sin(s.angle*0.5)
            waypoint(s, math.cos(s.angle)*r, math.sin(s.angle)*r)
        end
        return
    end
    animate(s, "walk")
    s.rest = 0
    local speed = s.wait <= 100 and 660 or 306
    local step = math.min(speed, d*5) * DT
    s.x, s.y = s.x + step*dx/d, s.y + step*dy/d
    U.setFacing(s.unit, math.deg(math.atan(dy, dx)))
    U.setXYKeepOrder(s.unit, s.x, s.y)
end

local function clearEffects(s)
    for _, fx in ipairs(s.effects) do FX.destroy(fx) end
    s.effects = {}
end

local function show(s, name, x, y, scale)
    local fx = FX.create(PATH .. name .. ".mdx", x, y, {core=true, scale=scale})
    if fx then s.effects[#s.effects+1] = fx end
    return fx
end

local function bless(s, u)
    local hp = U.getMaxHp(u)
    local m = s.miracle
    local x, y = U.getXY(u)
    if m.heal > 0 then
        U.setHp(u, math.min(hp, U.getHp(u)+math.floor(hp*m.heal)))
    end
    -- 通用护盾会各自取容量、时长最大值，避免给更厚的选卡盾续期。
    local st = Skills.getState(u)
    if m.shield > 0 and st and (st.shield or 0) < math.floor(hp*m.shield) then
        Skills.addShield(u, hp*m.shield, 6)
    end
    show(s, m.model, x, y, 1)
    if FX.floatText then
        FX.floatText("群星 · "..m.title, x, y, {z=126, r=215, g=191, b=255, size=0.026})
    end
end

local function beginCast(s)
    local target, ratio, index = choose(s, party(s))
    if not target then s.wait = 20; return end
    s.cursor, s.target = index, target
    s.miracle = s.count%3 == 2 and miracles.sky or (ratio < 0.92 and miracles.dawn or miracles.veil)
    s.cast = 0
    local x,y = U.getXY(target)
    U.setFacing(s.unit, math.deg(math.atan(y-s.y,x-s.x)))
    animate(s, s.miracle == miracles.sky and "spell channel" or "spell")
    show(s, "Invocation", s.x, s.y, 0.83)
end

local function cast(s)
    s.cast = s.cast+1
    -- 第 0.50 秒抬腕，第 1.00 秒星核落地。特效预算与地形高度不参与判定。
    if s.cast >= 10 and s.cast <= 20 then
        local list = party(s)
        local target = s.target
        local valid = false
        for _, u in ipairs(list) do if u == target then valid = true end end
        if not valid then target = choose(s, list); s.target = target end
        if s.cast == 10 then s.star = show(s, "GuidingStar", s.x, s.y, 1) end
        if target and s.star then
            local x,y = U.getXY(target)
            local t = (s.cast-10)/10
            x, y = s.x+(x-s.x)*t, s.y+(y-s.y)*t
            FX.move(s.star, x, y, FX.getTerrainZ(x,y)+156-110*t+175*math.sin(math.pi*t))
        end
        if s.cast == 20 then
            if s.star then
                FX.destroy(s.star)
                s.effects[#s.effects] = nil
                s.star = nil
            end
            if s.miracle == miracles.sky then
                for _, u in ipairs(list) do bless(s,u) end
            elseif target then bless(s,target) end
        end
    elseif s.cast == 34 then
        animate(s, "stand")
    elseif s.cast == 60 then
        clearEffects(s)
        s.wait = intervals[s.count%3+1]*20 - 60
        s.count, s.cast, s.target = s.count+1, nil, nil
        s.rest, s.tx, s.ty = 32, s.x, s.y
    end
end

function Astra.destroy()
    local s = active
    if not s then return end
    active = nil
    s.timer.cancel()
    clearEffects(s)
    U.remove(s.unit)
end

function Astra.spawn(arena, pids)
    Astra.destroy()
    local x, y = arena.heroSpawn.x-405, arena.heroSpawn.y+290
    local unit = U.create(Bridge.Player.get(15), Bridge.Util.s2id("nAst"), x, y, 325)
    if not unit or unit == 0 then return end
    local s = {unit=unit, pids=pids, bounds=arena.combatBounds, x=x, y=y, rest=0,
        angle=0, cursor=0, count=0, wait=140, effects={}}
    active = s
    waypoint(s, -740, 550)
    s.timer = Bridge.Timer.every(DT, function()
        if active ~= s then return end
        if Match.isOver() or not U.isAlive(unit) then Astra.destroy(); return end
        if s.cast then cast(s); return end
        s.wait = s.wait-1
        if s.wait <= 0 then beginCast(s); return end
        -- 巡游末段回到队友镜头附近，避免冲进目标脚下。
        if s.wait <= 100 and s.wait%10 == 0 then
            local u = choose(s, party(s))
            if u then
                local ax,ay = U.getXY(u)
                waypoint(s, ax+(s.count%2 == 0 and -365 or 365), ay+255)
            end
        end
        fly(s)
    end)
    Match.onFinish(Astra.destroy)
    return unit
end

return Astra
