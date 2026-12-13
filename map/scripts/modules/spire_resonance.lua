local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local Match = require "core.match_state"
local Damage = require "core.damage_pipeline"
local Buffs = require "core.buff_manager"
local Balance = require "config.spire_balance_cfg"
local Skills = require "modules.spire_skills"
local Director = require "modules.spire_vfx_director"

local Resonance = {}

local bursts = {
    cleave = {radius = 310, limit = 6, physical = true},
    blood = { radius = 360, power = 54, limit = 8, element = "fire" },
    ember = { radius = 280, power = 52, limit = 8, element = "fire" },
    arrows = { radius = 620, power = 74, limit = 3, physical = true },
    swords = { radius = 350, power = 58, limit = 6, element = "thunder" },
    prism = { radius = 580, power = 68, limit = 3, element = "light" },
    tide = { radius = 365, power = 46, limit = 8, element = "water" },
    seal = { radius = 420, power = 145, limit = 10, element = "light" },
    frenzy = { radius = 640, power = 155, limit = 16, element = "thunder" },
}

function Resonance.create()
    return { kills = 0, best = 0, expires = 0, emberReady = 0, attacks = 0, casts = 0, pending = {} }
end

local function queue(record, kind, posX, posY)
    record.pending[#record.pending + 1] = { kind = kind, posX = posX, posY = posY }
end

function Resonance.attack(record, hero, target, amount)
    local skill = Skills.getState(hero)
    if not record or not skill or skill.isAI then return end
    record.attacks = record.attacks + 1
    if record.attacks < 3 then return end
    record.attacks = 0
    if amount and amount > 0 then
        queue(record, "cleave", Bridge.Unit.getXY(target))
        record.pending[#record.pending].amount = math.floor(amount * Balance.combat.thirdHitMult)
        skill.mana = math.min(skill.maxMana, skill.mana + Balance.combat.thirdHitMana)
        if Bridge.Unit.setMana then Bridge.Unit.setMana(hero, skill.mana) end
    end
    if skill.flags.evo_sword_qi then queue(record, "swords", Bridge.Unit.getXY(target)) end
    if skill.flags.evo_ranger_split then queue(record, "arrows", Bridge.Unit.getXY(target)) end
end

function Resonance.cast(record, event)
    if not record or event.isAI or event.slot == "d" then return end
    local skill = Skills.getState(event.unit)
    if not skill or not Bridge.Unit.isAlive(event.unit) then return end
    local posX, posY = event.tx, event.ty
    if not posX or not posY then posX, posY = Bridge.Unit.getXY(event.unit) end
    if skill.flags.evo_qingming then
        skill.mana = math.min(skill.maxMana, skill.mana + 5)
        if Bridge.Unit.setMana then Bridge.Unit.setMana(event.unit, skill.mana) end
    end
    if skill.flags.evo_sword_qi then queue(record, "swords", posX, posY) end
    if skill.flags.evo_astral_refract then queue(record, "prism", posX, posY) end
    if skill.flags.evo_whale_tide then queue(record, "tide", posX, posY) end
    if skill.flags.evo_dragon_seal then
        record.casts = record.casts + 1
        if record.casts >= 3 then
            record.casts = 0
            queue(record, "seal", posX, posY)
        end
    end
end

function Resonance.kill(record, hero, victim, now)
    local skill = Skills.getState(hero)
    if not record or not skill or skill.isAI or not Bridge.Unit.isAlive(hero) then return end
    if now >= record.expires then record.kills = 0 end
    record.expires = now + Balance.survival.comboWindow
    record.kills = record.kills + 1
    record.best = math.max(record.best, record.kills)
    if skill.flags.evo_warlord_kill_heal then
        local maxHp = Bridge.Unit.getMaxHp(hero)
        Bridge.Unit.setHp(hero, math.min(maxHp, Bridge.Unit.getHp(hero) + math.floor(maxHp * 0.03)))
        if record.kills % 5 == 0 then queue(record, "blood", Bridge.Unit.getXY(victim)) end
    end
    if skill.flags.evo_dk_ember_nova and now >= record.emberReady then
        record.emberReady = now + 1
        queue(record, "ember", Bridge.Unit.getXY(victim))
    end
    if record.kills % 10 == 0 then
        record.milestone = record.kills
        record.refund = (record.refund or 0) + 1
        if record.kills % 30 == 0 then queue(record, "frenzy", Bridge.Unit.getXY(hero)) end
    end
end

local function release(hero, burst)
    local profile = bursts[burst.kind]
    local targets = Skills.sortedEnemiesInRange(Bridge.Player.owner(hero), burst.posX, burst.posY, profile.radius)
    local limit = math.min(#targets, profile.limit)
    if limit == 0 and burst.kind ~= "frenzy" then return end
    local amount = burst.amount or Skills.computeSkillDamage(hero, "q", profile.power, 1)
    Director.playResonance(burst.kind, hero, burst.posX, burst.posY, targets, limit)
    for index = 1, limit do
        local target = targets[index]
        if Match.isOver() then break end
        if Bridge.Unit.isAlive(target) then
            Damage.fire({
                source = hero, target = target, amount = amount, isSecondary = true,
                type = profile.physical and "physical" or "magic", element = profile.element,
            })
            if burst.kind == "tide" and Bridge.Unit.isAlive(target) and Entity.hasTag(target, "enemy")
                and not Entity.hasTag(target, "boss") and not Entity.hasTag(target, "elite") then
                Buffs.apply(target, { key = "resonance_tide", duration = 0.65, pausesUnit = true })
            end
        end
    end
end

function Resonance.tick(record, hero, now)
    if now >= record.expires then record.kills = 0 end
    if not hero or not Bridge.Unit.isAlive(hero) then
        record.pending, record.milestone, record.refund, record.kills = {}, nil, nil, 0
        return
    end
    if record.milestone then
        Skills.reduceCooldowns(hero, record.refund)
        Director.playStreak(hero, record.milestone, record.refund)
        record.milestone, record.refund = nil, nil
    end
    if #record.pending == 0 then return end
    local pending = record.pending
    record.pending = {}
    for index = 1, #pending do
        if Match.isOver() or not Bridge.Unit.isAlive(hero) then break end
        release(hero, pending[index])
    end
end

return Resonance
