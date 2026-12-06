---共享 UI 样式规范（「曜金黑曜」半屏高对比度版本）
---统一引用自定义 BLP 贴图与半屏清晰字号，消除原版木板拉伸糊化与透底问题。

---@class GameUIStyle
local UIStyle = {}

-- 底板与行纹理（自定义无损 BLP）
UIStyle.PANEL_TEX   = [[ui\fill_obsidian.blp]]
UIStyle.ROW_TEX     = [[ui\fill_slate.blp]]
UIStyle.DIVIDER_TEX = [[ui\border_gold.blp]]

-- 透明度（0-255，面板全不透明防透底）
UIStyle.PANEL_ALPHA   = 255
UIStyle.ROW_ALPHA     = 255
UIStyle.ROW_HOVER     = 255
UIStyle.DIVIDER_ALPHA = 220

-- 行尺寸（列表型面板共用）
UIStyle.ROW_W       = 0.490
UIStyle.ROW_H       = 0.044
UIStyle.ROW_STEP    = 0.050
UIStyle.ROW_START_Y = -0.082
UIStyle.ICON_SIZE   = 0.034
UIStyle.HEADER_H    = 0.082
UIStyle.FOOTER_H    = 0.024

-- 关闭按钮
UIStyle.CLOSE_W = 0.110
UIStyle.CLOSE_H = 0.030

-- 半屏清晰度字号
UIStyle.FONT_TITLE = 0.0158
UIStyle.FONT_SUB   = 0.0120
UIStyle.FONT_DESC  = 0.0106
UIStyle.FONT_PRICE = 0.0122

-- 配色（War3 颜色码）
UIStyle.COLOR_TITLE    = "ffd166"
UIStyle.COLOR_SUBTITLE = "38bdf8"
UIStyle.COLOR_TEXT     = "f5f2eb"
UIStyle.COLOR_DESC     = "c5d0e0"
UIStyle.COLOR_GOLD     = "ffd166"
UIStyle.COLOR_OK       = "4ade80"
UIStyle.COLOR_WARN     = "fb923c"
UIStyle.COLOR_BAD      = "f87171"

---面板居中 Y 位置（上移避开底部英雄栏与快捷功能横条）
UIStyle.PANEL_CENTER_Y = 0.355

return UIStyle
