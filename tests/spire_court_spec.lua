package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local w = dofile("tests/spire_world_fixture.lua")({0})

local arena = w.load("config.spire_rooms_cfg").byId.arena_main
local fx, seen = w.B.Effect, {}
local live = {}
w.B.Scenery = {}
w.B.Scenery.create = function(path,x,y,opts)
    if path:find([[court\]],1,true) then
        seen[#seen+1] = {path,x,y,opts.yawDeg}
    end
    local h = {}
    live[h] = true
    return h
end
w.B.Scenery.destroy = function(h) assert(live[h]) live[h]=nil end
local world = w.load("modules.spire_world")
assert(arena.courtArt)
arena.courtArt = false
world.spawnArenaFountains(arena)
assert(#seen == 0 and fx._active == 4)
arena.courtArt = true
world.spawnArenaFountains(arena)
assert(#seen == 37 and fx._active == 4)
assert(seen[1][1] == [[court\Compass.mdx]] and seen[1][2]==0 and seen[1][3]==0)
for i,f in ipairs(arena.fountains) do
    local index = (i-1)*9+2
    for j,dist in ipairs({1216,2048,2950}) do
        local p = seen[index+j-1]
        assert(p[2] == f.x*dist/2048 and p[3] == f.y*dist/2048)
    end
    for n=0,5 do
        local piece = seen[index+3+n]
        local x,y = f.x/2048,f.y/2048
        local u = (n-2.5)*896
        assert(piece[1]=="court\\Rim_"..f.id.."_"..n..".mdx")
        assert(piece[2]==x*2560+y*u and piece[3]==y*2560-x*u and piece[4]==0)
    end
    assert(seen[index+1][1] == "court\\Well_"..f.id..".mdx")
end
for _,t in ipairs({0,480,900}) do world.tick(.5,{elapsedSec=t}) end
assert(#seen == 37)
world.spawnArenaFountains(arena)
assert(fx._active == 4)
world.clearRoomVisuals()
world.clearRoomVisuals()
assert(fx._active == 0)
assert(next(live)==nil)
w.B.Scenery.create = function() return nil end
world.spawnArenaFountains(arena)
world.clearRoomVisuals()
assert(fx._active == 0)
print("PASS  native floor, relief placement and cleanup")
