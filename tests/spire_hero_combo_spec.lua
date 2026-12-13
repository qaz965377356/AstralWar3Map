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
    local function cast(key, pool, x, y)
        local ok, res = skills.cast(hero, key, {tx = x or 220, ty = y or 0, enemies = pool, allies = {hero}})
        assert(ok, id .. " " .. key .. " " .. tostring(res))
        return res
    end
    return w, skills, hero, st, enemy, cast
end

for _, id in ipairs(cfg.heroOrder) do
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
    elseif id == "H011" then
        assert(st.shield == math.floor(hero.maxHp*.16) and st.shieldRemain == 4)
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
    {"H010","w",820,330}, {"H011","w",0,280},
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

for _,case in ipairs({{"H009",680,135},{"H010",720,145},{"H011",540,165}}) do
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
do
    local w,skills,hero,st,enemy,cast=arena("H011")
    local q,e
    w.B.setAbilityTargeting=function(_,_,reach,area)
        if reach then q=reach else e=area end
    end
    st.incandescence=20
    skills.syncHeroSpec(hero)
    assert(q==540 and e==280)
    cast("w",{})
    assert(q==660)
    skills.clearActiveChannels()
    assert(q==540)
end

print("PASS  9 hero combos, isolation, expiration, death, cleanup, directional hits")

