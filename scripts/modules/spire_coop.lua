---[L3] 《碎渊高塔》联机协作、倒地互救、实时战报与连杀狂热模块（P0 + P1）
---职责：
---  1. 多人倒地灵魂墓碑与队友靠近 2.5s 互救 + 复活徽记自动复活
---  2. 实时战报统计（总伤/暴击/承伤/治疗/击杀/救援）与清层 MVP 评选
---  3. 全队连杀狂热系统（10/20/35 连杀触发全队临时激励 + 音效震屏）
---  4. 大厅就绪与三选一等待状态汇总
local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local AttrManager = require "core.attr_manager"
local BuffManager = require "core.buff_manager"
local EventBus = require "core.event_bus"
local Balance = require "config.spire_balance_cfg"
local SpireSkills = require "modules.spire_skills"

local Coop = {}

local TOMBSTONE_FX = [[common\models\CommonLootBeam.mdx]]
local RESCUE_FX = [[Abilities\Spells\Human\Resurrect\ResurrectCaster.mdx]]
local RESCUE_SFX = [[Abilities\Spells\Human\HolyBolt\HolyBolt.wav]]
local STREAK_SFX = [[Abilities\Spells\NightElf\BattleRoar\BattleRoar.wav]]

local _stats = {}         -- pid -> { damage, crits, taken, healed, kills, rescues }
local _downed = {}        -- pid -> { pid, unit, x, y, progress, fx, labelTag }
local _rescuesInRoom = 0
local _readyByPid = {}
local _streak = { count = 0, remain = 0, tierIdx = 0 }
local _roomElapsed = 0

local function ensureStat(pid)
    if pid == nil then return nil end
    if _stats[pid] == nil then
        _stats[pid] = {
            damage = 0,
            crits = 0,
            taken = 0,
            healed = 0,
            kills = 0,
            rescues = 0,
        }
    end
    return _stats[pid]
end

local function destroyDownedVisuals(rec)
    if not rec then return end
    if rec.fx ~= nil and Bridge.Effect and type(Bridge.Effect.destroy) == "function" then
        pcall(Bridge.Effect.destroy, rec.fx)
        rec.fx = nil
    end
    if rec.labelTag ~= nil and Bridge.Effect and type(Bridge.Effect.destroyLabel) == "function" then
        pcall(Bridge.Effect.destroyLabel, rec.labelTag)
        rec.labelTag = nil
    end
end

local function dist(x1, y1, x2, y2)
    local dx, dy = (x2 or 0) - (x1 or 0), (y2 or 0) - (y1 or 0)
    return math.sqrt(dx * dx + dy * dy)
end

local function playSfx(path, x, y)
    if Bridge.PlaySoundAt then
        pcall(Bridge.PlaySoundAt, path, x or 0, y or 0, 70, 0.15)
    end
end

local function clearStreakBuffs(humanPids)
    for i = 1, #(humanPids or {}) do
        local pid = humanPids[i]
        AttrManager.removeSource(pid, "spire_streak_fever")
        local h = Entity.getHero(pid)
        if h and Bridge.Unit.isAlive(h) then
            SpireSkills.syncHeroBaseStats(h)
        end
    end
end

---开局重置全部联机状态
function Coop.reset(humanPids)
    Coop.clearAll(humanPids)
    _stats = {}
    _readyByPid = {}
    _roomElapsed = 0
    for i = 1, #(humanPids or {}) do
        ensureStat(humanPids[i])
    end
end

---切房或清房时清理房间内倒地墓碑与救援计数
function Coop.resetRoom()
    local keys = {}
    for pid in Bridge.Util.safePairs(_downed) do
        keys[#keys + 1] = pid
    end
    table.sort(keys)
    for i = 1, #keys do
        destroyDownedVisuals(_downed[keys[i]])
    end
    _downed = {}
    _rescuesInRoom = 0
    _roomElapsed = 0
end

---局终彻底回收所有墓碑特效与连杀属性
function Coop.clearAll(humanPids)
    Coop.resetRoom()
    _streak = { count = 0, remain = 0, tierIdx = 0 }
    if humanPids ~= nil then
        clearStreakBuffs(humanPids)
    end
end

function Coop.setRoomElapsed(elapsed)
    _roomElapsed = math.max(0, tonumber(elapsed) or 0)
end

-- ============================================================================
-- 1. 倒地灵魂墓碑、复活徽记与队友互救
-- ============================================================================

---处理人类英雄阵亡：优先消耗复活徽记原地复活，其次进入可救援墓碑态
---@return string "token_revived"|"downed"|"dead"
function Coop.onHeroDowned(pid, hero, reviveTokens, humanPids)
    if pid == nil or hero == nil then
        return "dead"
    end
    local hx, hy = Bridge.Unit.getXY(hero)
    hx, hy = hx or 0, hy or 0

    -- A) 复活徽记自动原地复活
    if type(reviveTokens) == "table" and (reviveTokens[pid] or 0) > 0 then
        reviveTokens[pid] = reviveTokens[pid] - 1
        if Bridge.Unit.reviveHero then
            Bridge.Unit.reviveHero(hero, hx, hy, true)
        end
        SpireSkills.syncHeroBaseStats(hero)
        local mh = Bridge.Unit.getMaxHp(hero) or 600
        Bridge.Unit.setHp(hero, math.max(1, math.floor(mh * 0.65)))
        SpireSkills.addShield(hero, math.floor(mh * 0.30), 2.5)
        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
            Bridge.Effect.timed(RESCUE_FX, hx, hy, 1.2, 1.3, { core = true })
        end
        playSfx(RESCUE_SFX, hx, hy)
        if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
            Bridge.Player.broadcast(string.format("|cff4ade80【复活徽记生效！】|r玩家 %d 原地满血重燃（剩余徽记：%d）", pid + 1, reviveTokens[pid]), 4.5)
        end
        return "token_revived"
    end

    -- B) 若场上还有至少 1 名存活人类队友且未超本房救援上限，化作灵魂墓碑等待队友拉起
    local hasAliveMate = false
    for i = 1, #(humanPids or {}) do
        local mpid = humanPids[i]
        if mpid ~= pid then
            local mh = Entity.getHero(mpid)
            if mh and Bridge.Unit.isAlive(mh) then
                hasAliveMate = true
                break
            end
        end
    end
    local maxRescues = (Balance.coop and Balance.coop.maxRescuesPerRoom) or 2
    if not hasAliveMate or _rescuesInRoom >= maxRescues then
        return "dead"
    end

    if _downed[pid] ~= nil then
        destroyDownedVisuals(_downed[pid])
    end

    local fx = nil
    if Bridge.Effect and type(Bridge.Effect.create) == "function" then
        fx = Bridge.Effect.create(TOMBSTONE_FX, hx, hy, { scale = 1.2, core = true })
    end
    local labelTag = nil
    if Bridge.Effect and type(Bridge.Effect.staticLabel) == "function" then
        labelTag = Bridge.Effect.staticLabel(string.format("|cffff6666[P%d 灵魂墓碑]|r\n|cff99ffaa靠近 2.5s 拉起|r", pid + 1), hx - 90, hy + 40, { size = 0.019, z = 110 })
    end
    _downed[pid] = {
        pid = pid,
        unit = hero,
        x = hx,
        y = hy,
        progress = 0,
        fx = fx,
        labelTag = labelTag,
    }
    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
        Bridge.Player.broadcast(string.format("|cffff7777【队友倒地！】|r玩家 %d 化作灵魂墓碑，快靠近光柱停留 2.5 秒拉起队友！", pid + 1), 5.0)
    end
    return "downed"
end

---每帧驱动队友救援读条
function Coop.tickRescue(dt, humanPids)
    local radius = (Balance.coop and Balance.coop.rescueRadius) or 240
    local duration = (Balance.coop and Balance.coop.rescueDuration) or 2.5
    local list = humanPids or {}

    for i = 1, #list do
        local pid = list[i]
        local rec = _downed[pid]
        if rec ~= nil then
            local helpers = 0
            local nearestPid = nil
            local nearestDist = 1e12
            for j = 1, #list do
                local otherPid = list[j]
                if otherPid ~= pid then
                    local oh = Entity.getHero(otherPid)
                    if oh and Bridge.Unit.isAlive(oh) then
                        local ox, oy = Bridge.Unit.getXY(oh)
                        local d = dist(rec.x, rec.y, ox, oy)
                        if d <= radius then
                            helpers = helpers + 1
                            if d < nearestDist then
                                nearestDist = d
                                nearestPid = otherPid
                            end
                        end
                    end
                end
            end

            if helpers > 0 then
                local speedMult = helpers >= 2 and 1.5 or 1.0
                rec.progress = rec.progress + dt * speedMult
                if rec.progress >= duration then
                    _downed[pid] = nil
                    _rescuesInRoom = _rescuesInRoom + 1
                    destroyDownedVisuals(rec)

                    local hero = rec.unit
                    if hero ~= nil then
                        if Bridge.Unit.reviveHero then
                            Bridge.Unit.reviveHero(hero, rec.x, rec.y, true)
                        end
                        SpireSkills.syncHeroBaseStats(hero)
                        local mh = Bridge.Unit.getMaxHp(hero) or 600
                        Bridge.Unit.setHp(hero, math.max(1, math.floor(mh * 0.45)))
                        SpireSkills.addShield(hero, math.floor(mh * 0.25), 2.5)
                    end
                    if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                        Bridge.Effect.timed(RESCUE_FX, rec.x, rec.y, 1.1, 1.25, { core = true })
                    end
                    playSfx(RESCUE_SFX, rec.x, rec.y)

                    if nearestPid ~= nil then
                        Coop.recordRescue(nearestPid)
                        local rescuerHero = Entity.getHero(nearestPid)
                        if rescuerHero and Bridge.Unit.isAlive(rescuerHero) then
                            BuffManager.apply(rescuerHero, {
                                key = "coop_rescue_haste",
                                duration = 3.0,
                                onAttach = function()
                                    AttrManager.setSource(nearestPid, "coop_rescue_haste", { spd = 45, dmgPct = 12 })
                                    SpireSkills.syncHeroBaseStats(rescuerHero)
                                end,
                                onDetach = function()
                                    AttrManager.removeSource(nearestPid, "coop_rescue_haste")
                                    if Bridge.Unit.isAlive(rescuerHero) then
                                        SpireSkills.syncHeroBaseStats(rescuerHero)
                                    end
                                end,
                            })
                        end
                    end

                    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
                        Bridge.Player.broadcast(string.format("|cff4ade80【救援成功！】|r玩家 %d 拉起了玩家 %d！", (nearestPid or 0) + 1, pid + 1), 4.0)
                    end
                    EventBus.emit("ON_COOP_RESCUE", { pid = pid, rescuerPid = nearestPid, x = rec.x, y = rec.y })
                end
            else
                rec.progress = math.max(0, rec.progress - dt * 0.25)
            end
        end
    end
end

function Coop.hasDowned(pid)
    return _downed[pid] ~= nil
end

function Coop.getRescuesInRoom()
    return _rescuesInRoom
end

function Coop.getDownedList(humanPids)
    local out = {}
    local dur = (Balance.coop and Balance.coop.rescueDuration) or 2.5
    for i = 1, #(humanPids or {}) do
        local pid = humanPids[i]
        local rec = _downed[pid]
        if rec then
            out[#out + 1] = {
                pid = pid,
                x = rec.x,
                y = rec.y,
                progress = rec.progress,
                pct = math.min(100, math.floor((rec.progress / dur) * 100 + 0.5)),
            }
        end
    end
    return out
end

-- ============================================================================
-- 2. 实时战报统计与 MVP 评选
-- ============================================================================

function Coop.recordDamage(pid, amount, isCrit)
    local st = ensureStat(pid)
    if not st or not amount or amount <= 0 then return end
    st.damage = st.damage + math.floor(amount + 0.5)
    if isCrit then
        st.crits = st.crits + 1
    end
end

function Coop.recordTaken(pid, amount)
    local st = ensureStat(pid)
    if not st or not amount or amount <= 0 then return end
    st.taken = st.taken + math.floor(amount + 0.5)
end

function Coop.recordHeal(pid, amount)
    local st = ensureStat(pid)
    if not st or not amount or amount <= 0 then return end
    st.healed = st.healed + math.floor(amount + 0.5)
end

function Coop.recordKill(pid)
    local st = ensureStat(pid)
    if not st then return end
    st.kills = st.kills + 1
end

function Coop.recordRescue(pid)
    local st = ensureStat(pid)
    if not st then return end
    st.rescues = st.rescues + 1
end

function Coop.getStats(pid)
    return ensureStat(pid)
end

function Coop.getLeaderboard(humanPids)
    local rows = {}
    local elapsed = math.max(1.0, _roomElapsed)
    for i = 1, #(humanPids or {}) do
        local pid = humanPids[i]
        local st = ensureStat(pid)
        local hero = Entity.getHero(pid)
        local alive = hero and Bridge.Unit.isAlive(hero)
        local hpPct = 100
        if hero then
            local mh = math.max(1, Bridge.Unit.getMaxHp(hero) or 1)
            local ch = math.max(0, Bridge.Unit.getHp(hero) or 0)
            hpPct = math.floor((ch / mh) * 100 + 0.5)
        end
        rows[#rows + 1] = {
            pid = pid,
            damage = st.damage,
            dps = math.floor(st.damage / elapsed + 0.5),
            crits = st.crits,
            taken = st.taken,
            healed = st.healed,
            kills = st.kills,
            rescues = st.rescues,
            alive = alive == true,
            downed = _downed[pid] ~= nil,
            hpPct = hpPct,
        }
    end
    table.sort(rows, function(a, b)
        if a.damage ~= b.damage then
            return a.damage > b.damage
        end
        return a.pid < b.pid
    end)
    return rows
end

function Coop.computeMvpSummary(humanPids)
    local rows = Coop.getLeaderboard(humanPids)
    if #rows == 0 then
        return ""
    end
    local dmgTop = rows[1]
    local tankTop, rescueTop = rows[1], rows[1]
    for i = 2, #rows do
        local r = rows[i]
        if r.taken > tankTop.taken then tankTop = r end
        if (r.rescues * 1000 + r.healed) > (rescueTop.rescues * 1000 + rescueTop.healed) then
            rescueTop = r
        end
    end
    local parts = {
        string.format("|cffffd24a[输出MVP] P%d (%d伤)|r", dmgTop.pid + 1, dmgTop.damage),
    }
    if #rows > 1 then
        parts[#parts + 1] = string.format("|cff66ddff[铁壁] P%d (%d承伤)|r", tankTop.pid + 1, tankTop.taken)
        if rescueTop.rescues > 0 or rescueTop.healed > 0 then
            parts[#parts + 1] = string.format("|cff4ade80[救星] P%d (%d救/%d疗)|r", rescueTop.pid + 1, rescueTop.rescues, rescueTop.healed)
        end
    end
    return table.concat(parts, " · ")
end

-- ============================================================================
-- 3. 全队连杀狂热系统（10 / 20 / 35 连斩）
-- ============================================================================

function Coop.onEnemyKilled(killerPid, humanPids)
    if killerPid ~= nil then
        Coop.recordKill(killerPid)
    end
    _streak.count = _streak.count + 1
    _streak.remain = (Balance.coop and Balance.coop.streakDecaySec) or 4.5

    local tiers = (Balance.coop and Balance.coop.streakTiers) or {}
    local hitTierIdx = 0
    local hitTier = nil
    for i = 1, #tiers do
        if _streak.count >= tiers[i].kills then
            hitTierIdx = i
            hitTier = tiers[i]
        end
    end

    if hitTier ~= nil and hitTierIdx > _streak.tierIdx then
        _streak.tierIdx = hitTierIdx
        _streak.remain = math.max(_streak.remain, hitTier.dur or 6.0)
        for i = 1, #(humanPids or {}) do
            local pid = humanPids[i]
            AttrManager.setSource(pid, "spire_streak_fever", {
                spd = hitTier.spd or 30,
                aspd = hitTier.aspd or 15,
                spellAmp = hitTier.spellAmp or 10,
            })
            local h = Entity.getHero(pid)
            if h and Bridge.Unit.isAlive(h) then
                SpireSkills.syncHeroBaseStats(h)
            end
        end
        local leader = Entity.getHero((humanPids or {})[1] or 0)
        local sx, sy = 0, 0
        if leader then
            sx, sy = Bridge.Unit.getXY(leader)
        end
        playSfx(STREAK_SFX, sx, sy)
        if Bridge.Player and type(Bridge.Player.shakeAll) == "function" then
            Bridge.Player.shakeAll(5, 10, 0.20)
        end
        if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
            Bridge.Player.broadcast(string.format("|cffff9933【%s · %d连斩！】|r全队移速+%d · 攻速+%d%% · 技伤+%d%%！",
                hitTier.name, _streak.count, hitTier.spd or 0, hitTier.aspd or 0, hitTier.spellAmp or 0), 3.8)
        end
        EventBus.emit("ON_COOP_STREAK", { count = _streak.count, tier = hitTierIdx, name = hitTier.name })
    end
end

function Coop.tickStreak(dt, humanPids)
    if _streak.count <= 0 then
        return
    end
    _streak.remain = _streak.remain - dt
    if _streak.remain <= 0 then
        _streak = { count = 0, remain = 0, tierIdx = 0 }
        clearStreakBuffs(humanPids)
    end
end

function Coop.getStreak()
    local tiers = (Balance.coop and Balance.coop.streakTiers) or {}
    local tier = _streak.tierIdx > 0 and tiers[_streak.tierIdx] or nil
    return {
        count = _streak.count,
        remain = _streak.remain,
        tierIdx = _streak.tierIdx,
        tierName = tier and tier.name or nil,
    }
end

-- ============================================================================
-- 4. 大厅准备与等待选牌状态
-- ============================================================================

function Coop.setReady(pid, ready)
    if pid ~= nil then
        _readyByPid[pid] = (ready == true)
    end
end

function Coop.isReady(pid)
    return _readyByPid[pid] == true
end

function Coop.getReadyCount(humanPids)
    local ready = 0
    local total = #(humanPids or {})
    for i = 1, total do
        if _readyByPid[humanPids[i]] then
            ready = ready + 1
        end
    end
    return ready, total
end

function Coop.getDraftWaitSummary(humanPids, draftMod)
    local list = humanPids or {}
    if #list <= 1 or not draftMod or type(draftMod.getPending) ~= "function" then
        return nil
    end
    local pendingCount = 0
    for i = 1, #list do
        if draftMod.getPending(list[i]) ~= nil then
            pendingCount = pendingCount + 1
        end
    end
    if pendingCount == 0 then
        return nil
    end
    local doneCount = #list - pendingCount
    return string.format("等待队友选牌 (%d/%d)...", doneCount, #list)
end

return Coop
