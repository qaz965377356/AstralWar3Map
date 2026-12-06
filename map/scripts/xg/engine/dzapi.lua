local jass = require "jass.common"
local japi = require "jass.japi"

---DZAPI平台接口封装
---提供对战平台相关的API功能，如VIP检测、存档、商城等
---@class dzapi
local dzapi = {}

---@type fun(玩家:player, 商品:string):boolean
dzapi.DzAPI_Map_HasMallItem = japi.DzAPI_Map_HasMallItem

---@type fun(玩家:player):integer
dzapi.DzAPI_Map_GetMapLevel = japi.DzAPI_Map_GetMapLevel

---@type fun(数据类型:integer, 玩家:player?, 参数1:string?, 参数2:string?, 参数3:boolean, 参数4:integer, 参数5:integer, 参数6:integer):integer
dzapi.RequestExtraIntegerData = japi.RequestExtraIntegerData

---@type fun(数据类型:integer, 玩家:player?, 参数1:string?, 参数2:string?, 参数3:boolean, 参数4:integer, 参数5:integer, 参数6:integer):boolean
dzapi.RequestExtraBooleanData = japi.RequestExtraBooleanData

---@type fun(数据类型:integer, 玩家:player?, 参数1:string?, 参数2:string?, 参数3:boolean, 参数4:integer, 参数5:integer, 参数6:integer):string
dzapi.RequestExtraStringData = japi.RequestExtraStringData

---@type fun(数据类型:integer, 玩家:player, 参数1:string, 参数2:string, 参数3:boolean, 参数4:integer, 参数5:integer, 参数6:integer):number
dzapi.RequestExtraRealData = japi.RequestExtraRealData

---保存服务器存档
---@param whichPlayer player 玩家
---@param key string 键名
---@param value string? 值
---@return boolean 是否成功
function dzapi.DzAPI_Map_SaveServerValue(whichPlayer, key, value)
    return dzapi.RequestExtraBooleanData(4, whichPlayer, key, value, false, 0, 0, 0)
end

---读取服务器存档
---@param whichPlayer player 玩家
---@param key string 键名
---@return string 存档值
function dzapi.DzAPI_Map_GetServerValue(whichPlayer, key)
    return dzapi.RequestExtraStringData(5, whichPlayer, key, nil, false, 0, 0, 0)
end

---取游戏开始时间
---@return integer 游戏开始时间
function dzapi.DzAPI_Map_GetGameStartTime()
    return dzapi.RequestExtraIntegerData(11, nil, nil, nil, false, 0, 0, 0)
end

---判断当前是否rpg天梯
---@return boolean 是否rpg天梯
function dzapi.DzAPI_Map_IsRPGLadder()
    return dzapi.RequestExtraBooleanData(12, nil, nil, nil, false, 0, 0, 0)
end

---获取匹配类型
---@return integer 匹配类型
function dzapi.DzAPI_Map_GetMatchType()
    return dzapi.RequestExtraIntegerData(13, nil, nil, nil, false, 0, 0, 0)
end

---统计-提交地图数据
---@param whichPlayer player 玩家
---@param key string 键名
---@param value string 值
function dzapi.DzAPI_Map_Stat_SetStat(whichPlayer, key, value)
    dzapi.RequestExtraIntegerData(7, whichPlayer, key, value, false, 0, 0, 0)
end

---天梯-统计数据
---@param whichPlayer player 玩家
---@param key string 键名
---@param value string 值
function dzapi.DzAPI_Map_Ladder_SetStat(whichPlayer, key, value)
    dzapi.RequestExtraIntegerData(8, whichPlayer, key, value, false, 0, 0, 0)
end

---天梯-统计数据
---@param whichPlayer player 玩家
---@param key string 键名
---@param value string 值
function dzapi.DzAPI_Map_Ladder_SetPlayerStat(whichPlayer, key, value)
    dzapi.RequestExtraIntegerData(9, whichPlayer, key, value, false, 0, 0, 0)
end

---读取加载服务器存档时的错误码
---@param whichPlayer player 玩家
---@return integer 错误码
function dzapi.DzAPI_Map_GetServerValueErrorCode(whichPlayer)
    return dzapi.RequestExtraIntegerData(6, whichPlayer, nil, nil, false, 0, 0, 0)
end

---获取天梯等级
---@param whichPlayer player 玩家
---@return integer 天梯等级
function dzapi.DzAPI_Map_GetLadderLevel(whichPlayer)
    return dzapi.RequestExtraIntegerData(14, whichPlayer, nil, nil, false, 0, 0, 0)
end

---获取玩家身份类型
---@param whichPlayer player 玩家
---@param id integer 身份ID
---@return boolean 是否具有该身份
function dzapi.KKApiPlayerIdentityType(whichPlayer, id)
    return dzapi.RequestExtraBooleanData(92, whichPlayer, nil, nil, false, id, 0, 0)
end

---判断是否红V
---@param whichPlayer player 玩家
---@return boolean 是否红V
function dzapi.DzAPI_Map_IsRedVIP(whichPlayer)
    return dzapi.KKApiPlayerIdentityType(whichPlayer, 4)
end

---判断是否蓝V
---@param whichPlayer player 玩家
---@return boolean 是否蓝V
function dzapi.DzAPI_Map_IsBlueVIP(whichPlayer)
    return dzapi.KKApiPlayerIdentityType(whichPlayer, 3)
end

---获取天梯排名
---@param whichPlayer player 玩家
---@return integer 天梯排名
function dzapi.DzAPI_Map_GetLadderRank(whichPlayer)
    return dzapi.RequestExtraIntegerData(17, whichPlayer, nil, nil, false, 0, 0, 0)
end

---获取地图等级排名
---@param whichPlayer player 玩家
---@return integer 地图等级排名
function dzapi.DzAPI_Map_GetMapLevelRank(whichPlayer)
    return dzapi.RequestExtraIntegerData(18, whichPlayer, nil, nil, false, 0, 0, 0)
end

---获取公会职责 Member=10 Admin=20 Leader=30
---@param whichPlayer player 玩家
---@return integer 公会职责
function dzapi.DzAPI_Map_GetGuildRole(whichPlayer)
    return dzapi.RequestExtraIntegerData(20, whichPlayer, nil, nil, false, 0, 0, 0)
end

---检查是否大厅地图
---@return boolean 是否大厅地图
function dzapi.DzAPI_Map_IsRPGLobby()
    return dzapi.RequestExtraBooleanData(10, nil, nil, nil, false, 0, 0, 0)
end

---用作完成某个任务，发奖励
---@param whichPlayer player 玩家
---@param key string 键名
---@param value string 值
function dzapi.DzAPI_Map_MissionComplete(whichPlayer, key, value)
    dzapi.RequestExtraIntegerData(1, whichPlayer, key, value, false, 0, 0, 0)
end

---获取服务器上的活动数据
---@return string 活动数据
function dzapi.DzAPI_Map_GetActivityData()
    return dzapi.RequestExtraStringData(2, nil, nil, nil, false, 0, 0, 0)
end

---获取地图配置
---@param key string 键名
---@return string 配置值
function dzapi.DzAPI_Map_GetMapConfig(key)
    return dzapi.RequestExtraStringData(21, nil, key, nil, false, 0, 0, 0)
end

---保存服务器存档组
---@param whichPlayer player 玩家
---@param key string 键名
---@param value string 值
---@return boolean 是否成功
function dzapi.DzAPI_Map_SavePublicArchive(whichPlayer, key, value)
    return dzapi.RequestExtraBooleanData(31, whichPlayer, key, value, false, 0, 0, 0)
end

---读取服务器存档组
---@param whichPlayer player 玩家
---@param key string 键名
---@return string 存档值
function dzapi.DzAPI_Map_GetPublicArchive(whichPlayer, key)
    return dzapi.RequestExtraStringData(32, whichPlayer, key, nil, false, 0, 0, 0)
end

---使用消耗品
---@param whichPlayer player 玩家
---@param key string 键名
function dzapi.DzAPI_Map_UseConsumablesItem(whichPlayer, key)
    dzapi.RequestExtraIntegerData(33, whichPlayer, key, nil, false, 0, 0, 0)
end

---触发boss击杀
---@param whichPlayer player 玩家
---@param key string 键名
function dzapi.DzAPI_Map_OrpgTrigger(whichPlayer, key)
    dzapi.RequestExtraIntegerData(28, whichPlayer, key, nil, false, 0, 0, 0)
end

---读取服务器掉落数据
---@param whichPlayer player 玩家
---@param key string 键名
---@return string 掉落数据
function dzapi.DzAPI_Map_GetServerArchiveDrop(whichPlayer, key)
    return dzapi.RequestExtraStringData(27, whichPlayer, key, nil, false, 0, 0, 0)
end

---读取服务器装备数据
---@param whichPlayer player 玩家
---@param key string 键名
---@return integer 装备数据
function dzapi.DzAPI_Map_GetServerArchiveEquip(whichPlayer, key)
    return dzapi.RequestExtraIntegerData(26, whichPlayer, key, nil, false, 0, 0, 0)
end

---获取平台VIP状态
---@param whichPlayer player 玩家
---@return integer VIP状态
function dzapi.DzAPI_Map_GetPlatformVIP(whichPlayer)
    return dzapi.RequestExtraIntegerData(30, whichPlayer, nil, nil, false, 0, 0, 0)
end

---判断是否平台VIP
---@param whichPlayer player 玩家
---@return boolean 是否VIP
function dzapi.DzAPI_Map_IsPlatformVIP(whichPlayer)
    return dzapi.DzAPI_Map_GetPlatformVIP(whichPlayer) > 0
end

---全局获取存储字符串
---@param key string 键名
---@return string 存储的字符串
function dzapi.DzAPI_Map_Global_GetStoreString(key)
    return dzapi.RequestExtraStringData(36, jass.GetLocalPlayer(), key, nil, false, 0, 0, 0)
end

---全局存储字符串
---@param key string 键名
---@param value string 值
function dzapi.DzAPI_Map_Global_StoreString(key, value)
    dzapi.RequestExtraBooleanData(37, jass.GetLocalPlayer(), key, value, false, 0, 0, 0)
end

---全局变更消息
---@param trig trigger 触发器
function dzapi.DzAPI_Map_Global_ChangeMsg(trig)
    japi.DzTriggerRegisterSyncData(trig, "DZGAU", true)
end

---获取服务器存档
---@param whichPlayer player 玩家
---@param key string 键名
---@return string 存档值
function dzapi.DzAPI_Map_ServerArchive(whichPlayer, key)
    return dzapi.RequestExtraStringData(38, whichPlayer, key, nil, false, 0, 0, 0)
end

---保存服务器存档
---@param whichPlayer player 玩家
---@param key string 键名
---@param value string 值
function dzapi.DzAPI_Map_SaveServerArchive(whichPlayer, key, value)
    dzapi.RequestExtraBooleanData(39, whichPlayer, key, value, false, 0, 0, 0)
end

---是否RPG快速匹配
---@return boolean 是否快速匹配
function dzapi.DzAPI_Map_IsRPGQuickMatch()
    return dzapi.RequestExtraBooleanData(40, nil, nil, nil, false, 0, 0, 0)
end

---获取商城物品数量
---@param whichPlayer player 玩家
---@param key string 键名
---@return integer 物品数量
function dzapi.DzAPI_Map_GetMallItemCount(whichPlayer, key)
    return dzapi.RequestExtraIntegerData(41, whichPlayer, key, nil, false, 0, 0, 0)
end

---消耗商城物品
---@param whichPlayer player 玩家
---@param key string 键名
---@param count integer 数量
---@return boolean 是否成功
function dzapi.DzAPI_Map_ConsumeMallItem(whichPlayer, key, count)
    return dzapi.RequestExtraBooleanData(42, whichPlayer, key, nil, false, count, 0, 0)
end

---启用平台设置
---@param whichPlayer player 玩家
---@param option integer 选项
---@param enable boolean 是否启用
---@return boolean 是否成功
function dzapi.DzAPI_Map_EnablePlatformSettings(whichPlayer, option, enable)
    return dzapi.RequestExtraBooleanData(43, whichPlayer, nil, nil, enable, option, 0, 0)
end

---获取玩家服务器存档是否成功
---@param whichPlayer player 玩家
---@return boolean 是否成功
function dzapi.GetPlayerServerValueSuccess(whichPlayer)
    return dzapi.DzAPI_Map_GetServerValueErrorCode(whichPlayer) == 0
end

---存储整数EX
---@param whichPlayer player 玩家
---@param key string 键名
---@param value integer 值
function dzapi.DzAPI_Map_StoreIntegerEX(whichPlayer, key, value)
    key = "I" .. key
    dzapi.RequestExtraBooleanData(39, whichPlayer, key, tostring(value), false, 0, 0, 0)
end

---获取存储整数EX
---@param whichPlayer player 玩家
---@param key string 键名
---@return integer 整数值
function dzapi.DzAPI_Map_GetStoredIntegerEX(whichPlayer, key)
    key = "I" .. key
    local value = dzapi.RequestExtraStringData(38, whichPlayer, key, nil, false, 0, 0, 0)
    return tonumber(value) or 0
end

---存储整数
---@param whichPlayer player 玩家
---@param key string 键名
---@param value integer 值
function dzapi.DzAPI_Map_StoreInteger(whichPlayer, key, value)
    key = "I" .. key
    dzapi.DzAPI_Map_SaveServerValue(whichPlayer, key, tostring(value))
end

---获取存储整数
---@param whichPlayer player 玩家
---@param key string 键名
---@return integer 整数值
function dzapi.DzAPI_Map_GetStoredInteger(whichPlayer, key)
    key = "I" .. key
    local value = dzapi.DzAPI_Map_GetServerValue(whichPlayer, key)
    return tonumber(value) or 0
end

---评论总数1
---@param whichPlayer player 玩家
---@param id integer ID
---@return integer 评论总数
function dzapi.DzAPI_Map_CommentTotalCount1(whichPlayer, id)
    return dzapi.RequestExtraIntegerData(52, whichPlayer, nil, nil, false, id, 0, 0)
end

---存储实数
---@param whichPlayer player 玩家
---@param key string 键名
---@param value number 值
function dzapi.DzAPI_Map_StoreReal(whichPlayer, key, value)
    key = "R" .. key
    dzapi.DzAPI_Map_SaveServerValue(whichPlayer, key, tostring(value))
end

---获取存储实数
---@param whichPlayer player 玩家
---@param key string 键名
---@return number 实数值
function dzapi.DzAPI_Map_GetStoredReal(whichPlayer, key)
    key = "R" .. key
    local value = dzapi.DzAPI_Map_GetServerValue(whichPlayer, key)
    return tonumber(value) or 0
end

---存储布尔值
---@param whichPlayer player 玩家
---@param key string 键名
---@param value boolean 值
function dzapi.DzAPI_Map_StoreBoolean(whichPlayer, key, value)
    key = "B" .. key
    if value then
        dzapi.DzAPI_Map_SaveServerValue(whichPlayer, key, "1")
    else
        dzapi.DzAPI_Map_SaveServerValue(whichPlayer, key, "0")
    end
end

---获取存储布尔值
---@param whichPlayer player 玩家
---@param key string 键名
---@return boolean 布尔值
function dzapi.DzAPI_Map_GetStoredBoolean(whichPlayer, key)
    key = "B" .. key
    local value = dzapi.DzAPI_Map_GetServerValue(whichPlayer, key)
    return value == "1"
end

---存储字符串
---@param whichPlayer player 玩家
---@param key string 键名
---@param value string 值
function dzapi.DzAPI_Map_StoreString(whichPlayer, key, value)
    key = "S" .. key
    dzapi.DzAPI_Map_SaveServerValue(whichPlayer, key, value)
end

---获取存储字符串
---@param whichPlayer player 玩家
---@param key string 键名
---@return string 字符串值
function dzapi.DzAPI_Map_GetStoredString(whichPlayer, key)
    return dzapi.DzAPI_Map_GetServerValue(whichPlayer, "S" .. key)
end

---存储字符串EX
---@param whichPlayer player 玩家
---@param key string 键名
---@param value string 值
function dzapi.DzAPI_Map_StoreStringEX(whichPlayer, key, value)
    key = "S" .. key
    dzapi.RequestExtraBooleanData(39, whichPlayer, key, value, false, 0, 0, 0)
end

---获取存储字符串EX
---@param whichPlayer player 玩家
---@param key string 键名
---@return string 字符串值
function dzapi.DzAPI_Map_GetStoredStringEX(whichPlayer, key)
    return dzapi.RequestExtraStringData(38, whichPlayer, "S" .. key, nil, false, 0, 0, 0)
end

---获取存储单位类型
---@param whichPlayer player 玩家
---@param key string 键名
---@return integer 单位类型
function dzapi.DzAPI_Map_GetStoredUnitType(whichPlayer, key)
    key = "I" .. key
    local value = dzapi.DzAPI_Map_GetServerValue(whichPlayer, key)
    return tonumber(value) or 0
end

---获取存储技能ID
---@param whichPlayer player 玩家
---@param key string 键名
---@return integer 技能ID
function dzapi.DzAPI_Map_GetStoredAbilityId(whichPlayer, key)
    key = "I" .. key
    local value = dzapi.DzAPI_Map_GetServerValue(whichPlayer, key)
    return tonumber(value) or 0
end

---清除存储任务
---@param whichPlayer player 玩家
---@param key string 键名
function dzapi.DzAPI_Map_FlushStoredMission(whichPlayer, key)
    dzapi.DzAPI_Map_SaveServerValue(whichPlayer, key, nil)
end

---天梯提交整数数据
---@param whichPlayer player 玩家
---@param key string 键名
---@param value integer 值
function dzapi.DzAPI_Map_Ladder_SubmitIntegerData(whichPlayer, key, value)
    dzapi.DzAPI_Map_Ladder_SetStat(whichPlayer, key, tostring(value))
end

---统计提交单位ID数据
---@param whichPlayer player 玩家
---@param key string 键名
---@param value integer 单位ID
function dzapi.DzAPI_Map_Stat_SubmitUnitIdData(whichPlayer, key, value)
    if value ~= 0 then
        dzapi.DzAPI_Map_Ladder_SetStat(whichPlayer, key, tostring(value))
    end
end

---统计提交单位数据
---@param whichPlayer player 玩家
---@param key string 键名
---@param value unit 单位
function dzapi.DzAPI_Map_Stat_SubmitUnitData(whichPlayer, key, value)
    dzapi.DzAPI_Map_Stat_SubmitUnitIdData(whichPlayer, key, jass.GetUnitTypeId(value))
end

---天梯提交技能ID数据
---@param whichPlayer player 玩家
---@param key string 键名
---@param value integer 技能ID
function dzapi.DzAPI_Map_Ladder_SubmitAblityIdData(whichPlayer, key, value)
    if value ~= 0 then
        dzapi.DzAPI_Map_Ladder_SetStat(whichPlayer, key, tostring(value))
    end
end

---天梯提交物品ID数据
---@param whichPlayer player 玩家
---@param key string 键名
---@param value integer 物品ID
function dzapi.DzAPI_Map_Ladder_SubmitItemIdData(whichPlayer, key, value)
    if value ~= 0 then
        dzapi.DzAPI_Map_Ladder_SetStat(whichPlayer, key, tostring(value))
    end
end

---天梯提交物品数据
---@param whichPlayer player 玩家
---@param key string 键名
---@param value item 物品
function dzapi.DzAPI_Map_Ladder_SubmitItemData(whichPlayer, key, value)
    dzapi.DzAPI_Map_Ladder_SubmitItemIdData(whichPlayer, key, jass.GetItemTypeId(value))
end

---天梯提交布尔数据
---@param whichPlayer player 玩家
---@param key string 键名
---@param value boolean 布尔值
function dzapi.DzAPI_Map_Ladder_SubmitBooleanData(whichPlayer, key, value)
    if value then
        dzapi.DzAPI_Map_Ladder_SetStat(whichPlayer, key, "1")
    else
        dzapi.DzAPI_Map_Ladder_SetStat(whichPlayer, key, "0")
    end
end

---天梯提交标题
---@param whichPlayer player 玩家
---@param value string 标题
function dzapi.DzAPI_Map_Ladder_SubmitTitle(whichPlayer, value)
    dzapi.DzAPI_Map_Ladder_SetStat(whichPlayer, value, "1")
end

---天梯提交玩家排名
---@param whichPlayer player 玩家
---@param value integer 排名
function dzapi.DzAPI_Map_Ladder_SubmitPlayerRank(whichPlayer, value)
    dzapi.DzAPI_Map_Ladder_SetPlayerStat(whichPlayer, "RankIndex", tostring(value))
end

---天梯提交玩家额外经验
---@param whichPlayer player 玩家
---@param value integer 额外经验
function dzapi.DzAPI_Map_Ladder_SubmitPlayerExtraExp(whichPlayer, value)
    dzapi.DzAPI_Map_Ladder_SetStat(whichPlayer, "ExtraExp", tostring(value))
end

---获取已玩游戏数
---@param whichPlayer player 玩家
---@return integer 已玩游戏数
function dzapi.DzAPI_Map_PlayedGames(whichPlayer)
    return dzapi.RequestExtraIntegerData(45, whichPlayer, nil, nil, false, 0, 0, 0)
end

---获取评论数
---@param whichPlayer player 玩家
---@return integer 评论数
function dzapi.DzAPI_Map_CommentCount(whichPlayer)
    return dzapi.RequestExtraIntegerData(46, whichPlayer, nil, nil, false, 0, 0, 0)
end

---获取好友数
---@param whichPlayer player 玩家
---@return integer 好友数
function dzapi.DzAPI_Map_FriendCount(whichPlayer)
    return dzapi.RequestExtraIntegerData(47, whichPlayer, nil, nil, false, 0, 0, 0)
end

---是否鉴赏家
---@param whichPlayer player 玩家
---@return boolean 是否鉴赏家
function dzapi.DzAPI_Map_IsConnoisseur(whichPlayer)
    return dzapi.RequestExtraBooleanData(48, whichPlayer, nil, nil, false, 0, 0, 0)
end

---是否作者
---@param whichPlayer player 玩家
---@return boolean 是否作者
function dzapi.DzAPI_Map_IsAuthor(whichPlayer)
    return dzapi.RequestExtraBooleanData(50, whichPlayer, nil, nil, false, 0, 0, 0)
end

---获取评论总数
---@return integer 评论总数
function dzapi.DzAPI_Map_CommentTotalCount()
    return dzapi.RequestExtraIntegerData(51, nil, nil, nil, false, 0, 0, 0)
end

---统计
---@param whichPlayer player 玩家
---@param eventKey string 事件键名
---@param eventType string 事件类型
---@param value integer 值
function dzapi.DzAPI_Map_Statistics(whichPlayer, eventKey, eventType, value)
    dzapi.RequestExtraBooleanData(34, whichPlayer, eventKey, eventType, false, value, 0, 0)
end

---返回
---@param whichPlayer player 玩家
---@param label integer 标签
---@return boolean 是否成功
function dzapi.DzAPI_Map_Returns(whichPlayer, label)
    return dzapi.RequestExtraBooleanData(53, whichPlayer, nil, nil, false, label, 0, 0)
end

---获取连续次数
---@param whichPlayer player 玩家
---@param id integer ID
---@return integer 连续次数
function dzapi.DzAPI_Map_ContinuousCount(whichPlayer, id)
    return dzapi.RequestExtraIntegerData(54, whichPlayer, nil, nil, false, id, 0, 0)
end

---是否为玩家
---@param whichPlayer player 玩家
---@return boolean 是否为玩家
function dzapi.DzAPI_Map_IsPlayer(whichPlayer)
    return dzapi.RequestExtraBooleanData(55, whichPlayer, nil, nil, false, 0, 0, 0)
end

---获取所有地图的总游戏时长
---@param whichPlayer player 玩家
---@return integer 总游戏时长
function dzapi.DzAPI_Map_MapsTotalPlayed(whichPlayer)
    return dzapi.RequestExtraIntegerData(56, whichPlayer, nil, nil, false, 0, 0, 0)
end

---获取指定地图的地图等级
---@param whichPlayer player 玩家
---@param mapId integer 地图ID
---@return integer 地图等级
function dzapi.DzAPI_Map_MapsLevel(whichPlayer, mapId)
    return dzapi.RequestExtraIntegerData(57, whichPlayer, nil, nil, false, mapId, 0, 0)
end

---获取所有地图的金币消耗
---@param whichPlayer player 玩家
---@param mapId integer 地图ID
---@return integer 金币消耗
function dzapi.DzAPI_Map_MapsConsumeGold(whichPlayer, mapId)
    return dzapi.RequestExtraIntegerData(58, whichPlayer, nil, nil, false, mapId, 0, 0)
end

---获取所有地图的木材消耗
---@param whichPlayer player 玩家
---@param mapId integer 地图ID
---@return integer 木材消耗
function dzapi.DzAPI_Map_MapsConsumeLumber(whichPlayer, mapId)
    return dzapi.RequestExtraIntegerData(59, whichPlayer, nil, nil, false, mapId, 0, 0)
end

---消费 1-199
---@param whichPlayer player 玩家
---@param mapId integer 地图ID
---@return boolean 是否在此消费区间
function dzapi.DzAPI_Map_MapsConsumeLv1(whichPlayer, mapId)
    return dzapi.RequestExtraBooleanData(60, whichPlayer, nil, nil, false, mapId, 0, 0)
end

---消费 200-499
---@param whichPlayer player 玩家
---@param mapId integer 地图ID
---@return boolean 是否在此消费区间
function dzapi.DzAPI_Map_MapsConsumeLv2(whichPlayer, mapId)
    return dzapi.RequestExtraBooleanData(61, whichPlayer, nil, nil, false, mapId, 0, 0)
end

---消费 500~999
---@param whichPlayer player 玩家
---@param mapId integer 地图ID
---@return boolean 是否在此消费区间
function dzapi.DzAPI_Map_MapsConsumeLv3(whichPlayer, mapId)
    return dzapi.RequestExtraBooleanData(62, whichPlayer, nil, nil, false, mapId, 0, 0)
end

---消费 1000+
---@param whichPlayer player 玩家
---@param mapId integer 地图ID
---@return boolean 是否在此消费区间
function dzapi.DzAPI_Map_MapsConsumeLv4(whichPlayer, mapId)
    return dzapi.RequestExtraBooleanData(63, whichPlayer, nil, nil, false, mapId, 0, 0)
end

---检查是否装备着皮肤
---@param whichPlayer player 玩家
---@param skinType integer 皮肤类型（头像=1、边框=2、称号=3、底纹=4）
---@param id integer ID
---@return boolean 是否装备
function dzapi.DzAPI_Map_IsPlayerUsingSkin(whichPlayer, skinType, id)
    return dzapi.RequestExtraBooleanData(64, whichPlayer, nil, nil, false, skinType, id, 0)
end

---获取论坛数据
---@param whichPlayer player 玩家
---@param whichData integer 数据类型（0=累计获得赞数，1=精华帖数量，2=发表回复次数，3=收到的欢乐数，4=是否发过贴子，5=是否版主，6=主题数量）
---@return integer 数据值
function dzapi.DzAPI_Map_GetForumData(whichPlayer, whichData)
    return dzapi.RequestExtraIntegerData(65, whichPlayer, nil, nil, false, whichData, 0, 0)
end

---玩家标记
---@param whichPlayer player 玩家
---@param label integer 标签（1=曾经是平台回流用户，2=当前是平台回流用户，4=曾经是地图回流用户，8=当前是地图回流用户，16=地图是否被玩家收藏）
---@return boolean 是否具有该标记
function dzapi.DzAPI_Map_PlayerFlags(whichPlayer, label)
    return dzapi.RequestExtraBooleanData(53, whichPlayer, nil, nil, false, label, 0, 0)
end

---获取宝箱抽取次数EX
---@param whichPlayer player 玩家
---@param index integer 索引
---@return integer 抽取次数
function dzapi.DzAPI_Map_GetLotteryUsedCountEx(whichPlayer, index)
    return dzapi.RequestExtraIntegerData(68, whichPlayer, nil, nil, false, index, 0, 0)
end

---获取宝箱抽取次数
---@param whichPlayer player 玩家
---@return integer 抽取次数
function dzapi.DzAPI_Map_GetLotteryUsedCount(whichPlayer)
    return dzapi.DzAPI_Map_GetLotteryUsedCountEx(whichPlayer, 0) + dzapi.DzAPI_Map_GetLotteryUsedCountEx(whichPlayer, 1) +
    dzapi.DzAPI_Map_GetLotteryUsedCountEx(whichPlayer, 2)
end

---打开商城
---@param whichPlayer player 玩家
---@param whichkey string 键名
---@return boolean 是否成功
function dzapi.DzAPI_Map_OpenMall(whichPlayer, whichkey)
    return dzapi.RequestExtraBooleanData(66, whichPlayer, whichkey, nil, false, 0, 0, 0)
end

---游戏结算提交数据
---@param whichPlayer player 玩家
---@param key string 键名
---@param value string 值
function dzapi.DzAPI_Map_GameResult_CommitData(whichPlayer, key, value)
    dzapi.RequestExtraIntegerData(69, whichPlayer, key, value, false, 0, 0, 0)
end

---游戏结算提交标题
---@param whichPlayer player 玩家
---@param value string 标题
function dzapi.DzAPI_Map_GameResult_CommitTitle(whichPlayer, value)
    dzapi.DzAPI_Map_GameResult_CommitData(whichPlayer, value, "1")
end

---游戏结算提交玩家排名
---@param whichPlayer player 玩家
---@param value integer 排名
function dzapi.DzAPI_Map_GameResult_CommitPlayerRank(whichPlayer, value)
    dzapi.DzAPI_Map_GameResult_CommitData(whichPlayer, "RankIndex", tostring(value))
end

---游戏结算提交游戏模式
---@param value string 游戏模式
function dzapi.DzAPI_Map_GameResult_CommitGameMode(value)
    dzapi.DzAPI_Map_GameResult_CommitData(jass.GetLocalPlayer(), "InnerGameMode", value)
end

---游戏结算提交游戏结果
---@param whichPlayer player 玩家
---@param value integer 游戏结果
function dzapi.DzAPI_Map_GameResult_CommitGameResult(whichPlayer, value)
    dzapi.DzAPI_Map_GameResult_CommitData(whichPlayer, "GameResult", tostring(value))
end

---游戏结算提交游戏结果（不结束）
---@param whichPlayer player 玩家
---@param value integer 游戏结果
function dzapi.DzAPI_Map_GameResult_CommitGameResultNoEnd(whichPlayer, value)
    dzapi.DzAPI_Map_GameResult_CommitData(whichPlayer, "GameResultNoEnd", tostring(value))
end

---获取距最后一次游戏的秒数
---@param whichPlayer player 玩家
---@return integer 秒数
function dzapi.DzAPI_Map_GetSinceLastPlayedSeconds(whichPlayer)
    return dzapi.RequestExtraIntegerData(70, whichPlayer, nil, nil, false, 0, 0, 0)
end

---游戏内快速购买
---@param whichPlayer player 玩家
---@param key string 键名
---@param count integer 数量
---@param seconds integer 秒数
---@return boolean 是否成功
function dzapi.DzAPI_Map_QuickBuy(whichPlayer, key, count, seconds)
    return dzapi.RequestExtraBooleanData(72, whichPlayer, key, nil, false, count, seconds, 0)
end

---取消快速购买
---@param whichPlayer player 玩家
---@return boolean 是否成功
function dzapi.DzAPI_Map_CancelQuickBuy(whichPlayer)
    return dzapi.RequestExtraBooleanData(73, whichPlayer, nil, nil, false, 0, 0, 0)
end

---是否地图测试服
---@return boolean 是否测试服
function dzapi.DzAPI_Map_IsMapTest()
    return dzapi.RequestExtraBooleanData(74, nil, nil, nil, false, 0, 0, 0)
end

---判断是加载成功某个玩家的道具
---@param whichPlayer player 玩家
---@return boolean 是否加载成功
function dzapi.DzAPI_Map_PlayerLoadedItems(whichPlayer)
    return dzapi.RequestExtraBooleanData(77, whichPlayer, nil, nil, false, 0, 0, 0)
end

---获取自定义排行榜数量
---@param id integer ID
---@return integer 数量
function dzapi.DzAPI_Map_CustomRankCount(id)
    return dzapi.RequestExtraIntegerData(78, nil, nil, nil, false, id, 0, 0)
end

---获取排行榜上指定排名的用户名称
---@param id integer ID
---@param ranking integer 排名
---@return string 用户名称
function dzapi.DzAPI_Map_CustomRankPlayerName(id, ranking)
    return dzapi.RequestExtraStringData(79, nil, nil, nil, false, id, ranking, 0)
end

---获取排行榜上指定排名的值
---@param id integer ID
---@param ranking integer 排名
---@return integer 值
function dzapi.DzAPI_Map_CustomRankValue(id, ranking)
    return dzapi.RequestExtraIntegerData(80, nil, nil, nil, false, id, ranking, 0)
end

---获取玩家在KK平台的完整昵称
---@param whichPlayer player 玩家
---@return string 完整昵称
function dzapi.DzAPI_Map_GetPlayerUserName(whichPlayer)
    return dzapi.RequestExtraStringData(81, whichPlayer, nil, nil, false, 0, 0, 0)
end

---获取服务器存档限制余额
---@param whichPlayer player 玩家
---@param key string 键名
---@return integer 余额
function dzapi.KKApiGetServerValueLimitLeft(whichPlayer, key)
    return dzapi.RequestExtraIntegerData(82, whichPlayer, key, nil, false, 0, 0, 0)
end

---请求后端逻辑生成
---@param whichPlayer player 玩家
---@param key string 键名
---@param groupkey string 组键名
---@return boolean 是否成功
function dzapi.KKApiRequestBackendLogic(whichPlayer, key, groupkey)
    return dzapi.RequestExtraBooleanData(83, whichPlayer, key, groupkey, false, 0, 0, 0)
end

---获取后端逻辑生成结果是否存在
---@param whichPlayer player 玩家
---@param key string 键名
---@return boolean 是否存在
function dzapi.KKApiCheckBackendLogicExists(whichPlayer, key)
    return dzapi.RequestExtraBooleanData(84, whichPlayer, key, nil, false, 0, 0, 0)
end

---获取后端逻辑生成结果整型
---@param whichPlayer player 玩家
---@param key string 键名
---@return integer 整型结果
function dzapi.KKApiGetBackendLogicIntResult(whichPlayer, key)
    return dzapi.RequestExtraIntegerData(85, whichPlayer, key, nil, false, 0, 0, 0)
end

---获取后端逻辑生成结果字符串
---@param whichPlayer player 玩家
---@param key string 键名
---@return string 字符串结果
function dzapi.KKApiGetBackendLogicStrResult(whichPlayer, key)
    return dzapi.RequestExtraStringData(86, whichPlayer, key, nil, false, 0, 0, 0)
end

---获取后端逻辑生成时间
---@param whichPlayer player 玩家
---@param key string 键名
---@return integer 时间
function dzapi.KKApiGetBackendLogicUpdateTime(whichPlayer, key)
    return dzapi.RequestExtraIntegerData(87, whichPlayer, key, nil, false, 0, 0, 0)
end

---获取后端逻辑生成组
---@param whichPlayer player 玩家
---@param key string 键名
---@return string 组
function dzapi.KKApiGetBackendLogicGroup(whichPlayer, key)
    return dzapi.RequestExtraStringData(88, whichPlayer, key, nil, false, 0, 0, 0)
end

---删除后端逻辑生成结果
---@param whichPlayer player 玩家
---@param key string 键名
---@return boolean 是否成功
function dzapi.KKApiRemoveBackendLogicResult(whichPlayer, key)
    return dzapi.RequestExtraBooleanData(89, whichPlayer, key, nil, false, 0, 0, 0)
end

---获取随机存档剩余次数
---@param whichPlayer player 玩家
---@param groupkey string 组键名
---@return integer 剩余次数
function dzapi.KKApiRandomSaveGameCount(whichPlayer, groupkey)
    return dzapi.RequestExtraIntegerData(101, whichPlayer, groupkey, nil, false, 0, 0, 0)
end

---注册后端逻辑更新触发器
---@param trig trigger 触发器
function dzapi.KKApiTriggerRegisterBackendLogicUpdata(trig)
    japi.DzTriggerRegisterSyncData(trig, "DZBLU", true)
end

---注册后端逻辑删除触发器
---@param trig trigger 触发器
function dzapi.KKApiTriggerRegisterBackendLogicDelete(trig)
    japi.DzTriggerRegisterSyncData(trig, "DZBLD", true)
end

---获取同步后端逻辑
---@return string 同步数据
function dzapi.KKApiGetSyncBackendLogic()
    return japi.DzGetTriggerSyncData()
end

---是否游戏模式
---@return boolean 是否游戏模式
function dzapi.KKApiIsGameMode()
    return dzapi.RequestExtraBooleanData(90, nil, nil, nil, false, 0, 0, 0)
end

---初始化游戏键
---@param whichPlayer player 玩家
---@param setIndex integer 设置索引
---@param k string 键名
---@param data string 数据
---@return boolean 是否成功
function dzapi.KKApiInitializeGameKey(whichPlayer, setIndex, k, data)
    return dzapi.RequestExtraBooleanData(91, whichPlayer, "[{\"name\":\"" .. data .. "\",\"key\":\"" .. k .. "\"}]", nil,
        false, setIndex, 0, 0)
end

---获取玩家GUID
---@param whichPlayer player 玩家
---@return string GUID
function dzapi.KKApiPlayerGUID(whichPlayer)
    return dzapi.RequestExtraStringData(93, whichPlayer, nil, nil, false, 0, 0, 0)
end

---任务是否进行中
---@param whichPlayer player 玩家
---@param setIndex integer 设置索引
---@param taskstat integer 任务状态
---@return boolean 是否进行中
function dzapi.KKApiIsTaskInProgress(whichPlayer, setIndex, taskstat)
    return dzapi.RequestExtraIntegerData(94, whichPlayer, nil, nil, false, setIndex, 0, 0) == taskstat
end

---查询任务当前进度
---@param whichPlayer player 玩家
---@param setIndex integer 设置索引
---@return integer 当前进度
function dzapi.KKApiQueryTaskCurrentProgress(whichPlayer, setIndex)
    return dzapi.RequestExtraIntegerData(95, whichPlayer, nil, nil, false, setIndex, 0, 0)
end

---查询任务总进度
---@param whichPlayer player 玩家
---@param setIndex integer 设置索引
---@return integer 总进度
function dzapi.KKApiQueryTaskTotalProgress(whichPlayer, setIndex)
    return dzapi.RequestExtraIntegerData(96, whichPlayer, nil, nil, false, setIndex, 0, 0)
end

---获取玩家成就是否完成
---@param whichPlayer player 玩家
---@param id string 成就ID
---@return boolean 是否完成
function dzapi.KKApiIsAchievementCompleted(whichPlayer, id)
    return dzapi.RequestExtraBooleanData(98, whichPlayer, id, nil, false, 0, 0, 0)
end

---获取玩家地图成就点数
---@param whichPlayer player 玩家
---@return integer 成就点数
function dzapi.KKApiAchievementPoints(whichPlayer)
    return dzapi.RequestExtraIntegerData(99, whichPlayer, nil, nil, false, 0, 0, 0)
end

---判断游戏时长是否满足条件
---@param whichPlayer player 玩家
---@param minHours integer 最小小时数
---@param maxHours integer 最大小时数（0表示不限制）
---@return boolean 是否满足条件
function dzapi.KKApiPlayedTime(whichPlayer, minHours, maxHours)
    return dzapi.RequestExtraBooleanData(100, whichPlayer, nil, nil, false, minHours, maxHours, 0)
end

---开始批量保存存档
---@param whichPlayer player 玩家
---@return boolean 是否成功
function dzapi.KKApiBeginBatchSaveArchive(whichPlayer)
    return dzapi.RequestExtraBooleanData(102, whichPlayer, nil, nil, false, 0, 0, 0)
end

---添加批量保存存档条目
---@param whichPlayer player 玩家
---@param key string 键名
---@param value string 值
---@param caseInsensitive boolean 是否大小写不敏感
---@return boolean 是否成功
function dzapi.KKApiAddBatchSaveArchive(whichPlayer, key, value, caseInsensitive)
    return dzapi.RequestExtraBooleanData(103, whichPlayer, key, value, caseInsensitive, 0, 0, 0)
end

---结束批量保存存档
---@param whichPlayer player 玩家
---@param abandon boolean 是否放弃
---@return boolean 是否成功
function dzapi.KKApiEndBatchSaveArchive(whichPlayer, abandon)
    return dzapi.RequestExtraBooleanData(104, whichPlayer, nil, nil, abandon, 0, 0, 0)
end

---添加批量保存存档条目（整数）
---@param whichPlayer player 玩家
---@param key string 键名
---@param value integer 值
function dzapi.KKApiAddBatchSaveArchiveInteger(whichPlayer, key, value)
    key = "I" .. key
    dzapi.KKApiAddBatchSaveArchive(whichPlayer, key, tostring(value), false)
end

---添加批量保存存档条目（实数）
---@param whichPlayer player 玩家
---@param key string 键名
---@param value number 值
function dzapi.KKApiAddBatchSaveArchiveReal(whichPlayer, key, value)
    key = "R" .. key
    dzapi.KKApiAddBatchSaveArchive(whichPlayer, key, tostring(value), false)
end

---添加批量保存存档条目（布尔值）
---@param whichPlayer player 玩家
---@param key string 键名
---@param value boolean 值
function dzapi.KKApiAddBatchSaveArchiveBoolean(whichPlayer, key, value)
    key = "B" .. key
    if value then
        dzapi.KKApiAddBatchSaveArchive(whichPlayer, key, "1", false)
    else
        dzapi.KKApiAddBatchSaveArchive(whichPlayer, key, "0", false)
    end
end

---添加批量保存存档条目（字符串）
---@param whichPlayer player 玩家
---@param key string 键名
---@param value string 值
function dzapi.KKApiAddBatchSaveArchiveString(whichPlayer, key, value)
    key = "S" .. key
    dzapi.KKApiAddBatchSaveArchive(whichPlayer, key, value, false)
end

---注册天梯投降触发器
---@param trig trigger 触发器
function dzapi.KKApiTriggerRegisterLadderSurrender(trig)
    japi.DzTriggerRegisterSyncData(trig, "DZSR", true)
end

---获取天梯投降队伍ID
---@return integer 队伍ID
function dzapi.KKApiGetLadderSurrenderTeamId()
    return tonumber(japi.DzGetTriggerSyncData()) or 0
end

---获取公会等级
---@param whichPlayer player 玩家
---@return integer 公会等级
function dzapi.KKApiGetGuildLevel(whichPlayer)
    return dzapi.RequestExtraIntegerData(106, whichPlayer, nil, nil, false, 0, 0, 0)
end

---宠物探险次数
---@param whichPlayer player 玩家
---@return integer 探险次数
function dzapi.KKApiMapExplorationNum(whichPlayer)
    return dzapi.RequestExtraIntegerData(107, whichPlayer, nil, nil, false, 0, 0, 0)
end

---宠物探险时间
---@param whichPlayer player 玩家
---@return integer 探险时间
function dzapi.KKApiMapExplorationTime(whichPlayer)
    return dzapi.RequestExtraIntegerData(108, whichPlayer, nil, nil, false, 0, 0, 0)
end

---测试大厅预约人数
---@return integer 预约人数
function dzapi.KKApiMapOrderNum()
    return dzapi.RequestExtraIntegerData(109, nil, nil, nil, false, 0, 0, 0)
end

---发送云脚本数据
---@param whichPlayer player 玩家
---@param eventName string 事件名
---@param payload string 负载数据
---@return boolean 是否成功
function dzapi.KKApiMlScriptEvent(whichPlayer, eventName, payload)
    return dzapi.RequestExtraBooleanData(1009, whichPlayer, eventName, payload, false, 0, 0, 0)
end

---获取商城道具最后变动的数量
---@param whichPlayer player 玩家
---@param key string 键名
---@return integer 变动数量
function dzapi.KKApiGetMallItemUpdateCount(whichPlayer, key)
    return dzapi.RequestExtraIntegerData(110, whichPlayer, key, nil, false, 0, 0, 0)
end

---获取地图版本号
---@return string 版本号
function dzapi.KKApiGetMapVersion()
    return dzapi.RequestExtraStringData(111, nil, nil, nil, false, 0, 0, 0)
end

---获取赛事RPG地图游戏模式
---@return string 游戏模式
function dzapi.KKApiGetCompetitionGameMode()
    return dzapi.RequestExtraStringData(112, nil, nil, nil, false, 0, 0, 0)
end

---获取当天游戏局数
---@param whichPlayer player 玩家
---@return integer 游戏局数
function dzapi.KKApiDayRounds(whichPlayer)
    return dzapi.RequestExtraIntegerData(113, whichPlayer, nil, nil, false, 0, 0, 0)
end

---获取消费等级
---@param whichPlayer player 玩家
---@param mapId integer 地图ID
---@return integer 消费等级
function dzapi.KKApiConsumeLevel(whichPlayer, mapId)
    return dzapi.RequestExtraIntegerData(115, whichPlayer, nil, nil, false, mapId, 0, 0)
end

---获取是否已经置顶
---@param whichPlayer player 玩家
---@return boolean 是否置顶
function dzapi.KKApiIsPinned(whichPlayer)
    return dzapi.RequestExtraBooleanData(117, whichPlayer, nil, nil, false, 0, 0, 0)
end

if japi.SetEffectXY ~= nil then
    dzapi.EXSetEffectXY = japi.SetEffectXY
end

return dzapi
