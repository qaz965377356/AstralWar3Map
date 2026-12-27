-- 事件只由生存主循环推进。移动目标允许队友接力，限时击杀按队伍计数。
local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local Balance = require "config.spire_balance_cfg"
local World = require "modules.spire_world"
local Skills = require "modules.spire_skills"
local Surface = require "modules.spire_surface"
local Sound = require "modules.spire_sound"
local Events = {}

local zones = {
    hold = [[starcourt\vfx\WardOrbit.mdx]],
    altar = [[starcourt\vfx\VotiveCup.mdx]],
    beacon = [[starcourt\vfx\WaySpark.mdx]],
    release = [[starcourt\vfx\Unseal.mdx]],
}
local function radius(ev,time)
    if ev.def.kind == "hold" then return math.max(300, 850 - 15*(time-ev.def.time)) end
    return ev.def.radius or 260
end

local function showZone(ev,time)
    local kind = ev.def.kind
    ev.radius = radius(ev,time)
    local path = zones[kind] or zones.beacon
    if kind == "rift" then
        local step = math.min(7, math.floor(ev.count*8 / ev.def.goal))
        path = [[starcourt\vfx\Rift]] .. step .. ".mdx"
    end
    local authored = kind=="hold" and 600 or (kind=="rift" and 760 or 260)
    local opts = Surface.options(ev.x,ev.y,ev.radius,authored)
    if ev.fx then World.destroyZoneFx(ev.fx) end
    ev.fx = World.spawnPersistentZone(path,ev.x,ev.y,opts)
end

local function sparkle(x,y,name,pitch)
    if Bridge.Effect.timed then
        Bridge.Effect.timed(zones.release,x,y,.82,Surface.options(x,y,200,200),{core=false})
    end
    Sound.cue(name,x,y,74,pitch,.18)
end

local function inCircle(hero,ev)
    if not hero or not Bridge.Unit.isAlive(hero) then return false end
    local x,y = Bridge.Unit.getXY(hero)
    return (x-ev.x)^2+(y-ev.y)^2 <= ev.radius^2
end

local function stopOffer(ev,pid)
    local o=ev.offers[pid]
    if o and o.fx then World.destroyZoneFx(o.fx) end
    ev.offers[pid]=nil
end

-- Recheck during the half-second simulation step. This guard can only cancel.
-- Awards still occur in the main combat tick, in human player order.
local function guard(state,ev)
    if state.fieldEvent ~= ev then return end
    for _,pid in ipairs(ev.offerPids) do
        local o = ev.offers[pid]
        if o then
            local hero = Entity.getHero(pid)
            local st = hero and Skills.getState(hero)
            local present=false
            for _,p in ipairs(state.humanPids) do if p==pid then present=true; break end end
            if not present or hero ~= o.hero or not inCircle(hero,ev) or st ~= o.owner
                or (st and st.lifeEpoch ~= o.life)
                or Bridge.Unit.getHp(hero) <= math.floor(Bridge.Unit.getMaxHp(hero)*ev.def.cost) then
                stopOffer(ev,pid)
            elseif o.fx and Bridge.Effect.move then
                local x,y=Bridge.Unit.getXY(hero)
                local z=Bridge.Effect.getTerrainZ and Bridge.Effect.getTerrainZ(x,y) or 0
                Bridge.Effect.move(o.fx,x,y,z)
            end
        end
    end
end

local points = {
    {0, 1480, "北"}, {1480, 0, "东"}, {0, -1480, "南"}, {-1480, 0, "西"}, {0, 0, "中央"},
}

local function focus(state, ev)
    local text = ev.def.name
    if ev.direction then
        text = text .. " · " .. ev.direction
        if Bridge.Player.pingObjective then Bridge.Player.pingObjective(ev.x, ev.y) end
    elseif ev.def.kind == "twins" then
        text = text .. " · 击杀悬赏精英"
        for _, u in ipairs(state.roomEnemies) do
            if ev.targets[u] and Bridge.Player.pingObjective then Bridge.Player.pingObjective(Bridge.Unit.getXY(u)) end
        end
    end
    for _, pid in ipairs(state.humanPids) do
        local hero = Entity.getHero(pid)
        if hero and Bridge.Unit.isAlive(hero) and Bridge.Effect.floatText then
            local x, y = Bridge.Unit.getXY(hero)
            Bridge.Effect.floatText("|cffffd166事件 · " .. text .. "  " .. math.ceil(ev.ends-state.elapsedSec) .. "秒|r",
                x-110, y, {size=0.019, z=210, lifespan=3, fadepoint=2, speedY=0.01, priority=true})
        end
    end
    ev.remindAt = state.elapsedSec + 12
end

local function mark(ev,time)
    if ev.label then Bridge.Effect.destroyLabel(ev.label) end
    ev.remindAt = nil
    local point = points[ev.route[ev.count+1]]
    ev.x, ev.y, ev.direction = point[1], point[2], point[3]
    showZone(ev,time)
    if Bridge.Effect.staticLabel then
        ev.label = Bridge.Effect.staticLabel("|cffffd166" .. ev.def.name .. " · " .. (ev.def.kind=="altar" and "停留1.5秒 扣25%生命" or ev.direction) .. "|r",
            ev.x - 95, ev.y, {size=0.019, z=190})
    end
    if ev.def.randomStart then
        Bridge.Player.broadcast("|cffffd166" .. ev.def.name .. "|r  前往" .. ev.direction .. "侧金灯", 3)
    end
end

function Events.clear(state)
    local ev = state.fieldEvent
    if ev and ev.guard then
        ev.guard.cancel()
        for _,pid in ipairs(ev.offerPids) do stopOffer(ev,pid) end
    end
    if ev and ev.fx then World.destroyZoneFx(ev.fx) end
    if ev and ev.label then Bridge.Effect.destroyLabel(ev.label) end
    state.fieldEvent = nil
end

local function credit(state, pid, gold, reward)
    state.stardust[pid] = state.stardust[pid] + gold
    World.syncGoldDisplay(pid, state.stardust[pid])
    local queue = state.relicQueue[pid]
    if reward then queue[#queue+1] = reward end
end

local function complete(state, ev)
    local def = ev.def
    for _, pid in ipairs(state.humanPids) do
        credit(state, pid, def.gold, def.reward)
    end
    state.eventsWon = state.eventsWon + 1
    if ev.x then sparkle(ev.x,ev.y,"Offer",1.06) end
    Events.clear(state)
    Bridge.Player.broadcast(string.format("|cff8cd5bc%s完成|r  全队各得 %d 金币%s",
        def.name, def.gold, def.reward and "和一次遗物选择" or ""), 4)
end

function Events.onKill(state, victim, kind)
    local ev = state.fieldEvent
    if not ev or state.elapsedSec >= ev.ends then return end
    if ev.def.kind == "rift" and kind == "normal" then
        local x, y = Bridge.Unit.getXY(victim)
        if (x-ev.x)^2 + (y-ev.y)^2 > ev.radius^2 or ev.sealed[victim] then return end
        ev.sealed[victim] = true
        Sound.cue("Rift",x,y,68,.84+.052*ev.count,.12)
    elseif ev.def.kind == "twins" and ev.targets[victim] then
        ev.targets[victim] = nil
    else
        return
    end
    ev.count = ev.count + 1
    if ev.count == ev.def.goal then
        complete(state,ev)
    elseif ev.def.kind == "rift" then
        showZone(ev,state.elapsedSec)
    end
end

local function begin(state, def)
    local ev = {def=def, count=0, ends=def.time+def.duration, targets={}, claimed={}, spawned=0,
        offers={}, offerPids={}, low={}, sealed={}}
    state.fieldEvent = ev
    if def.route then
        ev.route = def.route
        if def.randomStart then
            local first = Bridge.Random.int(1,4)
            ev.route = {first, first%4+1, (first+1)%4+1}
        end
        mark(ev,state.elapsedSec)
        if def.kind == "altar" then
            ev.guard = Bridge.Timer.every(.1,function() guard(state,ev) end)
        end
    end
    Bridge.Player.broadcast("|cff94cbe4" .. def.name .. "|r  " .. def.hint, 6)
end

local function offer(state,ev,pid,hero)
    if ev.claimed[pid] then return end
    local price = math.floor(Bridge.Unit.getMaxHp(hero) * ev.def.cost)
    if Bridge.Unit.getHp(hero) <= price then
        if not ev.low[pid] then
            Bridge.Player.msg(Bridge.Player.get(pid),"当前生命不足以献祭。",2)
        end
        ev.low[pid]=true
        stopOffer(ev,pid)
        return
    end
    ev.low[pid] = nil
    local o = ev.offers[pid]
    if not o then
        local st = Skills.getState(hero)
        local x,y=Bridge.Unit.getXY(hero)
        local fx=World.spawnPersistentZone([[starcourt\vfx\Offering.mdx]],x,y,{scale=1,core=false})
        ev.offers[pid] = {hero=hero, owner=st, life=st and st.lifeEpoch, start=state.elapsedSec,fx=fx}
        local known = false
        for _,recorded in ipairs(ev.offerPids) do if recorded==pid then known=true; break end end
        if not known then ev.offerPids[#ev.offerPids+1]=pid end
        Bridge.Player.msg(Bridge.Player.get(pid),
            string.format("献祭需 %d 生命（最大生命的 25%%） · 1.5 秒内离开可取消",price),1.5)
        return
    end
    if state.elapsedSec - o.start < ev.def.channel then return end
    ev.claimed[pid]=true
    stopOffer(ev,pid)
    Bridge.Unit.setHp(hero, Bridge.Unit.getHp(hero)-price)
    ev.count = ev.count + 1
    credit(state, pid, 0, "elite")
    local x,y = Bridge.Unit.getXY(hero)
    sparkle(x,y,"Offer",1)
    Bridge.Player.msg(Bridge.Player.get(pid), "献祭完成，获得一次遗物选择。", 3)
end

local function visit(state, ev, dt)
    local kind = ev.def.kind
    if kind == "hold" then
        local size = radius(ev,state.elapsedSec)
        if size ~= ev.radius then
            ev.radius = size
            Surface.fit(ev.fx,ev.x,ev.y,size,600)
        end
    elseif kind == "altar" then
        guard(state,ev)
    end
    local occupied = false
    for _, pid in ipairs(state.humanPids) do
        local hero = Entity.getHero(pid)
        if inCircle(hero,ev) then
            occupied = true
            if kind == "altar" then offer(state,ev,pid,hero) end
        elseif kind == "altar" then
            stopOffer(ev,pid)
            ev.low[pid]=nil
        end
    end
    if kind == "altar" then return end
    if occupied and not ev.occupied then
        Sound.cue("Dwell",ev.x,ev.y,62,kind=="hold" and .94 or 1.07,.45)
    end
    ev.occupied = occupied
    if not occupied then return end
    if kind == "hold" then
        ev.count = ev.count + math.min(dt,state.elapsedSec-ev.def.time)
    else
        ev.count = ev.count + 1
    end
    if ev.count >= ev.def.goal then
        complete(state, ev)
    elseif kind ~= "hold" then
        sparkle(ev.x,ev.y,"Catch",.89+.071*ev.count)
        mark(ev,state.elapsedSec)
        ev.occupied = false
    end
end

function Events.tick(state, dt, spawn)
    local time = state.elapsedSec
    local ev = state.fieldEvent
    if ev and time >= ev.ends then
        if ev.def.kind == "altar" and ev.count > 0 then
            state.eventsWon = state.eventsWon + 1
        else
            Bridge.Player.broadcast("|cffd8b995" .. ev.def.name .. " · 已结束，未达成目标|r", 3)
        end
        Events.clear(state)
        ev = nil
    end
    local schedule = Balance.survival.events
    while schedule[state.eventIndex] and time >= schedule[state.eventIndex].time do
        local def = schedule[state.eventIndex]
        state.eventIndex = state.eventIndex + 1
        if time < def.time + def.duration then
            if ev then Events.clear(state) end
            begin(state, def)
            ev = state.fieldEvent
        end
    end
    if not ev then return end
    local kind = ev.def.kind
    if kind == "twins" then
        while ev.spawned < 2 do
            local units, elite = spawn(0, true, {bounty = true})
            if not elite then break end
            ev.targets[units[1]] = true
            ev.spawned = ev.spawned + 1
            ev.remindAt = nil
        end
    elseif kind == "echo" then
        if ev.warning or time < (ev.nextPulse or 0) then return end
        local hero = Entity.getHero(state.humanPids[ev.count % #state.humanPids + 1])
        if not hero or not Bridge.Unit.isAlive(hero) then
            for _, pid in ipairs(state.humanPids) do
                local h = Entity.getHero(pid)
                if h and Bridge.Unit.isAlive(h) then hero = h break end
            end
        end
        if not hero or not Bridge.Unit.isAlive(hero) then return end
        local x, y = Bridge.Unit.getXY(hero)
        ev.warning = true
        ev.nextPulse = time + 4
        World.triggerHazardRing(x, y, 360, 1.8, "残影追击，离开红圈", function()
            if state.fieldEvent ~= ev then return end
            ev.warning = false
            if Entity.getHeroPid(hero) == nil or not Bridge.Unit.isAlive(hero) then return end
            local hx, hy = Bridge.Unit.getXY(hero)
            if (hx-x)^2 + (hy-y)^2 > 360^2 then
                ev.count = ev.count + 1
                if ev.count >= ev.def.goal then complete(state, ev) end
            else
                local loss = Skills.absorbDamage(hero, Bridge.Unit.getMaxHp(hero)*0.15, "cost")
                Bridge.Unit.setHp(hero, math.max(1, Bridge.Unit.getHp(hero)-loss))
            end
        end)
    elseif kind ~= "rift" then
        visit(state, ev, dt)
    end
    if state.fieldEvent == ev and time >= (ev.remindAt or 0) then focus(state, ev) end
end

return Events
