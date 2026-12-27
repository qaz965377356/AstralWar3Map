---掠星。只在真实攻击到点时判定，由伤害方提供同一组圆心和半径。
---人在预告内起步，落地时躲过整组伤害、留在原危险圈外沿，才会得到一次反击。
local Bridge = require "bridge.engine_bridge"
local Match = require "core.match_state"
local Entity = require "core.entity"
local Damage = require "core.damage_pipeline"
local Buffs = require "core.buff_manager"
local Attr = require "core.attr_manager"
local Skills = require "modules.spire_skills"
local Sound = require "modules.spire_sound"
local Bus = require "core.event_bus"
local cfg = require("config.spire_balance_cfg").graze
local Graze = {}
local U = Bridge.Unit

local function valid(pid, hero)
    if Match.isOver() or not hero or not U.isAlive(hero) or Entity.getHero(pid) ~= hero then return end
    local st = Skills.getState(hero)
    if st and st.pid == pid and not st.isAI then return st end
end

local function distance2(x,y,p)
    return (x-p.x)^2 + (y-p.y)^2
end

-- The caller owns this ticket. Discarding an interrupted telegraph needs
-- neither a timer nor a global list. Never key the reward on a VFX handle.
function Graze.watch(source, pids, points, radius)
    local shot = {source=source, radius=radius, points={}, runners={}}
    for i=1,#points do shot.points[i]={x=points[i].x,y=points[i].y} end
    for i=1,#pids do
        local pid=pids[i]
        local hero=Entity.getHero(pid)
        local st=valid(pid,hero)
        if st then
            local x,y=U.getXY(hero)
            local inside={}
            for j=1,#shot.points do
                if distance2(x,y,shot.points[j]) <= radius*radius then inside[j]=true end
            end
            shot.runners[#shot.runners+1]={pid=pid,unit=hero,state=st,life=st.lifeEpoch,inside=inside}
        end
    end
    return shot
end

local function edge(shot, runner, x, y)
    local r2, outer = shot.radius^2, (shot.radius*cfg.outer)^2
    local eligible=false
    for i=1,#shot.points do
        local d=distance2(x,y,shot.points[i])
        if d<=r2 then return false end
        if runner.inside[i] and d<=outer then eligible=true end
    end
    return eligible
end

local function earn(runner,x,y)
    local st=runner.state
    if Buffs.get(runner.unit,cfg.key) then return false end
    Buffs.apply(runner.unit,{key=cfg.key, duration=cfg.seconds, maxStacks=1, data={owner=st}})
    if not Buffs.get(runner.unit,cfg.key) then return false end
    st.grazeEarned=(st.grazeEarned or 0)+1
    if Bridge.Effect and Bridge.Effect.floatText then
        Bridge.Effect.floatText("掠星  ·  下一招反击",x,y,
            {r=255,g=222,b=119,size=.025,z=83,lifespan=1.35,priority=true})
    end
    Sound.cue("Catch",x,y,78)
    Bus.emit("ON_GRAZE", {pid=runner.pid,unit=runner.unit,kind="earn",x=x,y=y})
    return true
end

function Graze.resolve(shot)
    if not shot or shot.used then return 0 end
    shot.used=true
    if Match.isOver() or not U.isAlive(shot.source) then return 0 end
    local n=0
    for i=1,#shot.runners do
        local runner=shot.runners[i]
        local st=valid(runner.pid,runner.unit)
        if st and st==runner.state and st.lifeEpoch==runner.life then
            local x,y=U.getXY(runner.unit)
            if edge(shot,runner,x,y) and earn(runner,x,y) then n=n+1 end
        end
    end
    return n
end

function Graze.remaining(hero)
    local h=hero and Buffs.get(hero,cfg.key)
    return h and math.max(0,h.expireTick*.1) or 0
end

local function targetAt(unit,x,y)
    local owner=Bridge.Player.owner(unit)
    local list=Skills.sortedEnemiesInRange(owner,x,y,cfg.search)
    local closest, best
    for i=1,#list do
        local other=list[i]
        -- The query already sorts by handle id. Strict < preserves that tie breaker.
        if other~=unit and not Entity.hasTag(other,"ally") and Entity.getHeroPid(other)==nil
            and not (U.isStructure and U.isStructure(other))
            and (not U.isEnemy or U.isEnemy(other,owner)) then
            local px,py=U.getXY(other)
            local d=(px-x)^2+(py-y)^2
            if not best or d<best then closest,best=other,d end
        end
    end
    return closest
end

local function reflect(hero,victim)
    local ax,ay=U.getXY(hero)
    local x,y=U.getXY(victim)
    local length=math.sqrt((x-ax)^2+(y-ay)^2)
    local fx=Bridge.Effect
    if fx and fx.timed then
        if length>30 then
            local z=fx.getTerrainZ and fx.getTerrainZ(ax,ay) or 0
            local dz=z-(fx.getTerrainZ and fx.getTerrainZ(x,y) or 0)
            fx.timed([[starcourt\vfx\Retort.mdx]],ax,ay,.49,{
                z=z, yawDeg=math.deg(math.atan(y-ay,x-ax)), pitchDeg=math.deg(math.atan(dz,length)),
                scaleX=math.sqrt(length^2+dz^2)/600, scaleY=1, scaleZ=1, pathEnd={x,y,z-dz}
            },{core=false})
        end
        fx.timed([[starcourt\vfx\Starcut.mdx]],x,y,.57,.90,{core=false})
    end
    Sound.cue("Retort",x,y,77)
end

function Graze.onCast(evt)
    if not evt or evt.pid==nil or evt.isAI or not cfg.slots[evt.slot] then return false end
    local hero=evt.unit or evt.caster
    local st=valid(evt.pid,hero)
    local buff=st and Buffs.get(hero,cfg.key)
    if not buff or buff.data.owner~=st then return false end
    local x,y=U.getXY(hero)
    local victim=targetAt(hero,evt.tx or x,evt.ty or y)
    if not victim then return false end
    -- Consume before entering the damage pipeline. No elemental reaction,
    -- spell crit, tactic trigger or mana refund can be repeated by the star.
    Buffs.remove(hero,cfg.key)
    local totals=Attr.getTotal(st.attrKey) or {}
    local raw=math.floor(cfg.base + cfg.perLevel*(st.level or 1) + cfg.attackRatio*(totals.dmg or 0) + .5)
    raw=math.max(cfg.minimum,math.min(cfg.maximum,raw))
    st.grazeSpent=(st.grazeSpent or 0)+1
    reflect(hero,victim)
    local dealt=Damage.fire({source=hero,target=victim,amount=raw,type="magic",
        isSecondary=true,skipPipelineSpellAmp=true,skipElement=true})
    Bus.emit("ON_GRAZE",{pid=evt.pid,unit=hero,kind="spend",target=victim,raw=raw,dealt=dealt})
    return true
end

return Graze
