-- H019 苍穹圣剑·瑟蕾娅：冷启动可选、星痕机制配置、觉醒、战绩存档与专属资源闭合。
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local cfg = require "config.spire_balance_cfg"
local content = require "config.spire_content_cfg"
local hero = assert(cfg.heroes.H019, "H019 registered")

assert(hero.name == "苍穹圣剑·瑟蕾娅" and hero.model == "Serea")
assert(hero.primary == "int" and hero.combatStyle == "ranged" and not hero.requiresClears)
assert(cfg.heroOrder[16] == "H019" and cfg.isSelectableHero("H019"))
assert(hero.combo.opener == "q" and hero.combo.finisher == "e" and hero.combo.name == "星落")
local expected = { q = "A105", w = "A106", e = "A107", r = "A108" }
for slot, id in pairs(expected) do
    local s = hero.skills[slot]
    assert(s and s.id == id and s.element == "light" and s.animation, "H019 " .. slot .. " native id")
end
assert(hero.skills.q.aim == "lane" and hero.skills.q.baseDmg == 72 and hero.skills.q.markDur == 6)
assert(hero.skills.w.aim == "dash" and hero.skills.w.halfWidth == 95)
assert(hero.skills.e.markBonus == .25 and hero.skills.r.markBonus == .10)
assert(hero.evoPassive.procKey == "evo_star" and hero.evoPassive.stats.int == 16 and hero.evoPassive.stats.mp == 60)
assert(cfg.survival.awakenings.H019.flag == "sky_verdict")
assert(require("config.meta_cfg").schema.wins.maxLen == 34, "seventeen two-digit win counters fit in archive")

local cards = {}
for _, card in ipairs(content.blessings) do
    if card.hero == "H019" then cards[card.flag] = card end
end
assert(cards.sky_singularity and cards.sky_singularity.id == "b_h019_e")
assert(cards.sky_verdict and cards.sky_verdict.id == "b_h019_r")
assert(cards.sky_singularity.desc:find("25%", 1, true) and cards.sky_singularity.desc:find("40%", 1, true))
assert(cards.sky_verdict.desc:find("10%", 1, true) and cards.sky_verdict.desc:find("20%", 1, true))

local files = {
    "map/resource/wave/models/Serea.mdx",
    "map/resource/wave/models/Serea_Portrait.mdx",
    "map/resource/common/icons/BTNH019Hero.blp",
    "map/resource/ReplaceableTextures/CommandButtonsDisabled/DISBTNH019Hero.blp",
    "map/resource/common/icons/PASBTNH019.blp",
    "map/resource/ReplaceableTextures/CommandButtonsDisabled/DISPASBTNH019.blp",
    "map/resource/SkillAudio/H019_Q.wav",
    "map/resource/SkillAudio/H019_W.wav",
    "map/resource/SkillAudio/H019_E.wav",
    "map/resource/SkillAudio/H019_R.wav",
    "map/resource/SkillAudio/H019_Return.wav",
    "map/resource/SkillAudio/H019_Nova.wav",
    "map/resource/SkillAudio/H019_Judgement.wav",
}
for _, name in ipairs({ "Q", "W", "E", "R" }) do
    files[#files + 1] = "map/resource/common/icons/BTNH019" .. name .. ".blp"
    files[#files + 1] = "map/resource/ReplaceableTextures/CommandButtonsDisabled/DISBTNH019" .. name .. ".blp"
end
for _, name in ipairs({ "Lance", "Return", "WingCut", "Omen", "Nova", "Judgement" }) do
    files[#files + 1] = "map/resource/wave/vfx/H019_" .. name .. ".mdx"
end
for _, path in ipairs(files) do
    local f = assert(io.open(path, "rb"), "missing H019 resource " .. path)
    assert(#f:read(4) == 4, path)
    f:close()
end

-- 首局即可选择；开始后天赋、四键与旅伴候选都包含新英雄。
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    local entity = w.load("core.entity")
    local skills = w.load("modules.spire_skills")
    local partner = w.load("modules.spire_ai_partner")
    assert(mode.configureLobby({ heroId = "H019", aiEnabled = false }))
    assert(mode.beginClimb())
    local unit = entity.getHero(0)
    assert(unit and unit.id == "H019")
    local st = skills.getState(unit)
    assert(st and st.heroId == "H019" and st.flags.evo_star)
    skills.syncLevelTo(unit, 10)
    assert(st.skills.q == 1 and st.skills.w >= 1 and st.skills.e >= 1 and st.skills.r >= 1)
    assert(cfg.getPartnerHeroId("H019", "H001") == "H019", "H019 is an available AI partner")
    assert(partner.registerDangerZone and #w.errors == 0, w.errors[1])
end

-- 首次进化前可确认 H019 会出现在候选卡中，转职后旧星痕与延迟技能均被旧状态带走。
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    local draft = w.load("systems.draft_system")
    local entity = w.load("core.entity")
    local skills = w.load("modules.spire_skills")
    local state = mode.getState()
    mode.configureLobby({ heroId = "H001", aiEnabled = false })
    assert(mode.beginClimb())
    local old = entity.getHero(0)
    skills.syncLevelTo(old, 6)
    w.B.Random.int = w.evolutionRoll(0, "H019", false)
    local index
    for i, card in ipairs(mode.triggerEvolutionDraft(0, false)) do
        if card.heroId == "H019" then
            index = i
            assert(not card.fusion and card.desc:find(hero.evoPassive.card.trigger, 1, true))
            assert(card.desc:find("替换当前技能", 1, true) and card.desc:find("保留原被动", 1, true))
        end
    end
    assert(index and draft.pick(0, index))
    local unit = entity.getHero(0)
    local st = skills.getState(unit)
    assert(unit.id == "H019" and st.heroId == "H019" and st.flags.evo_star)
    local mob = state.roomEnemies[1]
    mob.x, mob.y, mob.hp, mob.maxHp = unit.x + 120, unit.y, 10000, 10000
    assert(skills.cast(unit, "q", { tx = mob.x, ty = mob.y, enemies = { mob } }))
    assert(st.starMarks and st.starMarks[mob].stacks == 1 and st.waveJobs)
    local ok, evolved = mode.evolveHero(0, "H012")
    assert(ok and evolved == entity.getHero(0))
    assert(not st.starMarks and not st.waveJobs, "leaving H019 clears marks and return timers")
    assert(#w.errors == 0, w.errors[1])
    draft.clear(0)
end

-- 放弃转职会点亮本命觉醒【天裁】；HUD 同步有效星痕层数。
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    local entity = w.load("core.entity")
    local skills = w.load("modules.spire_skills")
    mode.configureLobby({ heroId = "H019", aiEnabled = false })
    assert(mode.beginClimb())
    local unit = entity.getHero(0)
    skills.syncLevelTo(unit, 10)
    assert(mode.skipEvolution(0))
    assert(skills.hasFlag(unit, "sky_verdict"))
    local spec = entity.getHeroSpec(0, "wave")
    assert(spec.starR == 20 and spec.starE == 25 and spec.starMarks == 0)
    local mob = mode.getState().roomEnemies[1]
    mob.x, mob.y, mob.hp, mob.maxHp = unit.x + 200, unit.y, 10000, 10000
    assert(skills.cast(unit, "q", { tx = mob.x, ty = mob.y, enemies = { mob } }))
    w.step(.4)
    local after = entity.getHeroSpec(0, "wave")
    assert(after.starMarks == 2, "HUD reflects two stacks after the returning lance")
    assert(#w.errors == 0, w.errors[1])
end

-- 第 16 位英雄战绩写入第 31~32 位并跨读档保留。
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    local archive = w.load("core.archive")
    local journal = w.load("modules.spire_journal")
    mode.configureLobby({ heroId = "H019", aiEnabled = false })
    assert(mode.beginClimb())
    local state = mode.getState()
    state.heroChoices[0] = "H019"
    journal.settle(state, 0, true)
    local rec = archive.getAll(0)
    assert(rec.wins:sub(31, 32) == "01" and #rec.wins == 34 and rec.wins:sub(33, 34) == "00")
    assert(table.concat(journal.pages(rec), " "):find("瑟蕾娅 1", 1, true))
    assert(archive.save(0))
    archive.loadAll()
    assert(archive.get(0, "wins"):sub(31, 32) == "01")
    assert(#w.errors == 0, w.errors[1])
end

print("PASS  H019 model, icons, VFX/audio closure, first-run lobby, evolution, awakening and archive slot")
