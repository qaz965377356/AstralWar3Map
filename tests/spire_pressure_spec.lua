package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local function start()
    local w = makeWorld({0})
    w.watches, w.pings = {}, {}
    w.B.onUnitDamaged = function(u, fn)
        w.watches[u] = fn
        return function() w.watches[u] = nil end
    end
    w.B.Player.pingObjective = function(x,y) w.pings[#w.pings+1] = {x,y} end
    w.B.Effect.moveLabel = function(tag,x,y,z)
        assert(tag.alive)
        tag.x, tag.y, tag.z = x,y,z
    end
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    mode.configureLobby({pid=0,difficulty=1,heroId="H011",aiEnabled=false})
    assert(mode.beginClimb())
    return w, mode, mode.getState(), w.load("core.entity").getHero(0)
end

-- 真正走过前五分钟，故意不清怪。满场时悬赏仍有目标，过期后撤销悬赏。
do
    local w,mode,s,hero = start()
    local balance = w.load("config.spire_balance_cfg")
    local first = balance.getSurvivalStats(0,1,1,false)
    assert(first.batchCount == 6 and first.mobHp == 197 and first.mobAtk == 27 and first.maxAlive >= 73)
    assert(balance.getSurvivalStats(0,2,1,false).mobHp > first.mobHp)
    hero.x, hero.y = 1150, 1150
    local seen, marks = {}, {}
    for i=1,599 do
        mode.stepSimulation(0.5)
        local ev = s.fieldEvent
        if ev and not seen[ev.def.kind] then
            seen[ev.def.kind] = s.elapsedSec
            if ev.label then marks[#marks+1] = ev.label end
            if ev.def.kind == "twins" then
                assert(ev.spawned == 2 and #w.pings == 2)
                for _, rec in ipairs(s.eliteRecords) do
                    if ev.targets[rec.unit] then
                        assert(rec.label.txt:find("悬赏"))
                        marks[#marks+1] = rec.label
                    end
                end
            end
        end
    end
    assert(seen.twins == 25 and seen.gold == 120 and seen.hold == 185 and seen.rift == 240)
    assert(s.eventsWon == 0 and not s.fieldEvent and #marks == 5)
    for _,tag in ipairs(marks) do assert(not tag.alive) end
    assert(#w.errors == 0 and #w.pings >= 5)
    mode.finishMatch("defeat")
    assert(s.labelTimer.cancelled)
    for _,tag in ipairs(w.B.Effect._labels) do assert(not tag.alive) end
end

do
    local w,mode,s,hero = start()
    local cfg = w.load("config.spire_rooms_cfg")
    local damage = w.load("core.damage_pipeline")
    local seen = {}
    for i=1,#cfg.eliteAffixes do
        local units,ok = mode.spawnHordeWave(0,true)
        local u,rec = units[1], s.eliteRecords[1]
        local a = rec.affix
        assert(ok and not seen[a.key] and rec.label.txt:find(a.name))
        seen[a.key] = true
        u.x, u.y = 1250, 750
        w.step(0.1)
        assert(rec.label.x == 1187 and rec.label.y == 750 and rec.label.z > 100)
        if a.spdBonus then assert(u.spd > 300) end
        if a.atkMult then assert(u.dmg == math.floor(27*1.37*a.atkMult)) end
        if a.magBonus then assert(damage.getTargetStats(u).magRes >= 27) end
        if a.armorBonus then assert(damage.getTargetStats(u).physRes >= 9) end
        if a.shieldPct then
            local before = math.floor(u.maxHp*a.shieldPct)
            assert(rec.shieldRemain == before)
            w.watches[u](40,hero,u)
            assert(rec.shieldRemain < before and rec.shieldRemain > 0)
            damage.fire({source=hero,target=u,type="magic",amount=before})
            assert(rec.shieldRemain == 0 and w.load("core.buff_manager").get(u,"elite_shield_break"))
        end
        if a.regenPct then
            u.hp = 10
            mode.stepSimulation(0.5)
            assert(u.hp > 10)
        end
        local tag = rec.label
        w.killUnit(u, hero)
        assert(not tag.alive and #s.eliteRecords == 0)
    end
    assert(seen.thorns and seen.berserker and seen.bulwark)
    mode.finishMatch("defeat")
end

do
    local w,mode,s,hero = start()
    local skill = w.load("modules.spire_skills").getState(hero)
    local record = s.resonance[0]
    local target = s.roomEnemies[1]
    for _,u in ipairs(s.roomEnemies) do u.hp,u.maxHp = 5000,5000 end
    skill.mana = 0
    local hit = w.watches[target]
    hit(0,hero,target)
    assert(record.attacks == 0)
    hit(100,hero,target)
    hit(100,hero,target)
    assert(#record.pending == 0 and skill.mana == 0 and target.hp < 5000)
    hit(100,hero,target)
    assert(#record.pending == 1 and record.pending[1].kind == "cleave" and skill.mana == 8)
    mode.stepSimulation(0.5)
    local damaged = 0
    for _,u in ipairs(s.roomEnemies) do if u.hp < 5000 then damaged = damaged+1 end end
    assert(damaged == 6 and record.attacks == 0 and #record.pending == 0)
    mode.finishMatch("defeat")
end
print("PASS  N1 first five minutes, eight elite affixes, overhead labels and native cleave")
