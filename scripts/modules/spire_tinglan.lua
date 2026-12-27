-- 听澜：判定只用有序敌人列表与同步时钟。水珠和月门不参与检测。
local Bridge = require "bridge.engine_bridge"
local Balance = require "config.spire_balance_cfg"

local Rain = {}
local U = Bridge.Unit

function Rain.clear(st)
    st.rainMirror, st.rainGate, st.rainGuard, st.rainWSerial = nil, nil, nil, nil
end

-- 先卸下架势，再让自己的 50 ms 时钟结算反击。这里既可能位于原生
-- DAMAGED 回调，也可能位于 Boss 的伤害计算中，不能在此嵌套 Damage.fire。
function Rain.intercept(st, amount, current)
    local guard = st.rainGuard
    if not guard or amount <= 0 or not current(guard) then return amount end
    st.rainGuard = nil
    guard.blocked = true
    return amount * (1 - guard.cfg.reduction)
end

local function notice(c, phase, data)
    c.ops.emit(c.st, c.slot, phase, data)
end

local function blade(c, x, y, angle, reach, multiplier, echo)
    local dx, dy = math.cos(angle), math.sin(angle)
    local b = { x=x, y=y, angle=angle, reach=reach, ratio=multiplier, seen={}, echo=echo }
    notice(c, "cut", { fromX=x, fromY=y, tx=x+reach*dx, ty=y+reach*dy,
        yaw=angle, reach=reach, halfWidth=c.cfg.halfWidth, echo=echo })
    return b
end

-- 每道刃独立去重，包含边缘。只检测上个时点到当前时点扫过的部分，
-- 允许目标走出走廊，也允许玩家用两道不同方向的水刃夹击同一个敌人。
local function showContact(c, x, y, twin)
    -- Share a single visual footprint within a dense pack. Damage and
    -- confirmation are still per enemy. The twin mark has its own channel.
    local marks=twin and c.twinMarks or c.cutMarks
    local minDist=twin and 148 or 88
    for _,p in ipairs(marks) do
        if (x-p.x)^2+(y-p.y)^2<minDist^2 then return false end
    end
    marks[#marks+1]={x=x,y=y}
    return true
end

local function sweep(c, b, part)
    local cfg, ops = c.cfg, c.ops
    local step = b.reach / cfg.steps
    local ox = b.x + (part-1)*step*math.cos(b.angle)
    local oy = b.y + (part-1)*step*math.sin(b.angle)
    local cx = ox + .5*step*math.cos(b.angle)
    local cy = oy + .5*step*math.sin(b.angle)
    local group = ops.nearby(c, cx, cy, step/2+cfg.halfWidth, function(x, y)
        return c.api.corridor(x, y, ox, oy, b.angle, step, cfg.halfWidth, 1e-5)
    end)
    local targets = {}
    for _,u in ipairs(group) do
        if not b.seen[u] then
            b.seen[u] = true
            targets[#targets+1] = u
        end
    end
    local hits = ops.hit(c, targets, b.ratio)
    if not ops.current(c) then return end
    for _,u in ipairs(hits) do
        local count = (c.slashes[u] or 0)+1
        c.slashes[u] = count
        if count==1 and c.marks and c.marks[u] then
            local mx, my = U.getXY(u)
            c.linked[#c.linked+1] = { id=U.handleId(u), x=mx, y=my }
        end
        local x,y = U.getXY(u)
        if (count==2 or #c.cutMarks<3) and showContact(c,x,y,count==2) then
            notice(c, "contact", {tx=x, ty=y, yaw=b.angle, twin=count==2, echo=b.echo,
                accent=count==2 and #c.twinMarks==1 or count==1 and #c.cutMarks==1})
        end
    end
end

-- Pure geometry shared by the local aim guide and the synchronized cast.
function Rain.echoPath(cfg, shadow, tx, ty, fallback)
    local dx,dy=tx-shadow.x,ty-shadow.y
    local d=math.sqrt(dx*dx+dy*dy)
    return d<1 and fallback or math.atan(dy,dx), math.min(cfg.echoReach,math.max(cfg.castRange,d+20))
end

local function cut(c)
    local st, ev, cfg = c.st, c.event, c.cfg
    c.linked,c.slashes,c.cutMarks,c.twinMarks={},{},{},{}
    ev.actualReach, ev.actualHalfW = cfg.castRange, cfg.halfWidth
    local shadow = st.rainMirror
    st.rainMirror = nil
    c.marks = shadow and st.combo and st.combo.marks
    st.combo = nil
    local first = blade(c, c.ux, c.uy, c.angle, cfg.castRange, 1, false)
    local other
    if shadow then
        local angle,reach=Rain.echoPath(cfg,shadow,ev.tx,ev.ty,c.angle)
        local ratio = st.flags.rain_twin and cfg.echoAwake or cfg.echoRatio
        notice(c,"reflect",{tx=shadow.x,ty=shadow.y,yaw=angle})
        other = blade(c, shadow.x, shadow.y, angle, reach, ratio, true)
    end
    c.ops.timeline(c,function(frame)
        local part=frame-cfg.first+1
        if part<=0 then return end
        sweep(c, first, part)
        if other and c.ops.current(c) then sweep(c,other,part) end
        if part==cfg.steps then
            if c.ops.current(c) and #c.linked>0 then
                table.sort(c.linked, function(a,b) return a.id < b.id end)
                local x,y = c.linked[1].x, c.linked[1].y
                ev.combo={name=Balance.heroes.H020.combo.name,x=x,y=y,count=#c.linked}
                notice(c,"join",{tx=x,ty=y,combo=ev.combo})
            end
            return false
        end
    end)
end

local function step(c)
    local st,ev,cfg = c.st,c.event,c.cfg
    local x,y = c.api.leap(st.unit,st,c.ux,c.uy,ev.tx,ev.ty)
    local length = math.sqrt((x-c.ux)^2+(y-c.uy)^2)
    ev.tx, ev.ty, ev.actualReach, ev.actualHalfW = x,y,length,cfg.halfWidth
    st.combo=nil
    local mirror = {x=c.ux,y=c.uy,left=cfg.mirrorFrames*.05,serial=c.sequence}
    st.rainMirror=mirror
    notice(c,"step",{fromX=c.ux,fromY=c.uy,tx=x,ty=y,reach=length,halfWidth=cfg.halfWidth,
        duration=mirror.left, yaw=math.atan(y-c.uy,x-c.ux)})
    if length>=1 then
        local hits=c.ops.hit(c,c.ops.segment(c,c.ux,c.uy,x,y,cfg.halfWidth))
        if c.ops.current(c) and st.rainMirror==mirror then c.ops.combo(c,hits) end
    end
    -- Room logic ticks every 0.5 seconds. Use the cast clock so a late
    -- step in that tick still leaves the full four seconds to aim Q.
    c.ops.timeline(c,function(frame)
        if st.rainMirror~=mirror then return false end
        mirror.left=(cfg.mirrorFrames-frame)*.05
        if frame>=cfg.mirrorFrames then
            st.rainMirror,st.combo=nil,nil
            notice(c,"vanish",{tx=mirror.x,ty=mirror.y})
            c.api.skills.syncHeroSpec(st.unit)
            return false
        end
        if frame%2==0 then c.api.skills.syncHeroSpec(st.unit) end
    end)
end

local function guard(c)
    local st,cfg = c.st,c.cfg
    st.rainWSerial=c.sequence
    st.rainGuard=c
    local gate=st.rainGate
    if gate and gate.window and not gate.gold and c.ops.current(gate) then
        gate.gold,c.caught=true,true
    end
    notice(c,"guard",{tx=c.ux,ty=c.uy,yaw=c.angle,radius=cfg.radius,caught=c.caught})
    c.ops.timeline(c,function(frame)
        local release=c.blocked or (c.caught and (not gate or not gate.window))
        if frame<cfg.guardFrames and not release then return end
        if st.rainGuard==c then st.rainGuard=nil end
        local perfect=c.blocked or c.caught or false
        local x,y=U.getXY(st.unit)
        if perfect then
            c.api.skills.reduceCooldowns(st.unit,99,"q")
            if st.castSequence==c.sequence and U.setAnimation then U.setAnimation(st.unit,"spell slam") end
        end
        notice(c,"parry",{tx=x,ty=y,radius=cfg.radius,perfect=perfect,blocked=c.blocked,caught=c.caught})
        c.ops.hit(c,c.ops.nearby(c,x,y,cfg.radius),perfect and cfg.parryMult or 1)
        if c.ops.current(c) then c.api.skills.syncHeroSpec(st.unit) end
        return false
    end)
end

local function openGate(c)
    local st,cfg,ev=c.st,c.cfg,c.event
    local cooling = (st.cooldowns.w or 0)>.01 and st.skills.w>0
    local serial = st.rainWSerial
    local x,y=ev.tx,ev.ty
    c.frame=0
    st.rainGate=c
    notice(c,"open",{tx=x,ty=y,radius=cfg.radius})
    c.ops.timeline(c,function(frame)
        c.frame=frame
        if frame==cfg.cue then
            c.window=true
            notice(c,"pearl",{tx=x,ty=y})
        elseif frame==cfg.catch then
            c.window=false
            notice(c,"crest",{tx=x,ty=y,gold=c.gold or false})
        elseif frame==cfg.endFrame then
            if st.rainGate==c then st.rainGate=nil end
            notice(c,"close",{tx=x,ty=y})
            c.api.skills.syncHeroSpec(st.unit)
            return false
        end
        if frame==cfg.first or frame==cfg.second or frame==cfg.impact then
            if frame==cfg.first and cooling and serial==st.rainWSerial then
                -- Never clear a fresh W pressed after this R.
                c.api.skills.reduceCooldowns(st.unit,99,"w")
            end
            local final=frame==cfg.impact
            local ratio=(frame==cfg.first and .18) or (not final and .22) or .60
            local bonus=st.flags.rain_golden and cfg.goldAwake or cfg.goldRatio
            if final and c.gold then ratio=ratio+bonus end
            notice(c,final and "deluge" or "tide",{tx=x,ty=y,radius=cfg.radius,
                gold=c.gold or false,second=frame==cfg.second})
            c.ops.hit(c,c.ops.nearby(c,x,y,cfg.radius),ratio)
        end
        if c.ops.current(c) and (frame%2==0 or frame==cfg.cue) then
            c.api.skills.syncHeroSpec(st.unit)
        end
    end)
end

local actions={q=cut,w=guard,e=step,r=openGate}
function Rain.cast(c,api,ops)
    c.api,c.ops=api,ops
    actions[c.slot](c)
end

function Rain.fill(st,spec)
    local gate=st.rainGate
    spec.rainMirror=st.rainMirror and st.rainMirror.left or 0
    spec.rainGuard=st.rainGuard~=nil
    spec.rainWindow=gate and gate.window or false
    spec.rainGold=gate and gate.gold or false
    spec.rainBeat=gate and math.max(0,(gate.cfg.catch-gate.frame)*.05) or 0
    spec.rainDew=(st.waveProgress and st.waveProgress.dew) or 0
    spec.rainTwin=st.flags.rain_twin and 100 or 65
end

return Rain
