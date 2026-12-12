---[L2/UI] 单时钟驱动本地帧属性。输入回调只登记表现，不创建计时器或写游戏状态。
local Bridge = require "bridge.engine_bridge"
local Motion = {}
local step = 1/30
local jobs, clock = {}, nil

-- 进度条变化会启动或停止其子光带。先固定本帧任务，避免绘制期间修改遍历中的表。
local queue = {}
local function tick()
    local n = 0
    for _,job in pairs(jobs) do
        n = n+1
        queue[n] = job
    end
    for i=1,n do
        local job = queue[i]
        queue[i] = nil
        if jobs[job.frame] == job then
            job.time = job.time + step
            local t = math.min(1, job.time / job.duration)
            job.paint(t)
            if t >= 1 and jobs[job.frame] == job then
                if job.loop then job.time = 0 else jobs[job.frame] = nil end
            end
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
    jobs[frame] = {frame=frame, time=0, duration=duration, paint=paint, loop=loop}
    paint(0)
end

function Motion.fadeIn(frame, from, duration)
    Motion.play(frame, duration, function(t)
        Bridge.UI.setAlpha(frame, math.floor(255 - (255-from)*(1-t)^2 + 0.5))
    end)
end

-- 光带始终位于父帧内部，改变的是装饰层的位置，不移动按钮、标签或数值。
function Motion.sweep(name, parent, texture, period, opacity, fraction, anchor, y)
    local ui = Bridge.UI
    local stripe = ui.createBackdrop(name, parent, texture, 0.001, 0.001)
    ui.setIgnoreTrackEvents(stripe, true)
    ui.setVisible(stripe, false)
    local width, height, span, phase = 0, 0, 0, 0
    local function paint(t)
        phase = t
        ui.setRelPos(stripe, anchor or ui.Anchor.LEFT, parent, anchor or ui.Anchor.LEFT, (width-span)*t, y or 0)
        ui.setAlpha(stripe, math.floor(opacity*math.min(1, t*7, (1-t)*6)))
    end
    return function(w, h)
        w, h = w or 0, h or 0
        if w < 0.009 or h <= 0 then w,h = 0,0 end
        if width == w and height == h then return end
        local running = width > 0
        width, height = w,h
        ui.setVisible(stripe,w>0)
        if w == 0 then
            Motion.stop(stripe)
            return
        end
        span = width*fraction
        ui.setSize(stripe,span,height)
        if running then paint(phase) else Motion.play(stripe,period,paint,true) end
    end
end

return Motion
