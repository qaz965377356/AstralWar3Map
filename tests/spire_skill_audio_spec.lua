package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local cfg = require "config.spire_balance_cfg"
local prefix = [[resource\SkillAudio\]]
local seen = {}

local function cast(id, slot, level)
    local w = makeWorld({0})
    local U = w.B.Unit
    local skills = w.load("modules.spire_skills")
    local hero = U.create(0,id,0,0,0)
    local st = skills.registerUnit(hero, {heroId=id, pid=0})
    st.skills[slot], st.mana, st.maxMana = level or 1, 500, 500
    local target = U.create(12,"nfoo",180,0,0)
    U.setMaxHp(target,100000,true)
    local sounds = {}
    w.B.PlaySoundAt = function(path,x,y,z,cd,opts)
        if path:sub(1,#prefix) == prefix then
            local cue = path:sub(#prefix+1)
            sounds[cue] = (sounds[cue] or 0) + 1
            seen[cue] = {x=x,y=y,cd=cd,opts=opts}
        end
    end
    w.load("modules.spire_world").init()
    local args = {tx=180,ty=0,enemies={target},allies={hero}}
    local ok, why = skills.cast(hero,slot,args)
    assert(ok,id..slot..tostring(why))
    local count = 0
    for _,n in pairs(sounds) do count = count+n end
    assert(not skills.cast(hero,slot,args), "cooldown")
    for _,n in pairs(sounds) do count = count-n end
    assert(count == 0, "a rejected cast cannot play another cue")
    return w, sounds, hero
end

local total = 0
for _,id in ipairs(cfg.heroOrder) do
    for _,slot in ipairs({"q","w","e","r"}) do
        local w, sounds = cast(id,slot)
        w.step(3)
        assert(#w.errors == 0, w.errors[1])
        local name = id.."_"..slot:upper()..".wav"
        local repeats = (id=="H007" and slot=="w") or (id=="H016" and slot=="e")
        assert(sounds[name] == (repeats and 3 or 1), name.." plays "..tostring(sounds[name]))
        total = total+1
    end
end
-- The final burst is level-dependent. Interrupted beams must release silently.
for _,test in ipairs({{1,false}, {2,false}, {3,true}, {3,false}}) do
    local level, cancel = table.unpack(test)
    local w,sounds,hero = cast("H009","r",level)
    w.step(4.4)
    assert(not sounds["H009_Nova.wav"],"early nova")
    if cancel then hero.hp=0 end
    w.step(.5)
    assert((sounds["H009_Nova.wav"] or 0) == ((level==3 and not cancel) and 1 or 0), "nova level/cancel")
    assert(#w.errors==0,w.errors[1])
end
local assets = 0
for cue,record in pairs(seen) do
    assets = assets+1
    assert(record.x and record.y and record.cd>0 and record.opts.volume<=105)
    local f = assert(io.open("map/resource/SkillAudio/"..cue,"rb"))
    local header = f:read(44)
    f:close()
    assert(header:sub(1,4)=="RIFF" and header:sub(9,12)=="WAVE")
    local fmt,channels,rate = string.unpack("<I2I2I4",header,21)
    assert(fmt==1 and channels==1 and rate==22050 and string.unpack("<I2",header,35)==16)
end
assert(assets == total+21, "missing second-stage audio")
for _,case in ipairs({
    {"H008","r","H008_Verdict.wav",cfg.heroes.H008.skills.r.phases[3].time},
    {"H011","r","H011_Impact.wav",cfg.heroes.H011.skills.r.impactStep*.05},
    {"H012","r","H012_Verdict.wav",1.15},
    {"H018","e","H018_Briar.wav",.45}, {"H018","r","H018_Crown.wav",.95},
    {"H016","r","H016_Sun.wav",cfg.heroes.H016.skills.r.step*.05},
    {"H020","q","H020_Contact.wav",.20},
    {"H020","w","H020_Turn.wav",.55},
    {"H020","r","H020_Spring.wav",.90},
    {"H020","r","H020_Signal.wav",1.05},
    {"H020","r","H020_Pearl.wav",1.60},
    {"H020","r","H020_Fall.wav",2.25},
    {"H019","q","H019_Return.wav",cfg.heroes.H019.skills.q.step*.05},
    {"H019","e","H019_Nova.wav",cfg.heroes.H019.skills.e.step*.05},
    {"H019","r","H019_Judgement.wav",cfg.heroes.H019.skills.r.step*.05},
}) do
    local id,slot,cue,delay = table.unpack(case)
    for _,cancel in ipairs({true,false}) do
        local w,sounds,hero = cast(id,slot)
        w.step(delay-.05)
        assert(not sounds[cue],"early "..cue)
        if cancel then hero.hp=0 end
        w.step(.05)
        assert((sounds[cue] or 0)==(cancel and 0 or 1),cue)
        assert(#w.errors==0,w.errors[1])
    end
end
print("PASS  skill audio for "..total.." casts, cooldowns, impact timing and cancellation")
