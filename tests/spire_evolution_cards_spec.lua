package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")

for _, variant in ipairs({"fusion", "transfer", "owned", "reroll"}) do
    local w = makeWorld({0})
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    local draft = w.load("systems.draft_system")
    local entity = w.load("core.entity")
    local cfg = w.load("config.spire_balance_cfg")
    mode.configureLobby({heroId="H001", aiEnabled=false})
    assert(mode.beginClimb())
    local hero = entity.getHero(0)
    local st = mode.getState()
    if variant == "owned" then assert(mode.fusePassive(0, "H012")) end
    if variant == "reroll" then w.load("core.archive").set(0, "talentRerollLv", 1) end
    w.B.Random.int = w.evolutionRoll(0, "H012", variant == "fusion" or variant == "reroll")
    cfg.heroes.H012.evoPassive.desc = "旧版详情没有标点"
    local choices = mode.triggerEvolutionDraft(0, false)
    local index
    for i, card in ipairs(choices) do
        if card.heroId == "H012" then
            index = i
            if variant == "owned" then
                assert(card.desc:find("已继承 青溟回响") and not card.fusion)
            else
                assert(card.desc:find("技伤 +12%", 1, true) and card.desc:find("回复 5 点法力"))
                assert(not card.desc:find("旧版详情"))
            end
        elseif card.heroId == "H017" then
            assert(card.desc:find("敏捷 +14", 1, true) and card.desc:find("法力 +60", 1, true))
        else
            assert(card.desc:find("%%"), "legacy passive benefits")
        end
        if card.fusion then assert(card.desc:find("保留当前技能"))
        else assert(card.desc:find("替换当前技能") and card.desc:find("保留原被动")) end
    end
    assert(index, variant)
    if variant == "reroll" then
        local nextChoices = assert(draft.reroll(0))
        for _, card in ipairs(nextChoices) do assert(card.heroId ~= "H012") end
        assert(not draft.reroll(0))
        draft.clear(0)
        assert(not draft.pick(0,index))
    else
        assert(draft.pick(0,index))
        assert((entity.getHero(0) == hero) == (variant == "fusion"))
        assert(not draft.pick(0,index), "expired click")
        local copies = 0
        for _, p in ipairs(st.inheritedPassives[0]) do
            if p.heroId == "H012" then copies = copies + 1 end
        end
        assert(copies == 1)
    end
    assert(#w.errors == 0, w.errors[1])
end

-- 新英雄的融合只继承被动，转职才切换四个技能；再次转职只携带进度，不携带灯影与计时器。
for _, id in ipairs({"H013", "H014", "H015", "H016", "H017", "H019", "H020"}) do
    for _, fusion in ipairs({false, true}) do
        local w = makeWorld({0})
        w.load("modules.main").start()
        local mode = w.load("modes.astral_spire")
        local draft = w.load("systems.draft_system")
        local entity = w.load("core.entity")
        local skills = w.load("modules.spire_skills")
        local cfg = w.load("config.spire_balance_cfg").heroes[id]
        mode.configureLobby({heroId = "H001", aiEnabled = false})
        assert(mode.beginClimb())
        local old = entity.getHero(0)
        skills.syncLevelTo(old, 6)
        w.B.Random.int = w.evolutionRoll(0, id, fusion)
        local cards = mode.triggerEvolutionDraft(0, false)
        local index
        for i, card in ipairs(cards) do
            if card.heroId == id then
                assert(card.fusion == fusion and card.desc:find(cfg.evoPassive.card.trigger, 1, true))
                index = i
            end
        end
        assert(index and draft.pick(0, index))
        local hero = entity.getHero(0)
        local state = skills.getState(hero)
        assert(state.flags[cfg.evoPassive.procKey] and not mode.fusePassive(0, id))
        assert((hero == old) == fusion and state.heroId == (fusion and "H001" or id))
        if not fusion then
            local mob = mode.getState().roomEnemies[1]
            mob.x, mob.y, mob.hp, mob.maxHp = hero.x + 100, hero.y, 10000, 10000
            local slot = id == "H013" and "w" or "q"
            assert(skills.cast(hero, slot, {tx = mob.x, ty = mob.y, enemies = {mob}}))
            if id == "H013" then skills.onBasicHit(hero) end
            if id == "H015" then hero.hp = 100; skills.tick(0.1) end
            if id == "H017" then assert(state.waveProgress.chimes == 1 and state.familiar) end
            if id == "H016" then w.step(.30); assert(state.waveProgress.embers == 1) end
            if id == "H020" then
                w.step(.20)
                assert(state.waveProgress.dew==1)
                assert(skills.cast(hero,"e",{tx=hero.x+260,ty=hero.y,enemies={}}))
                assert(state.rainMirror)
            end
            local p = state.waveProgress or {}
            local ok, nextHero = mode.evolveHero(0, "H012")
            assert(ok and nextHero == entity.getHero(0))
            local nextState = skills.getState(nextHero)
            assert(nextState.flags[cfg.evoPassive.procKey] and (id == "H019" or nextState.waveProgress ~= p))
            local np = nextState.waveProgress or {}
            assert(np.chimes == p.chimes and not nextState.familiar)
            assert(np.dew == p.dew and not state.rainMirror and not nextState.rainMirror)
            assert(np.roost == p.roost and np.wick == p.wick
                and np.guardCd == p.guardCd and np.embers == p.embers)
            assert(not state.waveJobs and not state.wing and not state.lamp and not state.eroding and not state.starMarks)
            assert(not nextState.lamp and not nextState.wing and not nextState.guardRemain)
        end
        assert(#w.errors == 0, w.errors[1])
    end
end
print("PASS  evolution benefits, legacy, transfer, fusion, inherited, reroll and expired click")
