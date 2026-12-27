-- 共用游戏引擎桩和真实伤害管线。测试中的一帧为 50 ms，不用墙钟推进技能。
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local function eq(a, b, what)
    assert(a == b, (what or "value") .. ": expected " .. tostring(b) .. ", got " .. tostring(a))
end

local function world()
    local w = makeWorld({0, 1, 2, 3})
    local skills = w.load("modules.spire_skills")
    local entity = w.load("core.entity")
    local bus = w.load("core.event_bus")
    local balance = w.load("config.spire_balance_cfg")
    w.steps, w.casts, w.hits, w.resets = {}, {}, {}, {}
    bus.on("ON_WAVE_STEP", function(a) w.steps[#w.steps + 1] = a end, 1)
    bus.on("ON_SPELL_CAST", function(a) w.casts[#w.casts + 1] = a end, 1)
    bus.on("ON_DAMAGE_POST", function(a) w.hits[#w.hits + 1] = a end, 1)
    w.B.Unit.resetAbilityCooldown = function(_, key) w.resets[#w.resets + 1] = key end
    local move = w.B.Unit.setXYKeepOrder
    w.B.Unit.setXYKeepOrder = function(u, x, y)
        u.keptOrderMoves = (u.keptOrderMoves or 0) + 1
        move(u, x, y)
    end
    w.load("core.buff_manager").init()
    function w.hero(id, pid, ai, level)
        local u = w.B.Unit.create(pid, id, 0, 0)
        if not ai then entity.bindHero(pid, u) end
        local st = skills.registerUnit(u, {heroId = id, pid = pid, isAI = ai})
        skills.syncLevelTo(u, level or 6)
        u.hp, st.mana = u.maxHp, st.maxMana
        return u, st
    end
    function w.enemy(x, y, tag)
        local u = w.B.Unit.create(12, "e000", x, y or 0)
        u.hp, u.maxHp = 100000, 100000
        entity.register(u, {tags = {"enemy", tag}})
        return u
    end
    function w.cast(u, slot, x, y, enemies, native)
        local ok, result = skills.cast(u, slot, {tx = x, ty = y, enemies = enemies, fromNative = native})
        assert(ok, slot .. " cast failed: " .. tostring(result))
        return result
    end
    function w.damage(u, slot)
        return skills.computeSkillDamage(u, slot, balance.heroes[u.id].skills[slot].baseDmg)
    end
    function w.advance(frames)
        for _ = 1, frames do w.step(0.05) end
        assert(#w.errors == 0, table.concat(w.errors, "\n"))
    end
    return w, skills
end

-- 鸦翎：命中同一人才能回血，路径与扇区各结算一次，重复枚举不会重复受击。
do
    local w, skills = world()
    local u, st = w.hero("H013", 0)
    local a, b, boss = w.enemy(120), w.enemy(200, 0, "elite"), w.enemy(280, 0, "boss")
    local side = w.enemy(140, 150)
    local pool = {side, boss, a, b, boss}
    st.flags.wing_hunt, st.flags.wing_trail = true, true
    u.hp = 100
    local dash = w.cast(u, "w", 600, 0, pool, true)
    eq(u.x, 360, "W respects range")
    eq(u.keptOrderMoves, 1, "W preserves native cooldown")
    eq(dash.targetsHit, 3)
    eq(st.wing.x, 0)
    eq(w.casts[1].pid, 0)
    eq(w.hits[1].target, a, "stable handle order")
    eq(w.hits[2].target, b)
    eq(w.hits[3].target, boss)
    eq(skills.cast(u, "w", {}), false, "cooldown")
    local before = a.hp
    local q = w.cast(u, "q", 0, 0, pool)
    eq(before - a.hp, 2 * w.damage(u, "q"), "front and return")
    eq(q.combo.count, 3)
    eq(q.healed, math.floor(u.maxHp * 0.05))
    eq(st.cooldowns.w, 6, "only W refunded, once per recall")
    eq(st.cooldowns.q, 4)
    eq(st.wing, nil)
    eq(st.combo, nil)
    eq(a.spd, 210)
    eq(b.spd, 300)
    eq(boss.spd, 300)
    w.advance(20)
    eq(a.spd, 300)
    eq(w.afterTimers[#w.afterTimers].dt, 6, "native CDR scheduled")
    local old = w.afterTimers[#w.afterTimers]
    skills.reduceCooldowns(u, 2, "w")
    assert(old.cancelled)
    old.fn()
    eq(st.cooldowns.w, 4, "late canceled native refresh")
    eq(#w.resets, 0)
end

do
    local w, skills = world()
    local u, st = w.hero("H013", 0)
    local a, b = w.enemy(140), w.enemy(180, 110)
    u.hp = 100
    w.B.Unit.canStandAt = function(x) return x < 300 end
    w.cast(u, "w", 360, 0, {a})
    assert(u.x > 140 and u.x < 300)
    local x = u.x
    u.y = 150
    local q = w.cast(u, "q", x + 240, 150, {b})
    eq(q.targetsHit, 1, "lateral move changes return path")
    eq(q.healed, 0, "different target")
    eq(q.combo, nil)
    st.cooldowns.w = 0
    w.cast(u, "w", 0, 0, {})
    assert(st.wing and not st.combo)
    local speed = u.spd
    local e = w.cast(u, "e")
    eq(e.shield, math.floor(u.maxHp * 0.14))
    eq(u.spd, speed + 60)
    skills.tick(2)
    eq(u.spd, speed)
    eq(st.shield, 0)
    assert(st.wing)
    skills.tick(2)
    eq(st.wing, nil, "wing expires")
end

do
    local w, skills = world()
    local u, st = w.hero("H013", 0)
    local a, b, off = w.enemy(110), w.enemy(380), w.enemy(100, -300)
    w.cast(u, "w", 50, 0, {})
    w.cast(u, "r", nil, nil, {off, a, b, a})
    u.x = 110
    w.advance(16)
    eq(w.steps[#w.steps].phase, "lock")
    eq(w.steps[#w.steps].tx, 110)
    u.x = -900
    w.advance(4)
    local raw = w.damage(u, "r")
    eq(a.maxHp - a.hp, math.floor(raw * 1.25))
    eq(b.maxHp - b.hp, raw)
    eq(off.hp, off.maxHp)
    assert(st.wing, "R leaves W untouched")
    eq(w.casts[#w.casts].targetsHit, 0, "broadcast cast snapshot")
    eq(w.steps[#w.steps].hits, 2)
end

-- 弥萝：W 没有灯时在脚下落灯，预警与实际判定一致，斜照独立于主光路。
do
    local w, skills = world()
    local u, st = w.hero("H014", 0)
    st.flags.lamp_diagonal, st.flags.lamp_focus = true, true
    local boss = w.enemy(0, 0, "boss")
    local straight, diagonal = w.enemy(360), w.enemy(210, 210)
    local pool = {boss, boss, straight, diagonal}
    st.cooldowns.e = 8
    w.cast(u, "w", 800, 0, pool)
    eq(st.lamp.x, 0)
    w.advance(3)
    eq(#w.hits, 0)
    w.advance(1)
    eq(#w.hits, 2)
    eq(st.cooldowns.e, 6)
    w.advance(8)
    eq(#w.hits, 4)
    local raw = w.damage(u, "w")
    eq(boss.maxHp - boss.hp, raw + math.floor(raw * 0.45))
    eq(straight.maxHp - straight.hp, raw)
    eq(diagonal.maxHp - diagonal.hp, math.floor(raw * 0.45))
    eq(st.cooldowns.e, 6, "only one E refund")
    eq(st.waveProgress.wick, 1)
    skills.tick(8)
    eq(st.lamp, nil)
end

do
    local w, skills = world()
    local u, st = w.hero("H014", 0)
    local v, other = w.hero("H014", 1)
    local a, b, side = w.enemy(200), w.enemy(470), w.enemy(550, 160)
    local pool = {a, b, side}
    w.cast(u, "q", 200, 0, pool)
    w.cast(v, "q", -400, 0, pool)
    eq(other.lamp.x, -400)
    eq(st.lamp.x, 200)
    local before = a.hp
    w.cast(u, "w", 0, 0, pool)
    w.cast(u, "e", 550, 160, pool)
    eq(side.hp, side.maxHp, "E never applies Q damage")
    eq(side.spd, 210)
    w.advance(4)
    local raw = w.damage(u, "w")
    eq(before - a.hp, math.floor(raw * 1.2), "marked target only")
    eq(b.maxHp - b.hp, raw)
    eq(side.hp, side.maxHp, "moving lamp does not move locked cross")
    eq(st.combo, nil)
    eq(st.waveProgress.wick, 2)
    eq(other.waveProgress, nil)
    eq(st.lamp.x, 550)
    w.advance(36)
    eq(side.spd, 300)
end

do
    local w, skills = world()
    local u, st = w.hero("H014", 0)
    local a, b = w.enemy(0), w.enemy(700)
    local pool = {a, b}
    st.waveProgress = { wick = 2 }
    w.cast(u, "r", nil, nil, pool)
    w.advance(4)
    eq(w.steps[#w.steps].phase, "lock")
    w.cast(u, "e", 700, 0, pool)
    local mana = st.mana
    w.advance(4)
    local raw = math.floor(w.damage(u, "r") / 3)
    eq(a.maxHp - a.hp, raw)
    eq(b.hp, b.maxHp)
    eq(st.mana, mana + 10)
    w.advance(18)
    eq(b.maxHp - b.hp, raw)
    u.x, u.y = 500, 200
    w.advance(18)
    eq(a.maxHp - a.hp, raw)
    eq(b.maxHp - b.hp, raw * 2)
    eq(st.waveProgress.wick, 0, "R counts once, not per wave")
    eq(st.mana, mana + 10)
    eq(w.steps[#w.steps].tx, 700)
    eq(w.steps[#w.steps].yaw, -math.pi / 4)
    eq(st.lampUlt, nil)
    eq(#st.waveJobs, 0)
end

-- 毒痕：同一人的同一目标只刷新，另一位玩家仍独立结算。光鞭只提前一跳。
do
    local w, skills = world()
    local u, st = w.hero("H015", 0)
    local a, b, side = w.enemy(160), w.enemy(140, 130), w.enemy(50, 200)
    local lower = w.enemy(160, -40)
    local pool = {side, b, a, a, lower}
    w.cast(u, "w", 500, 0, pool)
    eq(w.hits[1].target, lower, "W follows arc, not enumeration")
    eq(w.hits[2].target, a)
    eq(#w.hits, 2)
    local before = a.hp
    local q = w.cast(u, "q", 240, 0, {a, b, side})
    local raw = w.damage(u, "q")
    local tick = math.floor(raw * 0.5)
    eq(q.combo.count, 1)
    eq(before - a.hp, raw + tick)
    eq(b.maxHp - b.hp, raw)
    eq(side.hp, side.maxHp)
    w.advance(20)
    eq(before - a.hp, raw + tick)
    eq(b.maxHp - b.hp, raw + tick)
    w.advance(20)
    eq(before - a.hp, raw + tick * 2)
    eq(b.maxHp - b.hp, raw + tick * 2)
    eq(next(st.eroding), nil)
    st.flags.frost_claw, st.cooldowns.q = true, 0
    w.cast(u, "q", 240, 0, {side})
    eq(side.maxHp - side.hp, raw, "expanded arc")
end

do
    local w, skills = world()
    local u, st = w.hero("H015", 0)
    local v = w.hero("H015", 1)
    local a, b = w.enemy(130), w.enemy(170)
    local q = w.damage(u, "q")
    local tick = math.floor(q * 0.5)
    w.cast(u, "q", 250, 0, {a, b})
    w.cast(v, "q", 250, 0, {a})
    w.advance(10)
    st.cooldowns.q = 0
    w.cast(u, "q", 250, 0, {a})
    w.advance(10)
    eq(a.maxHp - a.hp, 3*q + tick, "other player's first tick")
    eq(b.maxHp - b.hp, q + tick, "recast leaves unrefreshed target")
    w.advance(30)
    eq(a.maxHp - a.hp, 3*q + 4*tick)
    eq(b.maxHp - b.hp, q + 2*tick)
end

-- 首刀两条裂纹重叠，每个目标每轮最多一次，波及者不能接力或成为下一轮的新圆心。
do
    local w, skills = world()
    local u, st = w.hero("H015", 0)
    local a, b, secondary, tertiary = w.enemy(180), w.enemy(220), w.enemy(200, 150), w.enemy(200, 280)
    local pool = {a, b, secondary, secondary, tertiary}
    local raw = w.damage(u, "r")
    local tick = math.floor(raw / 2)
    local cast = w.cast(u, "r", 600, 0, pool)
    eq(cast.targetsHit, 2)
    eq(secondary.hp, secondary.maxHp)
    w.advance(7)
    eq(#w.hits, 2)
    w.advance(1)
    eq(#w.hits, 5)
    w.advance(16)
    eq(a.maxHp - a.hp, raw + 3*tick)
    eq(b.maxHp - b.hp, raw + 3*tick)
    eq(secondary.maxHp - secondary.hp, 3*tick)
    eq(tertiary.hp, tertiary.maxHp)
    eq(#st.waveJobs, 0)
    st.cooldowns.r = 0
    w.cast(u, "r", -600, 0, pool)
    eq(#st.waveJobs, 0, "empty R cannot seed rupture")
    st.cooldowns.r, st.flags.frost_isolate = 0, true
    local boss = w.enemy(150, 0, "boss")
    w.cast(u, "r", 650, 0, {boss})
    boss.x, boss.y = 1200, -500
    w.advance(24)
    eq(boss.maxHp - boss.hp, raw + 2*tick + math.floor(raw * 0.75), "solitary boss")
    eq(w.steps[#w.steps].points[1].x, 1200)
end

-- 风之伤：同一波的五道风刃只判一次，按距离推进，施法者移动不改变轨迹。
do
    local w, skills = world()
    local u, st = w.hero("H015", 0)
    local near, mid, tip = w.enemy(72), w.enemy(380), w.enemy(760)
    local edge = math.rad(24)
    local rim = w.enemy(600 * math.cos(edge), 600 * math.sin(edge))
    local outside, far, rear = w.enemy(500, -225), w.enemy(761), w.enemy(-10)
    local pool = {far, tip, mid, outside, near, mid, rear, rim}
    local damage = w.damage(u, "e")
    local mp = st.mana
    local e = w.cast(u, "e", 1500, 0, pool, true)
    eq(e.shield, 0)
    eq(e.dealt, 0, "no instant damage")
    eq(st.mana, mp - 35)
    eq(st.cooldowns.e, 16)
    eq(w.casts[1].skillName, "风之伤")
    eq(w.casts[1].actualReach, 760)
    eq(w.casts[1].halfAngle, 24)
    eq(w.casts[1].tx, 760)
    local again, reason = skills.cast(u, "e", {tx=760, ty=0, fromNative=true})
    assert(not again and reason == "cooldown")
    eq(#w.resets, 0)
    w.advance(1)
    eq(#w.hits, 1)
    eq(w.hits[1].target, near)
    near.x, u.x, u.y = 550, 100, -250
    w.advance(3)
    eq(mid.hp, mid.maxHp)
    w.advance(1)
    eq(mid.maxHp - mid.hp, damage, "middle arrives at 250ms")
    w.advance(4)
    eq(tip.hp, tip.maxHp)
    w.advance(1)
    eq(tip.maxHp - tip.hp, damage)
    eq(rim.maxHp - rim.hp, damage, "exact angle")
    eq(near.maxHp - near.hp, damage, "a moving target cannot ride the front")
    eq(#w.hits, 4, "range, angle, back and duplicates")
    eq(#w.steps, 2, "visual accents are capped independently of damage")
    eq(w.steps[1].phase, "wind_hit")
    eq(w.steps[1].tx, 72)
    eq(w.steps[2].tx, 380)
    eq(#st.waveJobs, 0)
    eq(w.casts[1].dealt, 0, "cast snapshot stays frozen")
    eq(w.casts[1].targetsHit, 0)
end

-- 未登记的原生召唤物和已登记单位有序合并。跳过友军和建筑，不能因多次枚举而重伤。
do
    local w = world()
    local u = w.hero("H015", 0)
    local summon = w.B.Unit.create(12, "uske", 230, 0)
    local registered = w.enemy(231)
    local ally = w.B.Unit.create(0, "hfoo", 230, 0)
    local tower = w.B.Unit.create(12, "hgtw", 230, 0)
    w.B.Unit.isStructure = function(v) return v == tower end
    w.B.Unit.enumInRange = function(_, _, _, accept)
        local result = {}
        for _, v in ipairs({tower, registered, ally, summon, registered}) do
            if accept(v) then result[#result+1] = v end
        end
        return result
    end
    w.cast(u, "e", 760, 0)
    w.advance(10)
    eq(#w.hits, 2)
    eq(w.hits[1].target, summon)
    eq(w.hits[2].target, registered)
    eq(#w.steps, 1, "one impact per group")
end

-- 施法后实时选敌，朝北的空放可命中后来进入波前的单位，身后的新敌不追溯。
do
    local w = world()
    local u, st = w.hero("H015", 0)
    local ahead, behind = w.enemy(800), w.enemy(800)
    w.cast(u, "e", 0, 100)
    w.advance(4)
    ahead.x, ahead.y, behind.x, behind.y = -100, 500, 0, 100
    w.advance(6)
    eq(#w.hits, 1)
    eq(w.hits[1].target, ahead)
    eq(#st.waveJobs, 0)
end

for _, cause in ipairs({"death", "clear", "recast"}) do
    local w, skills = world()
    local u, st = w.hero("H015", 0)
    local target = w.enemy(600)
    w.cast(u, "e", 600, 0, {target})
    w.advance(2)
    if cause == "death" then u.hp = 0
    elseif cause == "clear" then skills.onRoomCleared(u)
    else
        st.cooldowns.e = 0
        w.cast(u, "e", -600, 0, {target})
    end
    w.advance(12)
    eq(#w.hits, 0, cause)
    eq(#(st.waveJobs or {}), 0, cause)
end

-- E 不提供护盾或加速墓碑，普通互救、房间限额与复活徽记仍按原规则处理。
do
    local w = world()
    local coop = w.load("modules.spire_coop")
    local ids = {0, 1, 2}
    coop.reset(ids)
    local u = w.hero("H015", 0)
    local a, b = w.hero("H013", 1), w.hero("H014", 2)
    a.x, b.x = 200, 80
    a.hp, b.hp = 0, 0
    eq(coop.onHeroDowned(1, a, {}, ids), "downed")
    eq(coop.onHeroDowned(2, b, {}, ids), "downed")
    local e = w.cast(u, "e", 100, 0, {})
    eq(e.shield, 0)
    coop.tickRescue(1, ids)
    eq(coop.getDownedList(ids)[2].progress, 1)
    eq(coop.getStats(0).rescues, 0)
    coop.tickRescue(1.5, ids)
    assert(not coop.hasDowned(1) and not coop.hasDowned(2))
    eq(coop.getRescuesInRoom(), 2)
    a.hp = 0
    eq(coop.onHeroDowned(1, a, {}, ids), "dead", "ordinary room cap")
    coop.resetRoom()
    b.hp = 0
    local tokens = { [2] = 1 }
    eq(coop.onHeroDowned(2, b, tokens, ids), "token_revived")
    eq(tokens[2], 0)
end

-- 空放不消耗栖羽。低血被动只在越线时触发，转职继承计数与冷却，旧施法按句柄隔离。
do
    local w, skills = world()
    local u, st = w.hero("H013", 0)
    local t = w.enemy(120)
    u.hp = 100
    for i = 1, 8 do skills.onBasicHit(u) end
    eq(st.waveProgress.roost, 3)
    w.cast(u, "q", 200, 0, {})
    eq(st.waveProgress.roost, 3)
    st.cooldowns.q = 0
    w.cast(u, "q", 200, 0, {t})
    eq(u.hp, 100 + math.floor(u.maxHp * 0.03))
    eq(st.waveProgress.roost, 0)
    for i = 1, 3 do skills.onBasicHit(u) end
    skills.setFlag(u, "evo_wick")
    skills.setFlag(u, "evo_frostguard")
    skills.setFlag(u, "evo_roost")
    local speed = u.spd
    skills.tick(0.1)
    eq(u.spd, speed + 60)
    eq(skills.absorbDamage(u, 100), 80)
    skills.tick(2)
    eq(u.spd, speed)
    eq(skills.absorbDamage(u, 100), 100)
    u.hp = u.maxHp
    skills.tick(1)
    u.hp = 100
    skills.tick(1)
    eq(skills.absorbDamage(u, 100), 100, "25s guard cooldown")
    st.waveProgress.wick = 2
    w.cast(u, "r", nil, nil, {t})
    local late = w.timers[#w.timers]
    local before = t.hp
    skills.unregisterUnit(u, {keepAttrs = true})
    local v, nextState = w.hero("H012", 0)
    assert(skills.transferState(st, v, "H012"))
    eq(nextState.waveProgress.guardCd, st.waveProgress.guardCd)
    assert(nextState.waveProgress ~= st.waveProgress)
    assert(late.cancelled and late.fn() == false)
    w.advance(20)
    eq(t.hp, before)
    v.hp = 100
    nextState.mana = 100
    local cost = w.load("config.spire_balance_cfg").heroes.H012.skills.e.mp
    w.cast(v, "e", 120, 0, {t})
    w.advance(10)
    eq(nextState.mana, 100 - cost + 10, "inherited wick counts E once")
    eq(v.hp, 100 + math.floor(v.maxHp * 0.03))
    eq(nextState.waveProgress.roost, 0)
end

-- 死亡、转职、结算及重复施法后，旧事件不能再制造伤害或覆盖新状态。
do
    for _, id in ipairs({"H013", "H014", "H015"}) do
        local w, skills = world()
        local u, st = w.hero(id, 0)
        local t = w.enemy(100)
        w.cast(u, "r", 300, 0, {t})
        local late = w.timers[#w.timers]
        st.cooldowns.r = 0
        w.cast(u, "r", 300, 0, {t})
        assert(late.cancelled and late.fn() == false, "old R must not land")
        local before = t.hp
        skills.onUnitDeath(u)
        w.advance(50)
        eq(t.hp, before)
        eq(st.lamp, nil)
        eq(st.waveJobs, nil)
        eq(w.steps[#w.steps].phase, "clear")
        st.cooldowns.r = 0
        w.cast(u, "r", 300, 0, {t})
        before = t.hp
        skills.clearActiveChannels()
        w.advance(50)
        eq(t.hp, before)
        eq(st.waveJobs, nil)
        local ai, aiState = w.hero(id, 1, true)
        local e = w.cast(ai, "e")
        if id == "H013" then
            local shieldPct = w.load("config.spire_balance_cfg").heroes[id].skills.e.shieldPct
            eq(e.shield, math.floor(ai.maxHp * shieldPct * 0.55))
        else
            eq(e.shield, 0, "offensive E")
        end
        ai.hp = 0
        skills.tick(0.5)
        eq(aiState.waveJobs, nil)
    end
end

-- 双印来自不同技能。伙伴的斩波不挪动单位，路径和落点重合只命中一次。
for _, ai in ipairs({false,true}) do
    local w, skills = world()
    local u, st = w.hero("H011",0,ai,15)
    local edge, miss, endHit = w.enemy(110,150), w.enemy(110,151), w.enemy(270)
    local q = w.cast(u,"q",270,0,{miss,endHit,edge},not ai)
    eq(q.targetsHit,2)
    eq(u.x,ai and 0 or 270)
    assert(st.lightSeal and not st.dragonSeal)
    assert(not skills.cast(u,"q",{fromNative=true}))
    local mana = st.mana
    local burst = w.cast(u,"w",900,0,{endHit})
    assert(burst.combo and st.dragonSeal and st.lightSeal)
    eq(st.mana, mana-32+25)
    eq(st.shield,math.floor(u.maxHp*.14))
    local a,b,c = w.enemy(u.x+300,95),w.enemy(u.x+300,96),w.enemy(u.x+580,0)
    local e = w.cast(u,"e",u.x+650,0,{a,b,c})
    eq(e.targetsHit,2)
    eq(w.casts[3].sealCount,2)
    assert(not st.lightSeal and not st.dragonSeal)
    local old = #w.hits
    w.cast(u,"r",u.x+650,0,{a,b,c})
    a.x, c.x = u.x+1200, u.x-200
    w.advance(12)
    eq(#w.hits,old)
    w.advance(1)
    eq(#w.hits,old+1)
    eq(w.hits[old+1].target,b)
    assert(st.lightSeal and st.dragonSeal)
    skills.onRoomCleared(u)
    assert(not st.lightSeal and not st.dragonSeal)
end
for _, cancel in ipairs({"death","room","unregister","miss"}) do
    local w, skills = world()
    local u, st = w.hero("H011",0,false,15)
    local t = w.enemy(400)
    st.flags.jinhsi_scale = true
    w.cast(u,"w",400,0,{t})
    assert(not st.dragonSeal and st.shield == math.floor(u.maxHp*.22))
    w.cast(u,"r",400,0,{t})
    w.advance(6)
    if cancel=="death" then u.hp=0; skills.onUnitDeath(u)
    elseif cancel=="room" then skills.onRoomCleared(u)
    elseif cancel=="unregister" then skills.unregisterUnit(u)
    else t.x=1100 end
    w.advance(20)
    assert(#w.hits==0 and not st.lightSeal and not st.dragonSeal and not skills.isBeaming(u))
end

-- 叶瞬光：满势 Q 与常态 R 两条入境路径，境内 E 贯穿，A073 只有一份真实冷却。
do
    local w, skills = world()
    local tips = {}
    w.B.Unit.setAlternate = function(u, value) u.alternate = value end
    w.B.setAbilityTip = function(u, key, title)
        eq(key, w.B.Util.s2id("A073"))
        tips[#tips + 1] = title
    end
    local u, st = w.hero("H012", 0)
    local anchor = w.enemy(200)
    local hud = w.load("core.entity").getHeroSpec(0, "shunguang")
    w.cast(u, "q", 200, 0, {anchor})
    w.cast(u, "w", 200, 0, {anchor})
    eq(st.swordForce, 6)
    assert(u.alternate and not st.mindRealm, "six stacks is a ready state")
    st.cooldowns.q = 0
    w.cast(u, "q", 300, 0, {anchor})
    assert(st.mindRealm and hud.mindRealm and w.casts[#w.casts].realmEntry)
    assert(tips[#tips]:find("斩妄开天"))
    local edge, out, endPoint = w.enemy(320, 90), w.enemy(320, 91), w.enemy(890)
    w.cast(u, "e", 890, 0, {edge, out, endPoint, endPoint})
    assert(w.casts[#w.casts].flyingLight and w.casts[#w.casts].skillName == "飞光")
    eq(w.casts[#w.casts].targetsHit, 2)
    local hp = edge.hp
    w.advance(9)
    assert(edge.hp < hp and out.hp == out.maxHp and endPoint.hp < endPoint.maxHp)
    assert(st.mindRealm and u.alternate and st.swordForce == 0)
    st.cooldowns.q = 0
    local q = w.cast(u, "q", 300, 0, {anchor})
    eq(q.dealt, skills.computeSkillDamage(u, "q", 86, 1.30))
    w.cast(u, "r", 300, 0, {anchor}, true)
    local r = w.casts[#w.casts]
    assert(r.realmFinish and r.skillName == "斩妄开天" and not st.mindRealm)
    eq(st.swordForce, 0)
    assert(not u.alternate and tips[#tips]:find("逐云惊霆"))
    eq(st.cooldowns.r, 26)
    assert(not skills.cast(u, "r", {fromNative = true}))
    eq(#w.resets, 0)
    w.advance(23)
    eq(st.cooldowns.r, 26)
    skills.tick(26)
    w.cast(u, "r", 300, 0, {anchor})
    r = w.casts[#w.casts]
    assert(r.realmEntry and not r.realmFinish and r.skillName == "逐云惊霆")
    eq(st.swordForce, 6)
    eq(st.cooldowns.r, 26)
    assert(st.mindRealm and u.alternate and not skills.cast(u, "r", {}))
    local tipCount = #tips
    skills.reduceCooldowns(u, 26, "r")
    eq(#tips, tipCount + 1, "restore current title after native ability reattach")
    assert(tips[#tips]:find("斩妄开天"))
    skills.onUnitDeath(u)
    assert(not st.mindRealm and not u.alternate)
    eq(st.swordForce, 0)
end

do
    local w, skills = world()
    local a, sa = w.hero("H013", 0)
    local b, sb = w.hero("H014", 1)
    local c = w.hero("H015", 2)
    local t = w.enemy(40)
    skills.onBasicHit(a)
    w.cast(a, "w", 80, 0, {t})
    w.cast(b, "q", 40, 0, {t})
    c.hp = 90
    skills.tick(0.5)
    local entity = w.load("core.entity")
    local wing, lamp, guard = entity.getHeroSpec(0, "wave"), entity.getHeroSpec(1, "wave"), entity.getHeroSpec(2, "wave")
    assert(wing.heroId == "H013" and wing.wingRemain == 3.5 and wing.roost == 1)
    assert(lamp.heroId == "H014" and lamp.lampRemain == 7.5 and lamp.wick == 1)
    assert(guard.heroId == "H015" and guard.guardCd == 25 and guard.guardRemain == 2)
    assert(wing.lampRemain == 0 and lamp.wingRemain == 0 and guard.shieldRemain == 0)
end

-- 并发施法：预警后才释放的 Q 不能反过来增强已有的 W；旧灯到期时留到 R 最后一轮。
do
    local w, skills = world()
    local hero, st = w.hero("H014", 0)
    local mob = w.enemy(120)
    w.cast(hero, "w", nil, nil, {mob})
    w.cast(hero, "q", 120, 0, {mob})
    local before = mob.hp
    w.advance(4)
    eq(before - mob.hp, w.damage(hero, "w"))
    assert(st.combo and st.combo.marks[mob], "later Q remains usable")
    skills.tick(7.9)
    w.cast(hero, "r", nil, nil, {mob})
    skills.tick(0.5)
    assert(st.lamp)
    w.advance(44)
    eq(st.lamp, nil)
    eq(w.steps[#w.steps].phase, "lamp_clear")
end

-- 使用真实联机事件链。死亡回调撤下伙伴的灯影及未完成的伤害，不能把 AI 死亡算成玩家阵亡。
for _, id in ipairs({"H013", "H014", "H015"}) do
    local w = makeWorld({0})
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    local skills, ai = w.load("modules.spire_skills"), w.load("modules.spire_ai_partner")
    assert(mode.configureLobby({pid = 0, heroId = "H004", aiEnabled = true, aiHeroId = id}))
    assert(mode.beginClimb())
    local unit = ai.getUnit()
    local st = skills.getState(unit)
    assert(st.heroId == id and st.isAI)
    skills.syncLevelTo(unit, 6)
    local target = mode.getState().roomEnemies[1]
    target.x, target.y, target.hp, target.maxHp = unit.x + 150, unit.y, 100000, 100000
    local baseline = w.B.Effect._active
    local act = ai.step(0.1, {enemies = {target}})
    eq(act.action, id == "H014" and "cast_q" or "cast_w", "partner opener")
    eq(w.B.Effect._active, baseline + (id == "H015" and 0 or 1), "AI anchor")
    assert(skills.cast(unit, "r", {tx = target.x, ty = target.y, enemies = {target}}))
    local pending = st.waveJobs[1].timer
    local hp = target.hp
    w.killUnit(unit, target)
    eq(st.waveJobs, nil)
    eq(st.lamp, nil)
    eq(st.wing, nil)
    eq(w.B.Effect._active, baseline)
    assert(pending.cancelled and pending.fn() == false)
    eq(target.hp, hp)
    eq(ai.step(0.1, {enemies = {target}}).action, "dead")
    assert(not mode.checkPartyDefeat())
    assert(#w.errors == 0, w.errors[1])
end

-- 原生击杀回调会修改 roomEnemies。重叠的崩坏不得重复计杀、掉落或把波及者当新圆心。
do
    local w = makeWorld({0})
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    local skills = w.load("modules.spire_skills")
    assert(mode.configureLobby({pid = 0, heroId = "H015", aiEnabled = false}))
    assert(mode.beginClimb())
    local hero = w.load("core.entity").getHero(0)
    local state = mode.getState()
    skills.syncLevelTo(hero, 6)
    local a, b, side = state.roomEnemies[1], state.roomEnemies[2], state.roomEnemies[3]
    a.x, a.y, a.hp = hero.x + 140, hero.y, 1
    b.x, b.y, b.hp = hero.x + 180, hero.y, 1
    side.x, side.y, side.hp = hero.x + 160, hero.y + 140, 1
    local gold = state.stardust[0] + state.enemyMeta[a].gold + state.enemyMeta[b].gold + state.enemyMeta[side].gold
    assert(skills.cast(hero, "r", {tx = hero.x + 500, ty = hero.y, enemies = {a, b, side, b}}))
    eq(state.playerKills[0], 2)
    eq(state.evoKills[0], 2)
    local timer = skills.getState(hero).waveJobs[1].timer
    for i = 1, 24 do timer.fn() end
    eq(state.playerKills[0], 3)
    eq(state.evoKills[0], 3)
    eq(state.stardust[0], gold)
    eq(w.load("modules.spire_coop").getStats(0).kills, 3)
    assert(#w.errors == 0, w.errors[1])
end

-- 伤害事件内部立即结算清场，返回时不得恢复旧连招、计数或生成过期的延迟命中。
do
    local w, skills = world()
    local h, st = w.hero("H014", 0)
    local a, b = w.enemy(150), w.enemy(160)
    local called = false
    w.load("core.event_bus").on("ON_DAMAGE_POST", function()
        called = true
        skills.clearActiveChannels()
    end, 1)
    w.cast(h, "q", 160, 0, {b, a})
    assert(called and a.hp < a.maxHp and b.hp == b.maxHp)
    assert(not st.lamp and not st.waveJobs and not st.combo and not st.waveProgress)
    eq(w.steps[#w.steps].phase, "clear")
end

-- H016 按一次施法计火。W 圈边、Q 扇区、延迟复查、多人穿透和被动均走实际结算。
do
    local w, skills = world()
    local u, st = w.hero("H016", 0)
    local a, b = w.enemy(465), w.enemy(466)
    local side = w.enemy(200, 200)
    local pool = {b, side, a, a}
    u.hp = 100
    w.cast(u, "w", 200, 0, pool, true)
    eq(u.keptOrderMoves, 1)
    eq(skills.cast(u, "w", {fromNative=true}), false, "native CD")
    w.advance(16)
    eq(#w.hits, 0)
    w.advance(1)
    eq(#w.hits, 2)
    eq(st.waveProgress.embers, 1)
    local hp = a.hp
    w.cast(u, "q", 540, 0, pool)
    w.advance(5)
    eq(a.hp, hp)
    w.advance(1)
    local raw = w.damage(u, "q")
    eq(hp-a.hp, raw+math.floor(raw*.55), "only W targets detonate")
    eq(b.maxHp-b.hp, raw)
    eq(st.waveProgress.embers, 2)
    eq(st.combo, nil)
    eq(w.steps[#w.steps].combo.count, 1)
    local heal = math.floor(u.maxHp*.06)
    w.cast(u, "e", 900, 0, pool)
    eq(u.hp, 100 + heal)
    eq(st.shield, heal)
    eq(st.waveProgress.embers, 0)
    local hit1 = a.hp
    a.y = 93
    w.advance(7)
    eq(a.hp, hit1, "left the lane")
    a.y = 92
    w.advance(7)
    eq(hit1-a.hp, math.floor(w.damage(u, "e")*.5))
    eq(st.waveProgress.embers, 0, "two later rounds count once")
    skills.tick(3)
    eq(st.shield, 0)
    st.shield, st.shieldRemain = 999, 1
    st.waveProgress.embers = 2
    st.cooldowns.q = 0
    w.cast(u, "q", 540, 0, {})
    w.advance(6)
    eq(st.waveProgress.embers, 2, "a miss cannot trigger rekindle")
    st.cooldowns.q = 0
    w.cast(u, "q", 540, 0, pool)
    w.advance(6)
    eq(st.shield, 999)
    eq(st.shieldRemain, 3)
end

for _, stop in ipairs({"death", "room", "release"}) do
    local w, skills = world()
    local u, st = w.hero("H016", 0)
    local fx, bus = w.B.Effect, w.load("core.event_bus")
    bus.on("ON_WAVE_STEP", w.load("modules.spire_vfx_director").playWaveStep, 15)
    local corner, out = w.enemy(1060, 160), w.enemy(1060, 161)
    local native = w.B.Unit.create(12, "uske", 100, -160)
    native.hp, native.maxHp = 10000, 10000
    w.B.Unit.enumInRange = function() return {native, native, corner} end
    st.flags.crown_afterburn = true
    w.cast(u, "r", 500, 0, nil, true)
    eq(fx._active, 1)
    u.x, u.y = 400, 700
    w.advance(46)
    eq(#w.hits, 0)
    if stop == "room" then skills.clearActiveChannels()
    elseif stop == "death" then u.hp=0; skills.onUnitDeath(u) end
    w.advance(1)
    eq(fx._active, 0, "crown released")
    if stop == "release" then
        eq(#w.hits, 2, "locked world coordinates, corner and native summon")
        local raw = w.damage(u, "r")
        eq(native.maxHp-native.hp, math.floor(raw*.75))
        corner.y, out.y = 170, 158
        w.advance(8)
        eq(#w.hits, 4)
        eq(out.maxHp-out.hp, math.floor(raw*.5))
        eq(st.waveProgress.embers, 1)
    else
        w.advance(12)
        eq(#w.hits, 0, "aborted cannon cannot fire")
        eq(#fx._timed, 0)
    end
end

-- 天狐：不命中也能布点，收网只结算一遍，命中同一敌人才能结契。
do
    local w, skills = world()
    local u, st = w.hero("H017", 0)
    local marked, stray, edge, outside = w.enemy(520), w.enemy(140), w.enemy(310,110), w.enemy(310,111)
    local enemies = {outside, marked, edge, stray, marked}
    w.cast(u,"q",520,0,enemies)
    assert(st.familiar and st.combo and st.combo.marks[marked] and not st.combo.marks[stray])
    eq(st.waveProgress.chimes,1)
    local result = w.cast(u,"e",0,0,enemies)
    eq(result.targetsHit,3)
    eq(result.combo.count,1)
    assert(not st.familiar and not st.combo and outside.hp == outside.maxHp)
    eq(edge.hp,stray.hp,"line and overlap")
    eq(st.waveProgress.chimes,2)
    local before = st.mana
    w.cast(u,"w",800,0,{stray},true)
    assert(u.keptOrderMoves and u.x <= 460 and u.x > 0)
    eq(st.waveProgress.chimes,0)
    eq(st.mana,before-29+12)
    eq(st.cooldowns.w,6)
    local spec = w.load("core.entity").getHeroSpec(0,"wave")
    eq(spec.chimes,0)
    eq(spec.foxRemain,0)
    st.cooldowns.q, st.cooldowns.e = 0,0
    w.cast(u,"q",0,0,{})
    assert(st.familiar and not st.combo)
    skills.tick(4.01)
    assert(not st.familiar)
    eq(w.cast(u,"e",0,0,{stray}).targetsHit,0)
end

-- R 在各次落火时重查范围，同一次施法只亮一枚铃。清场阻止后续结算。
for _,cancel in ipairs({false,true}) do
    local w, skills = world()
    local u, st = w.hero("H017",0)
    w.load("core.event_bus").on("ON_WAVE_STEP", w.load("modules.spire_vfx_director").playWaveStep, 15)
    local function countAccent(name)
        local count = 0
        for _, fx in ipairs(w.B.Effect._timed) do
            if fx.path:find("H017_" .. name .. ".mdx", 1, true) then
                eq(fx.x, 400)
                eq(fx.y, 0)
                count = count + 1
            end
        end
        return count
    end
    local a, b = w.enemy(400,330), w.enemy(400,331)
    w.cast(u,"r",400,0,{a,b})
    eq(countAccent("Lanterns"), 1, "light on first beat")
    eq(countAccent("Converge"), 0, "no premature return")
    assert(a.hp < a.maxHp and b.hp == b.maxHp)
    local hp = a.hp
    a.y,b.y = 331,330
    w.advance(12)
    assert(a.hp == hp and b.hp < b.maxHp)
    local second = b.hp
    eq(countAccent("Lanterns"), 1, "do not drop lamps twice")
    eq(countAccent("Converge"), 1, "return on second beat")
    eq(countAccent("NineTails"), 0, "no early finale")
    if cancel then skills.clearActiveChannels() end
    w.advance(12)
    eq(b.hp == second,cancel,"third burst cancellation")
    eq(countAccent("Lanterns"), 1)
    eq(countAccent("Converge"), 1)
    eq(countAccent("NineTails"), cancel and 0 or 1, "nine tails follow the third hit")
    eq(st.waveProgress.chimes,1)
end

-- 血印只作用于 Q 实际命中的单位，E 锁地，W 保持原生命令。三次命中只回复一次。
do
    local w,skills = world()
    local u, st = w.hero("H018",0)
    u.hp = 150
    local a,b,c = w.enemy(400),w.enemy(400,260),w.enemy(400,280)
    local foes = {a,a,b,c}
    eq(w.cast(u,"q",400,0,foes).targetsHit,1)
    eq(st.waveProgress.feast,1)
    w.cast(u,"e",400,0,foes)
    w.advance(8)
    local hp = a.hp
    b.y, c.y = 271, 270
    w.advance(1)
    assert(hp-a.hp > c.maxHp-c.hp and c.hp<c.maxHp and b.hp==b.maxHp)
    eq(st.waveProgress.feast,2)
    assert(not st.combo)
    eq(w.cast(u,"w",800,0,foes,true).targetsHit,1)
    eq(u.keptOrderMoves,1)
    eq(u.x,480)
    assert(not skills.cast(u,"w",{fromNative=true,tx=0,ty=0}))
    eq(st.waveProgress.feast,0)
    eq(u.hp,150+math.floor(u.maxHp*.06))
end

-- 重叠施法时 E 单独回收，R 只标记一次。转职/死亡时取消落柱和两种预兆。
for _,cancel in ipairs({"none","clear","death"}) do
    local w,skills = world()
    local u,st = w.hero("H018",0)
    local fx = w.B.Effect
    w.load("core.event_bus").on("ON_WAVE_STEP", w.load("modules.spire_vfx_director").playWaveStep, 15)
    local a,b = w.enemy(380,380), w.enemy(380,381)
    w.cast(u,"r",380,0,{a,b})
    w.cast(u,"e",0,0,{})
    eq(fx._active,3)
    local hp = a.hp
    assert(hp<a.maxHp and b.hp==b.maxHp)
    a.y,b.y=381,380
    w.advance(9)
    eq(fx._active,2)
    if cancel=="clear" then skills.clearActiveChannels()
    elseif cancel=="death" then u.hp=0 end
    w.advance(9)
    eq(b.hp,b.maxHp)
    w.advance(1)
    eq(b.hp<b.maxHp,cancel=="none")
    eq(a.hp,hp)
    eq(st.waveProgress.feast,1)
    eq(fx._active,0)
end

-- 瑟蕾娅：回旋星枪去程立即命中、回程按当前位置与星痕重算；E 引爆星痕并消耗，R 保留星痕。
do
    local w, skills = world()
    local u, st = w.hero("H019", 0)
    local a, far, side = w.enemy(300, 0), w.enemy(600, 0), w.enemy(600, 150)
    local pool = {a, far, side, far}
    local rawQ, rawW, rawE, rawR = w.damage(u, "q"), w.damage(u, "w"), w.damage(u, "e"), w.damage(u, "r")
    local q = w.cast(u, "q", 400, 0, pool)
    eq(q.targetsHit, 2, "star lance corridor hits both targets once")
    eq(a.maxHp - a.hp, rawQ, "outbound uses existing marks")
    eq(far.maxHp - far.hp, rawQ)
    eq(side.hp, side.maxHp, "side target outside corridor")
    eq(st.starMarks[a].stacks, 1)
    assert(st.combo and st.combo.marks[a] and st.combo.marks[far] and not st.combo.marks[side])
    w.advance(7)
    eq(a.maxHp - a.hp, rawQ, "no return before 0.4s")
    w.advance(1)
    eq(a.maxHp - a.hp, rawQ + math.floor(rawQ * 1.07), "return gets one stack amp")
    eq(far.maxHp - far.hp, rawQ + math.floor(rawQ * 1.07))
    eq(st.starMarks[a].stacks, 2, "two passes add two marks")
    eq(st.starMarks[a].left, 6)
    eq(st.starMarks[side], nil)
    eq(w.steps[1].phase, "lance")
    eq(w.steps[1].reach, 680)
    eq(w.steps[#w.steps].phase, "return")
    eq(w.steps[#w.steps].tx, 0)
    eq(w.steps[#w.steps].hits, 2)
    local spec = w.load("core.entity").getHeroSpec(0, "wave")
    eq(spec.starMarks, 2, "HUD sees returned star marks")

    local before = a.hp
    local dash = w.cast(u, "w", 300, 0, pool, true)
    eq(u.x, 300, "W lands at target inside range")
    eq(u.y, 0)
    eq(dash.targetsHit, 1)
    eq(before - a.hp, math.floor(rawW * 1.14), "W benefits from existing marks then adds one")
    eq(st.starMarks[a].stacks, 3, "star marks cap at three")
    eq(st.starMarks[far].stacks, 2, "path does not reach distant target")
    eq(st.starMarks[side], nil)
    eq(spec.starMarks, 3, "HUD tracks three stacks")

    before = a.hp
    local e = w.cast(u, "e", 300, 0, pool)
    eq(e.dealt, 0, "E is delayed")
    w.advance(8)
    eq(before - a.hp, math.floor(rawE * 1.75 * 1.21), "E detonates stacks with mark and passive amps")
    eq(st.starMarks[a], nil, "E consumes stacks on hit targets")
    eq(st.starMarks[far].stacks, 2, "E only consumes enemies it hits")
    eq(st.starMarks[side], nil)
    eq(st.starBest, 2)
    eq(spec.starMarks, 2, "HUD drops consumed stacks")
    eq(e.dealt, 0, "E result snapshot stays at cast time")
    eq(w.casts[#w.casts].targetsHit, 0, "broadcast snapshot stays at cast time")
    local sawCombo = false
    for i = 1, #w.steps do
        if w.steps[i].phase == "impact" and w.steps[i].combo then
            sawCombo = w.steps[i].combo.name == "星落"
        end
    end
    assert(sawCombo and st.combo == nil, "Q->E combo consumes opener")
end

-- 回程读取施法后的新位置；不在折返走廊上的原目标不会被重复结算。
do
    local w, skills = world()
    local u, st = w.hero("H019", 0)
    local a, b = w.enemy(300, 0), w.enemy(100, 150)
    local raw = w.damage(u, "q")
    w.cast(u, "q", 400, 0, {a, b})
    eq(a.maxHp - a.hp, raw)
    eq(b.hp, b.maxHp, "outbound misses side target")
    u.x, u.y = 0, 300
    w.advance(8)
    eq(a.maxHp - a.hp, raw, "moved return misses old target")
    eq(b.maxHp - b.hp, raw, "new return corridor hits new target")
    eq(st.starMarks[a].stacks, 1)
    eq(st.starMarks[b].stacks, 1)
    eq(w.steps[#w.steps].fromX, 680)
    eq(w.steps[#w.steps].fromY, 0)
    eq(w.steps[#w.steps].tx, 0)
    eq(w.steps[#w.steps].ty, 300)
end

-- 天穹圣裁只吃星痕增幅不消耗；觉醒天裁提高每层倍率，施放后离场不改变锁点。
do
    local w, skills = world()
    local u, st = w.hero("H019", 0)
    local a = w.enemy(320, 0)
    local rawR = w.damage(u, "r")
    w.cast(u, "q", 320, 0, {a})
    w.advance(8)
    eq(st.starMarks[a].stacks, 2)
    w.cast(u, "r", 320, 0, {a}, true)
    w.advance(13)
    local before = a.hp
    eq(a.hp, before, "judgement waits for 0.70s")
    u.x = -600
    w.advance(1)
    eq(before - a.hp, math.floor(rawR * 1.2 * 1.14), "R scales with two stacks and keeps them")
    eq(st.starMarks[a].stacks, 2, "R does not detonate marks")
    st.flags.sky_verdict = true
    st.cooldowns.r = 0
    a.hp, a.maxHp = 100000, 100000
    before = a.hp
    w.cast(u, "r", 320, 0, {a})
    w.advance(14)
    eq(before - a.hp, math.floor(rawR * 1.4 * 1.14), "Sky Verdict doubles per-stack R bonus")
    eq(st.starMarks[a].stacks, 2)
end

-- 星痕持续 6 秒后过期，换场与死亡都会回收标记、预兆与延迟落点。
for _, cancel in ipairs({"expire", "clear", "death"}) do
    local w, skills = world()
    local u, st = w.hero("H019", 0)
    local fx = w.B.Effect
    w.load("core.event_bus").on("ON_WAVE_STEP", w.load("modules.spire_vfx_director").playWaveStep, 15)
    local a, b = w.enemy(380, 0), w.enemy(380, 20)
    w.cast(u, "q", 380, 0, {a, b})
    w.advance(24)
    eq(st.starMarks[a].stacks, 2)
    eq(fx._active, 0, "lance and return visuals finished")
    if cancel == "expire" then
        skills.tick(3.1)
        assert(st.starMarks and st.starMarks[a].stacks == 2, "marks last past three seconds")
        skills.tick(3.1)
        assert(not st.starMarks, "marks expire after six seconds")
        eq(st.starBest, 0)
        eq(w.load("core.entity").getHeroSpec(0, "wave").starMarks, 0)
    else
        st.cooldowns.e, st.cooldowns.r = 0, 0
        w.cast(u, "e", 380, 0, {})
        w.cast(u, "r", 380, 0, {})
        eq(fx._active, 2, "both omens held independently")
        local hp = a.hp
        if cancel == "clear" then skills.clearActiveChannels()
        else u.hp = 0 end
        w.advance(16)
        eq(a.hp, hp, "cancelled delayed hits deal no damage")
        eq(st.starMarks, nil)
        eq(st.starBest, 0)
        w.advance(30)
        eq(fx._active, 0, "held omens and delayed bursts released")
    end
    eq(#w.errors, 0)
end

-- W 路径命中同排多个目标各叠一层；E 只引爆命中者，未被覆盖的星痕保留。
do
    local w, skills = world()
    local u, st = w.hero("H019", 0)
    local a, c = w.enemy(120, 0), w.enemy(500, 0)
    local pool = {c, a}
    w.cast(u, "q", 500, 0, pool)
    w.advance(8)
    eq(st.starMarks[a].stacks, 2)
    eq(st.starMarks[c].stacks, 2)
    w.cast(u, "e", 120, 0, pool)
    w.advance(8)
    eq(st.starMarks[a], nil, "E hit consumes")
    eq(st.starMarks[c].stacks, 2, "outside E keeps marks")
    eq(st.starBest, 2)
    local e = w.enemy(200, 80)
    pool[#pool + 1] = e
    eq(w.cast(u, "w", 300, 0, pool, true).targetsHit, 2)
    eq(st.starMarks[a].stacks, 1, "W marks fresh target")
    eq(st.starMarks[e].stacks, 1, "W marks side target")
    eq(st.starMarks[c].stacks, 2, "distant target untouched by W")
end

print("PASS  H011-H019 geometry, timings, forms, awakenings, rescue, passives, HUD and cleanup")
