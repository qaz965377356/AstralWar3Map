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
    -- H012 排在英雄表末尾，首抽决定融合，其后抽近战和远程。
    local rolls = 0
    w.B.Random.int = function(lo, hi)
        rolls = rolls + 1
        if rolls == 1 and variant == "transfer" then return lo end
        return hi
    end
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
print("PASS  evolution benefits, legacy, transfer, fusion, inherited, reroll and expired click")
