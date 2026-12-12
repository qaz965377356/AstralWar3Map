-- 事件只由生存主循环推进。移动目标允许队友接力，限时击杀按队伍计数。
local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local Balance = require "config.spire_balance_cfg"
local World = require "modules.spire_world"
local Skills = require "modules.spire_skills"
local Events = {}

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

local function mark(ev)
    if ev.label then Bridge.Effect.destroyLabel(ev.label) end
    ev.remindAt = nil
    if ev.fx then World.destroyZoneFx(ev.fx) end
    local point = points[ev.route[ev.count+1]]
    ev.x, ev.y, ev.direction = point[1], point[2], point[3]
    ev.fx = World.spawnPersistentZone([[common\models\CommonLootBeam.mdx]], ev.x, ev.y, 1.65)
    if Bridge.Effect.staticLabel then
        ev.label = Bridge.Effect.staticLabel("|cffffd166" .. ev.def.name .. " · " .. ev.direction .. "|r",
            ev.x - 95, ev.y, {size=0.019, z=190})
    end
    if ev.def.randomStart then
        Bridge.Player.broadcast("|cffffd166" .. ev.def.name .. "|r  前往" .. ev.direction .. "侧光柱", 3)
    end
end

function Events.clear(state)
    local ev = state.fieldEvent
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
    Events.clear(state)
    Bridge.Player.broadcast(string.format("|cff8cd5bc%s完成|r  全队各得 %d 金币%s",
        def.name, def.gold, def.reward and "和一次遗物选择" or ""), 4)
end

function Events.onKill(state, victim, kind)
    local ev = state.fieldEvent
    if not ev or state.elapsedSec >= ev.ends then return end
    if ev.def.kind == "rift" and kind == "normal" then
        local x, y = Bridge.Unit.getXY(victim)
        if (x-ev.x)^2 + (y-ev.y)^2 > 760^2 then return end
    elseif ev.def.kind == "twins" and ev.targets[victim] then
        ev.targets[victim] = nil
    else
        return
    end
    ev.count = ev.count + 1
    if ev.count == ev.def.goal then complete(state, ev) end
end

local function begin(state, def)
    local ev = {def=def, count=0, ends=def.time+def.duration, targets={}, claimed={}, spawned=0}
    state.fieldEvent = ev
    if def.route then
        ev.route = def.route
        if def.randomStart then
            local first = Bridge.Random.int(1,4)
            ev.route = {first, first%4+1, (first+1)%4+1}
        end
        mark(ev)
    end
    Bridge.Player.broadcast("|cff94cbe4" .. def.name .. "|r  " .. def.hint, 6)
end

local function visit(state, ev, dt)
    local kind = ev.def.kind
    local occupied = false
    for _, pid in ipairs(state.humanPids) do
        local hero = Entity.getHero(pid)
        if hero and Bridge.Unit.isAlive(hero) then
            local x, y = Bridge.Unit.getXY(hero)
            local radius = kind == "hold" and math.max(300, 850 - 15 * (state.elapsedSec-ev.def.time)) or 260
            if (x-ev.x)^2 + (y-ev.y)^2 <= radius^2 then
                occupied = true
                if kind == "altar" and not ev.claimed[pid] then
                    local price = math.floor(Bridge.Unit.getMaxHp(hero)*0.25)
                    if Bridge.Unit.getHp(hero) > price then
                        Bridge.Unit.setHp(hero, Bridge.Unit.getHp(hero)-price)
                        ev.claimed[pid] = true
                        ev.count = ev.count + 1
                        credit(state, pid, 0, "elite")
                        Bridge.Player.msg(Bridge.Player.get(pid), "献祭完成，获得一次遗物选择。", 3)
                    end
                end
            end
        end
    end
    if kind == "altar" then return end
    if not occupied then return end
    ev.count = ev.count + (kind == "hold" and dt or 1)
    if ev.count >= ev.def.goal then
        complete(state, ev)
    elseif kind ~= "hold" then
        mark(ev)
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
                local loss = Skills.absorbDamage(hero, Bridge.Unit.getMaxHp(hero)*0.15)
                Bridge.Unit.setHp(hero, math.max(1, Bridge.Unit.getHp(hero)-loss))
            end
        end)
    elseif kind ~= "rift" then
        visit(state, ev, dt)
    end
    if state.fieldEvent == ev and time >= (ev.remindAt or 0) then focus(state, ev) end
end

return Events
