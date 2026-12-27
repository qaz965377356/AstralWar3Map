--- War3 1.27a / KKWE Live-Lua Skill Choreography & 3D VFX Replay Sandbox
--- Loads real production modules (xg.effect, core.*, spire_skills, spire_vfx_director)
--- under an instrumented jass.common / jass.japi + virtual-clock environment, recording
--- frame-by-frame 3D transforms (exact KKWE left-multiply C33Matrix), unit motions,
--- floating text, and engineering-red-line telemetry as JSON.
---
--- Usage:
---   lua tools/vfx_studio/lua_vfx_sandbox.lua --list
---   lua tools/vfx_studio/lua_vfx_sandbox.lua --once H009 r
---   lua tools/vfx_studio/lua_vfx_sandbox.lua               (JSON-line RPC over stdin/stdout)

local SCRIPT_DIR = (arg and arg[0] or "tools/vfx_studio/lua_vfx_sandbox.lua"):match("^(.*[/\\])") or ""
package.path = SCRIPT_DIR .. "?.lua;tools/ui_studio/?.lua;scripts/?.lua;scripts/?/init.lua;" .. package.path

local json = require "json_codec"

local HERO_MODEL_BY_ID = {
    H001 = "warlord/models/RiftMarshal.mdx",
    H004 = "aegis/models/SunBastion.mdx",
    H005 = "dragonknight/models/EmberHeir.mdx",
    H006 = "dragonknight/models/WyrmAscendant.mdx",
    H007 = "ranger/models/WindKestrel.mdx",
    H008 = "swordimmortal/models/SwordImmortal.mdx",
    H009 = "astral/models/AstralMaiden.mdx",
    H010 = "dafeiyu/models/DeepSeekWhale.mdx",
    H012 = "shunguang/models/YeShunguang.mdx",
    H011 = "jinhsi/models/Jinhsi.mdx",
    H013 = "wave/models/Nocturne.mdx",
    H014 = "wave/models/Lamplighter.mdx",
    H018 = "wave/models/" .. require("config.spire_balance_cfg").heroes.H018.model .. ".mdx",
    H020 = "rain/models/Tinglan.mdx",
    H019 = "wave/models/" .. require("config.spire_balance_cfg").heroes.H019.model .. ".mdx",
    H017 = "wave/models/Tenko.mdx",
    H016 = "wave/models/Kotori.mdx",
    H015 = "wave/models/Sesshomaru.mdx",
}

local DEFAULT_SLOT_DURATION = {
    q = 2.6,
    w = 3.0,
    e = 2.4,
    r = 5.4,
    d = 3.0,
}

local function noop() end

local function normModelPath(p)
    if type(p) ~= "string" then return "" end
    local s = p:gsub("\\", "/"):gsub("^/+", "")
    return s
end

local function mat3Identity()
    return { { 1, 0, 0 }, { 0, 1, 0 }, { 0, 0, 1 } }
end

local function mat3Mul(A, B)
    local C = { {}, {}, {} }
    for r = 1, 3 do
        for c = 1, 3 do
            C[r][c] = A[r][1] * B[1][c] + A[r][2] * B[2][c] + A[r][3] * B[3][c]
        end
    end
    return C
end

local function makeMat4ColMajor(e)
    local M = e.mat
    local s = e.size or 1.0
    -- Column-major 4x4 for WebGL2 & NumPy
    return {
        M[1][1] * s, M[2][1] * s, M[3][1] * s, 0,
        M[1][2] * s, M[2][2] * s, M[3][2] * s, 0,
        M[1][3] * s, M[2][3] * s, M[3][3] * s, 0,
        e.x or 0,    e.y or 0,    e.z or 0,    1,
    }
end

local function roundN(v, digits)
    local m = 10 ^ (digits or 3)
    return math.floor((v or 0) * m + 0.5) / m
end

local function terrainHeightAt(mode, x, y)
    if mode == "slope" then
        local z = ((x or 0) - 120) * 0.09 + (y or 0) * 0.04
        if z < -48 then z = -48 end
        if z > 64 then z = 64 end
        return z
    end
    return 0.0
end

local rainDur={q=1.35,w=1.60,e=4.65,r=3.75}
local chains = {
    H020 = {
        { slot="eq", name="踏镜 → 剪雨 · 交叉合刃", interval=.45, defaultDuration=2.1 },
        { slot="wa", name="回澜伞 · 模拟受击", interval=.20, defaultDuration=1.60 },
        { slot="rw", name="开阙 → 接雨 · 金鲤跃门", interval=1.30, defaultDuration=3.8 },
        { slot="eqrwq", name="踏镜 → 剪雨 → 开阙 → 接雨 → 再剪雨",
          times={0,.45,1.05,2.35,3.05}, defaultDuration=5.4 },
    },
    H004 = {{ slot = "eq", name = "震慑 · 威慑破甲 → 裂阵盾击", defaultDuration = 2.5, interval = .65 }},
    H001 = {{ slot = "ewqr", name = "燃血 → 跃击 → 浴血斩 → 天崩", defaultDuration = 3.6, interval = .65 }},
    H007 = {{ slot = "wq", name = "碎霜 · W → Q", defaultDuration = 3.2 },
        {slot = "ea", name = "逐风步 → 贯穿普攻", defaultDuration = 2.1} },
    H008 = {{ slot = "wqer", name = "并蒂 → 御风 → 万剑归宗 → 双剑归位", defaultDuration = 4.35, interval = .60 }},
    H011 = {
        { slot = "qwe", name = "合璧 → 双印龙息", defaultDuration = 2.5, interval = .75 },
        { slot = "re", name = "天降 → 双印龙息", defaultDuration = 2.1, interval = .95 },
    },
    H012 = {
        { slot = "qwe", name = "照影 → 满势剑阵", defaultDuration = 2.5 },
        { slot = "re", name = "逐云惊霆 → 境内飞光", defaultDuration = 3.6, interval = 1.85 },
    },
    H013 = {{ slot = "wq", name = "留翎 → 剪羽", defaultDuration = 2.5 }},
    H014 = {
        { slot = "qwr", name = "落子 → 照局 → 长明局", defaultDuration = 4.5 },
        { slot = "qre", name = "长明局 · 首轮后移灯", defaultDuration = 3.5 },
    },
    H018 = {{ slot = "qwer", name = "夜蝠 → 瞬身 → 绯棘 → 红月加冕", interval = .72, defaultDuration = 4.8 }},
    H019 = {{ slot = "qwer", name = "回枪 → 裁断 → 星陨 → 天裁", interval = .80, defaultDuration = 5.4 }},
    H017 = {{ slot = "qwer", name = "寄灵 → 跨步 → 回契 → 百灯夜行", interval = .85, defaultDuration = 5.5 }},
    H016 = {{ slot = "wqer", name = "落日 → 爆芯 → 三连 → 炮之冠", interval = 1.1, defaultDuration = 7.2 }},
    H015 = {{ slot = "wqr", name = "光鞭 → 毒华爪 → 爆碎牙", defaultDuration = 4.45 }},
}

local function listSkills()
    local Balance = require "config.spire_balance_cfg"
    local heroes = {}
    for _, hid in ipairs(Balance.skillHeroOrder) do
        local hcfg = Balance.heroes and Balance.heroes[hid]
        if hcfg then
            local slots = {}
            local order = { "q", "w", "e", "r", "d" }
            for _, sl in ipairs(order) do
                local sc = hcfg.skills and hcfg.skills[sl]
                if sc then
                    slots[#slots + 1] = {
                        slot = sl,
                        name = sc.name or sl:upper(),
                        cd = sc.cd or 6,
                        radius = sc.radius or 320,
                        element = sc.element or "",
                        defaultDuration = (hid == "H009" and sl == "r") and 6.25
                            or ((hid == "H010" and sl == "r") and 4.2)
                            or (hid == "H008" and 3.35)
                            or (hid == "H011" and ({q=.98,w=1.55,e=1.35,r=2.05})[sl])
                            or (hid == "H012" and ({q=1.18,w=1.24,e=1.3,r=2.1})[sl])
                            or (hid=="H020" and rainDur[sl])
                            or DEFAULT_SLOT_DURATION[sl] or 3.0,
                    }
                end
            end
            for _, entry in ipairs(chains[hid] or {}) do slots[#slots + 1] = entry end
            heroes[#heroes + 1] = {
                heroId = hid,
                name = hcfg.name or hid,
                roleLabel = hcfg.roleLabel or "",
                modelPath = HERO_MODEL_BY_ID[hid] or "",
                slots = slots,
            }
        end
    end
    return { ok = true, heroes = heroes }
end

local function recordSkill(req)
    local heroId = tostring(req.heroId or "H009")
    local native = req.native or {}
    local directAI = req.directAI == true
    local dragonStart = heroId == "H005" and req.dragonStart == true
    local slot = string.lower(tostring(req.slot or "r"))
    local targetX = tonumber(req.targetX) or 480.0
    local targetY = tonumber(req.targetY) or 220.0
    local terrainMode = tostring(req.terrainMode or "flat")
    local dummyMode = tostring(req.dummyMode or "single")
    local dt = tonumber(req.dt) or 0.025
    if dt < 0.015 then dt = 0.015 end
    local defaultDur = (heroId == "H009" and slot == "r") and 6.25
        or ((heroId == "H010" and slot == "r") and 4.2)
        or (heroId == "H008" and 3.35)
        or (heroId == "H011" and ({q=.86,w=1.15,e=1,r=1.55})[slot])
        or (heroId == "H012" and ({q=1,w=1,e=1.3,r=2.1})[slot])
        or (heroId=="H020" and rainDur[slot])
        or DEFAULT_SLOT_DURATION[slot] or 3.0
    local chain
    for _, entry in ipairs(chains[heroId] or {}) do
        if entry.slot == slot then chain = entry end
    end
    local duration = tonumber(req.duration) or (chain and chain.defaultDuration or defaultDur)
    if duration < 0.5 then duration = 0.5 end
    if duration > 10.0 then duration = 10.0 end

    -- Isolated module loader so every recording starts with zero shared mutable state
    local modules = {}
    local env = setmetatable({}, { __index = _G })
    local function sandRequire(name)
        if modules[name] ~= nil then
            return modules[name]
        end
        local path = assert(package.searchpath(name, package.path), "missing module: " .. tostring(name))
        local chunk = assert(loadfile(path, "t", env))
        local res = chunk(name)
        if res == nil then res = true end
        modules[name] = res
        return res
    end
    env.require = sandRequire

    -- Simulation state
    local simTime = 0.0
    local inCastSync = false
    local nextId = 100
    local nextFxId = 0
    local nextTextId = 0
    local rngState = 133742
    local errors = {}

    local units = {}          -- ordered list
    local effectsById = {}    -- id -> effect record
    local effectsOrder = {}   -- ordered ids
    local textTags = {}       -- ordered floating texts
    local timers = {}         -- { id, due, interval, fn, cancelled }
    local nextTimerId = 0
    local fxCellLast = {}

    local telemetry = {
        transformBatches = {},   -- { t, fxId, modelPath, isCreate, ops, yawDeg, pitchDeg, scaleX, origin, mat4 }
        animEvents = {},         -- { t, unitId, role, anim }
        setUnitPosSwallows = {}, -- { t, unitId, x, y }
        dedupCollisions = {},    -- { t, modelPath, x, y, cellKey }
        sfxEvents = {},          -- { t, path, x, y }
        hitEvents = {},
        castAreas = {},
        totalEffectsCreated = 0,
        totalEffectsDestroyed = 0,
    }

    local function nextRand01()
        rngState = (rngState * 1103515245 + 12345) % 2147483648
        return rngState / 2147483648.0
    end

    -- Location probe for real xg/effect.lua GetLocationZ
    local probeX, probeY = 0.0, 0.0

    -- Active transform op batch accumulator
    local function recordOp(e, opName)
        if not e._curBatch then
            e._curBatch = {
                t = roundN(simTime, 3),
                fxId = e.id,
                modelPath = e.modelPath,
                isCreate = e._creating == true,
                ops = {},
            }
            telemetry.transformBatches[#telemetry.transformBatches + 1] = e._curBatch
        end
        e._curBatch.ops[#e._curBatch.ops + 1] = opName
        e._curBatch.yawDeg = e.lastYawDeg
        e._curBatch.pitchDeg = e.lastPitchDeg
        e._curBatch.scaleX = e.lastScaleX
        e._curBatch.origin = { roundN(e.x, 2), roundN(e.y, 2), roundN(e.z, 2) }
        e._curBatch.mat4 = makeMat4ColMajor(e)
    end

    local mockJass = {
        AddSpecialEffect = function(modelPath, x, y)
            nextFxId = nextFxId + 1
            telemetry.totalEffectsCreated = telemetry.totalEffectsCreated + 1
            local tz = terrainHeightAt(terrainMode, x or 0, y or 0)
            local e = {
                id = nextFxId,
                modelPath = normModelPath(modelPath),
                rawModelPath = tostring(modelPath or ""),
                x = x or 0,
                y = y or 0,
                z = tz,
                size = 1.0,
                speed = 1.0,
                mat = mat3Identity(),
                alive = true,
                createdAt = simTime,
                destroyedAt = nil,
                lastYawDeg = nil,
                lastPitchDeg = nil,
                lastScaleX = nil,
                lastScaleY = nil,
                lastScaleZ = nil,
                attachUnit = nil,
                attachPoint = nil,
                _creating = true,
                _curBatch = nil,
            }
            effectsById[e.id] = e
            effectsOrder[#effectsOrder + 1] = e.id
            return e
        end,
        AddSpecialEffectTarget = function(modelPath, unit, attachPoint)
            nextFxId = nextFxId + 1
            telemetry.totalEffectsCreated = telemetry.totalEffectsCreated + 1
            local ux, uy = (unit and unit.x or 0), (unit and unit.y or 0)
            local tz = terrainHeightAt(terrainMode, ux, uy)
            local uz = tz + (unit and unit.flyHeight or 0) + ((attachPoint == "overhead") and 115 or ((attachPoint == "chest") and 55 or 0))
            local e = {
                id = nextFxId,
                modelPath = normModelPath(modelPath),
                rawModelPath = tostring(modelPath or ""),
                x = ux,
                y = uy,
                z = uz,
                size = 1.0,
                speed = 1.0,
                mat = mat3Identity(),
                alive = true,
                createdAt = simTime,
                destroyedAt = nil,
                attachUnit = unit,
                attachPoint = tostring(attachPoint or "origin"),
                _creating = false,
                _curBatch = nil,
            }
            effectsById[e.id] = e
            effectsOrder[#effectsOrder + 1] = e.id
            return e
        end,
        DestroyEffect = function(e)
            if type(e) == "table" and e.alive then
                e.alive = false
                e.destroyedAt = simTime
                telemetry.totalEffectsDestroyed = telemetry.totalEffectsDestroyed + 1
            end
        end,
        Location = function(x, y)
            probeX, probeY = x or 0, y or 0
            return { _loc = true }
        end,
        MoveLocation = function(_, x, y)
            probeX, probeY = x or 0, y or 0
        end,
        GetLocationZ = function()
            return terrainHeightAt(terrainMode, probeX, probeY)
        end,
        CreateTextTag = function()
            nextTextId = nextTextId + 1
            local tt = {
                id = nextTextId,
                text = "",
                x = 0, y = 0, z = 25,
                r = 255, g = 220, b = 80, a = 255,
                vx = 0, vy = 0.03,
                permanent = false,
                lifespan = 1.6,
                createdAt = simTime,
                alive = true,
            }
            textTags[#textTags + 1] = tt
            return tt
        end,
        SetTextTagText = function(tt, txt, sz) if tt then tt.text = tostring(txt or ""); tt.size = sz or 0.023 end end,
        SetTextTagPos = function(tt, x, y, z) if tt then tt.x = x or 0; tt.y = y or 0; tt.z = z or 25 end end,
        SetTextTagColor = function(tt, r, g, b, a) if tt then tt.r = r; tt.g = g; tt.b = b; tt.a = a end end,
        SetTextTagVelocity = function(tt, vx, vy) if tt then tt.vx = vx or 0; tt.vy = vy or 0 end end,
        SetTextTagPermanent = function(tt, p) if tt then tt.permanent = p == true end end,
        SetTextTagLifespan = function(tt, l) if tt then tt.lifespan = l or 1.6 end end,
        SetTextTagFadepoint = noop,
        GetLocalPlayer = function() return 0 end,
        SetTextTagVisibility = function(tt, visible) tt.visible = visible end,
        DestroyTextTag = function(tt) if tt then tt.alive = false end end,
    }

    local mockJapi = {
        EXSetEffectXY = function(e, x, y)
            if type(e) == "table" then e.x = x or e.x; e.y = y or e.y end
        end,
        EXSetEffectZ = function(e, z)
            if type(e) == "table" then e.z = z or e.z end
        end,
        EXSetEffectSize = function(e, s)
            if type(e) == "table" then
                e.size = s or 1.0
                recordOp(e, "Size:" .. string.format("%.2f", e.size))
            end
        end,
        EXSetEffectSpeed = function(e, sp)
            if type(e) == "table" then e.speed = sp or 1.0 end
        end,
        EXEffectMatReset = function(e)
            if type(e) == "table" then
                e.mat = mat3Identity()
                e._creating = false
                e._curBatch = nil
                e.lastYawDeg = nil
                e.lastPitchDeg = nil
                e.lastScaleX = nil
                e.lastScaleY = nil
                e.lastScaleZ = nil
                recordOp(e, "Reset")
            end
        end,
        EXEffectMatScale = function(e, sx, sy, sz)
            if type(e) == "table" then
                e.mat = mat3Mul({ { sx or 1, 0, 0 }, { 0, sy or 1, 0 }, { 0, 0, sz or 1 } }, e.mat)
                e.lastScaleX = sx or 1
                e.lastScaleY = sy or 1
                e.lastScaleZ = sz or 1
                recordOp(e, "Scale")
            end
        end,
        EXEffectMatRotateX = function(e, deg)
            if type(e) == "table" then
                local r = math.rad(deg or 0)
                local c, s = math.cos(r), math.sin(r)
                e.mat = mat3Mul({ { 1, 0, 0 }, { 0, c, -s }, { 0, s, c } }, e.mat)
                recordOp(e, "RotX")
            end
        end,
        EXEffectMatRotateY = function(e, deg)
            if type(e) == "table" then
                local r = math.rad(deg or 0)
                local c, s = math.cos(r), math.sin(r)
                e.mat = mat3Mul({ { c, 0, s }, { 0, 1, 0 }, { -s, 0, c } }, e.mat)
                e.lastPitchDeg = deg or 0
                recordOp(e, "RotY")
            end
        end,
        EXEffectMatRotateZ = function(e, deg)
            if type(e) == "table" then
                local r = math.rad(deg or 0)
                local c, s = math.cos(r), math.sin(r)
                e.mat = mat3Mul({ { c, -s, 0 }, { s, c, 0 }, { 0, 0, 1 } }, e.mat)
                e.lastYawDeg = deg or 0
                recordOp(e, "RotZ")
            end
        end,
    }

    -- Deterministic virtual timer used by both xg.timer and Bridge.Timer
    local VirtualTimer = {}
    function VirtualTimer.after(delay, fn)
        nextTimerId = nextTimerId + 1
        local t = { id = nextTimerId, due = simTime + math.max(0.001, delay or 0.001), interval = nil, fn = fn, cancelled = false }
        timers[#timers + 1] = t
        return { cancel = function() t.cancelled = true end }
    end
    function VirtualTimer.every(interval, fn)
        nextTimerId = nextTimerId + 1
        local iv = math.max(0.01, interval or 0.05)
        local t = { id = nextTimerId, due = simTime + iv, interval = iv, fn = fn, cancelled = false }
        timers[#timers + 1] = t
        return { cancel = function() t.cancelled = true end }
    end

    modules["jass.common"] = mockJass
    modules["jass.japi"] = mockJapi
    modules["jass.runtime"] = { console = false }
    modules["xg.timer"] = VirtualTimer

    -- Load REAL scripts/xg/effect.lua!
    local RealXgEffect = sandRequire("xg.effect")

    local deathHandlers = {}
    local casterUnit = nil

    -- Wrap RealXgEffect with Bridge.Effect semantics (including spatial cell dedup tracking)
    local BridgeEffect = setmetatable({}, { __index = RealXgEffect })
    local function checkDedup(modelPath, isCore, x, y)
        if not modelPath or modelPath == "" then return false end
        if isCore then return true end
        if x ~= nil and y ~= nil then
            local cellKey = tostring(modelPath) .. "|" .. tostring(math.floor(x / 128)) .. "," .. tostring(math.floor(y / 128))
            local last = fxCellLast[cellKey]
            if last ~= nil and (simTime - last) < 0.06 then
                telemetry.dedupCollisions[#telemetry.dedupCollisions + 1] = {
                    t = roundN(simTime, 3),
                    modelPath = normModelPath(modelPath),
                    x = roundN(x, 1),
                    y = roundN(y, 1),
                    cellKey = cellKey,
                }
                return false
            end
            fxCellLast[cellKey] = simTime
        end
        return true
    end

    function BridgeEffect.create(modelPath, x, y, opts)
        local isCore = type(opts) ~= "table" or opts.core ~= false
        if not checkDedup(modelPath, isCore, x, y) then return nil end
        local e = RealXgEffect.create(modelPath, x, y, opts)
        if type(e) == "table" then
            e._creating, e._curBatch = false, nil
            if type(opts) == "table" then
                e.pathEnd, e.groundPlane = opts.pathEnd, opts.groundPlane
                e.movingProjectile = opts.movingProjectile
            end
        end
        return e
    end

    function BridgeEffect.timed(modelPath, x, y, dur, optsScale, opts)
        local isCore = (type(opts) == "table" and opts.core == true)
            or (type(optsScale) == "table" and optsScale.core == true)
        if not checkDedup(modelPath, isCore, x, y) then return nil end
        local createOpts
        if type(optsScale) == "table" then createOpts = optsScale
        elseif optsScale ~= nil then createOpts = { scale = optsScale } end
        local e = RealXgEffect.create(modelPath, x, y, createOpts)
        if type(e) == "table" then e._creating = false; e._curBatch = nil end
        if e ~= nil then
            e.pathEnd = createOpts and createOpts.pathEnd
            e.groundPlane = createOpts and createOpts.groundPlane
            VirtualTimer.after(dur or 1.0, function() RealXgEffect.destroy(e) end)
        end
        return e
    end

    function BridgeEffect.burst(modelPath, x, y, opts)
        local isCore = type(opts) == "table" and opts.core == true
        if not checkDedup(modelPath, isCore, x, y) then return nil end
        -- Give burst a brief 0.35s visual lifetime in replay so it is visible on frames, then auto-destroy
        local e = RealXgEffect.create(modelPath, x, y, nil)
        if type(e) == "table" then e._creating = false; e._curBatch = nil end
        if e ~= nil then
            VirtualTimer.after(0.35, function() RealXgEffect.destroy(e) end)
        end
        return e
    end

    function BridgeEffect.onUnit(modelPath, unit, attachPoint, dur, opts)
        local isCore = type(opts) == "table" and opts.core == true
        if not checkDedup(modelPath, isCore, unit and unit.x, unit and unit.y) then return nil end
        local e = RealXgEffect.attach(modelPath, unit, attachPoint or "origin")
        if e ~= nil then
            VirtualTimer.after((dur and dur > 0) and dur or 0.35, function() RealXgEffect.destroy(e) end)
        end
        return e
    end

    BridgeEffect.setScale = RealXgEffect.setScale

    function BridgeEffect.setTransform(e, yawDeg, pitchDeg, sx, sy, sz)
        RealXgEffect.setTransform(e, yawDeg, pitchDeg, sx, sy, sz)
        if type(e) == "table" then e._curBatch = nil end
    end

    function BridgeEffect.setYaw(e, yawDeg, scaleOverride)
        RealXgEffect.setYaw(e, yawDeg, scaleOverride)
        if type(e) == "table" then e._curBatch = nil end
    end

    local function makeUnit(owner, id, x, y, opts)
        nextId = nextId + 1
        opts = opts or {}
        local u = {
            hid = nextId,
            owner = owner,
            id = id,
            role = opts.role or "dummy",
            heroId = opts.heroId or id,
            modelPath = opts.modelPath or "",
            x = x or 0,
            y = y or 0,
            flyHeight = 0,
            facing = opts.facing or 0,
            anim = "stand",
            hp = opts.hp or 250000,
            maxHp = opts.hp or 250000,
            mana = opts.mana or 1500,
            maxMana = opts.mana or 1500,
            dmg = opts.dmg or 120,
            armor = opts.armor or 8,
            spd = opts.spd or 320,
            str = 45, agi = 45, int = 65,
            abilities = {},
            paused = false,
            invul = false,
        }
        units[#units + 1] = u
        return u
    end

    local soundLast = {}
    local BridgeMock = {
        -- engine_bridge.PlaySoundAt uses a per-file cooldown in game seconds.
        startCastSound = function(path,x,y,volume,pitch)
            local event = {t=roundN(simTime,3), path=path, x=roundN(x or 0,1), y=roundN(y or 0,1),
                           z=70,volume=volume or 100,pitch=pitch or 1,managed=true}
            telemetry.sfxEvents[#telemetry.sfxEvents+1]=event
            return function() event.stop=roundN(simTime,3) end
        end,
        PlaySoundAt = function(path, x, y, z, cooldown, opts)
            if not path or path == "" then return false end
            if soundLast[path] and simTime - soundLast[path] < (cooldown or .08) then return false end
            soundLast[path] = simTime
            opts = opts or {}
            telemetry.sfxEvents[#telemetry.sfxEvents + 1] = {
                t = roundN(simTime, 3), path = path, x = roundN(x or 0, 1), y = roundN(y or 0, 1),
                z = z, volume = opts.volume or 120, pitch = opts.pitch or 1,
            }
            return true
        end,
        DEBUG_MODE = true,
        Timer = VirtualTimer,
        Effect = BridgeEffect,
        Log = {
            info = noop,
            warn = noop,
            error = function(m) errors[#errors + 1] = tostring(m) end,
        },
        Util = {
            safePairs = pairs,
            s2id = function(s) return tostring(s) end,
            id2s = function(s) return tostring(s) end,
            colorText = function(_, s) return tostring(s) end,
            distance = function(x1, y1, x2, y2) return math.sqrt((x2 - x1)^2 + (y2 - y1)^2) end,
            angleBetween = function(x1, y1, x2, y2) return math.deg(math.atan(y2 - y1, x2 - x1)) end,
            polarOffset = function(x, y, dist, deg)
                local r = math.rad(deg or 0)
                return (x or 0) + math.cos(r) * (dist or 0), (y or 0) + math.sin(r) * (dist or 0)
            end,
        },
        Random = {
            next = nextRand01,
            float = function(a, b) return (a or 0) + nextRand01() * ((b or 1) - (a or 0)) end,
            int = function(a, b)
                a, b = math.floor(a or 1), math.floor(b or 100)
                if b <= a then return a end
                return a + math.floor(nextRand01() * (b - a + 1))
            end,
            chance = function(p) return nextRand01() < (p or 0) end,
        },
        Sound = {
            playAt = function(path, x, y)
                telemetry.sfxEvents[#telemetry.sfxEvents + 1] = {
                    t = roundN(simTime, 3), path = tostring(path or ""), x = roundN(x or 0, 1), y = roundN(y or 0, 1),
                }
            end,
            play = noop,
        },
        Player = {
            get = function(i) return i end,
            idOf = function(p) return p end,
            owner = function(u) return u and u.owner or 0 end,
            activeUsers = function() return { 0 } end,
            localPlayer = function() return 0 end,
            localId = function() return 0 end,
            msg = noop,
            broadcast = noop,
            shakeCamera = noop,
            shakeAll = noop,
        },
        Unit = {
            create = function(p, id, x, y, facing)
                return makeUnit(p, id, x, y, { facing = facing or 0, role = "summon", hp = 1000 })
            end,
            remove = function(u) if u then u.hp = 0 end end,
            handleId = function(u) return u and u.hid or 0 end,
            typeId = function(u) return u and u.id or "" end,
            isHero = function(u) return u ~= nil and u.role == "caster" end,
            isStructure = function() return false end,
            isAlive = function(u) return u ~= nil and (u.hp or 0) > 0 end,
            isEnemy = function(u, p) return u ~= nil and u.owner ~= p end,
            getXY = function(u) return (u and u.x or 0), (u and u.y or 0) end,
            setXY = function(u, x, y)
                if not u then return end
                if inCastSync and u == casterUnit then
                    telemetry.setUnitPosSwallows[#telemetry.setUnitPosSwallows + 1] = {
                        t = roundN(simTime, 3), unitId = u.hid, x = roundN(x or 0, 1), y = roundN(y or 0, 1),
                    }
                end
                u.x = x or u.x; u.y = y or u.y
            end,
            setXYKeepOrder = function(u, x, y)
                if u then u.x = x or u.x; u.y = y or u.y end
            end,
            getFacing = function(u) return u and u.facing or 0 end,
            setFacing = function(u, deg) if u then u.facing = deg or 0 end end,
            enableFly = noop,
            setAlternate = function(u, enabled) if u then u.alternate = enabled end end,
            setFlyHeight = function(u, h, rate)
                if not u then return end
                if (u.heroId == "H011" or u.heroId == "H012" or u.heroId == "H009") and (rate or 0) > 0 then
                    u.flight = { start = simTime, z = u.flyHeight or 0, target = h, speed = rate }
                else
                    u.flight, u.flyHeight = nil, h or 0
                end
            end,
            getFlyHeight = function(u) return u and u.flyHeight or 0 end,
            setAnimation = function(u, anim)
                if u then
                    u.anim = tostring(anim or "stand")
                    u.animStart = simTime
                    telemetry.animEvents[#telemetry.animEvents + 1] = {
                        t = roundN(simTime, 3), unitId = u.hid, role = u.role, anim = u.anim,
                    }
                end
            end,
            queueAnimation = noop,
            setTimeScale = noop,
            setPause = function(u, p) if u then u.paused = p == true end end,
            setPaused = function(u, p) if u then u.paused = p == true end end,
            isPaused = function(u) return u ~= nil and u.paused == true end,
            setInvulnerable = function(u, v) if u then u.invul = v == true end end,
            isInvulnerable = function(u) return u ~= nil and u.invul == true end,
            setVertexColor = noop,
            setScale = noop,
            morph = noop,
            addHp = function(u, d) if u then u.hp = math.max(0, math.min(u.maxHp, (u.hp or 0) + (d or 0))) end end,
            getHp = function(u) return u and u.hp or 0 end,
            getMaxHp = function(u) return u and u.maxHp or 100 end,
            setHp = function(u, v) if u then u.hp = math.max(0, math.min(u.maxHp, v or 0)) end end,
            setMaxHp = function(u, mh, fill) if u then u.maxHp = mh; if fill then u.hp = mh end end end,
            getMana = function(u) return u and u.mana or 0 end,
            getMaxMana = function(u) return u and u.maxMana or 100 end,
            setMana = function(u, v) if u then u.mana = math.max(0, math.min(u.maxMana, v or 0)) end end,
            setMaxMana = function(u, mm, fill) if u then u.maxMana = mm; if fill then u.mana = mm end end end,
            getBaseDamage = function(u) return u and u.dmg or 100 end,
            setBaseDamage = function(u, d) if u then u.dmg = d or u.dmg end end,
            getState = function(u) return u and u.dmg or 100 end,
            baseDamageState = function() return 0 end,
            getArmor = function(u) return u and u.armor or 0 end,
            setArmor = function(u, a) if u then u.armor = a or 0 end end,
            getMoveSpeed = function(u) return u and u.spd or 300 end,
            setMoveSpeed = function(u, s) if u then u.spd = s or 300 end end,
            addAbility = function(u, a) if u then u.abilities[a] = true end end,
            removeAbility = function(u, a) if u then u.abilities[a] = nil end end,
            setAbilityLevel = noop,
            resetAbilityCooldown = noop,
            issueOrder = noop,
            issueMove = noop,
            issueAttackTarget = noop,
            damage = function(src, tgt, amt)
                if tgt and tgt.hp > 0 then
                    telemetry.hitEvents[#telemetry.hitEvents + 1] = {
                        time = roundN(simTime), x = tgt.x, y = tgt.y,
                        target = tgt.heroId, amount = amt,
                    }
                    tgt.hp = math.max(1, tgt.hp - (amt or 0)) -- Keep dummies alive during full skill choreography
                end
            end,
            enumInRange = function(x, y, r, filterFn)
                local out = {}
                local r2 = (r or 0) * (r or 0)
                for i = 1, #units do
                    local u = units[i]
                    if u.hp > 0 then
                        local dx, dy = u.x - (x or 0), u.y - (y or 0)
                        if dx * dx + dy * dy <= r2 then
                            if not filterFn or filterFn(u) then out[#out + 1] = u end
                        end
                    end
                end
                return out
            end,
        },
        Hero = {
            getAttr = function(u, k) return (u and u[k]) or 40 end,
            setAttr = function(u, k, v) if u then u[k] = v end end,
            getStr = function(u) return u and u.str or 40 end,
            getAgi = function(u) return u and u.agi or 40 end,
            getInt = function(u) return u and u.int or 60 end,
            setStr = function(u, v) if u then u.str = v end end,
            setAgi = function(u, v) if u then u.agi = v end end,
            setInt = function(u, v) if u then u.int = v end end,
            getLevel = function() return 10 end,
            setLevel = noop,
        },
        Event = {
            onUnitDeath = function(fn) deathHandlers[#deathHandlers + 1] = fn end,
            onSpellEffect = noop,
            onChat = noop,
            onEsc = noop,
            emit = noop,
        },
        UI = { isAvailable = function() return false end },
    }
    modules["bridge.engine_bridge"] = BridgeMock

    -- Load real core & gameplay modules
    local EventBus = sandRequire("core.event_bus")
    local Entity = sandRequire("core.entity")
    local Match = sandRequire("core.match_state")
    local BuffManager = sandRequire("core.buff_manager")
    local Damage = sandRequire("core.damage_pipeline")
    local Projectile = sandRequire("core.projectile")
    local Balance = sandRequire("config.spire_balance_cfg")
    local SpireSkills = sandRequire("modules.spire_skills")
    local Director = sandRequire("modules.spire_vfx_director")

    if Match.reset then pcall(Match.reset) end
    if BuffManager.init then pcall(BuffManager.init) end
    if Damage.init then pcall(Damage.init) end

    -- Connect ON_SPELL_CAST -> Director.playHeroSkill identically to spire_world.lua:552
    EventBus.on("ON_SPELL_CAST", function(evt)
        if not evt or not evt.heroId or not evt.slot then return end
        local ex, ey = evt.tx, evt.ty
        if (ex == nil or ey == nil) and evt.unit then ex, ey = BridgeMock.Unit.getXY(evt.unit) end
        telemetry.castAreas[#telemetry.castAreas + 1] = {
            time = roundN(simTime), slot = evt.slot, phase = "cast", x = ex, y = ey,
            fromX = evt.fromX or casterUnit.x, fromY = evt.fromY or casterUnit.y,
            radius = evt.actualRadius, reach = evt.actualReach, halfWidth = evt.actualHalfW,
            halfAngle = evt.halfAngle, yaw = evt.castYaw,
        }
        Director.playHeroSkill(evt.heroId, evt.slot, ex or 0, ey or 0, {
            caster = evt.unit,
            pid = evt.pid,
            fromX = evt.fromX,
            fromY = evt.fromY,
            element = evt.element,
            giantSword = evt.giantSword,
            sealCount = evt.sealCount,
            fullSwordForce = evt.fullSwordForce,
            dragonForm = evt.dragonForm,
            parallelQ = evt.parallelQ,
            links = evt.links,
            actualRadius = evt.actualRadius,
            actualReach = evt.actualReach,
            actualHalfW = evt.actualHalfW,
            castYaw = evt.castYaw,
            halfAngle = evt.halfAngle,
            realmEntry = evt.realmEntry,
            realmFinish = evt.realmFinish,
            flyingLight = evt.flyingLight,
            combo = evt.combo,
            highlights = evt.highlights,
            pulled = evt.pulled,
            healedAllies = evt.healedAllies,
            stunned = evt.stunned,
            twin = evt.twin,
            healed = evt.healed,
            level = evt.level,
        })
    end, 20)

    EventBus.on("ON_LOTUS_STRIKE", function(evt)
        if evt.kind == "field" then
            telemetry.castAreas[#telemetry.castAreas+1] = {
                time=roundN(simTime),slot="r",phase="lotus"..evt.phase,x=evt.x,y=evt.y,radius=evt.radius,
            }
        end
        Director.playLotusStrike(evt)
    end, 20)
    EventBus.on("ON_SWORD_FIELD_STEP", Director.playSwordFieldStep, 20)
    EventBus.on("ON_RANGER_PIERCE", Director.playRangerPierce, 20)
    EventBus.on("ON_RANGER_PIERCE", function(evt)
        telemetry.castAreas[#telemetry.castAreas+1] = {
            time=roundN(simTime), slot="a", phase="impact", fromX=evt.x, fromY=evt.y,
            x=evt.tx, y=evt.ty, reach=evt.reach, halfWidth=evt.halfWidth, yaw=evt.yaw,
            remaining=evt.remaining,
        }
    end, 15)
    EventBus.on("ON_WAVE_STEP", Director.playWaveStep, 20)
    EventBus.on("ON_WAVE_STEP", function(evt)
        if evt.heroId == "H018" then
            if not evt.slot or not evt.radius and not evt.halfWidth then return end
        elseif evt.heroId == "H020" then
            if not evt.slot or evt.phase=="clear" or evt.phase=="dew" then return end
        elseif evt.heroId == "H019" then
            if not evt.slot or evt.phase == "clear" or (not evt.radius and not evt.halfWidth and not evt.reach) then return end
        elseif evt.heroId == "H017" then
            if not evt.slot or evt.phase == "fox_clear" then return end
        elseif evt.phase ~= "lock" and evt.phase ~= "impact" and evt.phase ~= "recall" then return end
        telemetry.castAreas[#telemetry.castAreas + 1] = {
            time = roundN(simTime), slot = evt.slot, phase = evt.phase, x = evt.tx, y = evt.ty,
            fromX = evt.fromX, fromY = evt.fromY, points = evt.points, radius = evt.radius,
            echo=evt.echo, twin=evt.twin, gold=evt.gold, caught=evt.caught, blocked=evt.blocked, perfect=evt.perfect,
            reach = evt.reach, halfAngle = evt.halfAngle, halfWidth = evt.halfWidth, yaw = evt.yaw and math.deg(evt.yaw),
        }
    end, 15)

    -- Configure arena & spawn caster + target dummies
    SpireSkills.setRoomBounds({ minX = -1600, maxX = 1600, minY = -1600, maxY = 1600 })
    local initYaw = math.deg(math.atan(targetY, targetX))
    casterUnit = makeUnit(0, heroId, 0, 0, {
        role = "caster",
        heroId = heroId,
        modelPath = HERO_MODEL_BY_ID[dragonStart and "H006" or heroId] or "",
        facing = initYaw,
        hp = 2400,
        mana = 1800,
        dmg = 160,
    })
    Entity.register(casterUnit, { kind = "hero", pid = 0, scope = "replay", tags = { hero = true, ally = true } })
    if Entity.bindHero then Entity.bindHero(0, casterUnit) end
    -- Keep the registered skill owner H005 while the native unit swaps meshes.
    BridgeMock.Unit.morphViaReverseBearForm = function(u, ability)
        u.modelPath = HERO_MODEL_BY_ID[ability == "A039" and "H006" or "H005"]
    end
    SpireSkills.registerUnit(casterUnit, { heroId = heroId, pid = 0, isAI = directAI })
    if SpireSkills.syncLevelTo then SpireSkills.syncLevelTo(casterUnit, 10) end
    local cst = SpireSkills.getState(casterUnit)
    if cst then
        cst.skills.q = 3; cst.skills.w = 3; cst.skills.e = 3; cst.skills.r = 2
        -- 展示圣女三级扫射结束后的以自身为中心的超新星。
        if heroId == "H009" and slot == "r" then cst.skills.r = 3 end
        if heroId == "H005" then
            cst.skills.d = 1
            cst.dragonForm = dragonStart
        end
        cst.mana = cst.maxMana
    end

    local dummyCoords = {}
    if dummyMode == "single" then
        dummyCoords = { { targetX, targetY } }
    elseif dummyMode == "pack" then
        local baseAng = math.atan(targetY, targetX)
        local baseDist = math.max(220, math.sqrt(targetX * targetX + targetY * targetY))
        dummyCoords = {
            { targetX, targetY },
            { math.cos(baseAng + 0.55) * (baseDist * 0.92), math.sin(baseAng + 0.55) * (baseDist * 0.92) },
            { math.cos(baseAng - 0.52) * (baseDist * 0.88), math.sin(baseAng - 0.52) * (baseDist * 0.88) },
            { math.cos(baseAng + 1.15) * (baseDist * 0.80), math.sin(baseAng + 1.15) * (baseDist * 0.80) },
        }
    end
    local rangerAttack = heroId == "H007" and slot == "ea"
    if rangerAttack and dummyMode == "pack" then
        local theta = math.atan(targetY,targetX)
        dummyCoords[2] = {math.cos(theta)*840, math.sin(theta)*840}
        dummyCoords[3] = {math.cos(theta)*290, math.sin(theta)*290}
    end
    local primary
    for idx, pt in ipairs(dummyCoords) do
        local du = makeUnit(12, "n001", pt[1], pt[2], { role = "dummy", heroId = "dummy_" .. idx, hp = 250000 })
        if idx == 1 then primary = du end
        Entity.register(du, { kind = "enemy", scope = "replay", tags = { enemy = true } })
    end

    local missile
    local function captureFrame()
        if missile and missile.alive then
            local t = math.min(1, (simTime-missile.launch)/missile.duration)
            missile.x, missile.y = primary.x*t, primary.y*t
            local z0 = terrainHeightAt(terrainMode,0,0)+(native.ulpz or 105)
            local z1 = terrainHeightAt(terrainMode,primary.x,primary.y)+58
            missile.z = z0 + t*(z1-z0) + 4*t*(1-t)*missile.distance*(native.uma1 or .12)
        end
        -- Sync attached effects to their unit positions
        for i = 1, #effectsOrder do
            local e = effectsById[effectsOrder[i]]
            if e and e.alive and e.attachUnit then
                local u = e.attachUnit
                e.x = u.x
                e.y = u.y
                local tz = terrainHeightAt(terrainMode, u.x, u.y)
                e.z = tz + (u.flyHeight or 0) + ((e.attachPoint == "overhead") and 115 or ((e.attachPoint == "chest") and 55 or 0))
            end
        end

        local uSnap = {}
        for i = 1, #units do
            local u = units[i]
            if u.hp > 0 then
                local tz = terrainHeightAt(terrainMode, u.x, u.y)
                uSnap[#uSnap + 1] = {
                    id = u.hid,
                    role = u.role,
                    heroId = u.heroId,
                    modelPath = u.modelPath,
                    modelScale = u == casterUnit and native.usca or nil,
                    x = roundN(u.x, 2),
                    y = roundN(u.y, 2),
                    z = roundN(tz + (u.flyHeight or 0), 2),
                    terrainZ = roundN(tz, 2),
                    flyHeight = roundN(u.flyHeight or 0, 2),
                    facingDeg = roundN(u.facing or 0, 2),
                    animAgeSec = roundN(simTime - (u.animStart or 0), 3),
                    anim = (u.anim or "stand") .. (u.alternate and " alternate" or ""),
                    hp = math.floor(u.hp),
                    maxHp = math.floor(u.maxHp),
                }
            end
        end

        local fxSnap = {}
        for i = 1, #effectsOrder do
            local e = effectsById[effectsOrder[i]]
            if e and e.alive then
                fxSnap[#fxSnap + 1] = {
                    id = e.id,
                    modelPath = e.modelPath,
                    x = roundN(e.x, 2),
                    y = roundN(e.y, 2),
                    z = roundN(e.z, 2),
                    size = roundN(e.size or 1.0, 3),
                    speed = roundN(e.speed or 1.0, 3),
                    mat4 = makeMat4ColMajor(e),
                    pathEnd = e.pathEnd, groundPlane = e.groundPlane, movingProjectile = e.movingProjectile,
                    pitchDeg = e.lastPitchDeg ~= nil and roundN(e.lastPitchDeg, 2) or nil,
                    yawDeg = e.lastYawDeg ~= nil and roundN(e.lastYawDeg, 2) or nil,
                    scaleX = e.lastScaleX ~= nil and roundN(e.lastScaleX, 3) or nil,
                    scaleY = e.lastScaleY ~= nil and roundN(e.lastScaleY, 3) or nil,
                    scaleZ = e.lastScaleZ ~= nil and roundN(e.lastScaleZ, 3) or nil,
                    ageSec = roundN(simTime - e.createdAt, 3),
                    attachUnitId = e.attachUnit and e.attachUnit.hid or nil,
                    attachPoint = e.attachPoint,
                }
            end
        end

        local ttSnap = {}
        for i = 1, #textTags do
            local tt = textTags[i]
            local age = simTime - tt.createdAt
            if tt.alive and tt.visible ~= false and (tt.permanent or age <= (tt.lifespan or 1.6)) then
                ttSnap[#ttSnap + 1] = {
                    id = tt.id,
                    text = tt.text,
                    x = roundN(tt.x, 1),
                    y = roundN(tt.y, 1),
                    z = roundN((tt.z or 25) + age * 45, 1),
                    r = tt.r, g = tt.g, b = tt.b,
                    ageSec = roundN(age, 2),
                }
            end
        end

        return {
            t = roundN(simTime, 3),
            units = uSnap,
            effects = fxSnap,
            floatTexts = ttSnap,
        }
    end

    local function runDueTimers()
        local guard = 0
        while guard < 120 do
            guard = guard + 1
            local firedAny = false
            -- Snapshot current length so timers created inside callbacks wait for next loop pass
            local n = #timers
            for i = 1, n do
                local tm = timers[i]
                if tm and not tm.cancelled and tm.due <= simTime + 1e-6 then
                    firedAny = true
                    if tm.interval then
                        tm.due = tm.due + tm.interval
                    else
                        tm.cancelled = true
                    end
                    local ok, ret = pcall(tm.fn)
                    if not ok then
                        errors[#errors + 1] = "Timer error: " .. tostring(ret)
                    elseif ret == false and tm.interval then
                        tm.cancelled = true
                    end
                end
            end
            if not firedAny then break end
        end
    end

    -- 回放连招也走真实判定。无靶时不会伪造照影或满势。
    local castOk = true
    local function castSlot(key)
        inCastSync = true
        local ok, result, reason = xpcall(function()
            if heroId=="H020" and key=="a" then
                -- 训练假人只提供一次来袭，减伤、反击、音画和刷新仍走地图代码。
                if primary then
                    local landed=SpireSkills.absorbDamage(casterUnit,160,"combat")
                    casterUnit.hp=math.max(1,casterUnit.hp-landed)
                end
                return true
            end
            if rangerAttack and key == "a" then
                if not primary then return true end
                -- 只模拟原生攻击前摇和飞行时间，直线筛选、副伤与特效走实际普攻回调。
                BridgeMock.Unit.setAnimation(casterUnit,"attack")
                local distance = math.sqrt(primary.x^2 + primary.y^2)
                local delay, speed = native.udp1 or .285, native.ua1z or 1200
                local launch = simTime + delay
                if distance > 0 then
                    VirtualTimer.after(delay, function()
                        missile = BridgeEffect.create(native.ua1m or [[ranger\models\KestrelFlight.mdx]],0,0,{yawDeg=initYaw})
                        missile.launch, missile.duration, missile.distance = launch, distance/speed, distance
                    end)
                end
                VirtualTimer.after(delay + distance/speed, function()
                    if missile then BridgeEffect.destroy(missile) end
                    SpireSkills.onBasicHit(casterUnit, primary, casterUnit.dmg or 100)
                end)
                return true
            end
            local skill = Balance.heroes[heroId].skills[key]
            if not directAI and skill and skill.animation then
                BridgeMock.Unit.setAnimation(casterUnit, skill.animation)
                if native.ucpt then
                    casterUnit.animStart = simTime - native.ucpt  -- 对齐物编 ucpt 与原生 SPELL_EFFECT
                end
            end
            local x, y = targetX, targetY
            if heroId == "H020" and key ~= "w" then
                if key=="e" and chain then
                    x, y = targetX*.60-targetY*.53, targetY*.60+targetX*.53
                end
                if not directAI then
                    casterUnit.facing=math.deg(math.atan(y-casterUnit.y,x-casterUnit.x))
                end
            elseif heroId == "H017" and slot == "qwer" and key == "w" then
                x, y = targetX*.35-targetY*.52, targetY*.35+targetX*.52
            elseif heroId == "H016" and slot == "wqer" and key == "w" then
                x, y = targetX*.65, targetY*.65
            elseif heroId == "H011" and slot == "qwe" and key == "q" then
                x, y = targetX*.88, targetY*.88
            elseif heroId == "H014" and slot == "qre" and key == "e" then
                -- 只改变施法输入，同步锁点、角度和目标命中全部由真实技能决定。
                x, y = targetX*.68 - targetY*.48, targetY*.68 + targetX*.48
            end
            return SpireSkills.cast(casterUnit, key, { tx = x, ty = y, fromNative = not directAI })
        end, debug.traceback)
        inCastSync = false
        if not ok or result == false then
            castOk = false
            errors[#errors + 1] = "Cast error " .. key .. ": " .. tostring(reason or result)
        end
    end
    castSlot(chain and slot:sub(1, 1) or slot)

    local frames = {}
    frames[#frames + 1] = captureFrame()

    local function advanceFrame()
        simTime = simTime + dt
        local f = casterUnit.flight
        if f then
            local dist = math.min(math.abs(f.target - f.z), (simTime - f.start) * f.speed)
            casterUnit.flyHeight = f.z + (f.target > f.z and dist or -dist)
        end
        runDueTimers()
    end
    local totalSteps = math.floor(duration / dt + 0.5)
    local function castTime(n)
        return (chain.times and chain.times[n]) or (n-1)*(chain.interval or .60)
    end
    local nextCast = 2
    for _ = 1, totalSteps do
        advanceFrame()
        local okTick, errTick = pcall(SpireSkills.tick, dt)
        if not okTick then errors[#errors + 1] = "SpireSkills.tick: " .. tostring(errTick) end
        if BuffManager.tick then pcall(BuffManager.tick, dt) end
        if chain and nextCast <= #slot and simTime + 1e-6 >= castTime(nextCast) then
            castSlot(slot:sub(nextCast, nextCast))
            nextCast = nextCast + 1
        end
        frames[#frames + 1] = captureFrame()
    end

    -- A late finisher refreshes elemental marks. Give the final cast the same
    -- grace window as a standalone cast, then check every persistent handle.
    local lastCast = chain and castTime(#slot) or 0
    local drainUntil = math.max(duration + 2.0, lastCast + 10.5)
    local graceSteps = math.floor(math.max(1.5, drainUntil - simTime) / dt + 0.5)
    for _ = 1, graceSteps do
        advanceFrame()
        pcall(SpireSkills.tick, dt)
        if BuffManager.tick then pcall(BuffManager.tick, dt) end
    end

    -- Back swords live as long as the hero. Exercise actual teardown before counting leaks.
    if heroId == "H008" then SpireSkills.unregisterUnit(casterUnit) end
    local leakedEffects = {}
    for i = 1, #effectsOrder do
        local e = effectsById[effectsOrder[i]]
        if e and e.alive then
            leakedEffects[#leakedEffects + 1] = {
                id = e.id,
                modelPath = e.modelPath,
                createdAt = roundN(e.createdAt, 3),
                attachPoint = e.attachPoint,
            }
        end
    end

    -- Unique models referenced across the recording
    local seenModels = {}
    local modelList = {}
    local function addModel(mp)
        if mp and mp ~= "" and not seenModels[mp] then
            seenModels[mp] = true
            modelList[#modelList + 1] = mp
        end
    end
    addModel(HERO_MODEL_BY_ID[dragonStart and "H006" or heroId])
    addModel(casterUnit.modelPath)
    for i = 1, #effectsOrder do
        addModel(effectsById[effectsOrder[i]].modelPath)
    end

    local hcfg = Balance.heroes and Balance.heroes[heroId] or {}
    local scfg = hcfg.skills and hcfg.skills[slot] or {}
    local _ = Projectile

    return {
        ok = true,
        heroId = heroId,
        heroName = hcfg.name or heroId,
        slot = slot,
        skillName = chain and chain.name or scfg.name or slot:upper(),
        target = { x = targetX, y = targetY, z = roundN(terrainHeightAt(terrainMode, targetX, targetY), 2) },
        terrainMode = terrainMode,
        dummyMode = dummyMode,
        cameraDistance = sandRequire("config.spire_rooms_cfg").byId.arena_main.cameraDistance,
        dt = dt,
        duration = duration,
        castOk = castOk,
        errors = errors,
        modelsUsed = modelList,
        frames = frames,
        telemetry = {
            totalEffectsCreated = telemetry.totalEffectsCreated,
            totalEffectsDestroyed = telemetry.totalEffectsDestroyed,
            leakedEffects = leakedEffects,
            transformBatches = telemetry.transformBatches,
            animEvents = telemetry.animEvents,
            setUnitPosSwallows = telemetry.setUnitPosSwallows,
            dedupCollisions = telemetry.dedupCollisions,
            sfxEvents = telemetry.sfxEvents,
            hitEvents = telemetry.hitEvents,
            castAreas = telemetry.castAreas,
        },
    }
end

-- CLI / RPC entry
if arg and arg[1] == "--list" then
    io.write(json.encode(listSkills()) .. "\n")
elseif arg and arg[1] == "--once" then
    local res = recordSkill({
        heroId = arg[2] or "H009",
        slot = arg[3] or "r",
        targetX = tonumber(arg[4]) or 480,
        targetY = tonumber(arg[5]) or 220,
        terrainMode = arg[6] or "flat",
    })
    io.write(json.encode(res) .. "\n")
else
    while true do
        local line = io.read("*l")
        if not line then break end
        line = line:match("^%s*(.-)%s*$")
        if line ~= "" then
            local okDec, req = pcall(json.decode, line)
            local resp
            if not okDec or type(req) ~= "table" then
                resp = { ok = false, error = "invalid json request" }
            elseif req.cmd == "list_skills" then
                local ok, r = pcall(listSkills)
                resp = ok and r or { ok = false, error = tostring(r) }
            elseif req.cmd == "record_skill" then
                local ok, r = pcall(recordSkill, req)
                resp = ok and r or { ok = false, error = tostring(r) }
            else
                resp = { ok = false, error = "unknown cmd: " .. tostring(req.cmd) }
            end
            io.write(json.encode(resp) .. "\n")
            io.flush()
        end
    end
end
