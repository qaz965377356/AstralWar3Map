---赤龙骑士的天灾。按施法时的形态、半径和面板锁地，每次落地重新检查目标。
local Bridge = require "bridge.engine_bridge"
local Damage = require "core.damage_pipeline"
local Match = require "core.match_state"
local Bus = require "core.event_bus"
local cfg = require("config.spire_balance_cfg").heroes.H005.skills.r
local Inferno = {}

local function signal(cast, phase, n)
    Bus.emit("ON_WAVE_STEP", {
        unit = cast.unit, heroId = "H005", slot = "r", phase = phase,
        tx = cast.x, ty = cast.y, radius = cast.radius, dragonForm = cast.dragon,
        step = n, count = #cfg.phases,
        nextDelay = n and cfg.phases[n+1] and (cfg.phases[n+1].time - cfg.phases[n].time),
    })
end

function Inferno.clear(st)
    local c = st and st.inferno
    if not c then return end
    st.inferno = nil
    for i = 1, #c.timers do
        local h = c.timers[i]
        if h and h.cancel then h.cancel() end
    end
    signal(c, "inferno_clear")
end

local function current(st, c)
    if st.inferno ~= c then return false end
    if not Match.isOver() and Bridge.Unit.isAlive(c.unit) then return true end
    Inferno.clear(st)
    return false
end

-- 只对累计占比取整。任意正整数伤害在第六轮恰好分完。
function Inferno.split(raw)
    local sum, used, shares = 0, 0, {}
    for i = 1, #cfg.phases do
        sum = sum + cfg.phases[i].share
        local endValue = math.floor(raw * sum / 100)
        shares[i], used = endValue - used, endValue
    end
    assert(sum == 100)
    return shares
end

function Inferno.cast(st, x, y, radius, raw, pool, initial, enemies, amplify, onHit, syncMana)
    Inferno.clear(st)
    local c = {unit = st.unit, x = x, y = y, radius = radius, dragon = st.dragonForm == true,
        timers = {}, crit = {}, refunded = {}, endless = st.flags.dk_endless_flame}
    st.inferno = c
    local shares = Inferno.split(raw)
    local function impact(i)
        if not current(st, c) then return 0 end
        signal(c, "impact", i)
        local group = i == 1 and initial or enemies(Bridge.Player.owner(c.unit), x, y, radius, pool)
        local total, refunds = 0, 0
        for j = 1, #group do
            if not current(st, c) then return total end
            local target = group[j]
            if shares[i] > 0 and Bridge.Unit.isAlive(target) then
                -- 同一目标只投一次暴击，首次接触才附着火元素。后续照常走抗性、易伤和首领锁血。
                local first = c.crit[target] == nil
                if first then c.crit[target] = Damage.rollSpellCrit(c.unit) or 1 end
                local amount = amplify(target, shares[i])
                local dealt = Damage.fire({
                    source=c.unit, target=target, amount=amount, type="magic",
                    isSkill=true, isContinuation=i>1, spellCritMult=c.crit[target],
                    skipPipelineSpellAmp=true, skipElement=not first, element=first and cfg.element or nil,
                })
                total = total + (type(dealt) == "number" and dealt or 0)
                if c.endless and not c.refunded[target] and not Bridge.Unit.isAlive(target) then
                    c.refunded[target] = true
                    refunds = refunds + 15
                end
            end
        end
        if not current(st, c) then return total end
        if refunds > 0 then
            st.mana = math.min(st.maxMana, st.mana + refunds)
            syncMana(c.unit, st)
        end
        if total > 0 and not c.hit then c.hit = true; onHit() end
        if i == #shares then Inferno.clear(st) end
        return total
    end
    -- 第一次打击可能立刻清场，提前登记后续时钟以便清理函数一并取消。
    for n = 2, #cfg.phases do
        c.timers[n-1] = Bridge.Timer.after(cfg.phases[n].time, function() impact(n) end)
    end
    return impact(1)
end

return Inferno
