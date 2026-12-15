---清玄独立剑位。计时与伤害只依赖同步施法，模型句柄、地面高度只参与表现。
local Bridge = require "bridge.engine_bridge"
local Balance = require "config.spire_balance_cfg"
local Damage = require "core.damage_pipeline"
local Buff = require "core.buff_manager"
local Bus = require "core.event_bus"
local Match = require "core.match_state"

local Lotus = {}
local cfg = Balance.heroes.H008
local passive = cfg.flyingSwords
local models = {
    [[swordimmortal\models\AzureJian.mdx]],
    [[swordimmortal\models\DawnJian.mdx]],
}
local step = .03
local U, FX = Bridge.Unit, Bridge.Effect

local function cancel(t)
    if t and t.cancel then t.cancel() end
end

function Lotus.clear(st)
    local set = st and st.lotus
    if not set then return end
    st.lotus = nil
    cancel(set.timer)
    for i = 1, 2 do
        local blade = set[i]
        cancel(blade.strike)
        cancel(blade.recall)
        if blade.fx then FX.destroy(blade.fx) end
    end
    for i = 1, #set.waves do cancel(set.waves[i]) end
end

local function valid(st, set)
    return st.lotus == set and not Match.isOver() and U.isAlive(st.unit)
end

local function dock(unit, side, clock)
    local x, y = U.getXY(unit)
    local facing = U.getFacing and U.getFacing(unit) or 0
    local yaw = math.rad(facing)
    local dx, dy = math.cos(yaw), math.sin(yaw)
    local pulse = side * math.sin(clock * 3.2)
    local width = side * (49 + 2 * pulse)
    -- 避开默认俯视机位的视线轴，否则侧身时一把剑只剩剑尖。
    local heading = facing + 125*side
    local front = math.max(0, -math.sin(math.rad(heading)))
    return x - 48*dx - width*dy, y - 48*dy + width*dx, 113 + 5*pulse,
        heading, -59 - 32*front^4 + 3*pulse
end

local function lerp(a, b, t)
    return a + (b-a)*t
end

local function position(unit, set, blade)
    local side = blade.side
    local x, y, z, yaw, pitch = dock(unit, side, set.clock)
    if not blade.away then return x, y, z, yaw, pitch end

    local age = set.clock - blade.start
    local dx, dy = blade.tx - blade.x, blade.ty - blade.y
    local angle = math.atan(dy, dx)
    if not blade.landed then
        local p = math.min(1, age / passive.hitTime)
        local arch = math.sin(p * math.pi)
        local bend = side * 40 * arch
        return blade.x + dx*p - bend*math.sin(angle), blade.y + dy*p + bend*math.cos(angle),
            lerp(blade.z, 52, p) + 50*arch, math.deg(angle) + 12*side*math.cos(p*math.pi),
            lerp(-22, 34, p)
    end
    -- 命中后剑尖向下悬停。最后半秒追向不断移动、转身的主人。
    local remaining = passive.returnTime - age
    if remaining >= .54 then
        local p = math.min(1, (age-passive.hitTime)/.21)
        return blade.tx, blade.ty, 52 + 8*p + 3*math.sin(age*5),
            math.deg(angle), lerp(34, 81, math.max(0,p))
    end
    local t = math.min(1, math.max(0, 1 - remaining/.54))
    local p = t*t*(3-2*t)
    local arch = math.sin(math.pi*p)
    local a = math.atan(y-blade.ty, x-blade.tx)
    local heading = math.deg(a)
    local diff = (yaw-heading+180)%360-180
    return lerp(blade.tx,x,p) - side*72*arch*math.sin(a),
        lerp(blade.ty,y,p) + side*72*arch*math.cos(a),
        lerp(60,z,p) + 82*arch, heading + diff*p^3, lerp(81,pitch,math.min(1,t*1.9))
end

local function show(unit, set, i)
    if not FX or not FX.create or not FX.move or not FX.setTransform then return end
    local b = set[i]
    local x,y,z,yaw,pitch = position(unit,set,b)
    if not b.fx and (not b.retry or set.clock >= b.retry) then
        b.retry = set.clock + .5
        b.fx = FX.create(models[i],x,y,{core=true, movingProjectile=true})
    end
    if b.fx then
        FX.move(b.fx, x,y,z + (FX.getTerrainZ and FX.getTerrainZ(x,y) or 0))
        FX.setTransform(b.fx,yaw,pitch,1,1,1)
    end
end

function Lotus.start(st)
    if st.heroId ~= "H008" or st.lotus or Match.isOver() or not U.isAlive(st.unit) then return end
    local set = { {side=1}, {side=-1}, clock=0, next=1, waves={} }
    st.lotus = set
    for i=1,2 do show(st.unit,set,i) end
    set.timer = Bridge.Timer.every(step, function()
        if not valid(st,set) then
            if st.lotus == set then Lotus.clear(st) end
            return false
        end
        set.clock = set.clock + step
        for i=1,2 do
            local b = set[i]
            if b.target and not b.landed and U.isAlive(b.target) then b.tx,b.ty = U.getXY(b.target) end
            show(st.unit,set,i)
        end
    end)
end

function Lotus.read(st, spec)
    local set = st.lotus
    spec.ready = 0
    for i=1,2 do
        local b = set and set[i]
        if b and not b.away then spec.ready = spec.ready + 1 end
        local remaining = b and b.away and math.max(.01, passive.returnTime - (set.clock-b.start)) or 0
        if i == 1 then spec.azure = remaining else spec.dawn = remaining end
    end
    spec.giantReady = st.flags.si_q_instant_giant or (st.qiStacks or 0) >= 1
    spec.nextElement = st.flags.si_w_twin_blades and "twin" or st.swordElementIdx == 2 and "fire" or "thunder"
    spec.shieldRemain = math.floor(st.shield or 0)
end

-- targets 已按 handleId 排好。同距离保留先到的那个，不能由特效创建结果决定选敌。
function Lotus.launch(st, tx, ty, targets, raw, syncMana, syncSpec)
    Lotus.start(st)
    local set = st.lotus
    if not set or not valid(st,set) then return end
    local i = set.next
    if set[i].away then i = 3-i end
    local b = set[i]
    if b.away then return end
    local target, nearest = nil, math.huge
    for n=1,#targets do
        if U.isAlive(targets[n]) then
            local x,y = U.getXY(targets[n])
            local d = (x-tx)^2 + (y-ty)^2
            if d < nearest then nearest, target = d, targets[n] end
        end
    end
    if target then tx,ty = U.getXY(target) end
    b.x,b.y,b.z = dock(st.unit,b.side,set.clock)
    b.start, b.tx, b.ty = set.clock, tx, ty
    b.away, b.landed, b.target, set.next = true, false, target, 3-i
    show(st.unit,set,i)
    -- 两个独立的精确定时点，跟随插值帧不参与伤害和充能判定。
    b.strike = Bridge.Timer.after(passive.hitTime,function()
        if not valid(st,set) then return end
        b.strike, b.target, b.landed = nil, nil, true
        if not target or not U.isAlive(target) then return end
        b.tx,b.ty = U.getXY(target)
        show(st.unit,set,i)
        Bus.emit("ON_LOTUS_STRIKE", {kind="hit",x=b.tx,y=b.ty,index=i})
        Damage.fire({source=st.unit,target=target,amount=raw,type="magic",
            isSkill=true,isSecondary=true,skipPipelineSpellAmp=true})
    end)
    b.recall = Bridge.Timer.after(passive.returnTime,function()
        if not valid(st,set) then return end
        b.recall,b.away,b.landed = nil,false,false
        show(st.unit,set,i)
        if Buff.get(st.unit,"si_lotus_heart") then
            st.mana = math.min(st.maxMana, st.mana + cfg.skills.e.refund)
            syncMana(st.unit,st)
        end
        syncSpec(st.unit)
        local x,y = dock(st.unit,b.side,set.clock)
        Bus.emit("ON_LOTUS_STRIKE", {kind="back",x=x,y=y,index=i})
    end)
    return i
end

-- 后两拍由同一地面落点重新选敌。离开剑阵能躲开，后进入的敌人也会受击。
function Lotus.field(st, tx, ty, radius, pool, raw, enemies, amplify, onHit)
    local set = st.lotus
    if not set then return end
    for n = 1,#set.waves do cancel(set.waves[n]) end
    local phases = cfg.skills.r.phases
    for n=2,#phases do
        local phase = phases[n]
        set.waves[n-1] = Bridge.Timer.after(phase.time,function()
            if not valid(st,set) then return end
            Bus.emit("ON_LOTUS_STRIKE", {kind="field",phase=n,x=tx,y=ty,radius=radius})
            local group = enemies(Bridge.Player.owner(st.unit),tx,ty,radius,pool)
            for j=1,#group do
                if not valid(st,set) then return end
                local target = group[j]
                local amount = amplify(target,math.max(1,math.floor(raw*phase.ratio)))
                local dealt = Damage.fire({source=st.unit,target=target,amount=amount,type="magic",
                    element=cfg.skills.r.element,isSkill=true,skipPipelineSpellAmp=true})
                if dealt and dealt > 0 then onHit() end
            end
        end)
    end
end

return Lotus
