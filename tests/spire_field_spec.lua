package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")

local function field(index,disabled)
    local w=makeWorld({0,1})
    local F,U=w.B.Effect,w.B.Unit
    local E=w.load("core.entity")
    local events=w.load("modules.spire_events")
    local S=w.load("modules.spire_skills")
    F.getTerrainZ=function(x,y)return .12*x-.09*y+4 end
    F.setTransform=function(e,yaw,pitch,sx,sy,sz)
        assert(e.alive)
        e.yaw,e.pitch,e.sx,e.sy,e.sz=yaw,pitch,sx,sy,sz
    end
    F.move=function(e,x,y,z)e.x,e.y,e.z=x,y,z end
    if disabled then F.create=function()return nil end end
    local def=w.load("config.spire_balance_cfg").survival.events[index]
    local st={elapsedSec=def.time,eventsWon=0,eventIndex=index,humanPids={0,1},
        roomEnemies={},stardust={[0]=0,0},relicQueue={[0]={},{}}}
    local function player(pid)
        local u=U.create(pid,"H001",2000,0,0)
        E.register(u,{kind="hero",pid=pid,tags={hero=true,ally=true}})
        E.bindHero(pid,u)
        S.registerUnit(u,{pid=pid,heroId="H001"})
        U.setMaxHp(u,1003,true)
        return u
    end
    local a,b=player(0),player(1)
    local function advance(seconds)
        st.elapsedSec=st.elapsedSec+seconds
        events.tick(st,seconds)
        assert(#w.errors==0,w.errors[1])
    end
    advance(0)
    return w,st,assert(st.fieldEvent),events,a,b,advance,player
end

-- Slope alignment is visual. Rotated and projected points have exactly the requested XY radius.
do
    local w=makeWorld({0})
    local surface=w.load("modules.spire_surface")
    local z=function(x,y)return .21*x-.11*y+12 end
    w.B.Effect.getTerrainZ=z
    for _,radius in ipairs({80,230,490,760,850}) do
        local opts=surface.options(17,51,radius,200)
        local a,b=math.rad(opts.yawDeg),math.rad(opts.pitchDeg)
        for i=0,19 do
            local t=i*math.pi/10
            local h,v=200*math.cos(t)*opts.scaleX,200*math.sin(t)*opts.scaleY
            local x=h*math.cos(b)*math.cos(a)-v*math.sin(a)
            local y=h*math.cos(b)*math.sin(a)+v*math.cos(a)
            assert(math.abs(math.sqrt(x*x+y*y)-radius)<1e-6)
            assert(math.abs(opts.z-h*math.sin(b)-z(17+x,51+y)-2)<1e-6)
        end
    end
    w.B.Effect.getTerrainZ=nil
    assert(surface.options(0,0,100,200).scale==.5)
end
for _,disabled in ipairs({false,true})do
    do
        local w,st,ev,events,a,b,step=field(7,disabled)
        local fx=ev.fx
        assert(ev.radius==850 and ev.count==0)
        a.x,b.x=842.5,842.5
        step(.5)
        assert(ev.fx==fx and ev.radius==842.5 and ev.count==.5)
        if not disabled then
            assert(fx.path:find("WardOrbit") and math.abs(fx.sy*600-ev.radius)<1e-5)
            assert(math.abs(fx.sx*600*math.cos(math.rad(fx.pitch))-ev.radius)<1e-5)
        end
        step(.5)
        assert(ev.count==.5)
        b.x=300
        for j=1,10 do step(.5) end
        assert(ev.count==5.5)
        a.x,b.x=400,1800
        for j=1,13 do step(.5) end
        assert(st.eventsWon==1 and st.stardust[1]==900 and not st.fieldEvent)
        assert(w.B.Effect._active==0)
    end
    do
        local w,st,ev,events,a,b,step=field(7,disabled)
        st.elapsedSec=ev.def.time+39.5
        step(.5)
        assert(ev.radius==300 and ev.count==0)
        a.x=301
        step(.5)
        assert(ev.count==0)
        a.x=300
        step(.5)
        assert(ev.count==.5)
        step(1)
        assert(st.eventsWon==0 and not st.fieldEvent and w.B.Effect._active==0)
    end
    do
        local w,st,ev,events=field(4,disabled)
        local function kill(x,y,kind)
            local u=w.B.Unit.create(12,"nfoo",x,y,0)
            events.onKill(st,u,kind)
            events.onKill(st,u,kind)
        end
        kill(760.01,0,"normal")
        kill(0,0,"elite")
        assert(ev.count==0)
        for j=0,7 do
            assert(ev.count==j)
            if not disabled then
                assert(ev.fx.path:find("Rift"..j.."%.mdx") and w.B.Effect._active==1)
            end
            kill(0,-760,"normal")
        end
        assert(st.eventsWon==1 and not st.fieldEvent and w.B.Effect._active==0)
        assert(#st.relicQueue[0]==1 and st.stardust[1]==300)
    end
    do
        local w,st,ev,events,a,b,step,player=field(5,disabled)
        a.x,b.x=ev.x,ev.x
        step(.5)
        assert(ev.offers[0] and ev.offers[1] and a.hp==1003)
        a.x=ev.x-264
        w.step(.1)
        a.x=ev.x
        assert(not ev.offers[0] and ev.offers[1])
        step(.5)
        a.hp=0
        w.step(.1)
        a.hp=1003
        step(.5)
        step(.5)
        assert(b.hp==753 and ev.count==1 and ev.claimed[1] and a.hp==1003)
        local other=player(0)
        other.x=ev.x
        step(.5)
        assert(ev.offers[0].hero==other and other.hp==1003)
        step(.5)
        other.hp=250
        step(.5)
        assert(not ev.offers[0] and other.hp==250)
        other.hp=251
        for i=1,4 do step(.5) end
        assert(other.hp==1 and b.hp==753 and ev.count==2)
        assert(#st.relicQueue[1]==1 and #st.relicQueue[0]==1 and st.eventsWon==0)
        st.elapsedSec=ev.ends-.5
        step(.5)
        assert(st.eventsWon==1 and ev.guard.cancelled and w.B.Effect._active==0)
    end
end
print("PASS  field: projected radius, relay, boundary, rift states, offering interruption, hero swap, two users, VFX disabled")
