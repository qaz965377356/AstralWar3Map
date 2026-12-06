---[L1] 对局流程状态机（Procedure）
---将开局选人、存档同步、爬塔选路/切房/选祝福、生存倒计时、对抗多回合等编排为显式状态机，
---支持重入安全切换（onEnter 内再次 transition 按 FIFO 队列依次执行）与局终自动停机。

local Bridge = require "bridge.engine_bridge"
local EventBus = require "core.event_bus"
local Match = require "core.match_state"

---@class CoreProcedure
local Procedure = {}

---创建一个流程状态机实例
---@param name string 状态机名称（如 "roguelike_tower" / "survival"）
---@param opts { stopOnMatchFinish:boolean|nil }|nil
---@return table machine
function Procedure.create(name, opts)
    assert(type(name) == "string" and name ~= "", "Procedure.create requires name")
    opts = opts or {}

    local _phases = {}
    local _current = nil
    local _ctx = {}
    local _running = false
    local _transitioning = false
    local _queue = {}

    local machine = {}

    local function runTransition(nextPhase, payload)
        assert(_phases[nextPhase] ~= nil, "[Procedure:" .. name .. "] 未知阶段: " .. tostring(nextPhase))
        if not _running then
            return false
        end
        local prev = _current
        if prev ~= nil and _phases[prev] ~= nil and type(_phases[prev].onExit) == "function" then
            local ok, err = pcall(_phases[prev].onExit, _ctx, nextPhase, payload)
            if not ok then
                Bridge.Log.error("[Procedure:" .. name .. "] onExit(" .. prev .. ") 失败: " .. tostring(err))
            end
        end
        if not _running then
            return false
        end
        _current = nextPhase
        EventBus.emit("ON_MATCH_PHASE", {
            machine = name,
            from = prev,
            to = nextPhase,
            payload = payload,
            ctx = _ctx,
        })
        local def = _phases[nextPhase]
        if def ~= nil and type(def.onEnter) == "function" then
            local ok, err = pcall(def.onEnter, _ctx, payload)
            if not ok then
                Bridge.Log.error("[Procedure:" .. name .. "] onEnter(" .. nextPhase .. ") 失败: " .. tostring(err))
            end
        end
        return true
    end

    ---注册流程阶段
    ---@param phaseName string
    ---@param def { onEnter:fun(ctx:table, payload:any)|nil, onExit:fun(ctx:table, nextPhase:string, payload:any)|nil, onEvent:fun(ctx:table, eventName:string, payload:any)|nil }
    ---@return table self
    function machine:add(phaseName, def)
        assert(type(phaseName) == "string" and phaseName ~= "", "phaseName must be a nonempty string")
        assert(type(def) == "table", "phase definition must be a table")
        _phases[phaseName] = def
        return self
    end

    ---启动状态机并进入初始阶段
    ---@param initialPhase string
    ---@param ctx table|nil
    ---@param payload any|nil
    function machine:start(initialPhase, ctx, payload)
        assert(not _running, "[Procedure:" .. name .. "] already running")
        assert(_phases[initialPhase] ~= nil, "[Procedure:" .. name .. "] unknown initial phase: " .. tostring(initialPhase))
        _ctx = ctx or {}
        _ctx.procedure = self
        _running = true
        _current = nil
        _queue = {}
        if opts.stopOnMatchFinish ~= false then
            Match.onFinish(function()
                self:stop()
            end)
        end
        return self:transition(initialPhase, payload)
    end

    ---切换到下一阶段（若当前正在切换中则自动排队，保证阶段生命周期严格串行）
    ---@param nextPhase string
    ---@param payload any|nil
    ---@return boolean
    function machine:transition(nextPhase, payload)
        if not _running then
            return false
        end
        assert(_phases[nextPhase] ~= nil, "[Procedure:" .. name .. "] 未知阶段: " .. tostring(nextPhase))
        if _transitioning then
            _queue[#_queue + 1] = { phase = nextPhase, payload = payload }
            return true
        end
        _transitioning = true
        local ok, res = pcall(function()
            runTransition(nextPhase, payload)
            while _running and #_queue > 0 do
                local item = table.remove(_queue, 1)
                runTransition(item.phase, item.payload)
            end
        end)
        _transitioning = false
        if not ok then
            Bridge.Log.error("[Procedure:" .. name .. "] transition 异常: " .. tostring(res))
            return false
        end
        return true
    end

    ---向当前阶段投递外部事件（如房间清场、选卡完成、倒计时结束）
    ---@param eventName string
    ---@param payload any|nil
    function machine:dispatch(eventName, payload)
        if not _running or _current == nil then
            return
        end
        local def = _phases[_current]
        if def ~= nil and type(def.onEvent) == "function" then
            local ok, err = pcall(def.onEvent, _ctx, eventName, payload)
            if not ok then
                Bridge.Log.error("[Procedure:" .. name .. "] onEvent(" .. _current .. "," .. tostring(eventName) .. ") 失败: " .. tostring(err))
            end
        end
    end

    ---当前阶段名
    ---@return string|nil
    function machine:current()
        return _current
    end

    ---状态机是否运行中
    ---@return boolean
    function machine:isRunning()
        return _running
    end

    ---共享上下文表
    ---@return table
    function machine:context()
        return _ctx
    end

    ---停止状态机（触发当前阶段 onExit 并清空待执行队列）
    function machine:stop()
        if not _running then
            return
        end
        _running = false
        _queue = {}
        local prev = _current
        _current = nil
        if prev ~= nil and _phases[prev] ~= nil and type(_phases[prev].onExit) == "function" then
            pcall(_phases[prev].onExit, _ctx, nil, nil)
        end
    end

    return machine
end

return Procedure