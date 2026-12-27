---战斗短音。每个文件独立节流，声音降级不会影响技能或奖励。
local Bridge = require "bridge.engine_bridge"
local Sound = {}
function Sound.cue(name, x, y, volume, pitch, cooldown)
    if not Bridge.PlaySoundAt then return end
    pcall(Bridge.PlaySoundAt, [[resource\CourtAudio\]] .. name .. ".wav",
        x or 0, y or 0, 52, cooldown or .09, {volume=volume or 76, pitch=pitch or 1})
end
return Sound
