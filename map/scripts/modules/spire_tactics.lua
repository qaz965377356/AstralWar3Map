-- 每局四次战术选择。属性以 pid 为键，技能标记随进化快照继承。
local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local Match = require "core.match_state"
local Attr = require "core.attr_manager"
local Buffs = require "core.buff_manager"
local Damage = require "core.damage_pipeline"
local Draft = require "systems.draft_system"
local Skills = require "modules.spire_skills"
local Director = require "modules.spire_vfx_director"
local Content = require "config.spire_content_cfg"
local Tactics = {}

local opposite = {
    mech_glass_cannon = "mech_thorns_burst",
    mech_thorns_burst = "mech_glass_cannon",
    mech_kill_siphon = "mech_mana_surge",
    mech_mana_surge = "mech_kill_siphon",
}

local function grant(pid, _, item)
    local hero = Entity.getHero(pid)
    Skills.setFlag(hero, item.flag)
    Attr.setSource(pid, item.id, item.attrs)
    Skills.syncHeroBaseStats(hero)
    Bridge.Player.msg(Bridge.Player.get(pid), "战术生效  " .. item.title, 3)
end

function Tactics.offer(pid, canSelect)
    if Draft.getPending(pid) or not canSelect(pid) then return false end
    local hero = Entity.getHero(pid)
    local pool = {}
    for _, def in ipairs(Content.blessings) do
        if def.pool == "tactical" and not Skills.hasFlag(hero, def.flag)
            and not Skills.hasFlag(hero, opposite[def.flag]) then
            pool[#pool+1] = {
                id = def.id, flag = def.flag, attrs = def.attrs, apply = grant,
                title = def.title, icon = def.icon, desc = def.desc, rarity = def.rarity,
            }
        end
    end
    local id = "spire_tactics_" .. pid
    Draft.registerPool(id, pool)
    return #pool > 0 and Draft.roll(pid, {
        poolId = id, count = 3, canSelect = canSelect,
        title = "战术刻印   ·   选择一项，转职后保留",
    }) ~= nil
end

function Tactics.mult(hero, target)
    local st = Skills.getState(hero)
    if not st or st.isAI then return 1 end
    local f, mult = st.flags, 1
    local boss = Entity.hasTag(target, "boss")
    if f.mech_execute and Bridge.Unit.getHp(target) < Bridge.Unit.getMaxHp(target) * 0.32 then
        mult = boss and 1.2 or 1.42
    end
    if f.mech_boss_slayer and (boss or Entity.hasTag(target, "elite") or Entity.hasTag(target, "boss_core")) then
        mult = mult * 1.26
    end
    return mult
end

local function strike(hero, target, amount, element)
    if not Match.isOver() and Bridge.Unit.isAlive(target) then
        Damage.fire({source = hero, target = target, amount = amount, type = "magic",
            element = element, isSecondary = true})
    end
end

local function nearby(hero, center, radius)
    local x, y = Bridge.Unit.getXY(center)
    return Skills.sortedEnemiesInRange(Bridge.Player.owner(hero), x, y, radius)
end

function Tactics.afterHit(ctx, now)
    local hero = ctx.source
    local st = Skills.getState(hero)
    if not st or st.isAI or not ctx.isSkill or ctx.isSecondary or ctx.isContinuation or Match.isOver() then return end
    if st.flags.mech_crit_cdr and (ctx.spellCritMult or 1) > 1 and now >= (st.critReady or 0) then
        st.critReady = now + 0.5
        Skills.reduceCooldowns(hero, 0.45)
    end
    if st.flags.mech_chain_bolt and now >= (st.chainReady or 0) then
        for _, target in ipairs(nearby(hero, ctx.target, 320)) do
            if target ~= ctx.target then
                st.chainReady = now + 0.5
                Director.playProc("bolt", Bridge.Unit.getXY(target))
                strike(hero, target, ctx.finalAmount * 0.45, "thunder")
                break
            end
        end
    end
end

local function slow(target)
    if not Bridge.Unit.getMoveSpeed or not Bridge.Unit.setMoveSpeed or Entity.hasTag(target, "boss") then return end
    local speed = Bridge.Unit.getMoveSpeed(target)
    if not speed or speed <= 0 then return end
    Buffs.apply(target, {key = "tactic_frost", duration = 2,
        onAttach = function() Bridge.Unit.setMoveSpeed(target, speed * 0.65) end,
        onDetach = function()
            if Bridge.Unit.isAlive(target) then Bridge.Unit.setMoveSpeed(target, speed) end
        end})
end

function Tactics.cast(event)
    if event.isAI or event.slot == "d" or not event.slot then return end
    local hero = event.unit
    local st = Skills.getState(hero)
    if not st or not st.flags.mech_cast_nova then return end
    st.novaCounter = ((st.novaCounter or 0) + 1) % 3
    if st.novaCounter ~= 0 then return end
    local power = Skills.computeSkillDamage(hero, "q", 72, 1)
    Director.playProc("nova", Bridge.Unit.getXY(hero))
    for _, target in ipairs(nearby(hero, hero, 360)) do
        slow(target)
        strike(hero, target, power, "frost")
    end
end

-- 受击只登记，统一步进结算反震，避免嵌套原生伤害事件。
function Tactics.hurt(hero)
    local st = Skills.getState(hero)
    if st and st.flags.mech_thorns_burst then st.thornsPending = true end
end

function Tactics.tick(hero, dt)
    local st = Skills.getState(hero)
    if not st or not Bridge.Unit.isAlive(hero) then return end
    if st.thornsPending then
        st.thornsPending = false
        local power = Skills.computeSkillDamage(hero, "q", 48, 1)
        local targets = nearby(hero, hero, 260)
        if #targets > 0 then Director.playProc("thorns", Bridge.Unit.getXY(hero)) end
        for _, target in ipairs(targets) do strike(hero, target, power, "light") end
    end
    if not st.flags.mech_auto_orb then return end
    st.orbTime = (st.orbTime or 0) + dt
    if st.orbTime < 3 then return end
    st.orbTime = st.orbTime % 3
    local x, y = Bridge.Unit.getXY(hero)
    local nearest, best
    for _, target in ipairs(nearby(hero, hero, 950)) do
        local tx, ty = Bridge.Unit.getXY(target)
        local d = (tx-x)^2 + (ty-y)^2
        if not best or d < best then nearest, best = target, d end
    end
    if nearest then
        Director.playProc("orb", Bridge.Unit.getXY(nearest))
        strike(hero, nearest, Skills.computeSkillDamage(hero, "q", 110, 1), "light")
    end
end

function Tactics.kill(hero)
    local st = Skills.getState(hero)
    if not st or not st.flags.mech_kill_siphon or not Bridge.Unit.isAlive(hero) then return end
    local hp = Bridge.Unit.getMaxHp(hero)
    Bridge.Unit.setHp(hero, math.min(hp, Bridge.Unit.getHp(hero) + math.floor(hp * 0.07)))
    st.mana = math.min(st.maxMana, st.mana + st.maxMana * 0.14)
    Buffs.apply(hero, {key = "tactic_haste", duration = 2,
        onAttach = function()
            Attr.setSource(st.attrKey, "tactic_haste", {spd = 45})
            Skills.syncHeroBaseStats(hero)
        end,
        onDetach = function()
            Attr.removeSource(st.attrKey, "tactic_haste")
            if Bridge.Unit.isAlive(hero) then Skills.syncHeroBaseStats(hero) end
        end})
end

return Tactics
