-- Exercise the production bridge with fake engine handles and a deterministic clock.
package.path="scripts/?.lua;scripts/?/init.lua;"..package.path
local time=0
local active={}
local make=function(path) local token={path=path} active[token]=true return token end
local xg={
    jass={CreateTimer=function()return {}end,TimerStart=function()end,TimerGetElapsed=function()return time end},
    japi={},UI={},Event={},Player={},Unit={},Timer={},
    Log={warn=function()end,info=function()end},Effect={
        create=make,attach=make,destroy=function(token)active[token]=nil end,
    }
}
package.loaded["xg.init"]=xg
local f=require("bridge.engine_bridge").Effect
local handles={}
local function remember(h)
    handles[#handles+1]=assert(h)
end
local function cleanup()
    for i=1,#handles do f.destroy(handles[i]) end
    handles={}
    assert(f.activeCount()==0 and next(active)==nil)
end
local opt={core=false}
remember(f.create("embers",1,3,opt))
assert(not f.create("embers",16,4,opt))
remember(f.create("embers",135,3,opt))
for i=3,28 do remember(f.attach("mark",{},"overhead",opt)) end
assert(not f.attach("mark",{},"overhead",opt))
assert(not f.create("cosmetic",512,19,opt))
remember(f.create("edge",0,0))
cleanup()
for i=1,64 do
    time=time+.3
    remember(f.create("detail",1,3,opt))
end
time=time+.3
assert(f.activeCount()==64 and not f.attach("mark",{},"overhead",opt))
assert(not f.create("embers",10,16,opt))
for i=65,96 do remember(f.attach("warning",{},"origin")) end
assert(f.activeCount()==96 and not f.create("extra",0,0,{core=true}))
assert(not f.attach("extra",{},"overhead"))
cleanup()
print("PASS  Effect admission: spatial deduplication, 28 burst, 64 non-core, 96 absolute, cleanup")
