package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local w = dofile("tests/spire_world_fixture.lua")({0})
local world = w.load("modules.spire_world")
local arena = w.load("config.spire_rooms_cfg").byId.arena_main
local fx, seen = w.B.Effect, {}
local create = fx.create
fx.create = function(path,x,y,opts)
    if path:find([[court\]],1,true) then
        seen[#seen+1] = {path,x,y}
    end
    return create(path,x,y,opts)
end
assert(arena.courtArt)
arena.courtArt = false
world.spawnArenaFountains(arena)
assert(#seen == 0 and fx._active == 4)
arena.courtArt = true
world.spawnArenaFountains(arena)
assert(#seen == 17 and fx._active == 21)
assert(seen[1][1] == [[court\Compass.mdx]] and seen[1][2]==0 and seen[1][3]==0)
for i,f in ipairs(arena.fountains) do
    local index = (i-1)*4+2
    for j,dist in ipairs({1216,2048,2950,2560}) do
        local p = seen[index+j-1]
        assert(p[2] == f.x*dist/2048 and p[3] == f.y*dist/2048)
    end
    assert(seen[index+1][1] == "court\\Well_"..f.id..".mdx")
end
for _,t in ipairs({0,480,900}) do world.tick(.5,{elapsedSec=t}) end
assert(#seen == 17)
world.spawnArenaFountains(arena)
assert(fx._active == 21)
world.clearRoomVisuals()
world.clearRoomVisuals()
assert(fx._active == 0)
fx.create = function() return nil end
world.spawnArenaFountains(arena)
world.clearRoomVisuals()
assert(fx._active == 0)
print("PASS  native floor, relief placement and cleanup")
