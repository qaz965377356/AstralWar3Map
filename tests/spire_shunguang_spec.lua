package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local function arena(ai)
    local w = makeWorld({0})
    local U = w.B.Unit
    U.setAlternate = function(u, enabled) u.alternate = enabled end
    local api = w.load("modules.spire_skills")
    local hero = U.create(0, "H012", 0, 0, 0)
    local st = api.registerUnit(hero, {heroId="H012",pid=0,isAI=ai})
    local enemy = U.create(12, "nfoo", 200, 0)
    U.setMaxHp(enemy, 100000, true)
    local function cast(slot, pool)
        local ok, result = api.cast(hero, slot, {tx=200,ty=0,enemies=pool or {enemy, enemy}, allies={hero}})
        assert(ok, tostring(result))
        return result
    end
    assert(not api.cast(hero, "w", {}))
    st.skills.w, st.skills.e, st.skills.r = 1, 1, 3
    return w, api, hero, st, enemy, cast
end

do
    local w, api, hero, st, enemy, cast = arena()
    assert(cast("q",{}).targetsHit == 0 and st.swordForce == 0)
    assert(not api.cast(hero, "q", {}) and st.swordForce == 0)
    st.cooldowns.q = 0
    api.setFlag(hero,"sg_glint")
    api.setFlag(hero,"sg_mirror")
    api.setFlag(hero,"sg_return")
    assert(cast("q").targetsHit == 1 and st.swordForce == 3)
    assert(cast("w").combo and hero.x == 200 and hero.alternate)
    assert(st.swordForce == 6 and st.shield == math.floor(hero.maxHp*.22))
    local mana = st.mana
    cast("e")
    assert(hero.anim == "spell slam")
    assert(st.mana == mana - 36 + 25 and st.swordForce == 2 and not hero.alternate)
    local hp = enemy.hp
    w.step(.44)
    assert(enemy.hp == hp)
    w.step(.01)
    assert(enemy.hp < hp and st.swordFields.e == nil)
    local resonance = w.load("modules.spire_resonance")
    api.setFlag(hero, "evo_qingming")
    mana = st.mana
    resonance.cast(resonance.create(), {unit=hero, slot="q"})
    assert(st.mana == mana + 5)
end

do
    local w, api, hero, st, enemy, cast = arena()
    cast("r")
    w.step(.74)
    assert(hero.anim == "spell channel")
    w.step(.01)
    assert(hero.anim == "spell slam")
    w.step(.40)
    assert(hero.flyHeight == 0 and hero.anim == "spell slam")
    assert(not st.swordFields.r)
end

do
    local w, api, hero, st, enemy, cast = arena()
    cast("r")
    w.step(.52)
    cast("q")
    w.step(.65)
    assert(hero.anim == "attack", "late R must not override the new animation")
    assert(hero.flyHeight == 0 and not st.swordFields.r)
end

-- One model drives the entire volley. A rejected recast must not double it.
for _,entry in ipairs({{"e","SpiralRain",1.12},{"r","MirrorVerdict",1.92}}) do
    local w, api, hero, st, enemy, cast = arena()
    local slot, model, lifetime = table.unpack(entry)
    local director = w.load("modules.spire_vfx_director")
    local fx = w.B.Effect
    fx.getTerrainZ = function(x,y) return x * .25 end
    director.playHeroSkill("H012", slot, 200, 0, {caster=hero,fromX=0,fromY=0})
    local count = 0
    for _,item in ipairs(fx._timed) do
        if item.path == [[shunguang\models\]] .. model .. ".mdx" then
            assert(item.dur >= lifetime and item.scale.z == 50)
            assert(item.scale.scale == 1 and not item.scale.scaleX and not item.scale.scaleY,
                "blade proportions must come from the MDX, not a stretched cast")
            count = count + 1
        end
    end
    assert(count == 1)
    cast(slot)
    local before = #fx._timed
    assert(not api.cast(hero, slot, {tx=200,ty=0,enemies={enemy}}))
    assert(#fx._timed == before)
end

for _,reason in ipairs({"finish","death","room","unregister","move"}) do
    local w, api, hero, st, enemy, cast = arena()
    cast("r")
    assert(st.swordForce == 6 and hero.alternate and hero.flyHeight > 0 and api.isBeaming(hero))
    local hp = enemy.hp
    w.step(.54)
    assert(enemy.hp == hp)
    w.step(.01)
    assert(enemy.hp < hp)
    hp = enemy.hp
    if reason == "death" then hero.hp = 0
    elseif reason == "room" then api.clearActiveChannels()
    elseif reason == "unregister" then api.unregisterUnit(hero)
    elseif reason == "move" then enemy.x = 666 end
    w.step(.59)
    assert(enemy.hp == hp)
    w.step(.01)
    assert((enemy.hp < hp) == (reason == "finish"), reason)
    assert(not api.isBeaming(hero) and hero.flyHeight == 0 and not st.swordFields.r)
    assert(#w.errors == 0, w.errors[1])
end

do
    local w, api, hero, st, enemy, cast = arena(true)
    cast("w")
    assert(hero.x == 0 and st.swordForce == 2, "partner cannot blink")
    cast("e")
    cast("r")
    api.onRoomCleared(hero)
    local hp = enemy.hp
    w.step(2)
    assert(enemy.hp == hp and hero.flyHeight == 0 and st.swordForce == 0)
end
print("PASS  H012 force, awakenings, native gates, multi-hit timing, cancellation, AI")
