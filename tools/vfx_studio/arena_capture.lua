-- Local art review. Player inputs and enemy kills are scripted; combat
-- timelines, field events, sounds and object lifetimes come from map Lua.
package.path = "tools/ui_studio/?.lua;scripts/?.lua;scripts/?/init.lua;" .. package.path
local json = require "json_codec"
local makeWorld = dofile("tests/spire_world_fixture.lua")
local cases = {
    silk    = {"蛛后 · 贴边闪避", 3.05, 1, 1810},
    share   = {"霜爆 · 双人分摊", 3.65, 2, 1900},
    rescue  = {"冰牢 · 队友解救", 3.20, 2, 1630},
    chain   = {"炽链 · 两人拉断", 3.15, 3, 1940},
    meteor  = {"末日陨石 · 进入庇护", 4.35, 3, 2590},
    throne  = {"主宰 · 终焉冲击", 3.85, 4, 2250},
    cores   = {"主宰 · 共振核心", 5.05, 4, 2350},
    aid     = {"双人 · 拉起倒地队友", 5.05, -1, 1850},
    redmoon = {"红月 · 暗影长枪", 6.95, 5, 2680},
    roses   = {"红月 · 绯棘绽放", 4.35, 5, 2540},
    stars   = {"红月 · 红月审判", 6.35, 5, 2720},
    rift    = {"裂隙 · 八次封印", 5.05, 0, 2710},
    vow     = {"献祭 · 离圈后重新停留", 5.10, 0, 1820},
    hold    = {"驻守 · 星环收缩（八倍时间）", 5.90, 0, 2960},
}
local name = arg[1] or "silk"
local title, length, bossId, camera = table.unpack((assert(cases[name], "unknown scenario")))
local flat = arg[2]=="flat"
local party = name=="aid" or name=="share" or name=="rescue" or name=="chain"
local w = makeWorld(party and {0,1} or {0})
local U,F = w.B.Unit,w.B.Effect
local t,frame,offset=0,0,name=="vow" and -1480 or 0
local function ground(x,y)
    if flat then return 0 end
    return math.max(-48,math.min(64,(x-offset-120)*.09+y*.04))
end
F.getTerrainZ = ground
local E = w.load("core.entity")
local units,seen,actors={}, {}, {
    H001={"warlord/models/RiftMarshal.mdx",1.22}, H004={"aegis/models/SunBastion.mdx",1.22},
    U0SW={"wave/units/SilkQueen.mdx",.79}, U0FR={"wave/units/Hoarfrost.mdx",.74},
    Nplh={"wave/units/CinderMarshal.mdx",.95}, Udre={"wave/units/MeridianRegent.mdx",.87},
    nRes={"wave/units/Dissonance.mdx",1},U0RM={"wave/models/Remilia.mdx",1.12},
    nFSe={"wave/units/RimePrison.mdx",1}, nWeb={"wave/units/Webling.mdx",.42}
}
local function show(u,role)
    if seen[u] then return end
    seen[u]=true
    units[#units+1]={unit=u,role=role or "boss",start=t}
end
U.setScale = function(u,s) u.sc=s end
local originalAnim=U.setAnimation
U.setAnimation=function(u,a) originalAnim(u,a);u.animAt=t end
local fx,frames,models,modelSet,despawn,sounds={}, {},{},{},0,{}
local function model(p)
    p=p:gsub("\\","/")
    if not modelSet[p] then
        local f=io.open("map/resource/"..p,"rb")
        assert(f,"missing "..p)
        f:close()
        models[#models+1]=p
        modelSet[p]=true
    end
    return p
end
-- Keep the permanent arena trim and fountain models out of the isolated cut.
-- They belong to the world lifetime, not the pattern under test.
local recording = bossId==0
local function record(path,x,y,opts,dur)
    if not recording then return {scene=true,alive=true,x=x,y=y,opts=opts} end
    if type(opts)=="number" then opts={scale=opts} end
    opts=opts or {}
    local s=opts.scale or 1
    local f={id=#fx+1,modelPath=model(path),path=path,opts=opts,alive=true,x=x,y=y,z=opts.z or ground(x,y),
        yawDeg=opts.yawDeg or 0,pitchDeg=opts.pitchDeg or 0,scaleX=opts.scaleX or s,scaleY=opts.scaleY or s,
        scaleZ=opts.scaleZ or s, speed=opts.speed or 1,size=1,start=t,stop=dur and t+dur}
    fx[#fx+1]=f
    return f
end
F.create=function(p,x,y,o) return record(p,x,y,o) end
F.timed=function(p,x,y,d,o) return record(p,x,y,o,d) end
F.move=function(f,x,y,z) assert(f.alive);f.x,f.y,f.z=x,y,z or ground(x,y) end
F.setTransform=function(f,a,b,x,y,z)
    assert(f.alive)
    f.yawDeg,f.pitchDeg,f.scaleX,f.scaleY,f.scaleZ=a,b,x,y,z
end
F.setScale=function(f,s) f.scaleX,f.scaleY,f.scaleZ=s,s,s end
F.destroy=function(f) if f and not f.scene and f.alive then f.alive=false;despawn=despawn+1 end end
w.B.PlaySoundAt=function(path,x,y,z,cd,opt)
    if type(path)~="string" or not path:find("CourtAudio",1,true) then return end
    if type(opt)~="table" then opt={} end
    sounds[#sounds+1]={path=path,t=t,x=(x or 0)-offset,y=y or 0,z=z or 40,volume=opt.volume or 78,pitch=opt.pitch or 1}
end
w.B.startCastSound=function(path,x,y,volume,pitch)
    local cue={path=path,t=t,x=x-offset,y=y,z=53,volume=volume or 83,pitch=pitch or 1}
    sounds[#sounds+1]=cue
    return function() cue.stop=t end
end
local main,mate,boss,prison,ai,mode,field,evt,state,def,cores
local function player(pid,x,y)
    local u=U.create(pid,"H001",x+offset,y,90)
    E.register(u,{kind="hero",pid=pid,tags={hero=true,ally=true}})
    E.bindHero(pid,u)
    w.load("modules.spire_skills").registerUnit(u,{pid=pid,heroId="H001"})
    U.setMaxHp(u,1000,true)
    show(u,"caster")
    return u
end
local function walk(u,x,y,a,target)
    if target and math.abs(u.x-(x+offset))+math.abs(u.y-y)>.15 then
        local yaw=math.deg(math.atan(y-u.y,x+offset-u.x))
        if u.anim~="walk" then U.setAnimation(u,"walk") end
        a=yaw
    elseif u.anim=="walk" then U.setAnimation(u,"stand") end
    u.x,u.y,u.facing=offset+x,y,a
end
local function smooth(a,b)
    local d=math.max(0,math.min(1,(t-a)/(b-a)))
    return d*d*(3-2*d)
end
local function deadUnit(u)
    u.died=t
    U.setAnimation(u,"death")
    w.killUnit(u,main)
end
if bossId~=0 then
    w.load("modules.main").start()
    mode=w.load("modes.astral_spire")
    mode.configureLobby({pid=0,heroId="H001",aiEnabled=false,difficulty=1})
    if party then mode.configureLobby({pid=1,heroId="H004"}) end
    assert(mode.beginClimb())
    main=E.getHero(0)
    walk(main,117,-139,108)
    show(main,"caster")
    if party then mate=E.getHero(1);walk(mate,-151,-64,25);show(mate,"ally") end
    ai=w.load("modules.spire_boss_ai")
    if name=="aid" then
        recording=true
        walk(main,-104,-49,22);walk(mate,449,39,183)
        main.hp=0
        U.setAnimation(main,"death")
        main.died=t
        assert(w.load("modules.spire_coop").onHeroDowned(0,main,{}, {0,1})=="downed")
    else
    if bossId==5 then
        for _,chat in ipairs(w.chats) do if chat.prefix=="-" then chat.fn(0,"-remi") end end
        boss=assert(mode.getState().activeBoss)
    else boss=assert(mode.spawnScheduledBoss(bossId)) end
    show(boss)
    walk(boss,-241,309,-51)
    recording=true
    local c=ai.getActiveState()
    -- Isolate this pattern from the normal rotation; do not edit the skill timers.
    c.shockTimer,c.specialTimer,c.meteorTimer=-60,-60,-60
    if name=="silk" then
        walk(main,115,-102,134);walk(boss,-321,243,-45)
        assert(ai.triggerCharge(main.x,main.y))
    elseif name=="share" then
        walk(main,188,-91,167);walk(mate,-278,-146,12)
        assert(ai.triggerFrostShare(main))
    elseif name=="rescue" then
        walk(main,42,-90,141);walk(mate,362,-156,175)
        assert(ai.triggerIcePrison(main))
        prison=c.prisons[1].unit
        U.setAnimation(prison,"birth");show(prison,"prison")
    elseif name=="chain" then
        walk(main,91,-127,180);walk(mate,-66,-83,0)
        assert(ai.triggerAbyssChain(main,mate))
    elseif name=="meteor" then
        walk(main,-164,-161,12)
        assert(ai.triggerDoomMeteor())
    elseif name=="throne" then
        c.pulse=.5
    elseif name=="cores" then
        walk(boss,0,62,-90)
        boss.hp=boss.maxHp*.58
        walk(main,-141,-174,150)
    elseif bossId==5 then
        walk(main,149,-133,119);walk(boss,-262,293,-53)
        c.redMoon=true
        boss.hp=boss.maxHp*.44
        c.beat=name=="roses" and 1 or 2
        c.remiClips={[3]=name=="stars" and 1 or 0}
        c.remiCd=.5
    end
    end
else
    local index=({rift=4,vow=5,hold=7})[name]
    def=w.load("config.spire_balance_cfg").survival.events[index]
    state={elapsedSec=def.time,eventsWon=0,eventIndex=index,humanPids={0},roomEnemies={},stardust={[0]=0},relicQueue={[0]={}}}
    field=w.load("modules.spire_events")
    main=player(0,name=="hold" and 970 or name=="rift" and 49 or 341,-25)
    field.tick(state,0)
    evt=assert(state.fieldEvent)
    if name=="rift" then
        for i=1,8 do
            local a=i*math.pi/4
            local u=U.create(12,"nWeb",368*math.cos(a),368*math.sin(a),math.deg(a)+180)
            show(u,"enemy")
        end
    end
end
local function input()
    if name=="silk" then
        local x=smooth(.46,1.21)
        walk(main,115+216*x,-102-162*x,151,true)
    elseif name=="share" then
        walk(main,188-142*smooth(.23,1.45),-91+72*smooth(.23,1.45),146,true)
        walk(mate,-278+242*smooth(.71,1.84),-146+113*smooth(.66,1.81),45,true)
    elseif name=="chain" then
        local k=smooth(.53,1.84)
        walk(main,91+268*k,-127-29*k,179,true)
        walk(mate,-66-232*k,-83+121*k,-24,true)
    elseif name=="meteor" then
        walk(main,-164+379*smooth(.56,2.21),-161+44*smooth(.61,2.1),127,true)
    elseif name=="throne" then
        local k=smooth(1.06,2.03)
        walk(main,117+291*k,-139-219*k,140,true)
    elseif name=="rescue" then
        if frame<=18 then walk(mate,362-156*smooth(.21,.89),-156+41*smooth(.2,.91),167,true) end
        if frame==12 then U.setAnimation(prison,"stand") end
        if frame==19 then U.setAnimation(mate,"attack") end
        if frame==34 then
            U.setAnimation(prison,"death")
            prison.died=t
            w.killUnit(prison,mate)
            assert(not main.paused)
        end
    elseif name=="aid" then
        walk(mate,449-463*smooth(.11,1.54),39-18*smooth(.51,1.62),204,true)
        if main.hp>0 and main.died then
            main.died=nil
            U.setAnimation(main,"stand")
        end
    elseif name=="cores" then
        if t>.5 and not cores then
            cores=mode.getState().bossCores
            assert(#cores==2)
            for _,q in ipairs(cores) do show(q.unit,"prism") end
        end
        if cores then
            if frame==36 or frame==70 then
                local k=frame==36 and 1 or 2
                local u=cores[k].unit
                deadUnit(u)
            end
            local k=smooth(.18,1.36)
            walk(main,-141-154*k+609*smooth(1.79,3.04),-174+301*k,frame<40 and 142 or 38,true)
            if frame==29 or frame==63 then U.setAnimation(main,"attack") end
        end
    elseif bossId==5 then
        local v=smooth(.91,2.18)
        walk(main,149+249*v,-133+277*v,159,true)
        if t>1 then ai.getActiveState().remiCd=100 end
    elseif name=="rift" and frame%10==0 and frame<=80 then
        local u=units[frame//10+1].unit
        field.onKill(state,u,"normal")
        main.facing=math.deg(math.atan(u.y-main.y,u.x-main.x))
        U.setAnimation(main,"attack")
        deadUnit(u)
    elseif name=="vow" then
        walk(main,341-231*smooth(.07,.84)+241*smooth(.94,1.5)-245*smooth(1.71,2.52),-25,180,true)
    elseif name=="hold" then
        walk(main,970-875*smooth(3.03,3.69),-25,180,true)
    end
end
local function capture()
    local view={t=t,units={},effects={},floatTexts={},aimLines={}}
    for _,entry in ipairs(units) do
        local u=entry.unit
        local z=ground(u.x,u.y)
        local display=assert(actors[u.id],u.id)
        local anim,age=u.anim or "stand",t-(u.animAt or entry.start)
        if not u.died and anim~="walk" and age>1.65 then anim,age="stand",age-1.65 end
        if not u.died or t-u.died<.77 then
            view.units[#view.units+1]={role=entry.role,id=u.hid,heroId=u.id,
                modelPath=model(display[1]), modelScale=display[2]*(u.sc or 1), x=u.x-offset,y=u.y,z=z+(u.flyHeight or 0),
                terrainZ=z,flyHeight=u.flyHeight or 0,anim=anim,animAgeSec=age,facingDeg=u.facing,hp=u.hp,maxHp=u.maxHp}
        end
    end
    for _,f in ipairs(fx) do
        if f.stop and f.stop<=t+.00001 then F.destroy(f) end
        if f.alive then
            view.effects[#view.effects+1]={id=f.id,ageSec=t-f.start,modelPath=f.modelPath,x=f.x-offset,y=f.y,z=f.z,
                yawDeg=f.yawDeg,pitchDeg=f.pitchDeg,scaleX=f.scaleX,scaleY=f.scaleY,scaleZ=f.scaleZ,size=1,speed=f.speed}
        end
    end
    frames[#frames+1]=view
end
for k=0,math.floor(length*20+.5) do
    frame,t=k,k/20
    if k>0 then
        input()
        w.step(.05)
        if state then
            local dt=name=="hold" and .4 or .05
            state.elapsedSec=state.elapsedSec+dt
            field.tick(state,dt)
        end
    end
    assert(#w.errors==0,w.errors[1])
    capture()
end
if field then field.clear(state) else
    if name=="aid" then
        assert(main.hp>0)
        w.load("modules.spire_coop").clearAll()
    end
    ai.clear()
    w.load("modules.spire_world").clearRoomVisuals()
end
local still={}
for _,f in ipairs(fx) do if f.alive then still[#still+1]=f.modelPath end end
local rec={heroId="ARENA",slot=name,heroName="场地演练",skillName=title,target={x=0,y=0,z=ground(offset,0)},
    dt=.05,frames=frames,duration=length,modelsUsed=models,cameraDistance=camera,castOk=true,ok=true,
    dummyMode="演练",terrainMode=flat and "flat" or "slope",errors={},
    telemetry={sfxEvents=sounds,castAreas={},animEvents={},hitEvents={},leakedEffects=still,
        totalEffectsCreated=#fx,totalEffectsDestroyed=despawn},audit={issues={},errors=#still,warnings=0,beamMetrics={}}}
io.write(json.encode(rec))
