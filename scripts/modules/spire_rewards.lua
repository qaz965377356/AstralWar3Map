local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local AttrManager = require "core.attr_manager"
local Match = require "core.match_state"
local Relics = require "systems.relic_system"
local Draft = require "systems.draft_system"
local Balance = require "config.spire_balance_cfg"
local Content = require "config.spire_content_cfg"
local Skills = require "modules.spire_skills"
local Synergy = require "modules.spire_synergy"

local Rewards = {}

function Rewards.canSelect(pid)
    local hero = Entity.getHero(pid)
    return not Match.isOver() and hero and Bridge.Unit.isAlive(hero)
end

function Rewards.grantExp(state, pid, hero, amount)
    Skills.grantExp(hero, amount)
    local skill = Skills.getState(hero)
    if not skill or skill.level < Balance.skillProgression.maxHeroLevel then return end
    local cfg = Balance.survival
    local rank = math.min(cfg.masteryCap, state.mastery[pid] + math.floor(skill.exp / cfg.masteryExp))
    if rank <= state.mastery[pid] then return end
    skill.exp = skill.exp % cfg.masteryExp
    state.mastery[pid] = rank
    AttrManager.setSource(pid, "spire_mastery", { str = rank * 3, agi = rank * 3, int = rank * 3, hp = rank * 65 })
    Skills.syncHeroBaseStats(hero)
    local posX, posY = Bridge.Unit.getXY(hero)
    if Bridge.Effect.floatText then
        Bridge.Effect.floatText("超越 +" .. rank .. "  全属性 +3", posX, posY,
            { r = 125, g = 233, b = 255, size = 0.022, lifespan = 1.6 })
    end
end

function Rewards.enqueue(state, boss)
    if not boss then
        state.elitesKilled = state.elitesKilled + 1
        if (state.elitesKilled - 1) % Balance.survival.eliteRelicInterval ~= 0 then return end
    end
    for _, pid in ipairs(state.humanPids) do
        local queue = state.relicQueue[pid]
        queue[#queue + 1] = boss and "boss" or "elite"
    end
end

local function grant(pid, _, item)
    if not Synergy.grantRelic(pid, item.id) then return end
    local hero = Entity.getHero(pid)
    Skills.syncHeroBaseStats(hero)
    local posX, posY = Bridge.Unit.getXY(hero)
    local tier = math.max(1, math.min(6, math.floor(tonumber(item.rarity) or 1)))
    Bridge.Effect.timed([[loot\models\LootBeamR]] .. tier .. ".mdx",posX,posY,1.1,.92,{core=true})
    Bridge.Player.msg(Bridge.Player.get(pid), "|cffffd166" .. item.title .. "|r  " .. Synergy.formatSummary(pid), 4)
end

function Rewards.offer(pid, kind)
    if not Rewards.canSelect(pid) or Draft.getPending(pid) then return false end
    local pool = {}
    local counts = Synergy.getCounts(pid)
    for _, relic in ipairs(Content.relics) do
        if (#relic.tags > 1) == (kind == "boss") and Relics.count(pid, relic.id) == 0 then
            local lines = {}
            for _, tag in ipairs(relic.tags) do
                local group = Content.synergies[tag]
                local nextCount = counts[tag] + 1
                local tier = group.tiers[nextCount]
                lines[#lines + 1] = string.format("|cff%s%s %d 件%s|r", group.color, group.name,
                    nextCount, tier and " · 激活" or "")
            end
            pool[#pool + 1] = {
                id = relic.id, icon = relic.icon, title = relic.name, rarity = relic.rarity,
                desc = table.concat(lines, "\n") .. "\n\n" .. relic.desc, apply = grant,
            }
        end
    end
    if #pool == 0 then return false end
    local poolId = "spire_treasure_" .. pid
    local label = kind == "boss" and "首领遗珍 · 双系传说" or (kind == "forge" and "星铸遗物")
    Draft.registerPool(poolId, pool)
    Draft.roll(pid, {
        poolId = poolId, count = 3, canSelect = Rewards.canSelect,
        title = (label or "精英遗物") .. "  ·  同系集齐 2 / 4 / 6 件激活羁绊",
    })
    return true
end

return Rewards
