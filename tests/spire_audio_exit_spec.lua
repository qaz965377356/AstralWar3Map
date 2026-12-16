package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path

-- 穿过真实 Bridge、XG.Player，仅模拟原生 JASS 边界。
local music, result, dialog, shown, scores
local jass = {
    GetLocalPlayer = function() return 0 end,
    SetMusicVolume = function(n) music = n end,
    Player = function(pid) return pid end,
    ConvertPlayerGameResult = function(n) return n end,
    RemovePlayer = function(p,r) assert(p == 0); result = r end,
    DialogCreate = function() dialog = {}; return dialog end,
    DialogSetMessage = function(d,m) assert(d == dialog and #m > 0) end,
    DialogAddQuitButton = function(d,flag) assert(d == dialog); scores = flag end,
    DialogDisplay = function(dpid,d,show)
        assert(d == dialog and show)
        shown = (shown or "") .. dpid
    end,
}
local env = setmetatable({}, {__index=_G})
local xg = {jass=jass,japi={},Log={info=function() end}}
env.require = function(k)
    if k == "jass.common" then return jass end
    assert(k == "xg.init", k)
    return xg
end
xg.Player = assert(loadfile("scripts/xg/player.lua","t",env))()
local bridge = assert(loadfile("scripts/bridge/engine_bridge.lua","t",env))()
bridge.setMusicVolume(.30)
bridge.setMasterVolume(.50)
assert(music == 19)
bridge.setMusicVolume(0,1)
assert(music == 19)
bridge.setMusicVolume(0,0)
bridge.setMasterVolume(1)
assert(music == 0)
bridge.setMusicVolume(2,0)
assert(music == 127)
bridge.setMusicVolume(-1,0)
assert(music == 0)

local path = [[resource\music\Starfall.mp3]]
local creates, starts, stops, fallback = 0,0,0,0
local check, soundVolume, playing
bridge.Timer = {after=function(delay,fn) assert(delay==3); check=fn end}
jass.CreateSound = function(file,loop,spatial,limited)
    assert(file == path and loop and not spatial and not limited)
    creates = creates + 1
    return {}
end
jass.SetSoundDuration = function(s,ms) s.duration = ms end
jass.SetSoundChannel = function(s,n) s.channel = n end
jass.SetSoundPitch = function(s,pitch) s.pitch = pitch end
jass.SetSoundVolume = function(_,v) soundVolume = v end
jass.StartSound = function(s)
    assert(s.duration == 128000 and s.channel == 0 and s.pitch == 1)
    starts = starts + 1
end
jass.GetSoundIsPlaying = function() return playing end
jass.PlayMusic = function(file) assert(file == path); fallback = fallback+1 end
jass.StopSound = function(_,destroy,fade) assert(destroy and fade); stops = stops+1 end
bridge.setMasterVolume(.5)
bridge.setMusicVolume(.5)
bridge.startBackgroundMusic(path,128000)
bridge.startBackgroundMusic(path,128000)
playing = true
check()
assert(creates == 1 and starts == 1 and soundVolume == 32 and fallback == 0)
bridge.setMusicVolume(0,1)
assert(soundVolume == 32)
bridge.setMusicVolume(0,0)
assert(soundVolume == 0)
bridge.setMusicVolume(.5,0)
assert(soundVolume == 32)
bridge.stopBackgroundMusic()
bridge.stopBackgroundMusic()
assert(stops == 1)
playing = false
bridge.startBackgroundMusic(path,128000)
check()
bridge.setMusicVolume(.75)
assert(fallback == 1 and music == 48 and soundVolume == 0)
bridge.stopBackgroundMusic()
bridge.startBackgroundMusic(path,128000)
bridge.stopBackgroundMusic()
check()
assert(fallback == 1 and stops == 3)
jass.CreateSound = function() return nil end
bridge.startBackgroundMusic(path,128000)
check()
assert(fallback == 2)
bridge.stopBackgroundMusic()

-- A managed cast can be interrupted. Its warmup handle is distinct from the audible one.
local castPath = [[resource\Crimson\Audio\Nightfall.wav]]
assert(not bridge.startCastSound(castPath,0,0,86))
local stopped, last, auto = {}, nil, nil
jass.CreateSound = function(file,loop)
    assert(file==castPath and not loop)
    return {}
end
jass.StartSound = function(sound) last=sound end
jass.StopSound = function(sound,destroy,fade)
    assert(destroy and not fade and not stopped[sound])
    stopped[sound]=true
end
jass.KillSoundWhenDone = function(sound) auto=sound end
local stop = bridge.startCastSound(castPath,0,0,86)
assert(stop and last and not stopped[last] and not auto and soundVolume==43)
stop()
stop()
assert(stopped[last])
assert(bridge.PlaySoundAt(castPath,0,0,0) and auto==last)

local player = bridge.Player
assert(player.finishGame(0,true,"",false) and result == 0)
assert(not player.endGame())
jass.EndGame = function() error("engine rejected exit") end
assert(not player.endGame())
jass.EndGame = function(flag) assert(flag) end
assert(player.endGame())
player.showScoreDialog({0,2})
assert(shown == "02" and scores)

local w = dofile("tests/spire_world_fixture.lua")({0,1})
local level, target
w.B.setMusicVolume = function(n,p) level,target = n,p end
local live = false
w.B.startBackgroundMusic = function(file,ms) assert(file==path and ms==128000); live=true end
w.B.stopBackgroundMusic = function() live=false end
w.load("modules.main").start()
assert(level == .5 and target == nil and not live)
w.step(.75)
assert(live)
local function chat(s)
    for _,c in ipairs(w.chats) do if c.prefix == "-" then c.fn(1,s) end end
end
chat("-bgm 0")
assert(level == 0 and target == 1)
chat("-bgm 250")
assert(level == 1)
chat("-bgm invalid")
assert(level == 1)
w.load("core.match_state").finish("victory")
assert(not live)
print("PASS  local BGM level, player 0, native result, exit failure and score dialog")
