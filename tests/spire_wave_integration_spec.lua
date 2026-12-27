-- 从开局装配走到伙伴决策和战绩写回。
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")

local function party(id)
    local w = makeWorld({0})
    w.load("modules.main").start()
    local mode, ai = w.load("modes.astral_spire"), w.load("modules.spire_ai_partner")
    mode.configureLobby({pid=0, heroId="H001", aiEnabled=true, aiHeroId=id})
    assert(mode.beginClimb())
    local unit = ai.getUnit()
    local skills = w.load("modules.spire_skills")
    skills.syncLevelTo(unit, 10)
    local enemy = w.B.Unit.create(12,"ugho",unit.x + 200,unit.y)
    enemy.hp, enemy.maxHp = 50000, 50000
    local opts = {leader=w.load("core.entity").getHero(0), enemies={enemy}}
    local function step()
        local action = ai.step(.25,opts).action
        skills.tick(.25)
        assert(#w.errors == 0, w.errors[1])
        return action
    end
    return w,unit,enemy,ai,step
end

do
    local _,u,t,ai,step = party("H013")
    local old = u.x
    ai.registerDangerZone(t.x,t.y,80,.4)
    assert(step() == "cast_q" and u.x == old, "do not leap into the warning")
    assert(step() == "cast_w" and u.x == t.x, "after the danger expires, use the real movement skill")
end

do
    local _,_,t,_,step = party("H014")
    assert(step() == "cast_q" and step() == "cast_w")
    assert(step() == "cast_r" and step() == "attack", "do not waste E at the lamp center")
    t.y = t.y + 165
    assert(step() == "cast_e", "bring the lamp to a moving enemy")
end

do
    local _,u,_,_,step = party("H015")
    assert(step() == "cast_w" and step() == "cast_q")
    u.hp = math.floor(u.maxHp * .33)
    assert(step() == "cast_e", "wind scar follows the poison combo")
    assert(step() == "cast_r")
end

do
    local _,u,t,_,step = party("H015")
    t.x = u.x + 740
    assert(step() == "cast_e", "healthy AI uses the full wind scar reach")
end

do
    local w = makeWorld({0})
    w.load("modules.main").start()
    local archive = w.load("core.archive")
    local journal = w.load("modules.spire_journal")
    local legacy = "010203040506070809"
    archive.set(0, "wins", legacy)
    local state = { fallen={}, changedHero={}, eventsWon=0, heroChoices={}, resonance={[0]={best=0}} }
    for i, id in ipairs({"H013","H014","H015","H016","H017","H018","H019","H020"}) do
        state.heroChoices[0] = id
        for _=1,i do journal.settle(state, 0, true) end
        journal.settle(state, 0, false)
    end
    local rec = archive.getAll(0)
    assert(rec.wins == legacy .. "0102030405060708", "keep legacy slots and append hero 17")
    local pages = table.concat(journal.pages(rec)," ")
    for _, text in ipairs({"17/17","叶瞬光 9","鸦翎 1","弥萝 2","杀生丸 3","琴里 4","铃绡 5","蕾咪 6","瑟蕾娅 7","听澜 8"}) do
        assert(pages:find(text,1,true), text)
    end
    assert(#w.errors == 0, w.errors[1])
end
do
    local _,_,_,_,step = party("H017")
    assert(step() == "cast_q" and step() == "cast_e")
end
do
    local _,_,_,_,step = party("H019")
    assert(step() == "cast_q" and step() == "cast_e", "star lance opens, starfall detonates")
end
print("PASS  wave partner decisions and 9-to-17 hero journal migration")
