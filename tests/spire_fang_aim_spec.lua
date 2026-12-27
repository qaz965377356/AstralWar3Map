-- Drive the local selection callback and the native spell event separately.
-- --trace also feeds the same positions and real damage results to the preview renderer.
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local trace = {}
local function near(a,b)
    assert(math.abs(a-b)<.001, tostring(a).." != "..tostring(b))
end

-- 穿过真实桥接，只替换 KKWE 接口。目标 ID 必须在本地回调内读取。
do
    local id, callback, delivered, visible
    local api = {
        DzRegisterOnTargetLocal = function(fn) callback=fn end,
        DzGetOnTargetAbilId = function() return id end,
        DzSetEffectVisible = function(handle,on) assert(handle==123); visible=on end,
    }
    local xg = {jass={}, japi=api, Log={errorHandle=error,info=function() end}}
    local env = setmetatable({require=function(name) assert(name=="xg.init"); return xg end}, {__index=_G})
    local bridge=assert(loadfile("scripts/bridge/engine_bridge.lua","t",env))()
    local release=bridge.Event.onLocalSpellTarget(function(value) delivered=value end)
    id=string.unpack(">I4","A085")
    callback(); assert(delivered==id)
    id=0; callback(); assert(delivered==0)
    release(); id=1; callback(); assert(delivered==0)
    bridge.Effect.setVisible(123,true); assert(visible)
    bridge.Effect.setVisible(123,false); assert(not visible)
    api.DzRegisterOnTargetLocal=nil
    assert(bridge.Event.onLocalSpellTarget(function() end)==nil)
end

local function setup(slope,hid)
    hid=hid or "H015"
    local w = makeWorld({0,1})
    local B = w.B
    local handles = {}
    local create = B.Effect.create
    B.Effect.create = function(path,x,y,opt)
        local fx = create(path,x,y,opt)
        handles[#handles+1] = fx
        return fx
    end
    B.Effect.setVisible = function(fx,on) fx.visible = on end
    B.Effect.move = function(fx,x,y,z) fx.x,fx.y,fx.z=x,y,z end
    B.Effect.setTransform = function(fx,a,pitch,sx,sy,sz)
        fx.yaw,fx.pitch,fx.sx,fx.sy,fx.sz=a,pitch,sx,sy,sz
    end
    B.Effect.getTerrainZ = function(x,y) return slope and .12*x-.06*y+8 or 0 end
    B.UI.isWindowActive = function() return not w.inactive end
    B.UI.getMouseTerrainXY = function() return w.mx,w.my end
    B.Event.onLocalSpellTarget = function(f)
        w.target=f
        return function() w.target=nil end
    end
    B.Event.onSpellEffect = function(_,f) w.native=f end
    w.world = w.load("modules.spire_world")
    w.world.init()
    w.world.init()
    w.skills = w.load("modules.spire_skills")
    w.entities = w.load("core.entity")
    w.balance = w.load("config.spire_balance_cfg")
    w.unit = B.Unit.create(0,hid,0,0)
    w.entities.bindHero(0,w.unit)
    w.st = w.skills.registerUnit(w.unit,{heroId=hid,pid=0})
    w.skills.syncLevelTo(w.unit,10)
    w.st.mana=w.st.maxMana
    w.mx,w.my=150,0
    function w.shown()
        local list = {}
        for _,fx in ipairs(handles) do
            if fx.alive and fx.visible then list[#list+1]=fx end
        end
        return list
    end
    function w.current()
        local visible
        for i=1,#handles do
            local fx=handles[i]
            if fx.alive and fx.visible then
                assert(not visible,"only one local overlay")
                visible=fx
            end
        end
        return visible
    end
    -- The passive owns two world-space models in addition to the 14 local guides.
    if hid == "H008" then
        assert(handles[15] == w.st.lotus[1].fx and handles[16] == w.st.lotus[2].fx)
    end
    assert(#handles==(hid=="H008" and 16 or 14) and not w.current())
    return w
end

local function boundary(key,slot,reach,angle,width)
    local w=setup()
    local u,st=w.unit,w.st
    local cfg=w.balance.heroes.H015.skills[slot]
    local originalMana=st.mana
    if key=="qWide" then w.skills.setFlag(u,"frost_claw") end
    w.target(cfg.id)
    w.step(.06)
    local fx=assert(w.current(),key)
    assert(fx.path=="wave\\vfx\\H015_Aim_"..key..".mdx")
    near(fx.x,0); near(fx.y,0); near(fx.yaw,0)
    assert(st.mana==originalMana and (st.cooldowns[slot] or 0)==0)
    local points={}
    local function sample(x,y,inside)
        local t=w.B.Unit.create(12,"e000",x,y)
        t.hp,t.maxHp=100000,100000
        w.entities.register(t,{tags={"enemy"}})
        points[#points+1]={x=x,y=y,expect=inside,unit=t}
    end
    sample(reach*.45,0,true)
    sample(reach,0,true)
    sample(reach+1,0,false)
    sample(-20,0,false)
    for _,side in ipairs({1,-1}) do
        if width then
            sample(reach*.7,side*width,true)
            sample(reach*.7,side*(width+1),false)
            sample(reach,side*width,true)
            sample(reach+1,side*width,false)
        else
            local function sector(d,a,hit)
                sample(d*math.cos(math.rad(a)),side*d*math.sin(math.rad(a)),hit)
            end
            sector(reach*.74,angle,true)
            sector(reach*.74,angle+1,false)
            sector(reach*.83,angle-7,true)
            sector(reach*1.11,angle-7,false)
        end
    end
    -- Visible spacing for the chart; retain the one-unit edge cases above as assertions.
    sample(reach*1.13,0,false)
    sample(reach*.67,0,true)
    for _,side in ipairs({1,-1}) do
        if width then
            sample(reach*.76,side*(width-37),true)
            sample(reach*.76,side*(width+37),false)
        else
            for _,delta in ipairs({-9,9}) do
                local a=math.rad(angle+delta)
                sample(reach*.63*math.cos(a),side*reach*.63*math.sin(a),delta<0)
            end
        end
    end
    local cast
    w.load("core.event_bus").on("ON_SPELL_CAST",function(ev) cast=ev end,1)
    w.native(u,cfg.id,w.mx,w.my,nil)
    assert(not w.current() and cast and cast.actualReach==reach and cast.castYaw==0)
    assert(cast.halfAngle==angle and cast.actualHalfW==width)
    if slot=="e" then w.step(.5) end
    for i,p in ipairs(points) do
        p.hit=p.unit.hp<p.unit.maxHp
        assert(p.hit==p.expect,key.." sample "..i)
        p.unit,p.expect=nil,nil
    end
    assert(#w.errors==0,table.concat(w.errors,"\n"))
    trace[#trace+1]={key=key,path=fx.path,reach=reach,half=angle,width=width,points=points}
end

boundary("q","q",280,55)
boundary("qWide","q",280,85)
boundary("w","w",680,30)
boundary("e","e",760,24)
boundary("r","r",650,nil,110)

-- R 的扩散中心是首刀命中者，随种子移动。不是光标，也不是矩形末端。
do
    local w=setup()
    local points={}
    local function sample(x,y,hit)
        local t=w.B.Unit.create(12,"e000",x,y)
        t.hp,t.maxHp=100000,100000
        w.entities.register(t,{tags={"enemy"}})
        points[#points+1]={x=x,y=y,expect=hit,unit=t}
        return t
    end
    local seed=sample(360,0,true)
    sample(500,150,true)
    sample(500,-150,true)
    sample(500,210,false)
    sample(500,-210,false)
    sample(670,0,true)
    sample(671,0,false)
    sample(713,0,false)
    local first
    w.load("core.event_bus").on("ON_WAVE_STEP",function(e)
        if e.phase=="rupture" then first=e end
    end,2)
    w.native(w.unit,"A088",150,0,nil)
    assert(seed.hp<seed.maxHp)
    for i=2,#points do assert(points[i].unit.hp==points[i].unit.maxHp) end
    points[1].x,seed.x=500,500
    w.step(.35)
    assert(not first)
    w.step(.05)
    assert(first and first.step==1 and first.tx==500 and first.radius==170)
    for i,p in ipairs(points) do
        p.hit=p.unit.hp<p.unit.maxHp
        assert(p.hit==p.expect,"spread sample "..i)
        p.unit,p.expect=nil,nil
    end
    trace[#trace+1]={key="spread",reach=650,cx=first.tx,cy=first.ty,radius=first.radius,
        points=points,path="wave/vfx/H015_FangCrack.mdx"}
end

do
    local w=setup(true)
    local u,st=w.unit,w.st
    local count=w.B.Effect._created
    u.x,u.y,u.facing=137,-168,90
    w.mx,w.my=u.x+1,u.y
    w.target("A085")
    near(w.current().yaw,90)
    w.mx,w.my=u.x,u.y-40
    w.step(.03)
    near(w.current().yaw,90) -- native backwards dead zone
    w.skills.setFlag(u,"frost_claw")
    w.step(.03)
    assert(w.current().path:find("qWide",1,true))
    w.target("A087")
    for j=0,35 do
        local a=math.rad(10*j)
        u.x,u.y=u.x+3,u.y-2
        w.mx,w.my=u.x+120*math.cos(a),u.y+120*math.sin(a)
        w.step(.03)
        local fx=assert(w.current())
        near(fx.x,u.x); near(fx.y,u.y); near(fx.sy,1)
        near(math.cos(math.rad(fx.yaw)),math.cos(a))
        near(math.sin(math.rad(fx.yaw)),math.sin(a))
        near(760*fx.sx*math.cos(math.rad(fx.pitch)),760)
        near(fx.z-760*fx.sx*math.sin(math.rad(fx.pitch)),
            w.B.Effect.getTerrainZ(u.x+760*math.cos(a),u.y+760*math.sin(a)))
    end
    assert(w.B.Effect._created==count and (st.cooldowns.e or 0)==0)
    w.target(0); assert(not w.current())
    w.target("A088"); assert(w.current())
    w.target("A001"); assert(not w.current())
    local modal=w.load("ui_core.ui_pool")
    local old=modal.topModal
    w.target("A085"); assert(w.current())
    modal.topModal=function() return "draft" end
    w.step(.03); assert(not w.current())
    w.target("A087"); assert(not w.current())
    modal.topModal=old
    st.skills.r=0
    w.target("A088"); assert(not w.current())
    w.B.Player.localId=function() return 1 end
    w.target("A085"); assert(not w.current())
    w.B.Player.localId=function() return 0 end
    w.target("A086"); w.inactive=true; w.step(.03); assert(not w.current())
    w.inactive=false; w.target("A086")
    w.mx=nil; w.step(.03); assert(not w.current())
    w.mx=600; w.step(.03); assert(w.current())
    w.world.clearRoomVisuals(); assert(not w.current())
    w.target("A086"); u.hp=0; w.step(.03); assert(not w.current())
    u.hp=100; w.target("A086"); assert(w.current())
    w.entities.bindHero(0,w.B.Unit.create(0,"H014",0,0))
    w.step(.03); assert(not w.current())
    w.load("core.match_state").finish("victory")
    assert(not w.target and w.B.Effect._active==0)
end
-- Drive every native point ID through the real world selection listener. Include
-- self, unit and wrong-form negatives, and assert that aiming never casts or moves.
do
    local b = dofile("scripts/config/spire_balance_cfg.lua")
    local count, covered = 0, 0
    for _, hid in ipairs(b.heroOrder) do
        local w = setup(false,hid)
        local st, u = w.st, w.unit
        local mana, made, any = st.mana, w.B.Effect._created, false
        local function check(aid,expected)
            w.target(aid)
            w.step(.03)
            assert((#w.shown()>0)==expected,hid.."/"..aid)
            if expected then count, any = count+1, true end
            assert(made==w.B.Effect._created and mana==st.mana and u.x==0 and u.y==0)
            w.target(0)
            assert(#w.shown()==0)
        end
        for _, slot in ipairs({"q","w","e","r","d"}) do
            local cfg = b.heroes[hid].skills[slot]
            if cfg then
                check(cfg.id,cfg.castRange>0 and cfg.id~="A029")
                if cfg.dragonId then
                    w.target(cfg.dragonId)
                    assert(#w.shown()==0)
                    st.dragonForm=true
                    check(cfg.dragonId,cfg.dragonRange>0)
                    w.target(cfg.id)
                    assert(#w.shown()==0)
                    st.dragonForm=false
                end
            end
        end
        if hid=="H011" then check("A069",false) end
        if any then covered=covered+1 end
        w.load("core.match_state").finish("defeat")
        assert(not w.target and w.B.Effect._active==0 and #w.errors==0)
    end
    assert(covered==17 and count==55, "point roster "..covered.."/"..count)
end

do
    local w=setup(true,"H007")
    w.mx,w.my=100,0
    w.target("A041")
    local bar,ring=table.unpack(w.shown())
    near(650*bar.sx*math.cos(math.rad(bar.pitch)),920)
    near(110*bar.sy,92)
    near(ring.x,100); near(ring.z,20); near(ring.sx*320,260)
    local function probe(x,y)
        local u=w.B.Unit.create(12,"e000",x,y)
        u.hp,u.maxHp=100000,100000
        w.entities.register(u,{tags={"enemy"}})
        return u
    end
    local edge, beyond = probe(920,92),probe(921,92)
    local inside,outside=probe(100,260),probe(100,261)
    w.native(w.unit,"A041",w.mx,w.my,nil)
    assert(#w.shown()==0 and edge.hp<edge.maxHp and inside.hp<inside.maxHp)
    assert(beyond.hp==beyond.maxHp and outside.hp==outside.maxHp)
end

do
    local w=setup(false,"H010")
    w.mx,w.my=1500,0
    w.target("A061")
    near(w.current().x,820); near(w.current().sx*320,330)
    w.st.skills.w=3
    w.skills.setFlag(w.unit,"dafeiyu_w_context")
    w.step(.03); near(w.current().sy*320,528)
    w.target("A063")
    w.st.skills.r=2
    w.step(.03); near(w.current().sx*320,549)
    w.target("A060")
    near(w.current().sy*110,145)
    w.skills.setFlag(w.unit,"dafeiyu_q_parallel")
    w.step(.03)
    local rays=w.shown()
    assert(#rays==3)
    near(rays[1].yaw,0); near(rays[2].yaw,22); near(rays[3].yaw,-22)
    w.mx=nil; w.step(.03); assert(#w.shown()==0)
end

do
    local w=setup(false,"H009")
    w.B.Unit.canStandAt=function(x,y) return x<360 end
    w.mx,w.my=600,0
    w.target("A057")
    local mark=w.current()
    assert(mark.path:find("AimPoint") and mark.x>0 and mark.x<360 and w.unit.x==0)
    local px=mark.x
    w.st.skills.e=3
    w.step(.03)
    near(w.current().sx*320,260)
    near(w.current().x,px)
    w.native(w.unit,"A057",600,0,nil)
    near(w.unit.x,px); assert(#w.shown()==0)
end

do
    local w=setup(false,"H013")
    w.target("A075"); assert(w.current().path:find("AimWing")); near(w.current().sx,1)
    w.st.wing={x=-170,y=0,left=3}
    w.step(.03); assert(#w.shown()==4)
    w.target("A076")
    local trail,cap,tip=table.unpack(w.shown())
    near(trail.sx*400,150); near(trail.sy*100,75)
    near(cap.x,0); near(tip.x,150); near(cap.sx*320,75)
    w.mx=0;w.step(.03); near(w.current().sx*320,75)
end

do
    local w=setup(false,"H012")
    w.target("A072")
    near(w.current().sx*320,330)
    w.st.mindRealm=true
    w.step(.03)
    local area,strip,cap=table.unpack(w.shown())
    near(area.x,150); near(strip.sx*400,150); near(cap.sx*320,w.balance.heroes.H012.skills.e.flightWidth)
    w.st.mindRealm=false; w.step(.03); assert(#w.shown()==1)
end

do
    local w=setup(false,"H005")
    w.st.dragonForm=true
    w.target("A035"); assert(w.current().path:find("AimBreath"))
    w.st.dragonForm=false
    w.step(.03); assert(#w.shown()==0)
end

-- H020 pre-aim reuses two existing lanes. A moving mouse changes neither the
-- stored E origin nor the synchronized point that arrives on SPELL_EFFECT.
do
    local w=setup(false,"H020")
    w.native(w.unit,"A112",0,300,nil)
    local shadow=assert(w.st.rainMirror)
    w.mx,w.my=360,0
    w.target("A110")
    local cuts=w.shown()
    assert(#cuts==2)
    local _,base,_,hw=w.balance.fangAim("r")
    near(cuts[1].y,300); near(cuts[1].yaw,math.deg(math.atan(-300,360)))
    near(cuts[2].y,0); near(cuts[2].yaw,0)
    near(cuts[2].sx*base,640); near(cuts[2].sy*hw,134)
    w.mx,w.my=0,1800; w.step(.03)
    near(cuts[2].sx*base,960); near(cuts[2].yaw,90)
    assert(w.st.rainMirror==shadow and shadow.x==0 and shadow.y==0)
    w.native(w.unit,"A110",360,0,nil)
    assert(#w.shown()==0 and not w.st.rainMirror and w.st.cooldowns.q>0)
end

if arg and arg[1]=="--gallery" then
    local rows = {}
    for _,case in ipairs({
        {"H007","A041",420}, {"H010","A060",570}, {"H005","A035",550},
        {"H013","A075",320}, {"H012","A072",560}, {"H014","A080",360}
    }) do
        local w=setup(false,case[1])
        local st=w.st
        if st.heroId=="H010" then w.skills.setFlag(w.unit,"dafeiyu_q_parallel") end
        if st.heroId=="H005" then st.dragonForm=true end
        if st.heroId=="H013" then st.wing={x=-300,y=-160,left=3} end
        if st.heroId=="H012" then st.mindRealm=true end
        w.mx,w.my=case[3],0
        w.target(case[2])
        local row={hero=st.heroId,id=case[2],models={}}
        for _,fx in ipairs(w.shown()) do
            row.models[#row.models+1]={path=fx.path,x=fx.x,y=fx.y,yaw=fx.yaw,sx=fx.sx,sy=fx.sy}
        end
        rows[#rows+1]=row
    end
    print(dofile("tools/ui_studio/json_codec.lua").encode(rows))
elseif arg and arg[1]=="--trace" then
    print(dofile("tools/ui_studio/json_codec.lua").encode(trace))
else
    print("PASS  17 heroes / 55 point IDs, composite guides, passive, H015 five aim profiles, H019 lane and return, H020 intersecting lanes, 90 hit probes, 8 spread samples, 36 slope headings, local cancel/cleanup")
end
