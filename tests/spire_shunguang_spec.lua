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
    assert(hero.anim == "spell throw")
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
    w.step(.19)
    assert(hero.anim == "spell channel")
    w.step(.01)
    assert(hero.anim == "spell slam")
    w.step(.60)
    assert(hero.flySpeed > 400 and hero.anim == "spell slam")
    w.step(.35)
    assert(hero.flyHeight == 0 and hero.anim == "spell slam")
    assert(not st.swordFields.r)
end

do
    local w, api, hero, st, enemy, cast = arena()
    cast("r")
    w.step(.52)
    cast("q")
    assert(hero.flyHeight == 0 and st.swordFields.r, "new pose lands, field survives")
    w.step(.65)
    assert(hero.anim == "attack slam", "late R must not override the new animation")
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
-- 通过正式的技能事件、世界转发和导演观察音画，不在测试中自行判定连携。
local function feedback()
    local w, api, hero, st, enemy, cast = arena()
    local events, steps, sounds = {}, {}, {}
    w.B.PlaySoundAt = function(path,x,y) sounds[#sounds+1] = {path=path,x=x,y=y} end
    local bus = w.load("core.event_bus")
    bus.on("ON_SPELL_CAST", function(e) events[#events+1] = e end)
    bus.on("ON_SWORD_FIELD_STEP", function(e) steps[#steps+1] = e end)
    w.load("modules.spire_world").init()
    return w, api, hero, st, enemy, cast, events, steps, sounds
end

local function count(list, suffix)
    local total = 0
    for _, item in ipairs(list) do
        if item.path:sub(-#suffix) == suffix then total = total + 1 end
    end
    return total
end

for _, reason in ipairs({"pack","empty","other","expired","player"}) do
    local w, api, hero, st, a, cast, events, steps, sounds = feedback()
    local b = w.B.Unit.create(12,"nfoo",235,0)
    w.B.Unit.setMaxHp(b,100000,true)
    a.x = 177
    cast("q",reason == "pack" and {b,a,a} or {a})
    assert(st.swordForce == 2)
    if reason == "expired" then api.tick(4) end
    if reason == "player" then
        local other = w.B.Unit.create(1,"H012",0,0,0)
        local state = api.registerUnit(other,{heroId="H012",pid=1})
        state.skills.w = 1
        assert(api.cast(other,"w",{tx=200,ty=0,enemies={a}}))
        assert(state.swordForce == 2 and st.swordForce == 2)
    else
        cast("w", reason == "empty" and {} or reason == "other" and {b} or {b,a,a})
    end
    local expected = reason == "pack" and 1 or 0
    assert(count(sounds,"H012_Q.wav") == 1 and count(sounds,"H012_W.wav") == 1, "distinct Q and W starts")
    assert(count(sounds,"EchoChime.wav") == expected, reason)
    assert(count(w.B.Effect._timed,"EchoFlash.mdx") == expected, reason)
    local labels = 0
    for _, tag in ipairs(w.B.Effect._floats) do
        if tag.txt:find("照影") then
            assert(tag.opt.visibleTo == 0 and tag.x == a.x and tag.txt:find("×2"))
            labels = labels + 1
        end
    end
    assert(labels == expected)
    if expected == 1 then
        assert(sounds[3].x == a.x and sounds[3].y == a.y)
        assert(st.swordForce == 6 and st.shield == math.floor(hero.maxHp*.12))
        local mana = st.mana
        cast("e",{a,b})
        assert(events[3].fullSwordForce and st.swordForce == 0 and st.mana == mana-36+25)
        assert(count(w.B.Effect._timed,"SixfoldSeal.mdx") == 1)
        w.step(.44)
        assert(#steps == 0)
        w.step(.01)
        assert(#steps == 1 and steps[1].hits == 2 and steps[1].final)
        assert(count(sounds,"MetalHeavyChopFlesh1.wav") == 1)
    end
    assert(#w.errors == 0,w.errors[1])
end

for _, reason in ipairs({"empty","death","swap","end","overwrite","both","blocked"}) do
    local w, api, hero, st, enemy, cast, events, steps, sounds = feedback()
    local slot = reason == "empty" and "e" or "r"
    cast(slot)
    if slot == "e" then
        assert(events[1].fullSwordForce == false and count(w.B.Effect._timed,"SixfoldSeal.mdx") == 0)
        enemy.x = 1500
    end
    w.step(.24)
    if reason == "death" then hero.hp = 0
    elseif reason == "swap" then api.unregisterUnit(hero)
    elseif reason == "end" then w.load("core.match_state").finish("defeat")
    elseif reason == "overwrite" then st.cooldowns.r = 0; cast("r")
    elseif reason == "both" then cast("e")
    elseif reason == "blocked" then w.load("core.damage_pipeline").fire = function() return 0 end end
    w.step(1.5)
    local expected = (reason == "overwrite" or reason == "both") and 1 or 0
    assert(count(sounds,"WarStompBirth1.wav") == expected, reason)
    assert(count(sounds,"MetalHeavySliceMetal1.wav") == expected, reason)
    assert(count(sounds,"MetalHeavyChopFlesh1.wav") == (reason == "both" and 1 or 0))
    if reason == "empty" or reason == "blocked" then assert(steps[1].hits == 0)
    elseif expected == 0 then assert(#steps == 0) end
    assert(#w.errors == 0,w.errors[1])
end
print("PASS  H012 force, combo feedback, native gates, multi-hit timing, cancellation, AI")
