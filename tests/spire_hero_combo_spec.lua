package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local cfg = require "config.spire_balance_cfg"

local function arena(id)
    local w = makeWorld({0})
    w.load("core.damage_pipeline").setSpellCritRoller(function() return 1 end)
    local U = w.B.Unit
    local skills = w.load("modules.spire_skills")
    local hero = U.create(0, id, 0, 0, 0)
    local st = skills.registerUnit(hero, {heroId = id, pid = 0})
    st.skills.w, st.skills.e, st.skills.d = 1, 1, 1
    st.mana, st.maxMana = 500, 1000
    hero.hp = math.floor(hero.maxHp * 0.5)
    local function enemy(x, y)
        local u = U.create(12, "nfoo", x, y)
        U.setMaxHp(u, 100000, true)
        return u
    end
    local lampImpact
    w.load("core.event_bus").on("ON_WAVE_STEP", function(event)
        if id == "H020" and event.unit == hero and event.phase == "join" then lampImpact = event end
        if event.unit == hero and (event.slot == "w" or id == "H016" or id == "H018" or (id == "H019" and event.slot == "e")) and event.phase == "impact" then lampImpact = event end
    end, 1)
    local function cast(key, pool, x, y)
        lampImpact = nil
        if id == "H016" and key == "w" and not x then x = 120 end
        local ok, res = skills.cast(hero, key, {tx = x or 220, ty = y or 0, enemies = pool, allies = {hero}})
        assert(ok, id .. " " .. key .. " " .. tostring(res))
        if id == "H016" then
            assert(not res.combo and not lampImpact)
            w.step(cfg.heroes[id].skills[key].step * .05)
            return assert(lampImpact, "Kotori combo requires actual contact")
        end
        if id == "H018" and key == "e" then
            w.step(.40)
            assert(not res.combo and not lampImpact, "blood marks are consumed at contact")
            w.step(.05)
            return assert(lampImpact, "E must settle at 0.45s")
        end
        if id == "H014" and key == "w" then
            assert(not res.combo and not lampImpact, "W waits for actual impact")
            w.step(0.20)
            return assert(lampImpact, "W must settle at 0.20s")
        end
        if id == "H020" and key == "q" then
            assert(not res.combo and not lampImpact, "wait for both swept lanes")
            w.step(.30)
            assert(not lampImpact, "summarize after the full flight")
            w.step(.05)
            return lampImpact or res
        end
        if id == "H019" and key == "e" then
            assert(not res.combo and not lampImpact, "star marks detonate at contact")
            w.step(cfg.heroes.H019.skills.e.step * .05 - .05)
            assert(not lampImpact, "no premature detonation")
            w.step(.05)
            return assert(lampImpact, "E must settle at 0.40s")
        end
        return res
    end
    return w, skills, hero, st, enemy, cast
end

-- 真实施法事件驱动导演，检查挂点、目标过滤和形态分支。
local function watch(w)
    local director = w.load("modules.spire_vfx_director")
    local events = {}
    local function note(path, u, socket, opts)
        local name = path:match("([^\\]+)%.mdx$")
        if not name then return end
        events[name] = events[name] or {}
        table.insert(events[name], {unit=u, socket=socket, opts=opts})
    end
    w.B.Effect.onUnit = function(path, u, socket, _, opts) note(path, u, socket, opts) end
    local create = w.B.Effect.create
    w.B.Effect.create = function(path, x, y, opts)
        note(path, nil, nil, opts)
        return create(path, x, y, opts)
    end
    w.load("core.event_bus").on("ON_SPELL_CAST", function(evt)
        director.playHeroSkill(evt.heroId, evt.slot, evt.tx, evt.ty, evt)
    end, 20)
    return events, function(name)
        for _, fx in ipairs(w.B.Effect._timed) do
            if fx.path:find(name .. ".mdx", 1, true) then return fx end
        end
    end
end

for _, level in ipairs({1,3}) do
    local w, _, hero, st, enemy, cast = arena("H001")
    local seen, find = watch(w)
    st.skills.e, st.skills.w = level, level
    local u = enemy(190,0)
    cast("e", {u})
    assert(seen.BloodAegis[1].unit == hero and not seen.BloodReturn)
    assert((find("BloodNova") ~= nil) == (level == 3))
    cast("w", {u})
    assert(find("Earthfall") and find(level == 3 and "Grasp" or "Rupture"))
    assert(not find(level == 3 and "Rupture" or "Grasp"))
    cast("q", {u})
    assert(find("SunRend") and seen.BloodReturn[1].unit == hero)
    assert(not find("RiftCoda") and not seen.RiftSpark)
end
do
    local w, api, hero, _, enemy, cast = arena("H004")
    local seen, find = watch(w)
    local mob, boss, outside = enemy(180,0), enemy(200,0), enemy(421,0)
    w.load("core.entity").register(boss, {tags = {boss = true}})
    cast("e", {mob, boss, outside})
    assert(#seen.Fracture == 2 and find("AegisRend") and find("SunShatter") and not find("AegisSeal"))
    cast("q", {mob, boss})
    assert(seen.Glint[1].socket == "weapon" and find("BashAegisSeal") and find("SunCrash"))
    assert(#seen.Daze == 1 and seen.Daze[1].unit == mob)
    local ally = w.B.Unit.create(0,"H001",50,0,0)
    local full = w.B.Unit.create(0,"H001",80,0,0)
    ally.hp, full.hp = 10, full.maxHp
    assert(api.cast(hero, "w", {allies={hero, ally, full}, enemies={}}))
    assert(#seen.Mend == 1 and seen.Mend[1].unit == ally)
    assert(find([[\AegisSeal]]) and seen.Bulwark[1].socket == "origin")
end
for _, dragon in ipairs({true,false}) do
    local w, _, _, st, enemy, cast = arena("H005")
    local seen, find = watch(w)
    st.dragonForm = dragon
    local u = enemy(210,0)
    cast("q", {u})
    assert(seen.Kindle[1].socket == "weapon")
    if dragon then
        local beam = assert(find("Breath")).scale
        assert(beam.scaleX == 1 and beam.scaleY == 1 and not find("EmberSeal"))
    else
        assert(find("EmberSeal") and find("DragonTalon") and not find("Breath"))
    end
    cast("w", {u})
    assert((seen.Recharge ~= nil) == not dragon)
end
-- R opens at the centre, then five separate stones hit at quarter-second intervals.
-- W is a single triple impact. A flight is not a landing.
for _, slot in ipairs({"w","r"}) do
    local w, _, _, st, enemy, cast = arena("H005")
    st.dragonForm, st.skills.r = true, 1
    local landings, tx, ty, calderas, frame = {}, 170, -90, 0, 0
    local timed = w.B.Effect.timed
    w.B.Effect.timed = function(path,x,y,...)
        assert(not path:find("Spines.mdx",1,true))
        local eruption = path:find("Caldera.mdx",1,true)
        if eruption then calderas=calderas+1 end
        if eruption or path:find("Spall.mdx",1,true) then
            local d = math.sqrt((x-tx)^2+(y-ty)^2)
            local opener = slot=="r" and #landings==0
            assert((opener and d==0 or not opener and d>60) and d < (slot=="w" and 310 or 440))
            assert(frame==(slot=="r" and #landings*5 or 0))
            for _,p in ipairs(landings) do assert((p[1]-x)^2+(p[2]-y)^2 > 80^2) end
            landings[#landings+1] = {x,y}
        end
        return timed(path,x,y,...)
    end
    local seen = watch(w)
    w.load("core.event_bus").on("ON_WAVE_STEP",w.load("modules.spire_vfx_director").playWaveStep,20)
    cast(slot, {enemy(tx,ty)}, tx, ty)
    for i=1,27 do frame=i; w.step(.05) end
    assert(#landings == (slot=="w" and 3 or 6))
    assert(calderas == (slot=="r" and 2 or 0))
    if slot=="r" then
        assert(#seen.Molten==5 and #seen.CinderField==1)
        assert(seen.Molten[1].opts.speed==2 and seen.Molten[5].opts.speed==1)
        assert(w.B.Effect._active==0)
    end
end
for _, twin in ipairs({true,false}) do
    local w, skills, hero, st, enemy, cast = arena("H008")
    local seen, find = watch(w)
    st.flags.si_w_twin_blades = twin
    local result = cast("e", {})
    assert(seen.LotusGuard[1].unit == hero and seen.LotusGuard[1].socket == "origin")
    assert(result.shield == math.floor(hero.maxHp * .16))
    cast("w", {enemy(200,0)})
    assert(find(twin and "LotusTwin" or "LotusStorm"))
    w.step(2.8)
    assert(w.B.Effect._active == 2 and st.lotus[1].away and st.lotus[2].away)
    skills.unregisterUnit(hero)
    assert(w.B.Effect._active == 0)
end
do
    local w, _, _, _, enemy, cast = arena("H007")
    local seen, find = watch(w)
    cast("w", {enemy(200,0),enemy(220,0),enemy(250,0)})
    assert(#seen.Rime == 3 and find("GaleSeal"))
    cast("q", {})
    assert(not find("GaleCoda"))
end

for _, id in ipairs(cfg.skillHeroOrder) do
    local rule = cfg.heroes[id].combo
    local w, skills, hero, st, enemy, cast = arena(id)
    local a, b = enemy(210,0), enemy(240,8)
    if id == "H004" or id == "H009" then
        w.load("core.entity").register(b, {tags = {boss = true}})
    end
    cast(rule.opener, {b,a,a})
    assert(st.combo and st.combo.left == cfg.comboWindow, id)
    local hp, mp = hero.hp, st.mana
    local hits = {}
    w.load("core.event_bus").on("ON_DAMAGE_PRE", function(ev)
        if ev.source == hero and ev.isSkill then hits[#hits+1] = ev.amount end
    end, 999)
    local res = cast(rule.finisher, {b,a,a})
    assert(res.combo and res.combo.count == 2 and not st.combo, id)
    assert(res.combo.name == rule.name and res.combo.x == a.x)
    if id == "H001" then
        assert(hero.x == 220 and hero.hp-hp == math.floor(hero.maxHp*.06))
    elseif id == "H004" or id == "H009" then
        assert(a.paused and not b.paused, id)
        w.load("core.buff_manager").removeAll(a)
        assert(not a.paused)
    elseif id == "H005" then
        assert(st.mana == mp - 34 + 28 + 24)
    elseif id == "H007" then
        local normal = skills.computeSkillDamage(hero,"q",84,1)
        assert(#hits == 2 and hits[1] == math.floor(normal * 1.35) and hits[2] == hits[1], table.concat(hits,","))
    elseif id == "H008" then
        assert(st.qiStacks == 0 and #hits == 2 and hits[1] == skills.computeSkillDamage(hero,"q",86,1.55))
    elseif id == "H010" then
        assert(st.mana == mp - 34 + 16)
    elseif id == "H012" then
        assert(st.swordForce == 6 and st.shield == math.floor(hero.maxHp*.12) and st.shieldRemain == 4)
    end
    assert(not skills.cast(hero,rule.finisher,{fromNative=true}))
    st.cooldowns[rule.finisher] = 0
    assert(not cast(rule.finisher,{a}).combo, "single use")
    for _, reason in ipairs({"other", "expired", "room", "death", "empty"}) do
        local _, api, caster, state, spawn, run = arena(id)
        local x, y = spawn(210,0), spawn(220,0)
        run(rule.opener,reason == "empty" and {} or {x})
        if reason == "expired" then api.tick(cfg.comboWindow)
        elseif reason == "room" then api.clearActiveChannels()
        elseif reason == "death" then
            caster.hp = 0
            api.tick(.1)
            caster.hp = 100
        end
        assert(not run(rule.finisher,{reason == "other" and y or x}).combo, id .. " " .. reason)
        if reason ~= "other" then assert(state.combo == nil) end
    end
end

do
    local _, _, _, _, enemy, cast = arena("H007")
    local path, burst, outside, behind = enemy(170,0), enemy(800,205), enemy(150,110), enemy(-150,0)
    local r = cast("q",{burst,path,outside,behind,path},800,0)
    assert(r.targetsHit == 2 and path.hp < 100000 and burst.hp < 100000)
    assert(outside.hp == 100000 and behind.hp == 100000)
end

do
    local _, _, _, st, enemy, cast = arena("H005")
    st.dragonForm = true
    local near, far, outside = enemy(110,118), enemy(660,225), enemy(-65,0)
    local r = cast("q",{near,far,outside},700,0)
    assert(r.targetsHit == 1 and far.hp < 100000 and near.hp == outside.hp)
    local impact = cast("w",{far,near},660,225)
    assert(impact.combo and impact.combo.count == 1)
end
do
    local w, api, caster, st, enemy, cast = arena("H005")
    local ids, flashes = {}, {}
    w.B.Unit.resetAbilityCooldown = function(_, id) ids[#ids+1] = id end
    w.load("core.event_bus").on("ON_SPELL_CAST", function(ev) flashes = ev.highlights end, 0)
    local a, b, c, d = enemy(90,0), enemy(110,0), enemy(140,0), enemy(145,0)
    st.dragonForm = true
    cast("q",{d,c,b,a,a})
    assert(#flashes == 3 and flashes[1] == a and flashes[3] == c)
    api.onRoomCleared(caster)
    assert(ids[1] == "A035" and not st.combo)
    st.dragonForm, st.skills.w = false, 0
    cast("q",{a})
    assert(flashes == nil)
    api.reduceCooldowns(caster, 6)
    assert(ids[2] == "A029")
end

-- Center, edge and one unit past the edge. Passing a remote point must not move self AoEs.
for _,case in ipairs({
    {"H001","q",650,340}, {"H004","e",0,420}, {"H005","w",0,310},
    {"H007","w",850,340}, {"H008","w",900,300}, {"H009","w",820,320},
    {"H010","w",820,330},
}) do
    local id,key,x,r = table.unpack(case)
    local w,_,hero,_,enemy,cast = arena(id)
    local evt
    w.load("core.event_bus").on("ON_SPELL_CAST", function(e) evt=e end, 0)
    local center,edge,out = enemy(x,0),enemy(x,r),enemy(x,r+1)
    local result = cast(key,{out,edge,center,edge},1500,0)
    assert(result.targetsHit==2 and center.hp<100000 and edge.hp<100000 and out.hp==100000,id)
    assert(evt.tx==x and evt.ty==0 and evt.actualRadius==r,id)
end

for _,case in ipairs({{"H009",680,135},{"H010",720,145}}) do
    local id,reach,width=table.unpack(case)
    local w,_,hero,st,enemy,cast=arena(id)
    local evt
    w.load("core.event_bus").on("ON_SPELL_CAST",function(e) evt=e end,0)
    local miss=cast("q",{enemy(-1,0),enemy(reach+1,0),enemy(300,width+1)},900,0)
    assert(miss.targetsHit==0 and miss.dealt==0,id.." empty lane must not auto-select")
    st.cooldowns.q=0
    local result=cast("q",{enemy(reach,width)},900,0)
    assert(result.targetsHit==1 and evt.actualReach==reach and evt.actualHalfW==width,id)
end

do
    local w,_,hero,st,enemy,cast=arena("H009")
    local evt
    w.load("core.event_bus").on("ON_SPELL_CAST",function(e) evt=e end,0)
    local a,b,c,d=enemy(320,0),enemy(320,400),enemy(680,400),enemy(319,401)
    cast("q",{d,c,b,a},680,0)
    assert(#evt.links==2 and evt.links[1][1]==320 and evt.links[1][4]==400)
    assert(evt.links[2][3]==319 and c.hp==100000 and d.hp<100000,"nearest next bounce")
end

do
    local w,skills,hero,st,enemy,cast=arena("H010")
    local updates,anim={},nil
    w.B.setAbilityTargeting=function(u,aid,reach,area)
        assert(u==hero)
        updates[#updates+1]=area
    end
    w.B.Unit.setAnimation=function(_,key) anim=key end
    st.skills.w=3
    skills.setFlag(hero,"dafeiyu_w_context")
    skills.syncHeroSpec(hero)
    assert(#updates==1 and updates[1]==528,"changed indicator sent once")
    assert(cast("w",{enemy(0,528),enemy(0,529)},0,0).targetsHit==1)
    assert(anim=="spell","direct casts must animate")
    anim=nil
    assert(not skills.cast(hero,"w",{}))
    assert(anim==nil,"failed casts do not interrupt recovery")
end

print("PASS  " .. #cfg.skillHeroOrder .. " hero combos, isolation, expiration, death, cleanup, directional hits")

