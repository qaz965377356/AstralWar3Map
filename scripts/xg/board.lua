---原生多面板 UI 模块
---封装 CreateMultiboard，每次读写单元格后立即释放 multiboarditem 句柄

local jass = require "jass.common"
local Util = require "xg.util"

---@class CoreBoardInstance
---@field _mb multiboard
---@field _rows integer
---@field _cols integer
---@field _colWidths number[]

---@class CoreBoard
local Board = {}
local BoardInstance = Util.class("CoreBoardInstance")

---构造多面板实例
---@param title string 面板标题
---@param rows integer 行数
---@param cols integer 列数
---@param colWidths number[]|nil 每列宽度（0..1 屏幕比例）
function BoardInstance:ctor(title, rows, cols, colWidths)
    local mb = jass.CreateMultiboard()
    self._mb = mb
    self._rows = rows
    self._cols = cols
    self._colWidths = colWidths or {}

    jass.MultiboardSetRowCount(mb, rows)
    jass.MultiboardSetColumnCount(mb, cols)
    jass.MultiboardSetTitleText(mb, title or "")

    for r = 1, rows do
        for c = 1, cols do
            local item = jass.MultiboardGetItem(mb, r - 1, c - 1)
            if item ~= nil then
                jass.MultiboardSetItemStyle(item, true, false)
                jass.MultiboardSetItemWidth(item, self._colWidths[c] or 0.08)
                jass.MultiboardSetItemValue(item, "")
                jass.MultiboardReleaseItem(item)
            end
        end
    end
end

---设置多面板标题
---@param title string
function BoardInstance:setTitle(title)
    jass.MultiboardSetTitleText(self._mb, tostring(title))
end

---设置指定单元格文本（1 基行列索引）
---@param row integer 行号 (1..rows)
---@param col integer 列号 (1..cols)
---@param text any 文本内容
function BoardInstance:setCell(row, col, text)
    if row < 1 or row > self._rows or col < 1 or col > self._cols then
        return
    end
    local item = jass.MultiboardGetItem(self._mb, row - 1, col - 1)
    if item ~= nil then
        jass.MultiboardSetItemValue(item, tostring(text))
        jass.MultiboardReleaseItem(item)
    end
end

---显示或隐藏多面板（请勿在地图 0.00 秒初始化同步调用）
---@param visible boolean
function BoardInstance:show(visible)
    jass.MultiboardDisplay(self._mb, visible ~= false)
    if visible ~= false then
        jass.MultiboardMinimize(self._mb, false)
    end
end

---创建一个新的原生多面板
---@param title string 面板标题
---@param rows integer 行数
---@param cols integer 列数
---@param colWidths number[]|nil 每列宽度数组
---@return CoreBoardInstance
function Board.create(title, rows, cols, colWidths)
    return BoardInstance.new(title, rows, cols, colWidths)
end

return Board
