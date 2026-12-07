---KKWE 原生 Lua 框架总入口
---基于 yd_lua_engine / yd_jass_api / kkapi 构建

local jass = require "jass.common"
local japi = require "jass.japi"
local runtime = require "jass.runtime"

-- 配置 Lua 引擎运行时参数：handle_level=1 使用 lightuserdata 与 JASS 对齐，禁用 sleep 并开启崩溃捕获
runtime.handle_level = 1
runtime.sleep = false
runtime.catch_crash = true

local Util = require "xg.util"
local Log = require "xg.log"

-- 立即初始化日志与全局错误处理器（线上默认关闭黑色控制台窗口，保留文件日志与异常捕获）
Log.init(false)

local Timer = require "xg.timer"
local Event = require "xg.event"
local Unit = require "xg.unit"
local Player = require "xg.player"
local Effect = require "xg.effect"
local Board = require "xg.board"
local Sync = require "xg.sync"
local UI = require "xg.ui"

-- 可选加载 KKWE 平台扩展封装
local okKk, kkapi = pcall(require, "xg.engine.kkapi")
local okDz, dzapi = pcall(require, "xg.engine.dzapi")

---@class Core
local Core = {
    Util = Util,
    Log = Log,
    Timer = Timer,
    Event = Event,
    Unit = Unit,
    Player = Player,
    Effect = Effect,
    Board = Board,
    Sync = Sync,
    UI = UI,
    jass = jass,
    japi = japi,
    kkapi = okKk and kkapi or nil,
    dzapi = okDz and dzapi or nil,
}

Log.info("[Core] KKWE原生框架初始化完成, 日志目录:", Log.getLogPath())

return Core
