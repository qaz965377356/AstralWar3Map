-- 《碎渊高塔 / Astral Spire》全 1~25 层数值曲线、装备权重、防秒杀与 AI 占比仿真门禁（AS8）
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path

local Balance = require "config.spire_balance_cfg"
local Content = require "config.spire_content_cfg"

local function assertRange(val, lo, hi, label)
    assert(val >= lo and val <= hi,
        string.format("%s out of range: %.3f (expected [%.3f, %.3f])", label, val, lo, hi))
end

---计算合理成长主角在指定层数时的模拟面板（含/不含装备，校验 AS6 装备低权重）
local function simulateHeroBuild(heroId, floor, withEquip)
    local hcfg = Balance.heroes[heroId]
    local lv = math.min(15, floor + (floor >= 5 and 1 or 0))
    local lvGain = lv - 1
    local b, p = hcfg.base, hcfg.perLevel

    local hp = b.hp + p.hp * lvGain
    local dmg = b.dmg + p.dmg * lvGain
    local armor = b.armor + p.armor * lvGain
    local physRes = (b.physRes or 18) + (p.physRes or 18.0) * lvGain
    local primary = b[hcfg.primary] + p[hcfg.primary] * lvGain
    local spellAmp = 0
    local dmgPct = 0
    local crit = 8
    local cdr = 0
    local aspd = 0

    -- 合理遗物与羁绊进度（1F=0件 -> 5F=3件(2羁绊) -> 10F=6件(4羁绊) -> 15F=9件(6羁绊)）
    local relicCount = math.min(10, math.floor(floor * 0.62))
    dmg = dmg + relicCount * 15
    hp = hp + relicCount * 110
    spellAmp = spellAmp + relicCount * 10
    dmgPct = dmgPct + relicCount * 4
    crit = crit + relicCount * 3
    cdr = cdr + relicCount * 2.2
    if relicCount >= 2 then spellAmp = spellAmp + 14; dmgPct = dmgPct + 8 end
    if relicCount >= 5 then spellAmp = spellAmp + 18; dmgPct = dmgPct + 12; crit = crit + 10 end
    if relicCount >= 8 then spellAmp = spellAmp + 22; dmgPct = dmgPct + 14; crit = crit + 12 end

    -- 合理祝福进度（约每 2 层拿 1 张祝福，后期含 1 张专属觉醒）
    local blessCount = math.floor(floor / 2)
    dmgPct = dmgPct + blessCount * 7
    spellAmp = spellAmp + blessCount * 9
    hp = hp + blessCount * 85
    armor = armor + blessCount * 1.1

    -- 4 格低权重基础装备
    if withEquip then
        local tier = 1
        if floor >= 12 then tier = 5
        elseif floor >= 8 then tier = 4
        elseif floor >= 5 then tier = 3
        elseif floor >= 2 then tier = 2 end

        local w = Balance.equipSlotStats.weapon[tier]
        local a = Balance.equipSlotStats.armor[tier]
        local t = Balance.equipSlotStats.trinket[tier]
        local bt = Balance.equipSlotStats.boots[tier]
        dmg = dmg + (w.dmg or 0)
        primary = primary + (w.primary or 0) + (t.primary or 0)
        hp = hp + (a.hp or 0)
        armor = armor + (a.armor or 0)
        physRes = physRes + (a.physRes or 0)
        spellAmp = spellAmp + (t.spellAmp or 0)
        crit = crit + (t.crit or 0)
        aspd = aspd + (bt.aspd or 0)
        cdr = cdr + (bt.cdr or 0)
    end

    -- 属性硬上限裁剪
    crit = math.min(Balance.attrCaps.crit, crit)
    cdr = math.min(Balance.attrCaps.cdr, cdr)

    -- 技能等级（按 1F..15F 正常渐进解锁加点）
    local qLv = math.min(5, 1 + math.floor(floor / 3))
    local wLv = lv >= 2 and math.min(5, 1 + math.floor(math.max(0, floor - 2) / 3)) or 0
    local rLv = lv >= 6 and math.min(3, 1 + math.floor(math.max(0, floor - 5) / 4)) or 0

    local qMult = Balance.skillProgression.basicMultipliers[qLv]
    local wMult = wLv > 0 and Balance.skillProgression.basicMultipliers[wLv] or 0
    local rMult = rLv > 0 and Balance.skillProgression.ultMultipliers[rLv] or 0

    local primaryMult = 1.0 + primary / Balance.combat.primaryDivisor
    local ampMult = 1.0 + (spellAmp + dmgPct) / 100.0
    local critExpected = 1.0 + (crit / 100.0) * (Balance.combat.baseCritMult - 1.0)
    local elemExpected = 1.0 + (floor >= 3 and 0.14 or 0.05) -- 元素反应期望增益
    local cdrFactor = 1.0 / (1.0 - cdr / 100.0)

    -- 估算单目标持续 DPS（普攻 + Q/W/R 技能循环）
    local autoDps = dmg * (1.0 + dmgPct / 100.0) * (1.0 + aspd / 100.0) * 0.92 * critExpected
    local qDps = (hcfg.skills.q.baseDmg * qMult * primaryMult * ampMult * critExpected * elemExpected) / (hcfg.skills.q.cd / cdrFactor)
    local wDps = wLv > 0 and ((hcfg.skills.w.baseDmg or 0) * wMult * primaryMult * ampMult * critExpected * elemExpected) / (hcfg.skills.w.cd / cdrFactor) or 0
    local rDps = rLv > 0 and ((hcfg.skills.r.baseDmg or 0) * rMult * primaryMult * ampMult * critExpected * elemExpected) / (hcfg.skills.r.cd / cdrFactor) or 0

    local singleTargetDps = autoDps + qDps + wDps + rDps
    local aoeClearDps = autoDps * 1.15 + (qDps + wDps + rDps) * 2.35 -- 技能群体命中约 2.35 只
    local ehp = hp / Balance.armorMitigation(armor)

    return {
        lv = lv, hp = hp, armor = armor, physRes = physRes, ehp = ehp,
        singleDps = singleTargetDps, aoeDps = aoeClearDps,
        power = math.sqrt(singleTargetDps * ehp),
    }
end

---计算 AI 守护伙伴（霍克 H004）在指定层数的贡献（含同步战备成长）
local function simulateHawkeAI(floor)
    local hcfg = Balance.heroes.H004
    local lv = math.min(15, floor + (floor >= 5 and 1 or 0))
    local lvGain = lv - 1
    local aiGearMult = 1.0 + lvGain * (hcfg.aiScale.floorGrowth or 0.14)
    local hp = (hcfg.base.hp + hcfg.perLevel.hp * lvGain) * hcfg.aiScale.hp * aiGearMult
    local armor = (hcfg.base.armor + hcfg.perLevel.armor * lvGain) * hcfg.aiScale.armor + lvGain * 0.45
    local dmg = (hcfg.base.dmg + hcfg.perLevel.dmg * lvGain) * hcfg.aiScale.dmg * (1.0 + lvGain * 0.08)
    local primary = (hcfg.base.str + hcfg.perLevel.str * lvGain) * 0.80
    local qLv = math.min(5, 1 + math.floor(floor / 3))
    local wLv = lv >= 2 and math.min(5, 1 + math.floor(math.max(0, floor - 2) / 3)) or 0
    local qMult = Balance.skillProgression.basicMultipliers[qLv]
    local wMult = wLv > 0 and Balance.skillProgression.basicMultipliers[wLv] or 0
    local qDps = (hcfg.skills.q.baseDmg * qMult * hcfg.aiScale.dmg * (1 + primary / 65) * aiGearMult) / hcfg.skills.q.cd
    local wDps = wLv > 0 and (hcfg.skills.w.baseDmg * wMult * hcfg.aiScale.dmg * (1 + primary / 65) * aiGearMult) / hcfg.skills.w.cd or 0
    local singleDps = dmg * 0.9 + qDps + wDps
    local aoeDps = singleDps * 1.75
    -- 霍克 E 威慑破甲 + R 战吼提供等效全队增伤
    local teamAmp = lv >= 4 and 1.18 or 1.0
    return { hp = hp, armor = armor, ehp = hp / Balance.armorMitigation(armor), singleDps = singleDps, aoeDps = aoeDps, teamAmp = teamAmp }
end

-- ============================================================================
-- 1. 校验 1F ~ 15F 清房 TTK、Boss TTK 与防秒杀护栏
-- ============================================================================
print("--- [Balance Audit] 1F ~ 15F Solo + Hawke AI (N1) ---")
for f = 1, 15 do
    local fs = Balance.getFloorStats(f, 1, 1, true)
    local hero = simulateHeroBuild("H008", f, true)
    local ai = simulateHawkeAI(f)
    local mobMit = Balance.armorMitigation(fs.armor)
    local heroMit = Balance.armorMitigation(hero.armor)

    local teamAoeDps = (hero.aoeDps * ai.teamAmp + ai.aoeDps) * mobMit
    local teamSingleDps = (hero.singleDps * ai.teamAmp + ai.singleDps) * mobMit

    if fs.boss then
        local bossMit = Balance.armorMitigation(fs.boss.armor)
        local bossTotalHp = fs.boss.hp * (1.0 + (fs.boss.shieldHpPct or 0)) + fs.mobHp * fs.count * 0.4
        local bossDps = (hero.singleDps * ai.teamAmp + ai.singleDps) * bossMit
        local bossTtk = bossTotalHp / bossDps
        local bossHitPct = (fs.boss.atk * heroMit) / hero.hp
        local bossShockPct = (fs.boss.atk * fs.boss.shockMult * heroMit) / hero.hp

        print(string.format("  %2dF BOSS %-20s | BossHP=%6d | TTK=%5.1fs | Hit=%.1f%% | Shock=%.1f%%",
            f, fs.boss.name, bossTotalHp, bossTtk, bossHitPct * 100, bossShockPct * 100))

        assertRange(bossTtk, 35.0, 115.0, f .. "F boss TTK")
        assertRange(bossHitPct, 0.06, 0.22, f .. "F boss basic hit % of Hero HP (防秒杀)")
        assertRange(bossShockPct, 0.14, 0.48, f .. "F boss shock hit % of Hero HP (可躲重击不秒杀)")
    else
        local roomTotalHp = fs.mobHp * fs.count
        local clearTtk = roomTotalHp / teamAoeDps
        local mobHitPct = (fs.mobAtk * heroMit) / hero.hp

        print(string.format("  %2dF ROOM (x%2d) | MobHP=%5d | ClearTTK=%4.1fs | MobHit=%.1f%% | HeroEHP=%5.0f",
            f, fs.count, fs.mobHp, clearTtk, mobHitPct * 100, hero.ehp))

        assertRange(clearTtk, 16.0, 52.0, f .. "F room clear TTK")
        assertRange(mobHitPct, 0.03, 0.14, f .. "F mob hit % of Hero HP (防秒杀)")
    end
end

-- ============================================================================
-- 2. 校验 4 格装备低权重占比（5F / 10F / 15F 均须严格落在 18% ~ 33%）
-- ============================================================================
print("--- [Balance Audit] Equipment Weight Share (Target: 18% ~ 33%) ---")
for _, f in ipairs({ 5, 10, 15 }) do
    local withEq = simulateHeroBuild("H008", f, true)
    local noEq = simulateHeroBuild("H008", f, false)
    local equipShare = (withEq.power - noEq.power) / withEq.power
    print(string.format("  %2dF Equip Power Share = %.1f%% (with=%.1f, without=%.1f)",
        f, equipShare * 100, withEq.power, noEq.power))
    assertRange(equipShare, 0.18, 0.33, f .. "F equipment weight share")
end

-- ============================================================================
-- 3. 校验 AI 霍克定位：合格前排但绝不超模不死 + 温和输出不抢主角风头
-- ============================================================================
for _, f in ipairs({ 1, 5, 10, 15 }) do
    local hero = simulateHeroBuild("H007", f, true) -- 游侠主角配霍克坦克
    local ai = simulateHawkeAI(f)
    local aiDpsShare = ai.singleDps / (hero.singleDps + ai.singleDps)
    assertRange(ai.ehp / hero.ehp, 0.75, 1.55, f .. "F Hawke AI EHP/Hero EHP (扎实但可被击倒)")
    assertRange(aiDpsShare, 0.05, 0.35, f .. "F Hawke AI DPS share (辅助不抢风头)")
end

-- ============================================================================
-- 4. 校验孤狼/联机缩放与 16F ~ 25F 无尽层单调平滑增长
-- ============================================================================
local soloNoAI = Balance.getFloorStats(10, 1, 1, false)
local soloWithAI = Balance.getFloorStats(10, 1, 1, true)
local p2 = Balance.getFloorStats(10, 1, 2, false)
local p4 = Balance.getFloorStats(10, 1, 4, false)
assert(soloNoAI.mobHp < soloWithAI.mobHp, "lone wolf HP < solo+AI")
assert(soloWithAI.mobHp < p2.mobHp and p2.mobHp < p4.mobHp, "multiplayer HP scales up monotonically")
assert(p4.count <= 32, "4-player mob count capped at 32 to avoid lag")

local prevHp = Balance.getFloorStats(15, 1, 1, true).mobHp
for f = 16, 25 do
    local st = Balance.getFloorStats(f, 1, 1, true)
    assert(st.isEndless == true, f .. "F should be marked endless")
    assert(st.mobHp > prevHp and st.mobHp < 1e9, f .. "F endless HP grows cleanly without overflow")
    assert(st.count <= 32, f .. "F endless mob count capped")
    prevHp = st.mobHp
end

-- 校验内容库完备性（35 遗物覆盖 5 羁绊）
assert(#Content.relics == 35, "expected 35 relics, got " .. tostring(#Content.relics))

-- ============================================================================
-- 5. 校验 1F ~ 15F 物抗直减实战生存护栏（禁用原版护甲后绝不 10 秒秒杀）
-- ============================================================================
print("--- [Balance Audit] 1F ~ 15F Flat PhysRes Survival (N1) ---")
for f = 1, 15 do
    local fs = Balance.getFloorStats(f, 1, 1, true)
    local hero = simulateHeroBuild("H008", f, f >= 2)
    if fs.boss then
        local bossHit = math.max(1, fs.boss.atk - hero.physRes)
        local bossHitPct = bossHit / hero.hp
        assertRange(bossHitPct, 0.020, 0.18, f .. "F boss flat-physRes hit % of Hero HP")
    else
        local mobHit = math.max(1, fs.mobAtk - hero.physRes)
        local mobHitPct = mobHit / hero.hp
        assertRange(mobHitPct, 0.010, 0.11, f .. "F mob flat-physRes hit % of Hero HP (防开局秒杀)")
    end
end

-- ============================================================================
-- 6. 校验 20 分钟无限刷潮、4 大定时 Boss 与 6 件极简装备 Lv.1~Lv.10 MAX 曲线
-- ============================================================================
local prevSurvHp = 0
for sec = 0, 1200, 120 do
    local ss = Balance.getSurvivalStats(sec, 1, 1, true)
    assert(ss.mobHp >= prevSurvHp and ss.mobHp < 1e7, "survival mobHp grows monotonically")
    assert(ss.maxAlive <= Balance.survival.horde.maxAliveCap, "survival maxAlive stays within cap")
    assert(ss.killGold > 0 and ss.killExp > 0, "survival kill gold & exp positive")
    prevSurvHp = ss.mobHp
end

local sched = Balance.survival.bossSchedule
assert(#sched == 4 and sched[4].time == 1200 and sched[4].isFinal == true, "4 scheduled bosses ending at 20m final boss")
for i = 2, #sched do
    assert(sched[i].time > sched[i - 1].time and sched[i].hp > sched[i - 1].hp, "boss schedule strictly escalates")
end

assert(Balance.getNextEvolutionKills(0) == 30 and Balance.getNextEvolutionKills(1) == 120, "evolution thresholds 30, 120...")
assert(#Balance.simpleEquipOrder == 6, "6 simple equips defined")
for _, slot in ipairs(Balance.simpleEquipOrder) do
    local c0 = Balance.getSimpleEquipCost(slot, 0)
    local c9 = Balance.getSimpleEquipCost(slot, 9)
    local c10 = Balance.getSimpleEquipCost(slot, 10)
    assert(c0 > 0 and c9 > c0 and c10 == nil, slot .. " equip cost curve valid & caps at Lv.10")
    local st1 = Balance.getSimpleEquipStats(slot, 1, "str")
    local st10 = Balance.getSimpleEquipStats(slot, 10, "str")
    local hasGain = false
    for k, v in pairs(st10) do
        if v > (st1[k] or 0) then hasGain = true end
    end
    assert(hasGain, slot .. " Lv.10 MAX stats exceed Lv.1")
end

print("PASS  spire_balance_spec: 1-25F + 20m survival + 6-equip MAX curves passed!")
