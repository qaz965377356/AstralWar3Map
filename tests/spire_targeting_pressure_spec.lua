package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")

-- 原生选点是本机状态。直接运行底层适配器，核对 Player(0)、中立玩家与唤醒调用。
do
    local calls = {}
    local native = {
        GetLocalPlayer = function() return 0 end,
        ForceUICancel = function() calls.cancel = (calls.cancel or 0) + 1 end,
        PLAYER_STATE_NO_CREEP_SLEEP = 901,
        SetPlayerState = function(p,key,value)
            assert(p == 12 and key == 901)
            calls.disabled = value
        end,
        SetUnitCreepGuard = function(u,b) u.guard = b end,
        UnitAddSleep = function(u,b) u.natural = b end,
        UnitAddSleepPerm = function(u,b) u.permanent = b end,
        UnitIsSleeping = function(u) return u.asleep end,
        UnitWakeUp = function(u) assert(u.asleep); u.asleep = false end,
        GetUnitCurrentOrder = function(u) return u.order end,
    }
    local env = setmetatable({require = function(key)
        if key == "jass.common" then return native end
        return {}
    end}, { __index = _G })
    local player = assert(loadfile("scripts/xg/player.lua", "t", env))()
    local unit = assert(loadfile("scripts/xg/unit.lua", "t", env))()
    player.cancelTargeting(1)
    player.cancelTargeting(0)
    assert(calls.cancel == 1)
    player.setCreepSleepEnabled(12, false)
    assert(calls.disabled == 1)
    local creep = {asleep=true,order=0}
    unit.prepareCreep(creep)
    unit.prepareCreep(creep)
    assert(not creep.asleep and creep.guard == false and creep.natural == false and creep.permanent == false)
    assert(unit.isIdle(creep))
    creep.order = 851983
    assert(not unit.isIdle(creep))
end

local function start(pids, lobby)
    local w = makeWorld(pids or {0}, {uiAvailable=true})
    local B = w.B
    local handlers = {}
    B.Event.onSpellEffect = function(_, fn) handlers[#handlers+1] = fn end
    B.Event.onEsc = function(fn) w.esc = fn end
    B.Player.cancelTargeting = function(p)
        assert(p == 0)
        w.cancels = (w.cancels or 0) + 1
        w.cursor = nil
    end
    B.Player.setCreepSleepEnabled = function(p, enabled)
        assert(p == 12 and not enabled)
        w.sleepOff = true
    end
    B.Unit.prepareCreep = function(u)
        assert(w.sleepOff and u.owner == 12)
        u.awake = true
    end
    B.Unit.isIdle = function(u) return u.idle == true end
    B.Unit.issueAttackMove = function(u,x,y)
        assert(u.awake)
        u.orders = (u.orders or 0)+1
        u.attackMoved = {x=x,y=y}
        u.idle = false
    end
    w.damageHandlers = {}
    B.onUnitDamaged = function(u,fn)
        w.damageHandlers[u] = fn
        return function() w.damageHandlers[u] = nil end
    end
    w.cast = function(u,id,x,y)
        assert(#handlers>0)
        for _, fn in ipairs(handlers) do fn(u,id,x,y,nil) end
    end
    w.load("modules.main").start()
    local mode, entity = w.load("modes.astral_spire"), w.load("core.entity")
    assert(mode.configureLobby(lobby or {pid=0,heroId="H009",aiEnabled=false}))
    assert(mode.beginClimb())
    return w, mode, entity, w.load("modules.spire_skills"), w.load("systems.draft_system"), mode.getState()
end

local function offer(w,mode,draft,state)
    local rand, calls = w.B.Random.int, 0
    w.B.Random.int = function(lo,hi)
        calls = calls+1
        if calls == 1 then return lo end
        return hi
    end
    state.evoKills[0] = state.nextEvoKills[0]
    mode.stepSimulation(.5)
    w.B.Random.int = rand
    for i,c in ipairs(assert(draft.getPending(0))) do
        if c.heroId == "H012" and not c.fusion then return i,c end
    end
    error("missing transfer")
end

-- 按测试图最后一次 H009 → H012 的指令顺序复核。施法回调表示指令已成功到达施法点。
do
    local w, mode, entity, skills, draft, state = start()
    local old = entity.getHero(0)
    w.load("modules.spire_astra").destroy() -- 隔离白龙的独立 12% 援护，单测选牌盾。
    skills.syncLevelTo(old,12)
    w.cursor = "A055"
    local pick = offer(w,mode,draft,state)
    local panel = w.load("ui_core.panel_draft")
    assert(not w.cursor and w.cancels == 1 and panel.isVisible())
    w.esc(0)
    assert(panel.isVisible() and draft.getPending(0), "ESC must not discard draft")
    panel.close()
    assert(draft.reopen(0) and w.cancels == 2)
    w.step(9)
    assert(skills.getState(old).shield == 0 and not w.load("core.match_state").isOver())
    local remove = w.B.Unit.remove
    w.B.Unit.remove = function(u)
        if u == old then
            assert(entity.getHero(0) and entity.getHero(0) ~= old, "no unbound transfer frame")
            for _,fn in ipairs(w.deaths) do fn(u,nil) end
        end
        remove(u)
    end
    w.load("core.ui_sync").request("draft_pick", tostring(pick))
    local h = entity.getHero(0)
    local st = skills.getState(h)
    assert(st.heroId == "H012" and not panel.isVisible() and not draft.getPending(0))
    assert(st.shield == math.floor(h.maxHp*.30) and not w.damageHandlers[old])
    local token = state.reviveTokens[0]
    local mob = state.roomEnemies[1]
    mob.x, mob.y, mob.maxHp, mob.hp = h.x+155,h.y,900000,900000
    w.cast(old,"A055",mob.x,mob.y)
    w.cast(h,"A055",mob.x,mob.y)
    assert(st.cooldowns.q == 0 and st.swordForce == 0)
    local rewritten = {}
    w.B.Unit.setEventDamage = function(n) rewritten[#rewritten+1]=n; return true end
    w.damageHandlers[h](80,mob,h)
    w.damageHandlers[h](80,mob,h)
    assert(#rewritten==2 and rewritten[1]==0 and rewritten[2]==0)
    w.step(.97)
    w.cast(h,"A070",mob.x,mob.y)
    assert(st.swordForce == 2 and mob.hp < mob.maxHp)
    w.step(.55)
    w.cast(h,"A071",mob.x,mob.y)
    assert(st.swordForce == 6 and w.B.Unit.isAlive(h))
    assert(state.reviveTokens[0] == token and not mode.checkPartyDefeat())
    assert(not draft.pick(0,pick) and #w.errors == 0,w.errors[1])
end

do
    local w,mode,entity,skills,draft,state = start({0,1})
    mode.triggerEvolutionDraft(1,true)
    assert(w.cancels == nil and draft.getPending(1), "remote draft cannot cancel my targeting")
    local old = entity.getHero(0)
    local pick,card = offer(w,mode,draft,state)
    local n = #state.inheritedPassives[0]
    local create = w.B.Unit.create
    w.B.Unit.create = function() return nil end
    assert(not draft.pick(0,pick))
    assert(entity.getHero(0)==old and w.B.Unit.isAlive(old) and skills.getState(old))
    assert(#state.inheritedPassives[0]==n and draft.getAcquiredCount(0,card.id)==0)
    assert(draft.getPending(0)[pick]==card and draft.getPending(1))
    w.B.Unit.create = create
    assert(draft.pick(0,pick) and draft.getAcquiredCount(0,card.id)==1)
    assert(#w.errors==0,w.errors[1])
end

-- 录像中的英雄选择顺序。装备与等级设为压力用例，录像不含实际购买结果和生命值。
do
    local w,mode,entity,skills,draft,state = start({0},{pid=0,heroId="H012"})
    assert(w.load("modules.spire_ai_partner").getUnit())
    skills.syncLevelTo(entity.getHero(0),15)
    state.stardust[0]=1000000
    for _,slot in ipairs(w.load("modules.spire_equip").SLOTS) do
        for _=1,4 do assert(mode.buyOrUpgradeEquip(0,slot)) end
    end
    for _,id in ipairs({"H009","H010","H012","H009","H012"}) do
        local old=entity.getHero(0)
        local x,y=old.x,old.y
        local ok,hero=mode.evolveHero(0,id)
        assert(ok and hero==entity.getHero(0) and old.removed and not skills.getState(old))
        assert(hero.x==x and hero.y==y and skills.getState(hero).level==15)
        assert(not mode.checkPartyDefeat() and not w.damageHandlers[old])
    end
    local h=entity.getHero(0)
    h.x,h.y=-470,-100
    local target=state.roomEnemies[1]
    target.x,target.y,target.hp,target.maxHp=-480,-90,100000,100000
    w.cast(h,"A070",-542,-144)
    w.step(.55)
    w.cast(h,"A071",-384,19)
    assert(skills.getState(h).swordForce==6 and h.hp>0 and not mode.checkPartyDefeat())
    assert(#w.errors==0,w.errors[1])
end

for _,outcome in ipairs({"recovered","delayed","failed","finished"}) do
    local w,mode,entity,skills,draft,state = start()
    local h = entity.getHero(0)
    local n = 0
    state.reviveTokens[0] = 1
    w.B.Unit.reviveHero = function(hero)
        n = n+1
        if outcome == "recovered" and n==2 then hero.hp=1; return true end
        return false
    end
    w.killUnit(h,nil)
    assert(not mode.checkPartyDefeat() and state.reviveTokens[0]==1)
    for _,fn in ipairs(w.deaths) do fn(h,nil) end
    if outcome == "finished" then mode.finishMatch("victory") end
    if outcome == "delayed" then h.hp=1 end
    w.step(.15)
    if outcome == "finished" then
        assert(n==1 and state.reviveTokens[0]==1)
    elseif outcome == "failed" then
        assert(n==2 and state.reviveTokens[0]==1 and mode.checkPartyDefeat())
    else
        assert(n==(outcome=="delayed" and 1 or 2))
        assert(state.reviveTokens[0]==0 and h.hp==math.floor(h.maxHp*.65))
        for _,fn in ipairs(w.deaths) do fn(h,nil) end
        assert(not mode.checkPartyDefeat() and state.reviveTokens[0]==0)
        w.killUnit(h,nil)
        assert(w.load("core.match_state").getResult()=="defeat","real wipe still ends the game")
    end
    assert(#w.errors==0,w.errors[1])
end

do
    local w,mode,entity,skills,draft,state = start({0,1})
    local h,other = entity.getHero(0),entity.getHero(1)
    local a,b,c=state.roomEnemies[1],state.roomEnemies[2],state.roomEnemies[3]
    assert(w.sleepOff and a.awake and a.guardRemoved and a.orders==1)
    a.idle,b.idle,b.paused=true,true,true
    other.x,other.y=a.x+20,a.y
    mode.stepSimulation(1.5)
    assert(a.orders==2 and a.attackMoved.x==other.x and b.orders==1 and c.orders==1)
    local new = mode.spawnHordeWave(2,true)
    local elite
    for _,unit in ipairs(new) do
        assert(unit.awake)
        if state.enemyMeta[unit].elite then elite=unit end
    end
    assert(elite)
    local ai = state.enemyMeta[elite].elite
    ai.activeAction,elite.idle="windup",true
    mode.stepSimulation(1.5)
    assert(elite.orders==1, "do not steal the windup order")
    local E = w.load("modules.spire_elite_ai")
    local rec = E.register(elite,{archetypeId="necro_archmage",scope="test",humanPids={0,1}})
    assert(E.triggerNecroRitual(rec,h))
    w.step((rec.cfg.windup or 1)+.1)
    local summons = entity.listByTag("summon")
    assert(#summons>0)
    for _,u in ipairs(summons) do assert(u.awake and u.guardRemoved and u.orders==1) end
    assert(#w.errors==0,w.errors[1])
end
print("PASS  draft cursor, H009 to H012 Q/W, token retry, night spawns, idle pursuit and summons")
