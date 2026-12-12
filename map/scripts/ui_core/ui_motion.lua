---[L2/UI] 单时钟驱动本地帧属性。输入回调只登记表现，不创建计时器或写游戏状态。
local Bridge = require "bridge.engine_bridge"
local Motion = {}
local step = 1/30
local jobs, clock = {}, nil

local function tick()
    for frame, job in pairs(jobs) do
        job.time = job.time + step
        local t = math.min(1, job.time / job.duration)
        job.paint(t)
        if t >= 1 then
            if job.loop then job.time = 0 else jobs[frame] = nil end
        end
    end
end

-- 在所有客户端初始化时统一启动，包含对局结束后的结算面板。
function Motion.start()
    if not clock and Bridge.Timer and Bridge.Timer.every then
        clock = Bridge.Timer.every(step, tick)
    end
end

function Motion.stop(frame)
    if frame then jobs[frame] = nil end
end

function Motion.play(frame, duration, paint, loop)
    if not frame or frame == 0 then return end
    if not clock then paint(1) return end
    if loop and jobs[frame] then return end
    jobs[frame] = {time=0, duration=duration, paint=paint, loop=loop}
    paint(0)
end

function Motion.fadeIn(frame, from, duration)
    Motion.play(frame, duration, function(t)
        Bridge.UI.setAlpha(frame, math.floor(255 - (255-from)*(1-t)^2 + 0.5))
    end)
end

return Motion
