---只给圆形地表特效选姿态。局部高度不得用于选敌、计时、奖励或句柄数量。
local Bridge = require "bridge.engine_bridge"
local Surface = {}

function Surface.options(x, y, radius, authored, opts)
    opts = opts or {}
    local scale = radius / authored
    opts.scale, opts.groundPlane = scale, true
    local probe = Bridge.Effect and Bridge.Effect.getTerrainZ
    if not probe then return opts end
    local function height(a,b) return probe(a,b) or 0 end
    local d = math.min(150, radius*.72)
    if d <= 0 then return opts end
    local gx = (height(x+d,y) - height(x-d,y))/(2*d)
    local gy = (height(x,y+d) - height(x,y-d))/(2*d)
    local gradient = math.sqrt(gx*gx + gy*gy)
    local slope = math.min(.38, gradient)
    local z = height(x,y)
    local residual = 0
    for i=0,7 do
        local a = i * math.pi/4
        local dx, dy = radius*math.cos(a), radius*math.sin(a)
        residual = math.max(residual, height(x+dx,y+dy)-z-gx*dx-gy*dy)
    end
    -- Pitch tilts local X uphill. Projecting the stretched X into XY preserves the radius.
    opts.z = z + 2 + math.min(15, residual)
    if gradient > .0001 then
        opts.yawDeg = math.deg(math.atan(gy,gx))
        opts.pitchDeg = -math.deg(math.atan(slope))
        opts.scaleX = scale*math.sqrt(1+slope*slope)
        opts.scaleY, opts.scaleZ = scale, scale
    end
    return opts
end

---Moving and shrinking zones share one height and orientation calculation.
function Surface.fit(fx,x,y,radius,authored)
    if not fx then return end
    local e = Bridge.Effect
    local o = Surface.options(x,y,radius,authored)
    if e.move then e.move(fx,x,y,o.z) end
    if e.setTransform then
        e.setTransform(fx,o.yawDeg or 0,o.pitchDeg or 0,o.scaleX or o.scale,o.scale,o.scale)
    elseif e.setScale then
        e.setScale(fx,o.scale)
    end
end

return Surface
