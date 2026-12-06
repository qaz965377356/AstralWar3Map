local japi = require "jass.japi"
local jass = require "jass.common"

---@class dzeffectgroup:integer

---KKAPI/KKPRE 扩展接口
---@class kkapi
local kkapi = {}

-- 常量
kkapi.MOVE_TYPE_NONE = "none"
kkapi.MOVE_TYPE_FOOT = "foot"
kkapi.MOVE_TYPE_HORSE = "horse"
kkapi.MOVE_TYPE_FLY = "fly"
kkapi.MOVE_TYPE_HOVER = "hover"
kkapi.MOVE_TYPE_FLOAT = "float"
kkapi.MOVE_TYPE_AMPH = "amph"
kkapi.MOVE_TYPE_UNBUILD = "unbuild"
kkapi.DEFENSE_TYPE_SMALL = 0
kkapi.DEFENSE_TYPE_MEDIUM = 1
kkapi.DEFENSE_TYPE_LARGE = 2
kkapi.DEFENSE_TYPE_FORT = 3
kkapi.DEFENSE_TYPE_NORMAL = 4
kkapi.DEFENSE_TYPE_HERO = 5
kkapi.DEFENSE_TYPE_DIVINE = 6
kkapi.DEFENSE_TYPE_NONE = 7

-- 原生接口
---设置技能启用/禁用
---设置 ${技能} 的启用状态为 ${启用} ，隐藏UI为 ${隐藏}
---@type fun(whichAbility:ability,enable:boolean,hideUI:boolean)
kkapi.DzAbilitySetEnable = japi.DzAbilitySetEnable

---设置技能数据-字符串
---设置 ${技能} 的字符串 ${名字} 数据为 ${内容}
---@type fun(whichAbility:ability,key:string,value:string)
kkapi.DzAbilitySetStringData = japi.DzAbilitySetStringData

---建造 - 异步获取当前正在建造的技能Id
---异步获取当前正在建造的技能Id
---@type fun():integer
kkapi.DzAsyncGetCurrentBuildingAbilityId = japi.DzAsyncGetCurrentBuildingAbilityId

---建造 - 异步获取当前正在建造的单位Id
---异步获取当前正在建造的单位Id
---@type fun():integer
kkapi.DzAsyncGetCurrentBuildingUnitId = japi.DzAsyncGetCurrentBuildingUnitId

---结束普攻技能CD
---结束普攻 ${whichAbility} 的技能CD
---@type fun(whichHandle:ability)
kkapi.DzAttackAbilityEndCooldown = japi.DzAttackAbilityEndCooldown

---绑定特效
---在 ${单位} 附着点 ${origin} 绑定特效 ${特效}
---@type fun(parent:widget,attachPoint:string,whichEffect:effect)
kkapi.DzBindEffect = japi.DzBindEffect

---按位与 [NEW]
---${a} 和 ${b} 按位与
---@type fun(a:integer,b:integer):integer
kkapi.DzBitAnd = japi.DzBitAnd

---整数的2进制的位值 [NEW]
--- ${i} 的2进制的第 ${byteIndex} 位的值
---@type fun(i:integer,byteIndex:integer):integer
kkapi.DzBitGet = japi.DzBitGet

---整数的256进制的位值 [NEW]
--- ${i} 256进制第 ${byteIndex} 位的值
---@type fun(i:integer,byteIndex:integer):integer
kkapi.DzBitGetByte = japi.DzBitGetByte

---按位取反 [NEW]
--- ${i} 按位取反
---@type fun(i:integer):integer
kkapi.DzBitNot = japi.DzBitNot

---按位或 [NEW]
---${a} 和 ${b} 按位或
---@type fun(a:integer,b:integer):integer
kkapi.DzBitOr = japi.DzBitOr

---设置整数的2进制的位值 [NEW]
---设置 ${i} 的2进制的第 ${byteIndex} 位的值：${byteValue}
---@type fun(i:integer,byteIndex:integer,byteValue:integer):integer
kkapi.DzBitSet = japi.DzBitSet

---设置整数的256进制的位值 [NEW]
---设置 ${i} 的256进制的第 ${byteIndex} 位的值：${byteValue}
---@type fun(i:integer,byteIndex:integer,byteValue:integer):integer
kkapi.DzBitSetByte = japi.DzBitSetByte

---按位左移 [NEW]
--- ${i} 的所有位向左移动 ${bitsToShift} 位
---@type fun(i:integer,bitsToShift:integer):integer
kkapi.DzBitShiftLeft = japi.DzBitShiftLeft

---按位右移 [NEW]
--- ${i} 的所有位向右移动 ${bitsToShift} 位
---@type fun(i:integer,bitsToShift:integer):integer
kkapi.DzBitShiftRight = japi.DzBitShiftRight

---4字节组合为整数 [NEW]
---在4个字节(${A},${B},${C},${D})组合成一个整数。
---@type fun(b1:integer,b2:integer,b3:integer,b4:integer):integer
kkapi.DzBitToInt = japi.DzBitToInt

---按位异或 [NEW]
---${a} 和 ${b} 按位异或
---@type fun(a:integer,b:integer):integer
kkapi.DzBitXor = japi.DzBitXor

---界面 - 调整 Buff 栏
---设置 Buff 栏为 ${row} 行 ${col} 列
---@type fun(row:integer,col:integer)
kkapi.DzBuffBarResize = japi.DzBuffBarResize

---设置魔兽窗口大小
---设置魔兽窗口大小：${宽}/${高}
---@type fun(width:integer,height:integer):boolean
kkapi.DzChangeWindowSize = japi.DzChangeWindowSize

---转换屏幕坐标到世界x坐标
---转换屏幕坐标（ ${x}，${Y}）为世界x坐标
---@type fun(x:number,y:number):number
kkapi.DzConvertScreenPositionX = japi.DzConvertScreenPositionX

---转换屏幕坐标到世界y坐标
---转换屏幕坐标（ ${x}，${Y}）为世界y坐标
---@type fun(x:number,y:number):number
kkapi.DzConvertScreenPositionY = japi.DzConvertScreenPositionY

---转化 - 目标允许字符串转整数
---转换 ${目标允许} 为整数
---@type fun(targs:string):integer
kkapi.DzConvertStr2Targs = japi.DzConvertStr2Targs

---转化 - 目标允许整数转字符串
---转换 ${目标允许} 为字符串
---@type fun(targs:integer):string
kkapi.DzConvertTargs2Str = japi.DzConvertTargs2Str

---DzDieEffectTimed
---@type fun(whichEffect:effect,time:number):boolean
kkapi.DzDieEffectTimed = japi.DzDieEffectTimed

---游戏 - 禁用攻速限制
---禁用攻速限制
---@type fun()
kkapi.DzDisableAttackSpeedLimit = japi.DzDisableAttackSpeedLimit

---游戏 - 屏蔽按键 (游戏UI消息)
---让玩家 ${player} 屏蔽游戏UI按键 ${key_code} 的消息
---@type fun(p:player,key_code:integer)
kkapi.DzDisableGameUIKeyboard = japi.DzDisableGameUIKeyboard

---界面 - 屏蔽所有物品指向UI
---屏蔽所有物品指向UI
---@type fun()
kkapi.DzDisableItemPreselectUi = japi.DzDisableItemPreselectUi

---游戏 - 禁用加载完毕按键继续
---禁用加载完毕按键继续
---@type fun()
kkapi.DzDisableLoadingPressAKey = japi.DzDisableLoadingPressAKey

---游戏 - 禁用移除多余死亡英雄
---禁用移除多余死亡英雄
---@type fun()
kkapi.DzDisableRemoveExtraDeadHero = japi.DzDisableRemoveExtraDeadHero

---界面 - 屏蔽所有单位指向UI跟血条
---屏蔽所有单位指向UI跟血条
---@type fun()
kkapi.DzDisableUnitPreselectUi = japi.DzDisableUnitPreselectUi

---游戏 - 屏蔽按键 (窗口消息)
---让玩家 ${player} 屏蔽窗口键盘 ${key_code} 的消息
---@type fun(p:player,key_code:integer)
kkapi.DzDisableWindowKeyboard = japi.DzDisableWindowKeyboard

---新建地形装饰物
---创建 ${doodadid} 版本：${var} 坐标：(${x}，${Y}，${z}) 角度：${rotate} 缩放：${scale}
---@type fun(id:integer,var:integer,x:number,y:number,z:number,rotate:number,scale:number):integer
kkapi.DzDoodadCreate = japi.DzDoodadCreate

---装饰物动画数量
--- ${doodad} 的动画数量
---@type fun(doodad:integer):integer
kkapi.DzDoodadGetAnimationCount = japi.DzDoodadGetAnimationCount

---装饰物动画名
--- ${doodad} 第 ${index} 个动画的动画名
---@type fun(doodad:integer,index:integer):string
kkapi.DzDoodadGetAnimationName = japi.DzDoodadGetAnimationName

---装饰物动画时间
--- ${doodad} 第 ${index} 个动画的时间
---@type fun(doodad:integer,index:integer):integer
kkapi.DzDoodadGetAnimationTime = japi.DzDoodadGetAnimationTime

---装饰物当前动画编号
--- ${doodad} 的当前动画编号
---@type fun(doodad:integer):integer
kkapi.DzDoodadGetCurrentAnimationIndex = japi.DzDoodadGetCurrentAnimationIndex

---装饰物动画播放速度
--- ${doodad} 的动画播放速度
---@type fun(doodad:integer):number
kkapi.DzDoodadGetTimeScale = japi.DzDoodadGetTimeScale

---装饰物的类型ID
---获取 ${doodadid} 的类型ID
---@type fun(doodad:integer):integer
kkapi.DzDoodadGetTypeId = japi.DzDoodadGetTypeId

---装饰物的X坐标
---获取 ${doodad} 的X坐标
---@type fun(doodad:integer):number
kkapi.DzDoodadGetX = japi.DzDoodadGetX

---装饰物的Y坐标
---获取 ${doodad} 的Y坐标
---@type fun(doodad:integer):number
kkapi.DzDoodadGetY = japi.DzDoodadGetY

---装饰物的Z坐标
---获取 ${doodad} 的Z坐标
---@type fun(doodad:integer):number
kkapi.DzDoodadGetZ = japi.DzDoodadGetZ

---删除装饰物  [NEW]
---删除 ${doodad} 
---@type fun(doodad:integer)
kkapi.DzDoodadRemove = japi.DzDoodadRemove

---装饰物播放动画
---设置 ${doodad} 播放${Animation Name}  随机播放${inNoAnim}
---@type fun(doodad:integer,animName:string,animRandom:boolean)
kkapi.DzDoodadSetAnimation = japi.DzDoodadSetAnimation

---设置装饰物颜色
---设置 ${doodad} 的颜色：${color} 
---@type fun(doodad:integer,color:integer)
kkapi.DzDoodadSetColor = japi.DzDoodadSetColor

---设置装饰物模型
---设置 ${doodad} 的模型：${modelFile} 
---@type fun(doodad:integer,modelFile:string)
kkapi.DzDoodadSetModel = japi.DzDoodadSetModel

---装饰物重置大小
---设置 ${doodad} 重置大小
---@type fun(doodad:integer)
kkapi.DzDoodadSetOrientMatrixResize = japi.DzDoodadSetOrientMatrixResize

---设置装饰物旋转
---设置 ${doodad} 旋转，角度：${rotate} 方向：(${axisX}，${axisY}，${axisZ})
---@type fun(doodad:integer,angle:number,axisX:number,axisY:number,axisZ:number)
kkapi.DzDoodadSetOrientMatrixRotate = japi.DzDoodadSetOrientMatrixRotate

---修改装饰物尺寸
---设置 ${doodad} 缩放：(${x}，${y}，${z})
---@type fun(doodad:integer,x:number,y:number,z:number)
kkapi.DzDoodadSetOrientMatrixScale = japi.DzDoodadSetOrientMatrixScale

---设置装饰物位置
---设置 ${doodad} 的坐标：(${x}，${Y}，${z})
---@type fun(doodad:integer,x:number,y:number,z:number)
kkapi.DzDoodadSetPosition = japi.DzDoodadSetPosition

---改变装饰物队伍颜色
---改变 ${doodad} 的队伍颜色：${Color}
---@type fun(doodad:integer,color:integer)
kkapi.DzDoodadSetTeamColor = japi.DzDoodadSetTeamColor

---设置装饰物动画播放速度
---设置 ${doodad} 的动画播放速度为正常速度的 ${Percent} 倍
---@type fun(doodad:integer,scale:number)
kkapi.DzDoodadSetTimeScale = japi.DzDoodadSetTimeScale

---装饰物显示/隐藏
---设置 ${doodad} ${Show/Hide}
---@type fun(doodad:integer,enable:boolean)
kkapi.DzDoodadSetVisible = japi.DzDoodadSetVisible

---特效 - 特效绑定特效
---给特效 ${特效} 的附加点 ${附加点} 绑定特效 ${特效} 
---@type fun(Handle:handle,AttachName:string,eff:effect)
kkapi.DzEffectBindEffect = japi.DzEffectBindEffect

---DzEffectGroupAdd
---@type fun(whichEffectGroup:dzeffectgroup,whichEffect:effect,allowDuplicate:boolean):integer
kkapi.DzEffectGroupAdd = japi.DzEffectGroupAdd

---特效组 - 第N个特效
---获取 ${特效组} 里的第 ${N} 个特效
---@type fun(whichEffectGroup:dzeffectgroup,index:integer):effect
kkapi.DzEffectGroupAt = japi.DzEffectGroupAt

---特效组 - 清除
---清除 ${特效组}
---@type fun(whichEffectGroup:dzeffectgroup):integer
kkapi.DzEffectGroupClear = japi.DzEffectGroupClear

---特效组 - 是否包含特效
---${特效组} 是否包含 ${特效} 
---@type fun(whichEffectGroup:dzeffectgroup,whichEffect:effect):boolean
kkapi.DzEffectGroupContains = japi.DzEffectGroupContains

---DzEffectGroupCreate
---@type fun():dzeffectgroup
kkapi.DzEffectGroupCreate = japi.DzEffectGroupCreate

---特效组 - 删除
---删除 ${特效组}
---@type fun(whichEffectGroup:dzeffectgroup):boolean
kkapi.DzEffectGroupDestroy = japi.DzEffectGroupDestroy

---DzEffectGroupEnumRange
---@type fun(whichEffectGroup:dzeffectgroup,x:number,y:number,range:number,clear:boolean,allowDuplicate:boolean):integer
kkapi.DzEffectGroupEnumRange = japi.DzEffectGroupEnumRange

---DzEffectGroupEnumRect
---@type fun(whichEffectGroup:dzeffectgroup,whichRect:rect,clear:boolean,allowDuplicate:boolean):integer
kkapi.DzEffectGroupEnumRect = japi.DzEffectGroupEnumRect

---特效组 - 获取特效数量
---获取 ${特效组} 里的特效数量
---@type fun(whichEffectGroup:dzeffectgroup):integer
kkapi.DzEffectGroupGetSize = japi.DzEffectGroupGetSize

---特效组 - 移出
---从 ${特效组} 移出 ${特效} (只移出第一个 ${flag})
---@type fun(whichEffectGroup:dzeffectgroup,whichEffect:effect,firstOnly:boolean):boolean
kkapi.DzEffectGroupRemove = japi.DzEffectGroupRemove

---特效 - 重新播放出生动画
---重新播放 ${特效} 的出生动画
---@type fun(whichEffect:effect)
kkapi.DzEffectReplayBirth = japi.DzEffectReplayBirth

---允许查看指定单位技能
---允许查看指定单位 ${单位} 的技能, 是否开启 ${enable} 
---@type fun(u:unit,is_enable:boolean)
kkapi.DzEnableDrawSkillPanel = japi.DzEnableDrawSkillPanel

---允许查看指定玩家单位技能
---允许查看指定玩家 ${玩家} 的单位技能, 是否开启 ${enable} 
---@type fun(p:player,is_enable:boolean)
kkapi.DzEnableDrawSkillPanelByPlayer = japi.DzEnableDrawSkillPanelByPlayer

---哈希表 - 开启保存空值(逆天设置null)
---哈希表是否 ${是否开启} 开启保存空值(逆天设置null)
---@type fun(is_enable:boolean)
kkapi.DzEnableHashtableSetNull = japi.DzEnableHashtableSetNull

---游戏 - 修复单位命令事件泄漏
---修复单位命令事件泄漏
---@type fun()
kkapi.DzFixUnitEventMemoryLeak = japi.DzFixUnitEventMemoryLeak

---游戏 - 模拟按键 (游戏UI消息)
---让玩家 ${player} 发送游戏UI消息 模拟键盘 ${key_code} 进行 ${is_down} 的消息
---@type fun(p:player,key_code:integer,is_down:integer)
kkapi.DzForceUiKeyboard = japi.DzForceUiKeyboard

---特效组 - 选取做多动作
---选取 ${特效组} 中的每个特效做动作
---@type fun(whichEffectGroup:dzeffectgroup,callback:code):integer
kkapi.DzForEffectGroup = japi.DzForEffectGroup

---界面 - 创建ui模型控件
---创建ui模型控件 指定父控件 ${parent} 
---@type fun(parent_frame:integer):integer
kkapi.DzFrameAddModel = japi.DzFrameAddModel

---界面 - ui模型 - 添加绑定特效
---为ui模型控件 ${model_frame} 绑定特效, 附加点 ${attach_point} , 特效模型文件路径 ${model_path} 
---@type fun(model_frame:integer,attach_point:string,model_file:string):integer
kkapi.DzFrameAddModelEffect = japi.DzFrameAddModelEffect

---界面 - 添加文字阴影
---为 ${Frame} 添加文字阴影 偏移X ${X} 偏移Y ${Y} 颜色 ${颜色}
---@type fun(whichFrame:integer,offsetX:number,offsetY:number,color:integer):boolean
kkapi.DzFrameAddTextShadow = japi.DzFrameAddTextShadow

---世界坐标 - 为绑定的Frame添加隐藏区域
---为绑定的Frame ${frame} 添加隐藏区域( ${左0~0.8}, ${下0~0.6}, ${右0~0.8}, ${上0~0.6} ) 控件大小( ${宽度}, ${高度} )
---@type fun(frame:integer,left:number,bottom:number,right:number,top:number,width:number,height:number)
kkapi.DzFrameBindAddHideRect = japi.DzFrameBindAddHideRect

---世界坐标 - 绑定Frame到单位实时位置
---绑定Frame ${frame} 到单位 ${unit} 的实时位置, 偏移世界坐标(X ${X} , Y ${Y} , Z ${Z})偏移屏幕坐标(X ${SX} , Y ${SY})战争迷雾可见 ${fog_visible} 有单位视野可见 ${unit_visible} 单位死亡可见 ${dead_visible} 
---@type fun(frame:integer,u:widget,world_x:number,world_y:number,world_z:number,screen_x:number,screen_y:number,fog_visible:boolean,unit_visible:boolean,dead_visible:boolean)
kkapi.DzFrameBindWidget = japi.DzFrameBindWidget

---世界坐标 - 绑定Frame到世界坐标实时位置
---绑定Frame ${frame} 世界坐标(X ${X} , Y ${Y} , Z ${Z})偏移屏幕坐标(X ${SX} , Y ${SY})战争迷雾可见 ${fog_visible} 
---@type fun(frame:integer,world_x:number,world_y:number,world_z:number,screen_x:number,screen_y:number,fog_visible:boolean)
kkapi.DzFrameBindWorldPos = japi.DzFrameBindWorldPos

---界面 - 复制文字阴影(模拟描边)
---为 ${Frame} 复制 ${数量} 份阴影
---@type fun(whichFrame:integer,count:integer):boolean
kkapi.DzFrameDuplicateTextShadow = japi.DzFrameDuplicateTextShadow

---游戏界面限制设置
---界面 ${是/否} 限制在游戏窗口内
---@type fun(enable:boolean)
kkapi.DzFrameEnableClipRect = japi.DzFrameEnableClipRect

---界面 - 原生 - 获取聊天输入栏控件
---获取聊天输入栏控件
---@type fun():integer
kkapi.DzFrameGetChatEditBar = japi.DzFrameGetChatEditBar

---界面 - 获取复选框勾选状态
---获取复选框 ${checkbox} 勾选状态
---@type fun(check_box_frame:integer):boolean
kkapi.DzFrameGetCheckBoxState = japi.DzFrameGetCheckBoxState

---获取子控件
---获取 ${界面} 的第 ${编号} 个子控件
---@type fun(whichframe:integer,index:integer):integer
kkapi.DzFrameGetChild = japi.DzFrameGetChild

---获取子控件数量
---获取 ${界面} 的子控件数量
---@type fun(whichframe:integer):integer
kkapi.DzFrameGetChildrenCount = japi.DzFrameGetChildrenCount

---获取技能自动施法指示器
---获取 ${技能控件} 自动施法指示器
---@type fun(whichframe:integer):integer
kkapi.DzFrameGetCommandBarButtonAutoCastIndicator = japi.DzFrameGetCommandBarButtonAutoCastIndicator

---获取技能冷却指示器
---获取 ${技能控件} 冷却指示器
---@type fun(whichframe:integer):integer
kkapi.DzFrameGetCommandBarButtonCooldownIndicator = japi.DzFrameGetCommandBarButtonCooldownIndicator

---获取技能右下角数字文本框体
---获取 ${技能控件} 右下角数字文本框体
---@type fun(whichframe:integer):integer
kkapi.DzFrameGetCommandBarButtonNumberOverlay = japi.DzFrameGetCommandBarButtonNumberOverlay

---获取技能右下角数字文本控件
---获取 ${技能控件} 右下角数字文本控件
---@type fun(whichframe:integer):integer
kkapi.DzFrameGetCommandBarButtonNumberText = japi.DzFrameGetCommandBarButtonNumberText

---界面 - 获取控件绑定的整数
---获取控件 ${frame} 绑定的整数
---@type fun(frame:integer):integer
kkapi.DzFrameGetContext = japi.DzFrameGetContext

---获取BUFF控件
---获取第 ${编号} 个BUFF控件
---@type fun(index:integer):integer
kkapi.DzFrameGetInfoPanelBuffButton = japi.DzFrameGetInfoPanelBuffButton

---获取框选控件
---获取第 ${编号} 个框选控件
---@type fun(index:integer):integer
kkapi.DzFrameGetInfoPanelSelectButton = japi.DzFrameGetInfoPanelSelectButton

---界面 - 获取低于控制台的底层Frame
---获取低于控制台的底层Frame
---@type fun():integer
kkapi.DzFrameGetLowerLevelFrame = japi.DzFrameGetLowerLevelFrame

---界面 - ui模型 - 获取颜色
---获取ui模型控件 ${model_frame} 的颜色
---@type fun(model_frame:integer):integer
kkapi.DzFrameGetModelColor = japi.DzFrameGetModelColor

---界面 - ui模型 - 获取缩放大小
---获取ui模型控件 ${model_frame} 的缩放大小
---@type fun(model_frame:integer):number
kkapi.DzFrameGetModelSize = japi.DzFrameGetModelSize

---界面 - ui模型 - 获取动画播放速度
---获取ui模型控件 ${model_frame} 场景内的动画播放速度
---@type fun(model_frame:integer):number
kkapi.DzFrameGetModelSpeed = japi.DzFrameGetModelSpeed

---界面 - ui模型 - 获取场景内的坐标X轴
---获取ui模型控件 ${model_frame} 场景内的坐标X轴
---@type fun(model_frame:integer):number
kkapi.DzFrameGetModelX = japi.DzFrameGetModelX

---界面 - ui模型 - 获取场景内的坐标Y轴
---获取ui模型控件 ${model_frame} 场景内的坐标Y轴
---@type fun(model_frame:integer):number
kkapi.DzFrameGetModelY = japi.DzFrameGetModelY

---界面 - ui模型 - 获取场景内的坐标Z轴
---获取ui模型控件 ${model_frame} 场景内的坐标Z轴
---@type fun(model_frame:integer):number
kkapi.DzFrameGetModelZ = japi.DzFrameGetModelZ

---界面 - 获取鼠标控件
---获取鼠标控件
---@type fun():integer
kkapi.DzFrameGetMouse = japi.DzFrameGetMouse

---界面 - 获取控件的全局名字
---获取控件 ${frame} 的全局名字
---@type fun(frame:integer):string
kkapi.DzFrameGetName = japi.DzFrameGetName

---获取农民控件
---获取农民控件
---@type fun():integer
kkapi.DzFrameGetPeonBar = japi.DzFrameGetPeonBar

---获取相对锚点所在界面 [NEW]
---判断 ${whichFrame} 的相对锚点 ${anchor} 所在界面
---@type fun(frame:integer,anchor:integer):integer
kkapi.DzFrameGetPointRelative = japi.DzFrameGetPointRelative

---获取相对锚点的界面锚点 [NEW]
---判断 ${whichFrame} 的相对锚点 ${anchor} 所在界面的锚点
---@type fun(frame:integer,anchor:integer):integer
kkapi.DzFrameGetPointRelativePoint = japi.DzFrameGetPointRelativePoint

---是否有指定锚点 [NEW]
---判断 ${whichFrame} 是否有 ${anchor} 锚点
---@type fun(frame:integer,anchor:integer):boolean
kkapi.DzFrameGetPointValid = japi.DzFrameGetPointValid

---获取锚点X坐标 [NEW]
---${whichFrame} 的 ${anchor} X坐标
---@type fun(frame:integer,anchor:integer):number
kkapi.DzFrameGetPointX = japi.DzFrameGetPointX

---获取锚点Y坐标 [NEW]
---${whichFrame} 的 ${anchor} Y坐标
---@type fun(frame:integer,anchor:integer):number
kkapi.DzFrameGetPointY = japi.DzFrameGetPointY

---界面 - 获取控件实际高度
---获取控件 ${控件} 实际高度
---@type fun(frame:integer):number
kkapi.DzFrameGetRealHeight = japi.DzFrameGetRealHeight

---界面 - 获取控件实际宽度
---获取控件 ${控件} 实际宽度
---@type fun(frame:integer):number
kkapi.DzFrameGetRealWidth = japi.DzFrameGetRealWidth

---触发的血条 [NEW]
---触发的血条
---@type fun():integer
kkapi.DzFrameGetTriggerHpBar = japi.DzFrameGetTriggerHpBar

---触发血条的单位 [NEW]
---触发血条的单位
---@type fun():unit
kkapi.DzFrameGetTriggerHpBarUnit = japi.DzFrameGetTriggerHpBarUnit

---获取单位血条 [NEW]
---获取 ${whichUnit} 血条
---@type fun(whichUnit:unit):integer
kkapi.DzFrameGetUnitHpBar = japi.DzFrameGetUnitHpBar

---DzFrameGetWidth
---@type fun(frame:integer):number
kkapi.DzFrameGetWidth = japi.DzFrameGetWidth

---游戏提示信息界面
---游戏提示信息界面
---@type fun():integer
kkapi.DzFrameGetWorldFrameMessage = japi.DzFrameGetWorldFrameMessage

---血条刷新事件 [NEW]
---血条刷新事件
---@type fun(func:code)
kkapi.DzFrameHookHpBar = japi.DzFrameHookHpBar

---界面 - 获取控件是否焦点
---获取控件 ${frame} 是否焦点
---@type fun(frame:integer):boolean
kkapi.DzFrameIsFocus = japi.DzFrameIsFocus

---界面 - ui模型 - 移除绑定特效
---为ui模型控件 ${model_frame} 移除绑定的特效 ${effect_frame} 
---@type fun(model_frame:integer,effect_frame:integer)
kkapi.DzFrameRemoveModelEffect = japi.DzFrameRemoveModelEffect

---设置模型界面播放动画（编号）
---设置 ${模型界面} 播放第 ${index}）个动画，播放方式${flag}
---@type fun(frame:integer,index:integer,flag:integer)
kkapi.DzFrameSetAnimateByIndex = japi.DzFrameSetAnimateByIndex

---界面 - 设置UI模型绑定特效的缩放大小
---设置 ${frame} UI模型绑定特效的缩放 X: ${scaleX} Y: ${scaleY} Z: ${scaleZ}
---@type fun(frame:integer,scaleX:number,scaleY:number,scaleZ:number):boolean
kkapi.DzFrameSetAttachedModelScale = japi.DzFrameSetAttachedModelScale

---界面 - 设置复选框勾选状态
---设置复选框 ${check_box} 的勾选状态为 ${checked} 
---@type fun(check_box_frame:integer,checked:boolean)
kkapi.DzFrameSetCheckBoxState = japi.DzFrameSetCheckBoxState

---设置控件视口
---设置 ${frame} 的视口为 ${状态}
---@type fun(whichframe:integer,enable:boolean)
kkapi.DzFrameSetClip = japi.DzFrameSetClip

---界面 - 设置编辑框激活状态
---设置编辑框 ${editbox} 激活状态 ${active} 
---@type fun(frame:integer,is_active:boolean)
kkapi.DzFrameSetEditBoxActive = japi.DzFrameSetEditBoxActive

---界面 - 设置编辑框禁用输入法
---设置编辑框 ${editbox} 是否禁用输入法 ${disable} 
---@type fun(frame:integer,is_disable:boolean)
kkapi.DzFrameSetEditBoxDisableIme = japi.DzFrameSetEditBoxDisableIme

---界面 - 设置Frame控件忽略点击事件
---设置Frame控件 ${frame} 忽略点击事件为 ${是否} 
---@type fun(frame:integer,ignore:boolean)
kkapi.DzFrameSetIgnoreTrackEvents = japi.DzFrameSetIgnoreTrackEvents

---界面 - ui模型 - 设置模型文件
---设置ui模型控件 ${model_frame} 的文件路径为 ${model_path} , 队伍颜色id为 ${color_id} 
---@type fun(model_frame:integer,model_file:string,team_color_id:integer)
kkapi.DzFrameSetModel2 = japi.DzFrameSetModel2

---界面 - ui模型 - 播放动画指定动画名
---ui模型控件 ${model_frame} 播放动画指定动画名 ${animation} 
---@type fun(model_frame:integer,animation:string)
kkapi.DzFrameSetModelAnimation = japi.DzFrameSetModelAnimation

---界面 - ui模型 - 播放动画指定索引
---ui模型控件 ${model_frame} 播放动画指定索引 ${anim_index} 
---@type fun(model_frame:integer,anim_index:integer)
kkapi.DzFrameSetModelAnimationByIndex = japi.DzFrameSetModelAnimationByIndex

---界面 - ui模型 - 设置场景内镜头源点
---ui模型控件 ${model_frame} 设置镜头源点 x轴 ${x轴} ,y轴 ${y轴} ,z轴 ${z轴} 
---@type fun(model_frame:integer,x:number,y:number,z:number)
kkapi.DzFrameSetModelCameraSource = japi.DzFrameSetModelCameraSource

---界面 - ui模型 - 设置场景内镜头目标点
---ui模型控件 ${model_frame} 设置镜头目标点 x轴 ${x轴} ,y轴 ${y轴} ,z轴 ${z轴} 
---@type fun(model_frame:integer,x:number,y:number,z:number)
kkapi.DzFrameSetModelCameraTarget = japi.DzFrameSetModelCameraTarget

---界面 - ui模型 - 设置模型颜色
---ui模型控件 ${model_frame} 设置模型颜色 ${color} 
---@type fun(model_frame:integer,color:integer)
kkapi.DzFrameSetModelColor = japi.DzFrameSetModelColor

---界面 - ui模型 - 设置宽屏补丁
---设置ui模型控件 ${model_frame} 强制开启或关闭 ${is_enable} 宽屏补丁
---@type fun(frame:integer,is_enable:boolean)
kkapi.DzFrameSetModelEnableWideScreen = japi.DzFrameSetModelEnableWideScreen

---界面 - ui模型 - 设置矩阵重置
---ui模型控件 ${model_frame} 设置矩阵重置
---@type fun(model_frame:integer)
kkapi.DzFrameSetModelMatReset = japi.DzFrameSetModelMatReset

---界面 - ui模型 - 设置粒子2缩放大小
---ui模型控件 ${model_frame} 设置粒子2缩放大小 ${scale} 
---@type fun(model_frame:integer,scale:number)
kkapi.DzFrameSetModelParticle2Size = japi.DzFrameSetModelParticle2Size

---界面 - ui模型 - 设置场景内的坐标(X Y Z)
---ui模型控件 ${model_frame} 设置 X轴 ${X轴} , Y轴 ${Y轴} , Z轴 ${Z轴} 
---@type fun(model_frame:integer,x:number,y:number,z:number)
kkapi.DzFrameSetModelPosition = japi.DzFrameSetModelPosition

---界面 - ui模型 - 设置矩阵旋转X轴
---ui模型控件 ${model_frame} 设置矩阵旋转X轴 ${X轴} 
---@type fun(model_frame:integer,x:number)
kkapi.DzFrameSetModelRotateX = japi.DzFrameSetModelRotateX

---界面 - ui模型 - 设置矩阵旋转Y轴
---ui模型控件 ${model_frame} 设置矩阵旋转Y轴 ${Y轴} 
---@type fun(model_frame:integer,y:number)
kkapi.DzFrameSetModelRotateY = japi.DzFrameSetModelRotateY

---界面 - ui模型 - 设置矩阵旋转Z轴
---ui模型控件 ${model_frame} 设置矩阵旋转Z轴 ${Z轴} 
---@type fun(model_frame:integer,z:number)
kkapi.DzFrameSetModelRotateZ = japi.DzFrameSetModelRotateZ

---界面 - ui模型 - 设置矩阵缩放
---ui模型控件 ${model_frame} 设置 矩阵缩放 (X轴 ${x轴} , Y轴 ${y轴} , Z轴 ${z轴})
---@type fun(model_frame:integer,x:number,y:number,z:number)
kkapi.DzFrameSetModelScale = japi.DzFrameSetModelScale

---界面 - ui模型 - 设置缩放大小
---ui模型控件 ${model_frame} 设置 缩放 ${size} 
---@type fun(model_frame:integer,size:number)
kkapi.DzFrameSetModelSize = japi.DzFrameSetModelSize

---界面 - ui模型 - 设置动画播放速度
---ui模型控件 ${model_frame} 设置 动画播放速度 ${倍率} 
---@type fun(model_frame:integer,speed:number)
kkapi.DzFrameSetModelSpeed = japi.DzFrameSetModelSpeed

---界面 - ui模型 - 替换模型id贴图
---ui模型控件 ${model_frame} 设置贴图路径 ${texture_file} , 指定id ${id} 
---@type fun(model_frame:integer,texture_file:string,replace_texutre_id:integer)
kkapi.DzFrameSetModelTexture = japi.DzFrameSetModelTexture

---界面 - ui模型 - 设置场景内的坐标X轴
---ui模型控件 ${model_frame} 设置 X轴 ${X轴} 
---@type fun(model_frame:integer,x:number)
kkapi.DzFrameSetModelX = japi.DzFrameSetModelX

---界面 - ui模型 - 设置场景内的坐标Y轴
---ui模型控件 ${model_frame} 设置 Y轴 ${Y轴} 
---@type fun(model_frame:integer,y:number)
kkapi.DzFrameSetModelY = japi.DzFrameSetModelY

---界面 - ui模型 - 设置场景内的坐标Z轴
---ui模型控件 ${model_frame} 设置 Z轴 ${Z轴} 
---@type fun(model_frame:integer,z:number)
kkapi.DzFrameSetModelZ = japi.DzFrameSetModelZ

---界面 - 设置控件全局名字跟绑定整数
---设置控件 ${frame} 全局名字 ${name} 绑定整数 ${context} 
---@type fun(frame:integer,name:string,context:integer)
kkapi.DzFrameSetNameContext = japi.DzFrameSetNameContext

---设置界面纹理坐标 [NEW]
---设置 ${frame} 的纹理坐标为 (${left}, ${top}, ${right}, ${bottom})
---@type fun(frame:integer,left:number,top:number,right:number,bottom:number)
kkapi.DzFrameSetTexCoord = japi.DzFrameSetTexCoord

---界面 - 设置文本控件字间距
---设置文本控件 ${frame} 设置字间距 ${spacint} 
---@type fun(text_frame:integer,spacing:number)
kkapi.DzFrameSetTextFontSpacing = japi.DzFrameSetTextFontSpacing

---世界坐标 - 解除Frame的绑定
---解除Frame ${frame} 的绑定
---@type fun(frame:integer)
kkapi.DzFrameUnBind = japi.DzFrameUnBind

---界面 - 解锁右下角区域鼠标焦点限制
---解锁右下角区域鼠标焦点限制 是否解锁 ${is_unlock} 
---@type fun(is_unlock:boolean)
kkapi.DzFrameUnlockMouseRectLimit = japi.DzFrameUnlockMouseRectLimit

---转换地图坐标为小地图x坐标
---转换地图坐标(${x},${y})为小地图x坐标
---@type fun(x:number,y:number):number
kkapi.DzFrameWorldToMinimapPosX = japi.DzFrameWorldToMinimapPosX

---转换地图坐标为小地图y坐标
---转换地图坐标(${x},${y})为小地图y坐标
---@type fun(x:number,y:number):number
kkapi.DzFrameWorldToMinimapPosY = japi.DzFrameWorldToMinimapPosY

---获取商店目标
---获取 ${商店} 选中的 ${玩家} 单位
---@type fun(store:unit,p:player):unit
kkapi.DzGetActivePatron = japi.DzGetActivePatron

---获取普攻技能
---${whichUnit} 普攻技能
---@type fun(whichUnit:unit):ability
kkapi.DzGetAttackAbility = japi.DzGetAttackAbility

---界面 - 获取 Buff 栏
---获取 Buff 栏
---@type fun():integer
kkapi.DzGetBuffBar = japi.DzGetBuffBar

---界面 - 获取 Buff 栏按钮
---获取 Buff 栏第 ${row} 行第 ${col} 列按钮
---@type fun(row:integer,col:integer):integer
kkapi.DzGetBuffBarButton = japi.DzGetBuffBarButton

---获取当前缓存模型的数量
---获取当前缓存模型的数量
---@type fun():integer
kkapi.DzGetCacheModelCount = japi.DzGetCacheModelCount

---鼠标界面 [NEW]
---鼠标界面
---@type fun():integer
kkapi.DzGetCursorFrame = japi.DzGetCursorFrame

---装饰物 - 获取当前地形装饰物数量
---获取当前地形装饰物数量
---@type fun():integer
kkapi.DzGetDoodadsCount = japi.DzGetDoodadsCount

---获取特效透明度
---获取 ${特效} 的透明度
---@type fun(whichEffect:effect):integer
kkapi.DzGetEffectVertexAlpha = japi.DzGetEffectVertexAlpha

---获取特效颜色
---获取 ${特效} 的颜色
---@type fun(whichEffect:effect):integer
kkapi.DzGetEffectVertexColor = japi.DzGetEffectVertexColor

---特效组 - 选取特效
---选取特效
---@type fun():effect
kkapi.DzGetEnumEffect = japi.DzGetEnumEffect

---获取 FPS 帧数
---获取 FPS 帧数
---@type fun():integer
kkapi.DzGetFPS = japi.DzGetFPS

---界面 - 获取游戏外界面底层
---获取游戏外界面底层
---@type fun():integer
kkapi.DzGetGlueUI = japi.DzGetGlueUI

---英雄 - 获取主属性
---获取英雄 ${hero} 的主属性 包括加成 ${flag}
---@type fun(whichUnit:unit,include_bonus:boolean):integer
kkapi.DzGetHeroPrimaryAttribute = japi.DzGetHeroPrimaryAttribute

---英雄 - 获取属性成长
---获取英雄 ${hero} 的 ${attribute} 属性成长
---@type fun(whichUnit:unit,attribute:integer):number
kkapi.DzGetHeroPrimaryAttributePlus = japi.DzGetHeroPrimaryAttributePlus

---英雄 - 获取主属性类型
---获取英雄 ${hero} 的主属性类型
---@type fun(whichUnit:unit):integer
kkapi.DzGetHeroPrimaryAttributeType = japi.DzGetHeroPrimaryAttributeType

---物品栏 - 获取物品栏按钮
---获取物品栏第 ${i} 个按钮
---@type fun(slot:integer):integer
kkapi.DzGetInventoryBarButton = japi.DzGetInventoryBarButton

---物品栏 - 获取 移动物品 的命令ID
---获取 移动物品到第 ${n} 格的命令ID
---@type fun(slot:integer):integer
kkapi.DzGetInventoryDropSlotOrderID = japi.DzGetInventoryDropSlotOrderID

---物品栏 - 获取物品栏最大格数
---获取物品栏最大格数
---@type fun():integer
kkapi.DzGetInventoryMaxSize = japi.DzGetInventoryMaxSize

---物品栏 - 获取 使用物品 的命令ID
---获取 使用第 ${n} 格物品 的命令ID
---@type fun(slot:integer):integer
kkapi.DzGetInventoryUseSlotOrderID = japi.DzGetInventoryUseSlotOrderID

---获取物品技能
---获取 ${物品} 的第 ${编号} 个技能
---@type fun(whichEffect:item,index:integer):ability
kkapi.DzGetItemAbility = japi.DzGetItemAbility

---物品 - 获取物品的碰撞体积
---获取 ${物品} 的碰撞体积
---@type fun(it:item):number
kkapi.DzGetItemCollisionSize = japi.DzGetItemCollisionSize

---获取字符串数量
---获取字符串数量
---@type fun():integer
kkapi.DzGetJassStringTableCount = japi.DzGetJassStringTableCount

---物品 - 当前选择的物品(异步)
---获取主控物品
---@type fun():item
kkapi.DzGetLastSelectedItem = japi.DzGetLastSelectedItem

---玩家 - 获取本地玩家的聊天频道
---获取本地玩家的聊天频道
---@type fun():integer
kkapi.DzGetLocalChatRecipient = japi.DzGetLocalChatRecipient

---获取玩家选中的单位
---获取玩家选中的第 ${编号} 个单位
---@type fun(index:integer):unit
kkapi.DzGetLocalSelectUnit = japi.DzGetLocalSelectUnit

---获取玩家选中的单位数量
---获取玩家选中的单位数量
---@type fun():integer
kkapi.DzGetLocalSelectUnitCount = japi.DzGetLocalSelectUnitCount

---获取预建造对象
---获取预建造对象
---@type fun():widget
kkapi.DzGetOnBuildAgent = japi.DzGetOnBuildAgent

---获取建造的命令id
---获取建造的命令id
---@type fun():integer
kkapi.DzGetOnBuildOrderId = japi.DzGetOnBuildOrderId

---获取建造的命令类型
---获取建造的命令类型
---@type fun():integer
kkapi.DzGetOnBuildOrderType = japi.DzGetOnBuildOrderType

---获取监听到的技能
---获取监听到的技能
---@type fun():integer
kkapi.DzGetOnTargetAbilId = japi.DzGetOnTargetAbilId

---获取监听到技能预选目标
---获取监听到技能预选目标
---@type fun():widget
kkapi.DzGetOnTargetAgent = japi.DzGetOnTargetAgent

---获取监听到技能预选目标
---获取监听到技能预选目标
---@type fun():widget
kkapi.DzGetOnTargetInstantTarget = japi.DzGetOnTargetInstantTarget

---获取监听到技能预选命令
---获取监听到技能预选命令
---@type fun():integer
kkapi.DzGetOnTargetOrderId = japi.DzGetOnTargetOrderId

---获取监听到技能预选命令类型
---获取监听到技能预选命令类型
---@type fun():integer
kkapi.DzGetOnTargetOrderType = japi.DzGetOnTargetOrderType

---物品 - 玩家当前选择的物品(同步)
---获取玩家 ${玩家} 当前选择的物品(同步)
---@type fun(p:player):item
kkapi.DzGetPlayerLastSelectedItem = japi.DzGetPlayerLastSelectedItem

---当前选择的单位(异步)
---获取主控单位
---@type fun():unit
kkapi.DzGetSelectedLeaderUnit = japi.DzGetSelectedLeaderUnit

---移动物品栏物品事件 - 获取来源格子ID
---移动物品栏物品事件 - 获取来源格子ID
---@type fun():integer
kkapi.DzGetSwapItemSlotEventFromSlotID = japi.DzGetSwapItemSlotEventFromSlotID

---移动物品栏物品事件 - 获取目标格子ID
---移动物品栏物品事件 - 获取目标格子ID
---@type fun():integer
kkapi.DzGetSwapItemSlotEventToSlotID = japi.DzGetSwapItemSlotEventToSlotID

---硬件 - 获取屏幕设备高度
---获取屏幕设备高度
---@type fun():integer
kkapi.DzGetSystemMetricsHeight = japi.DzGetSystemMetricsHeight

---硬件 - 获取屏幕设备宽度
---获取屏幕设备宽度
---@type fun():integer
kkapi.DzGetSystemMetricsWidth = japi.DzGetSystemMetricsWidth

---坐标 - 获取地形Z轴高度
---获取 地形坐标(${X轴}, ${Y轴}) 的Z轴高度
---@type fun(x:number,y:number):number
kkapi.DzGetTerrainZ = japi.DzGetTerrainZ

---技能 - 获取技能施法范围
---获取 单位 ${unit} 当前拥有的技能 ${id} 的施法范围
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityArea = japi.DzGetUnitAbilityArea

---技能 - 获取技能图标
---获取单位 ${单位} 当前的技能 ${技能id} 的技能图标
---@type fun(u:unit,abil_id:integer):string
kkapi.DzGetUnitAbilityArt = japi.DzGetUnitAbilityArt

---技能 - 设置技能魔法施放回复(后摇)
---获取单位 ${unit} 当前拥有的技能 ${id} 的魔法施放回复(后摇)
---@type fun(u:unit,abil_id:integer):number
kkapi.DzGetUnitAbilityBackSwing = japi.DzGetUnitAbilityBackSwing

---技能 - 获取建造技能命令ID（象牙塔）
---获取 单位 ${unit} 当前拥有的技能 ${id} 的命令ID
---@type fun(Unit:unit,abil_code:integer):integer
kkapi.DzGetUnitAbilityBuildOrderId = japi.DzGetUnitAbilityBuildOrderId

---技能 - 获取技能魔法施放点(前摇)
---获取单位 ${unit} 当前拥有的技能 ${id} 的魔法施放点(前摇)
---@type fun(u:unit,abil_id:integer):number
kkapi.DzGetUnitAbilityCastPoint = japi.DzGetUnitAbilityCastPoint

---技能 - 获取技能魔法施法时间
---获取单位 ${unit} 当前拥有的技能 ${id} 的魔法施法时间
---@type fun(u:unit,abil_id:integer):number
kkapi.DzGetUnitAbilityCastTime = japi.DzGetUnitAbilityCastTime

---技能 - 获取技能当前冷却时间
---获取 单位 ${unit} 当前拥有的技能 ${id} 的当前冷却时间
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityCool = japi.DzGetUnitAbilityCool

---技能 - 获取技能魔法消耗
---获取 单位 ${unit} 当前拥有的技能 ${id} 的魔法消耗
---@type fun(Unit:unit,abil_code:integer):integer
kkapi.DzGetUnitAbilityCost = japi.DzGetUnitAbilityCost

---技能 - 获取技能数据A
---获取 单位 ${unit} 当前拥有的技能 ${id} 的数据A
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityDataA = japi.DzGetUnitAbilityDataA

---技能 - 获取技能数据B
---获取 单位 ${unit} 当前拥有的技能 ${id} 的数据B
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityDataB = japi.DzGetUnitAbilityDataB

---技能 - 获取技能数据C
---获取 单位 ${unit} 当前拥有的技能 ${id} 的数据C
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityDataC = japi.DzGetUnitAbilityDataC

---技能 - 获取技能数据D
---获取 单位 ${unit} 当前拥有的技能 ${id} 的数据D
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityDataD = japi.DzGetUnitAbilityDataD

---技能 - 获取技能数据E
---获取 单位 ${unit} 当前拥有的技能 ${id} 的数据E
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityDataE = japi.DzGetUnitAbilityDataE

---技能 - 获取技能数据F
---获取 单位 ${unit} 当前拥有的技能 ${id} 的数据F
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityDataF = japi.DzGetUnitAbilityDataF

---技能 - 获取技能数据G
---获取 单位 ${unit} 当前拥有的技能 ${id} 的数据G
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityDataG = japi.DzGetUnitAbilityDataG

---技能 - 获取技能数据H
---获取 单位 ${unit} 当前拥有的技能 ${id} 的数据H
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityDataH = japi.DzGetUnitAbilityDataH

---技能 - 获取技能数据I
---获取 单位 ${unit} 当前拥有的技能 ${id} 的数据I
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityDataI = japi.DzGetUnitAbilityDataI

---技能 - 获取当前禁用的内部计数
---获取单位 ${单位} 的技能 ${技能id} 当前禁用的内部计数
---@type fun(u:unit,abil_id:integer):integer
kkapi.DzGetUnitAbilityDisabledCount = japi.DzGetUnitAbilityDisabledCount

---技能 - 获取技能持续时间(普通)
---获取单位 ${unit} 当前拥有的技能 ${id} 的持续时间(普通) 
---@type fun(u:unit,abil_id:integer):number
kkapi.DzGetUnitAbilityDuration = japi.DzGetUnitAbilityDuration

---技能 - 工程升级 - 获取替换后的技能ID
---获取单位 ${unit} 的技能 ${old_id} 工程升级替换后的技能ID
---@type fun(whichUnit:unit,old_id:integer):integer
kkapi.DzGetUnitAbilityEngineeringUpgradeNewId = japi.DzGetUnitAbilityEngineeringUpgradeNewId

---技能 - 工程升级 - 获取替换前的技能ID
---获取单位 ${unit} 的技能 ${new_id} 工程升级替换前的技能ID
---@type fun(whichUnit:unit,new_id:integer):integer
kkapi.DzGetUnitAbilityEngineeringUpgradeOldId = japi.DzGetUnitAbilityEngineeringUpgradeOldId

---技能 - 获取技能持续时间(英雄)
---获取单位 ${unit} 当前拥有的技能 ${id} 的持续时间(英雄)
---@type fun(u:unit,abil_id:integer):number
kkapi.DzGetUnitAbilityHeroDuration = japi.DzGetUnitAbilityHeroDuration

---技能 - 获取当前是否禁用状态
---获取单位 ${单位} 的技能 ${技能id} 当前是否禁用状态
---@type fun(u:unit,abil_id:integer):boolean
kkapi.DzGetUnitAbilityIsDisabled = japi.DzGetUnitAbilityIsDisabled

---技能 - 获取技能最大冷却时间
---获取 单位 ${unit} 当前拥有的技能 ${id} 的最大冷却时间
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityMaxCool = japi.DzGetUnitAbilityMaxCool

---技能 - 获取技能投射物弧度
---获取单位 ${单位} 的技能 ${技能id} 的投射物弧度
---@type fun(u:unit,abil_id:integer):number
kkapi.DzGetUnitAbilityMissileArc = japi.DzGetUnitAbilityMissileArc

---技能 - 获取技能投射物模型
---获取单位 ${单位} 的技能 ${技能id} 的投射物模型
---@type fun(u:unit,abil_id:integer):string
kkapi.DzGetUnitAbilityMissileArt = japi.DzGetUnitAbilityMissileArt

---技能 - 获取技能投射物数量 (弹幕攻击)
---获取单位 ${单位} 的弹幕攻击技能 ${技能id} 的投射物数量
---@type fun(u:unit,abil_id:integer):integer
kkapi.DzGetUnitAbilityMissileCount = japi.DzGetUnitAbilityMissileCount

---技能 - 获取技能投射物伤害 (弹幕攻击)
---获取单位 ${单位} 的弹幕攻击技能 ${技能id} 的投射物伤害
---@type fun(u:unit,abil_id:integer):number
kkapi.DzGetUnitAbilityMissileDamage = japi.DzGetUnitAbilityMissileDamage

---技能 - 获取技能投射物允许自导
---获取单位 ${单位} 的技能 ${技能id} 的投射物允许自导
---@type fun(u:unit,abil_id:integer):boolean
kkapi.DzGetUnitAbilityMissileHoming = japi.DzGetUnitAbilityMissileHoming

---技能 - 获取技能投射物最大伤害 (弹幕攻击)
---获取单位 ${单位} 的弹幕攻击技能 ${技能id} 的投射物最大伤害
---@type fun(u:unit,abil_id:integer):number
kkapi.DzGetUnitAbilityMissileMaxDamage = japi.DzGetUnitAbilityMissileMaxDamage

---技能 - 获取技能投射物速度
---获取单位 ${单位} 的技能 ${技能id} 的投射物速度
---@type fun(u:unit,abil_id:integer):number
kkapi.DzGetUnitAbilityMissileSpeed = japi.DzGetUnitAbilityMissileSpeed

---技能 - 获取技能命令ID
---获取单位 ${单位} 当前的技能 ${技能id} 的当前的命令ID
---@type fun(u:unit,abil_id:integer):integer
kkapi.DzGetUnitAbilityOrderId = japi.DzGetUnitAbilityOrderId

---技能 - 获取技能施法距离
---获取 单位 ${unit} 当前拥有的技能 ${id} 的施法距离
---@type fun(Unit:unit,abil_code:integer):number
kkapi.DzGetUnitAbilityRange = japi.DzGetUnitAbilityRange

---技能 - 获取技能等级要求
---获取 单位 ${unit} 当前拥有的技能 ${id} 的等级要求
---@type fun(Unit:unit,abil_code:integer):integer
kkapi.DzGetUnitAbilityReqLevel = japi.DzGetUnitAbilityReqLevel

---技能 - 获取魔法书的技能列表
---获取单位 ${单位} 的魔法书技能 ${技能id} 的技能列表
---@type fun(u:unit,abil_id:integer):string
kkapi.DzGetUnitAbilitySpellBookList = japi.DzGetUnitAbilitySpellBookList

---技能 - 获取技能目标允许
---获取 单位 ${unit} 当前拥有的技能 ${id} 的目标允许
---@type fun(Unit:unit,abil_code:integer):integer
kkapi.DzGetUnitAbilityTargs = japi.DzGetUnitAbilityTargs

---技能 - 获取当前科技条件是否达成
---获取单位 ${单位} 的技能 ${技能id} 当前科技条件是否达成
---@type fun(u:unit,abil_id:integer):boolean
kkapi.DzGetUnitAbilityTechReach = japi.DzGetUnitAbilityTechReach

---技能 - 获取技能提示
---获取单位 ${单位} 当前的技能 ${技能id} 的技能提示
---@type fun(u:unit,abil_id:integer):string
kkapi.DzGetUnitAbilityTip = japi.DzGetUnitAbilityTip

---技能 - 获取技能提示扩展
---获取单位 ${单位} 当前的技能 ${技能id} 的技能提示扩展
---@type fun(u:unit,abil_id:integer):string
kkapi.DzGetUnitAbilityUberTip = japi.DzGetUnitAbilityUberTip

---技能 - 获取建造技能单位ID（象牙塔）
---获取 单位 ${unit} 当前拥有的技能 ${id} 的单位ID
---@type fun(Unit:unit,abil_code:integer):integer
kkapi.DzGetUnitAbilityUnitId = japi.DzGetUnitAbilityUnitId

---单位 - 获取单位作为目标类型
---获取单位 ${单位} 作为目标类型
---@type fun(u:unit):integer
kkapi.DzGetUnitAsAttackTargetType = japi.DzGetUnitAsAttackTargetType

---单位 - 获取单位攻击1目标允许
---获取单位 ${单位} 攻击1目标允许
---@type fun(u:unit):integer
kkapi.DzGetUnitAttack1TargetType = japi.DzGetUnitAttack1TargetType

---单位 - 获取单位攻击2目标允许
---获取单位 ${单位} 攻击2目标允许
---@type fun(u:unit):integer
kkapi.DzGetUnitAttack2TargetType = japi.DzGetUnitAttack2TargetType

---单位 - 获取攻击最大目标数
---设置单位 ${unit} 的攻击 ${index} 最大目标数
---@type fun(whichUnit:unit,index:integer):integer
kkapi.DzGetUnitAttackTargetCount = japi.DzGetUnitAttackTargetCount

---单位 - 获取魔法施放回复(后摇)
---获取 ${单位} 的魔法施放回复(后摇)
---@type fun(whichUnit:unit):number
kkapi.DzGetUnitBackSwing = japi.DzGetUnitBackSwing

---单位 - 获取魔法施放点(前摇)
---获取 ${单位} 的魔法施放点(前摇)
---@type fun(whichUnit:unit):number
kkapi.DzGetUnitCastPoint = japi.DzGetUnitCastPoint

---单位 - 获取单位的碰撞体积
---获取 ${单位} 的碰撞体积
---@type fun(Unit:unit):number
kkapi.DzGetUnitCollisionSize = japi.DzGetUnitCollisionSize

---单位 - 获取单位控制命令是否被屏蔽
---获取单位 ${单位} 控制命令是否被屏蔽
---@type fun(u:unit):boolean
kkapi.DzGetUnitDisableControlOrder = japi.DzGetUnitDisableControlOrder

---单位 - 获取单位本地命令是否被屏蔽
---获取单位 ${单位} 本地命令是否被屏蔽
---@type fun(u:unit):boolean
kkapi.DzGetUnitDisableLocalOrder = japi.DzGetUnitDisableLocalOrder

---单位 - 获取每秒生命恢复
---获取 ${单位} 的每秒生命恢复
---@type fun(whichUnit:unit):number
kkapi.DzGetUnitLifeRegen = japi.DzGetUnitLifeRegen

---单位 - 获取每秒魔法恢复
---获取 ${单位} 的每秒魔法恢复
---@type fun(whichUnit:unit):number
kkapi.DzGetUnitManaRegen = japi.DzGetUnitManaRegen

---单位 - 获取最高移动速度
---获取 ${单位} 的最高移动速度
---@type fun(whichUnit:unit):number
kkapi.DzGetUnitMaxSpeed = japi.DzGetUnitMaxSpeed

---单位 - 获取最低移动速度
---获取 ${单位} 的最低移动速度
---@type fun(whichUnit:unit):number
kkapi.DzGetUnitMinSpeed = japi.DzGetUnitMinSpeed

---单位 - 获取单位头顶高度偏移
---获取 单位 ${unit} 头顶高度偏移
---@type fun(u:widget):number
kkapi.DzGetUnitOverheadOffset = japi.DzGetUnitOverheadOffset

---单位 - 获取投射物发射坐标X
---获取 ${单位} 的投射物发射坐标X
---@type fun(u:unit):number
kkapi.DzGetUnitPojectileLaunchX = japi.DzGetUnitPojectileLaunchX

---单位 - 获取投射物发射坐标Y
---获取 ${单位} 的投射物发射坐标Y
---@type fun(u:unit):number
kkapi.DzGetUnitPojectileLaunchY = japi.DzGetUnitPojectileLaunchY

---单位 - 获取投射物发射坐标Z
---获取 ${单位} 的投射物发射坐标Z
---@type fun(u:unit):number
kkapi.DzGetUnitPojectileLaunchZ = japi.DzGetUnitPojectileLaunchZ

---单位 - 获取单位Z轴高度
---获取 单位 ${unit} 地形Z轴高度
---@type fun(u:unit):number
kkapi.DzGetUnitZ = japi.DzGetUnitZ

---获取单位组里单位数量 [NEW]
---获取 ${group} 里单位数量
---@type fun(g:group):integer
kkapi.DzGroupGetCount = japi.DzGroupGetCount

---获取单位组里指定索引的单位 [NEW]
---获取 ${group} 里第 ${index} 个单位
---@type fun(g:group,index:integer):unit
kkapi.DzGroupGetUnitAt = japi.DzGroupGetUnitAt

---特效组 - 转换 handle ID 为特效组
---转换 handle ID ${handleID} 为特效组
---@type fun(handleID:integer):dzeffectgroup
kkapi.DzHandle2EffectGroup = japi.DzHandle2EffectGroup

---聊天框是否打开
---获取聊天框是否打开
---@type fun():boolean
kkapi.DzIsChatBoxOpen = japi.DzIsChatBoxOpen

---硬件 - 当前游戏窗口是否活动窗口
---当前游戏窗口是否活动窗口
---@type fun():boolean
kkapi.DzIsWindowActive = japi.DzIsWindowActive

---硬件 - 当前游戏是否窗口化模式
---当前游戏是否窗口化模式
---@type fun():boolean
kkapi.DzIsWindowMode = japi.DzIsWindowMode

---物品 - 获取物品大小
---获取 ${物品} 的缩放大小
---@type fun(Item:item):number
kkapi.DzItemGetSize = japi.DzItemGetSize

---物品 - 获取物品颜色
---获取 ${物品} 的颜色
---@type fun(Item:item):integer
kkapi.DzItemGetVertexColor = japi.DzItemGetVertexColor

---物品 - 模型重置旋转缩
---物品 ${物品} 模型重置旋转缩
---@type fun(Item:item)
kkapi.DzItemMatReset = japi.DzItemMatReset

---物品 - 模型按照X轴旋转
---物品 ${物品} 按照X轴 ${X} 进行旋转
---@type fun(Item:item,x:number)
kkapi.DzItemMatRotateX = japi.DzItemMatRotateX

---物品 - 模型按照Y轴旋转
---物品 ${物品} 按照Y轴 ${Y} 进行旋转
---@type fun(Item:item,y:number)
kkapi.DzItemMatRotateY = japi.DzItemMatRotateY

---物品 - 模型按照Z轴旋转
---物品 ${物品} 按照Z轴 ${Z} 进行旋转
---@type fun(Item:item,z:number)
kkapi.DzItemMatRotateZ = japi.DzItemMatRotateZ

---物品 - 模型按照XYZ轴缩放
---物品 ${物品} 按照X轴 ${X} ,Y轴 ${Y} ,Z轴 ${Z} 进行缩放
---@type fun(Item:item,x:number,y:number,z:number)
kkapi.DzItemMatScale = japi.DzItemMatScale

---设置物品透明度(0-255) [NEW]
---设置 ${whichItem} 的透明度为 ${alpha}
---@type fun(whichItem:item,color:integer)
kkapi.DzItemSetAlpha = japi.DzItemSetAlpha

---设置物品模型 [NEW]
---设置 ${whichItem} 的模型：${modelFile} 
---@type fun(whichItem:item,file:string)
kkapi.DzItemSetModel = japi.DzItemSetModel

---设置物品头像 [NEW]
---设置 ${whichItem} 的头像：${modelFile} 
---@type fun(whichItem:item,modelPath:string)
kkapi.DzItemSetPortrait = japi.DzItemSetPortrait

---物品 - 物品大小
---物品 ${物品} 按照 ${大小} 进行缩放
---@type fun(Item:item,size:number)
kkapi.DzItemSetSize = japi.DzItemSetSize

---设置物品颜色 [NEW]
---设置 ${whichItem} 的颜色：${color} 
---@type fun(whichItem:item,color:integer)
kkapi.DzItemSetVertexColor = japi.DzItemSetVertexColor

---单位 - 杀死(指定凶手)
---杀死 ${单位} 凶手为 ${killer}
---@type fun(whichUnit:unit,killer:unit):boolean
kkapi.DzKillUnit = japi.DzKillUnit

---投射物 - 发射炮火
---发射炮火 伤害来源: ${source} 目标: ${target} 目标坐标: ${target_x} ${target_y} 模型: ${model} 队伍颜色: ${i} 颜色: ${color} 创建坐标: ${x} ${y} ${z} 缩放: ${scale} 速度: ${speed} 攻击类型: ${at} 伤害类型: ${dt} 武器类型: ${wt} 伤害: ${damage} 孤度: ${arc} 攻击: ${attack} flag: ${flag} 最小范围: ${min_distance} 目标允许: ${targetflags} 中伤害参数: ${half_factor} 小伤害参数: ${quar_factor} 全伤害范围: ${full_area} 半伤害范围: ${half_area} 小伤害范围: ${quar_area}
---@type fun(source:unit,target:widget,target_x:number,target_y:number,model:string,team_color:integer,color:integer,x:number,y:number,z:number,scale:number,speed:number,attack_type:attacktype,damage_type:damagetype,weapon_type:weapontype,damage:number,arc:number,attack:boolean,flags:integer,min_distance:number,target_flags:integer,half_factor:number,quar_factor:number,full_area:number,half_area:number,quar_area:number):boolean
kkapi.DzLaunchArtillery = japi.DzLaunchArtillery

---投射物 - 发射炮火(穿透)
---发射炮火(穿透) 伤害来源: ${source} 目标: ${target} 目标坐标: ${target_x} ${target_y} 模型: ${model} 队伍颜色: ${i} 颜色: ${color} 创建坐标: ${x} ${y} ${z} 缩放: ${scale} 速度: ${speed} 攻击类型: ${at} 伤害类型: ${dt} 武器类型: ${wt} 伤害: ${damage} 孤度: ${arc} 攻击: ${attack} flag: ${flag} 最小范围: ${min_distance} 目标允许: ${targetflags} 中伤害参数: ${half_factor} 小伤害参数: ${quar_factor} 全伤害范围: ${full_area} 半伤害范围: ${half_area} 小伤害范围: ${quar_area} 伤害衰减: ${damage_loss} 距离: ${distance} 范围: ${range}
---@type fun(source:unit,target:widget,target_x:number,target_y:number,model:string,team_color:integer,color:integer,x:number,y:number,z:number,scale:number,speed:number,attack_type:attacktype,damage_type:damagetype,weapon_type:weapontype,damage:number,arc:number,attack:boolean,flags:integer,min_distance:number,target_flags:integer,half_factor:number,quar_factor:number,full_area:number,half_area:number,quar_area:number,damage_loss:number,distance:number,range:number):boolean
kkapi.DzLaunchArtilleryLine = japi.DzLaunchArtilleryLine

---投射物 - 发射箭矢
---发射箭矢 伤害来源: ${source} 目标: ${target} 模型: ${model} 队伍颜色: ${i} 颜色: ${color} 创建坐标: ${x} ${y} ${z} 缩放: ${scale} 速度: ${speed} 攻击类型: ${at} 伤害类型: ${dt} 武器类型: ${wt} 伤害: ${damage} 孤度: ${arc} 自导: ${homing} 可以丢失: ${can_miss} 永不丢失: ${never_miss} 攻击: ${attack} flag: ${flag}
---@type fun(source:unit,target:widget,model:string,team_color:integer,color:integer,x:number,y:number,z:number,scale:number,speed:number,attack_type:attacktype,damage_type:damagetype,weapon_type:weapontype,damage:number,arc:number,homing:boolean,can_miss:boolean,never_miss:boolean,attack:boolean,flags:integer):boolean
kkapi.DzLaunchMissile = japi.DzLaunchMissile

---投射物 - 发射箭矢(弹射)
---发射箭矢(弹射) 伤害来源: ${source} 目标: ${target} 模型: ${model} 队伍颜色: ${i} 颜色: ${color} 创建坐标: ${x} ${y} ${z} 缩放: ${scale} 速度: ${speed} 攻击类型: ${at} 伤害类型: ${dt} 武器类型: ${wt} 伤害: ${damage} 孤度: ${arc} 自导: ${homing} 可以丢失: ${can_miss} 永不丢失: ${never_miss} 攻击: ${attack} flag: ${flag} 目标允许: ${target_flag} 最大目标数: ${target_count} 弹射距离: ${range} 伤害衰减: ${damage_loss}
---@type fun(source:unit,target:widget,model:string,team_color:integer,color:integer,x:number,y:number,z:number,scale:number,speed:number,attack_type:attacktype,damage_type:damagetype,weapon_type:weapontype,damage:number,arc:number,homing:boolean,can_miss:boolean,never_miss:boolean,attack:boolean,flags:integer,target_flags:integer,target_count:integer,bounce_range:number,damage_loss:number):boolean
kkapi.DzLaunchMissileBounce = japi.DzLaunchMissileBounce

---投射物 - 发射技能投射物(腐臭蜂群)
---发射技能投射物(腐臭蜂群) 伤害来源: ${source} 模型: ${model} 队伍颜色: ${i} 颜色: ${color} 创建坐标: ${x} ${y} ${z} 角度: ${degree} 距离: ${distance} 缩放: ${scale} 速度: ${speed} 攻击类型: ${at} 伤害类型: ${dt} 武器类型: ${wt} 伤害: ${damage} flag: ${flag} 目标允许: ${targetflags} 初始范围: ${start_radius} 最终范围: ${start_radius} 最大伤害: ${max_damage} 魔法效果: ${buffID}
---@type fun(source:unit,model:string,team_color:integer,color:integer,x:number,y:number,z:number,facing:number,distance:number,scale:number,speed:number,attack_type:attacktype,damage_type:damagetype,weapon_type:weapontype,damage:number,flags:integer,target_flags:integer,start_radius:number,end_radius:number,max_damage:number,buffID:integer):boolean
kkapi.DzLaunchMissileCarrionSwarmEx = japi.DzLaunchMissileCarrionSwarmEx

---投射物 - 发射箭矢(穿透)
---发射箭矢(穿透) 伤害来源: ${source} 目标: ${target} 模型: ${model} 队伍颜色: ${i} 颜色: ${color} 创建坐标: ${x} ${y} ${z} 缩放: ${scale} 速度: ${speed} 攻击类型: ${at} 伤害类型: ${dt} 武器类型: ${wt} 伤害: ${damage} 孤度: ${arc} 自导: ${homing} 可以丢失: ${can_miss} 永不丢失: ${never_miss} 攻击: ${attack} flag: ${flag} 目标允许: ${target_flag} 伤害衰减: ${damage_loss} 距离: ${distance} 范围: ${range}
---@type fun(source:unit,target:widget,model:string,team_color:integer,color:integer,x:number,y:number,z:number,scale:number,speed:number,attack_type:attacktype,damage_type:damagetype,weapon_type:weapontype,damage:number,arc:number,homing:boolean,can_miss:boolean,never_miss:boolean,attack:boolean,flags:integer,target_flags:integer,damage_loss:number,distance:number,range:number):boolean
kkapi.DzLaunchMissileLine = japi.DzLaunchMissileLine

---投射物 - 发射箭矢(溅射)
---发射箭矢(溅射) 伤害来源: ${source} 目标: ${target} 模型: ${model} 队伍颜色: ${i} 颜色: ${color} 创建坐标: ${x} ${y} ${z} 缩放: ${scale} 速度: ${speed} 攻击类型: ${at} 伤害类型: ${dt} 武器类型: ${wt} 伤害: ${damage} 孤度: ${arc} 自导: ${homing} 可以丢失: ${can_miss} 永不丢失: ${never_miss} 攻击: ${attack} flag: ${flag} 目标允许: ${targetflags} 中伤害参数: ${half_factor} 小伤害参数: ${quar_factor} 全伤害范围: ${full_area} 半伤害范围: ${half_area} 小伤害范围: ${quar_area}
---@type fun(source:unit,target:widget,model:string,team_color:integer,color:integer,x:number,y:number,z:number,scale:number,speed:number,attack_type:attacktype,damage_type:damagetype,weapon_type:weapontype,damage:number,arc:number,homing:boolean,can_miss:boolean,never_miss:boolean,attack:boolean,flags:integer,target_flags:integer,half_factor:number,quar_factor:number,full_area:number,half_area:number,quar_area:number):boolean
kkapi.DzLaunchMissileSplash = japi.DzLaunchMissileSplash

---哈希表 - 读取Handle ID
---从哈希表 ${哈希表} 主Key ${主Key} 子Key ${子Key} 读取Handle ID
---@type fun(whichHashtable:hashtable,parentKey:integer,childKey:integer):integer
kkapi.DzLoadHandleId = japi.DzLoadHandleId

---清除所有模型内存缓存
---清除所有模型内存缓存
---@type fun()
kkapi.DzModelRemoveAllFromCache = japi.DzModelRemoveAllFromCache

---清除模型内存缓存
---清除模型 ${模型} 内存缓存
---@type fun(path:string)
kkapi.DzModelRemoveFromCache = japi.DzModelRemoveFromCache

---界面 - 获取多面板Frame
---获取多面板 ${多面板} 的Frame
---@type fun(whichMultiboard:multiboard):integer
kkapi.DzMultiboardGetFrame = japi.DzMultiboardGetFrame

---打开QQ群链接
---打开QQ群链接：${地址}
---@type fun(url:string):boolean
kkapi.DzOpenQQGroupUrl = japi.DzOpenQQGroupUrl

---设置特效播放动画
---设置 ${特效} 播放 ${death} 动画，附加动画链接名 ${alternate}
---@type fun(whichEffect:effect,anim:string,link:string)
kkapi.DzPlayEffectAnimation = japi.DzPlayEffectAnimation

---玩家 - 发送聊天消息(触发同步事件)
---玩家 ${player} 发送聊天消息 ${message} 使用聊天频道 ${recipient} 
---@type fun(p:player,msg:string,recipient:integer)
kkapi.DzPlayerSendChat = japi.DzPlayerSendChat

---坐标 - 是否可以能够通过物体
---判断 地形坐标(${X轴}, ${Y轴}) 是否可以能够通过 碰撞范围 ${collision} 碰撞类型 ${collision_type} 的物体
---@type fun(x:number,y:number,collision_size:number,collision_type:integer):boolean
kkapi.DzPositionCanPlaceAround = japi.DzPositionCanPlaceAround

---对单位组添加命令到队列(无目标) [NEW]
---对单位组 ${whichGroup} 添加 ${order} 命令到队列
---@type fun(whichGroup:group,order:integer):boolean
kkapi.DzQueueGroupImmediateOrderById = japi.DzQueueGroupImmediateOrderById

---对单位组添加命令到队列(指定坐标) [NEW]
---对单位组 ${whichGroup} 添加 ${order} 命令到队列，位置 (${x}, ${y}) 
---@type fun(whichGroup:group,order:integer,x:number,y:number):boolean
kkapi.DzQueueGroupPointOrderById = japi.DzQueueGroupPointOrderById

---DzQueueGroupTargetOrderById
---@type fun(whichGroup:group,order:integer,targetWidget:widget):boolean
kkapi.DzQueueGroupTargetOrderById = japi.DzQueueGroupTargetOrderById

---对单位添加建造命令到队列 [NEW]
---对单位 ${whichPeon} 添加建造 ${unitId} 命令到队列，位置 (${x}, ${y})
---@type fun(whichPeon:unit,unitId:integer,x:number,y:number):boolean
kkapi.DzQueueIssueBuildOrderById = japi.DzQueueIssueBuildOrderById

---对单位添加命令到队列(无目标) [NEW]
---对单位 ${whichUnit} 添加 ${order} 命令到队列
---@type fun(whichUnit:unit,order:integer):boolean
kkapi.DzQueueIssueImmediateOrderById = japi.DzQueueIssueImmediateOrderById

---DzQueueIssueInstantPointOrderById
---@type fun(whichUnit:unit,order:integer,x:number,y:number,instantTargetWidget:widget):boolean
kkapi.DzQueueIssueInstantPointOrderById = japi.DzQueueIssueInstantPointOrderById

---DzQueueIssueInstantTargetOrderById
---@type fun(whichUnit:unit,order:integer,targetWidget:widget,instantTargetWidget:widget):boolean
kkapi.DzQueueIssueInstantTargetOrderById = japi.DzQueueIssueInstantTargetOrderById

---添加中介命令到队列(无目标) [NEW]
---使 ${forWhichPlayer} 对 ${neutralStructure} 添加 ${unitId} 命令到队列
---@type fun(forWhichPlayer:player,neutralStructure:unit,unitId:integer):boolean
kkapi.DzQueueIssueNeutralImmediateOrderById = japi.DzQueueIssueNeutralImmediateOrderById

---添加中介命令到队列(指定坐标) [NEW]
---使 ${forWhichPlayer} 对 ${neutralStructure} 添加 ${unitId} 命令到队列，位置 (${x}, ${y})
---@type fun(forWhichPlayer:player,neutralStructure:unit,unitId:integer,x:number,y:number):boolean
kkapi.DzQueueIssueNeutralPointOrderById = japi.DzQueueIssueNeutralPointOrderById

---DzQueueIssueNeutralTargetOrderById
---@type fun(forWhichPlayer:player,neutralStructure:unit,unitId:integer,target:widget):boolean
kkapi.DzQueueIssueNeutralTargetOrderById = japi.DzQueueIssueNeutralTargetOrderById

---对单位添加命令到队列(指定坐标) [NEW]
---对单位 ${whichUnit} 添加 ${order} 命令到队列，位置 (${x}, ${y}) 
---@type fun(whichUnit:unit,order:integer,x:number,y:number):boolean
kkapi.DzQueueIssuePointOrderById = japi.DzQueueIssuePointOrderById

---DzQueueIssueTargetOrderById
---@type fun(whichUnit:unit,order:integer,targetWidget:widget):boolean
kkapi.DzQueueIssueTargetOrderById = japi.DzQueueIssueTargetOrderById

---监听建筑选位置
---监听建筑选位置
---@type fun(func:code)
kkapi.DzRegisterOnBuildLocal = japi.DzRegisterOnBuildLocal

---监听技能预选目标
---监听技能预选目标
---@type fun(func:code)
kkapi.DzRegisterOnTargetLocal = japi.DzRegisterOnTargetLocal

---特效 - 立即删除(不播放死亡动画)
---立即删除 ${特效}
---@type fun(whichEffect:effect):boolean
kkapi.DzRemoveEffect = japi.DzRemoveEffect

---DzRemoveEffectTimed
---@type fun(whichEffect:effect,time:number):boolean
kkapi.DzRemoveEffectTimed = japi.DzRemoveEffectTimed

---降低玩家科技等级 [NEW]
--- 降低${玩家} 的 ${科技} ${等级} 个等级
---@type fun(whichPlayer:player,techid:integer,removelevels:integer)
kkapi.DzRemovePlayerTechResearched = japi.DzRemovePlayerTechResearched

---复活单位
---设置 ${whichUnit} 复活为 ${whichPlayer} 的单位，生命值：${hp}，魔法值：${mp}，坐标(${x},${y})
---@type fun(whichUnit:unit,whichPlayer:player,hp:number,mp:number,x:number,y:number)
kkapi.DzReviveUnit = japi.DzReviveUnit

---哈希表 - 保存Handle ID
---保存Handle ID到哈希表 ${哈希表} 主Key ${主Key} 子Key ${子Key} Handle ID ${HandleId}
---@type fun(whichHashtable:hashtable,parentKey:integer,childKey:integer,handleId:integer):boolean
kkapi.DzSaveHandleId = japi.DzSaveHandleId

---哈希表 - 保存Handle ID(指定类型)
---保存Handle ID到哈希表 ${哈希表} 主Key ${主Key} 子Key ${子Key} Handle ID ${HandleId} 类型 ${类型}
---@type fun(whichHashtable:hashtable,parentKey:integer,childKey:integer,handleId:integer,handleType:integer):boolean
kkapi.DzSaveHandleIdEx = japi.DzSaveHandleIdEx

---游戏 - 模拟按键 (窗口消息)
---让玩家 ${player} 发送窗口消息 模拟键盘 ${key_code} 进行 ${is_down} 的消息
---@type fun(p:player,key_code:integer,is_down:integer)
kkapi.DzSendKeyboard = japi.DzSendKeyboard

---界面 - 设置 Buff 栏显示重复 Buff
---设置 Buff 栏显示重复 Buff：${flag}
---@type fun(flag:boolean)
kkapi.DzSetBuffBarShowDuplicatedBuff = japi.DzSetBuffBarShowDuplicatedBuff

---设置剪切板 [NEW]
---设置剪切板 ${内容}
---@type fun(content:string):boolean
kkapi.DzSetClipboard = japi.DzSetClipboard

---技能按钮 - 设置快捷键文本背景
---设置命令按钮快捷键文本背景为 ${路径}
---@type fun(filepath:string)
kkapi.DzSetCommandButtonHotkeyBackground = japi.DzSetCommandButtonHotkeyBackground

---技能按钮 - 显示冷却时间文本
---技能按钮显示冷却时间文本 ${显示技能冷却} 物品按钮显示冷却时间文本 ${显示物品冷却}
---@type fun(showAbility:boolean,showItem:boolean)
kkapi.DzSetCommandButtonShowCooldown = japi.DzSetCommandButtonShowCooldown

---技能按钮 - 显示快捷键文本
---技能按钮显示快捷键文本 ${显示技能快捷键} 物品按钮显示快捷键文本 ${显示物品快捷键}
---@type fun(showAbility:boolean,showItem:boolean)
kkapi.DzSetCommandButtonShowHotkey = japi.DzSetCommandButtonShowHotkey

---装饰物 - 设置地形装饰物矩阵重置
---装饰物 ${doodads} 矩阵重置
---@type fun(doodads_index:integer)
kkapi.DzSetDoodadsMatReset = japi.DzSetDoodadsMatReset

---装饰物 - 设置地形装饰物矩阵旋转X轴
---装饰物 ${doodads} 设置 X轴 ${X轴} 旋转
---@type fun(doodads_index:integer,x:number)
kkapi.DzSetDoodadsMatRotateX = japi.DzSetDoodadsMatRotateX

---装饰物 - 设置地形装饰物矩阵旋转Y轴
---装饰物 ${doodads} 设置 Y轴 ${Y轴} 旋转
---@type fun(doodads_index:integer,y:number)
kkapi.DzSetDoodadsMatRotateY = japi.DzSetDoodadsMatRotateY

---装饰物 - 设置装饰物矩阵旋转Z轴
---装饰物 ${doodads} 设置 Z轴 ${Z轴} 旋转
---@type fun(doodads_index:integer,z:number)
kkapi.DzSetDoodadsMatRotateZ = japi.DzSetDoodadsMatRotateZ

---装饰物 - 设置地形装饰物矩阵缩放
---装饰物 ${doodads} 设置 X轴 ${X轴} , Y轴 ${Y轴} , Z轴 ${Z轴} 缩放
---@type fun(doodads_index:integer,x:number,y:number,z:number)
kkapi.DzSetDoodadsMatScale = japi.DzSetDoodadsMatScale

---特效 - 设置始终渲染
---设置特效 ${effect} 始终渲染 ${flag}
---@type fun(whichEffect:effect,flag:boolean):boolean
kkapi.DzSetEffectAlwaysRender = japi.DzSetEffectAlwaysRender

---设置特效播放动画
---设置 ${特效} 播放第 ${编号} 号动画，播放方式${方式} 
---@type fun(whichEffect:effect,index:integer,flag:integer)
kkapi.DzSetEffectAnimation = japi.DzSetEffectAnimation

---特效 - 设置绑定特效的缩放大小
---设置 ${特效} 绑定模型的缩放 X: ${scaleX} Y: ${scaleY} Z: ${scaleZ}
---@type fun(whichEffect:effect,scaleX:number,scaleY:number,scaleZ:number):boolean
kkapi.DzSetEffectAttachedModelScale = japi.DzSetEffectAttachedModelScale

---特效 - 设置特效迷雾可见
---设置特效 ${特效} 在迷雾里可见 ${enable} 
---@type fun(eff:effect,is_visible:boolean)
kkapi.DzSetEffectFogVisible = japi.DzSetEffectFogVisible

---特效 - 设置特效组黑名单(异步特效坐标专用)
---设置 ${特效} 不会被特效组选取 ${flag}
---@type fun(whichEffect:effect,flag:boolean):boolean
kkapi.DzSetEffectGroupBlacklist = japi.DzSetEffectGroupBlacklist

---特效 - 设置特效黑色阴影可见
---设置特效 ${特效} 在黑色阴影里可见 ${enable} 
---@type fun(eff:effect,is_visible:boolean)
kkapi.DzSetEffectMaskVisible = japi.DzSetEffectMaskVisible

---设置特效模型
---设置 ${特效} 的模型： ${modelFile}
---@type fun(whichEffect:effect,model:string)
kkapi.DzSetEffectModel = japi.DzSetEffectModel

---设置特效坐标
---设置 ${特效} 的坐标（ ${x},${y},${z}）
---@type fun(whichEffect:effect,x:number,y:number,z:number)
kkapi.DzSetEffectPos = japi.DzSetEffectPos

---特效缩放
---设置 ${特效} 的缩放为 ${scale} 
---@type fun(whichHandle:effect,scale:number)
kkapi.DzSetEffectScale = japi.DzSetEffectScale

---设置特效队伍颜色
---设置 ${特效} 的队伍颜色： ${Color}
---@type fun(whichHandle:effect,playerId:integer)
kkapi.DzSetEffectTeamColor = japi.DzSetEffectTeamColor

---设置特效透明度
---设置 ${特效} 的透明度：${alpha} 
---@type fun(whichEffect:effect,alpha:integer)
kkapi.DzSetEffectVertexAlpha = japi.DzSetEffectVertexAlpha

---设置特效颜色
---设置 ${特效} 的颜色：${color} 
---@type fun(whichEffect:effect,color:integer)
kkapi.DzSetEffectVertexColor = japi.DzSetEffectVertexColor

---特效显示/隐藏
---设置 ${whichEffect}  ${Show/Hide}
---@type fun(whichHandle:effect,enable:boolean)
kkapi.DzSetEffectVisible = japi.DzSetEffectVisible

---游戏 - 设置人口上限常量
---设置人口上限常量为 ${值}
---@type fun(value:integer)
kkapi.DzSetGameConstantFoodCeiling = japi.DzSetGameConstantFoodCeiling

---游戏 - 设置全局移速 上/下 限
---设置全局移速 硬编码限制(建筑 ${building_min}-${building_max} 单位 ${unit_min}-${unit_max}) 平衡性常数限制(建筑 ${GC_building_min}-${GC_building_max} 单位 ${GC_unit_min}-${GC_unit_max}) 采矿最低移速 ${harvest_min} 疾步风最高移速 ${windwalk_max}
---@type fun(building_min:number,building_max:number,unit_min:number,unit_max:number,GC_building_min:number,GC_building_max:number,GC_unit_min:number,GC_unit_max:number,harvest_min:number,windwalk_max:number)
kkapi.DzSetGlobalUnitMinMaxMoveSpeed = japi.DzSetGlobalUnitMinMaxMoveSpeed

---哈希表 - 设置数量上限
---设置哈希表数量上限为 ${上限}
---@type fun(maxCount:integer)
kkapi.DzSetHashtableLimit = japi.DzSetHashtableLimit

---英雄 - 设置主属性
---设置英雄 ${hero} 的主属性为 ${value}
---@type fun(whichUnit:unit,attribute:integer):boolean
kkapi.DzSetHeroPrimaryAttribute = japi.DzSetHeroPrimaryAttribute

---英雄 - 设置属性成长
---设置英雄 ${hero} 的 ${attribute} 属性成长为 ${value} 保留当前数值: ${flag}
---@type fun(whichUnit:unit,attreibute:integer,value:number,keep_current_bonus:boolean):boolean
kkapi.DzSetHeroPrimaryAttributePlus = japi.DzSetHeroPrimaryAttributePlus

---英雄 - 设置主属性类型
---设置英雄 ${hero} 的主属性类型为 ${attribute} 保留当前主属性加成 ${flag}
---@type fun(whichUnit:unit,attribute:integer,keep_primary_bonus:boolean):boolean
kkapi.DzSetHeroPrimaryAttributeType = japi.DzSetHeroPrimaryAttributeType

---物品栏 - 设置快捷键
---设置物品栏第 ${slot} 格的快捷键为 ${hotkey}
---@type fun(slot:integer,hotkey:string):boolean
kkapi.DzSetInventoryHotkey = japi.DzSetInventoryHotkey

---物品 - 修改物品碰撞体积
---修改物品 ${物品} 的碰撞体积为 ${碰撞体积} 
---@type fun(it:item,size:number)
kkapi.DzSetItemCollisionSize = japi.DzSetItemCollisionSize

---游戏 - 限制最高帧数
---限制最高帧数 为 ${max_fps} 
---@type fun(max_fps:integer)
kkapi.DzSetMaxFps = japi.DzSetMaxFps

---游戏 - 设置攻速上限
---设置攻速上限为 ${min} - ${max}
---@type fun(min_factor:number,max_factor:number)
kkapi.DzSetMinMaxAttackSpeedFactor = japi.DzSetMinMaxAttackSpeedFactor

---游戏 - 设置移速可叠加
---设置移速可叠加 ${flag}
---@type fun(is_enable:boolean)
kkapi.DzSetMoveSpeedBonusesStack = japi.DzSetMoveSpeedBonusesStack

---DzSetPariticle2Size
---@type fun(Widget:handle,scale:number)
kkapi.DzSetPariticle2Size = japi.DzSetPariticle2Size

---游戏 - 设置玩家寻路上限
---设置 ${玩家} 的寻路上限 深度 ${limit1} 动态 ${limit2} 快速 ${limit3} 本地 ${limit4}
---@type fun(whichPlayer:player,limit1:integer,limit2:integer,limit3:integer,limit4:integer):boolean
kkapi.DzSetPlayerPathFindingLimit = japi.DzSetPlayerPathFindingLimit

---技能 - 设置技能施法范围
---设置单位 ${unit} 当前拥有的技能 ${id} 的施法范围 ${area} 
---@type fun(Unit:unit,abil_code:integer,value:number):boolean
kkapi.DzSetUnitAbilityArea = japi.DzSetUnitAbilityArea

---技能 - 设置技能图标
---设置单位 ${unit} 当前拥有的技能 ${id} 的图标为 ${art_path} 
---@type fun(u:unit,abil_id:integer,art_path:string):boolean
kkapi.DzSetUnitAbilityArt = japi.DzSetUnitAbilityArt

---技能 - 设置技能魔法施放回复(后摇)
---设置单位 ${unit} 当前拥有的技能 ${id} 的魔法施放回复(后摇) ${cast_time} 
---@type fun(u:unit,abil_id:integer,value:number):boolean
kkapi.DzSetUnitAbilityBackSwing = japi.DzSetUnitAbilityBackSwing

---技能 - 设置建造技能模型（象牙塔）
---设置单位 ${unit} 当前拥有的技能 ${id} 模型 ${model} 缩放 ${scale} 
---@type fun(Unit:unit,abil_code:integer,model_path:string,model_scale:number):boolean
kkapi.DzSetUnitAbilityBuildModel = japi.DzSetUnitAbilityBuildModel

---技能 - 设置建造技能命令ID（象牙塔）
---设置单位 ${unit} 当前拥有的技能 ${id} 的命令id ${OrderId} 
---@type fun(Unit:unit,abil_code:integer,value:integer):boolean
kkapi.DzSetUnitAbilityBuildOrderId = japi.DzSetUnitAbilityBuildOrderId

---技能 - 设置技能按钮位置
---设置单位 ${unit} 当前拥有的技能 ${id} 的按钮X轴 ${X} , Y轴 ${Y} 
---@type fun(Unit:unit,abil_code:integer,x:integer,y:integer):boolean
kkapi.DzSetUnitAbilityButtonPos = japi.DzSetUnitAbilityButtonPos

---技能 - 设置技能魔法施放点(前摇)
---设置单位 ${unit} 当前拥有的技能 ${id} 的魔法施放点(前摇) ${cast_time} 
---@type fun(u:unit,abil_id:integer,value:number):boolean
kkapi.DzSetUnitAbilityCastPoint = japi.DzSetUnitAbilityCastPoint

---技能 - 设置技能魔法施法时间
---设置单位 ${unit} 当前拥有的技能 ${id} 的魔法施法时间 ${cast_time} 
---@type fun(u:unit,abil_id:integer,value:number):boolean
kkapi.DzSetUnitAbilityCastTime = japi.DzSetUnitAbilityCastTime

---技能 - 设置技能冷却时间
---设置单位 ${unit} 当前拥有的技能 ${id} 的当前冷却时间 ${cool} /最大冷却时间 ${max_cool} 
---@type fun(Unit:unit,abil_code:integer,cool:number,max_cool:number):boolean
kkapi.DzSetUnitAbilityCool = japi.DzSetUnitAbilityCool

---技能 - 设置技能魔法消耗
---设置单位 ${unit} 当前拥有的技能 ${id} 的魔法消耗 ${Cost} 
---@type fun(Unit:unit,abil_code:integer,value:integer):boolean
kkapi.DzSetUnitAbilityCost = japi.DzSetUnitAbilityCost

---技能 - 设置技能数据A
---设置单位 ${unit} 当前拥有的技能 ${id} 的数据A ${DataA} 
---@type fun(Unit:unit,abil_code:integer,value:number):boolean
kkapi.DzSetUnitAbilityDataA = japi.DzSetUnitAbilityDataA

---技能 - 设置技能数据B
---设置单位 ${unit} 当前拥有的技能 ${id} 的数据B ${DataB} 
---@type fun(Unit:unit,abil_code:integer,value:number):boolean
kkapi.DzSetUnitAbilityDataB = japi.DzSetUnitAbilityDataB

---技能 - 设置技能数据C
---设置单位 ${unit} 当前拥有的技能 ${id} 的数据C ${DataC} 
---@type fun(Unit:unit,abil_code:integer,value:number):boolean
kkapi.DzSetUnitAbilityDataC = japi.DzSetUnitAbilityDataC

---技能 - 设置技能数据D
---设置单位 ${unit} 当前拥有的技能 ${id} 的数据D ${DataD} 
---@type fun(Unit:unit,abil_code:integer,value:number):boolean
kkapi.DzSetUnitAbilityDataD = japi.DzSetUnitAbilityDataD

---技能 - 设置技能数据E
---设置单位 ${unit} 当前拥有的技能 ${id} 的数据E ${DataE} 
---@type fun(Unit:unit,abil_code:integer,value:number):boolean
kkapi.DzSetUnitAbilityDataE = japi.DzSetUnitAbilityDataE

---技能 - 设置技能数据F
---设置单位 ${unit} 当前拥有的技能 ${id} 的数据F ${DataF} 
---@type fun(Unit:unit,abil_code:integer,value:number):boolean
kkapi.DzSetUnitAbilityDataF = japi.DzSetUnitAbilityDataF

---技能 - 设置技能数据G
---设置单位 ${unit} 当前拥有的技能 ${id} 的数据G ${DataG} 
---@type fun(Unit:unit,abil_code:integer,value:number):boolean
kkapi.DzSetUnitAbilityDataG = japi.DzSetUnitAbilityDataG

---技能 - 设置技能数据H
---设置单位 ${unit} 当前拥有的技能 ${id} 的数据H ${DataH} 
---@type fun(Unit:unit,abil_code:integer,value:number):boolean
kkapi.DzSetUnitAbilityDataH = japi.DzSetUnitAbilityDataH

---技能 - 设置技能数据I
---设置单位 ${unit} 当前拥有的技能 ${id} 的数据I ${DataI} 
---@type fun(Unit:unit,abil_code:integer,value:number):boolean
kkapi.DzSetUnitAbilityDataI = japi.DzSetUnitAbilityDataI

---技能 - 设置技能禁用
---设置单位 ${unit} 当前拥有的技能 ${id} 禁用状态
---@type fun(u:unit,abil_id:integer):boolean
kkapi.DzSetUnitAbilityDisable = japi.DzSetUnitAbilityDisable

---技能 - 设置技能持续时间(普通)
---设置单位 ${unit} 当前拥有的技能 ${id} 的持续时间(普通) ${cast_time} 
---@type fun(u:unit,abil_id:integer,value:number):boolean
kkapi.DzSetUnitAbilityDuration = japi.DzSetUnitAbilityDuration

---技能 - 设置技能启用
---设置单位 ${unit} 当前拥有的技能 ${id} 的启用状态 
---@type fun(u:unit,abil_id:integer):boolean
kkapi.DzSetUnitAbilityEnable = japi.DzSetUnitAbilityEnable

---技能 - 工程升级 - 替换技能(要相同模板)
---工程升级替换技能 单位 ${u} 原有技能 ${old_id} 到目标技能 ${new_id} 更新英雄技能 ${flag}
---@type fun(whichUnit:unit,old_id:integer,new_id:integer,update_hero_ability:boolean):boolean
kkapi.DzSetUnitAbilityEngineeringUpgrade = japi.DzSetUnitAbilityEngineeringUpgrade

---技能 - 工程升级 - 取消替换技能
---工程升级取消替换技能 单位 ${u} 原有技能 ${old_id} 
---@type fun(whichUnit:unit,old_id:integer):boolean
kkapi.DzSetUnitAbilityEngineeringUpgradeCancel = japi.DzSetUnitAbilityEngineeringUpgradeCancel

---技能 - 设置技能持续时间(英雄)
---设置单位 ${unit} 当前拥有的技能 ${id} 的持续时间(英雄) ${cast_time} 
---@type fun(u:unit,abil_id:integer,value:number):boolean
kkapi.DzSetUnitAbilityHeroDuration = japi.DzSetUnitAbilityHeroDuration

---技能 - 设置技能快捷键
---设置单位 ${unit} 当前拥有的技能 ${id} 的按钮快捷键 ${Hotkey} 
---@type fun(Unit:unit,abil_code:integer,key:string):boolean
kkapi.DzSetUnitAbilityHotkey = japi.DzSetUnitAbilityHotkey

---技能 - 设置技能投射物弧度
---设置单位 ${unit} 当前拥有的技能 ${id} 的投射物弧度 ${missile_arc} 
---@type fun(u:unit,abil_id:integer,missile_arc:number):boolean
kkapi.DzSetUnitAbilityMissileArc = japi.DzSetUnitAbilityMissileArc

---技能 - 设置技能投射物模型
---设置单位 ${unit} 当前拥有的技能 ${id} 的投射物模型 ${missile_art} 
---@type fun(u:unit,abil_id:integer,missile_art:string):boolean
kkapi.DzSetUnitAbilityMissileArt = japi.DzSetUnitAbilityMissileArt

---技能 - 设置技能投射物数量 (弹幕攻击)
---设置单位 ${unit} 当前拥有的弹幕攻击技能 ${id} 的投射物数量 ${missile_count} 
---@type fun(u:unit,abil_id:integer,missile_count:integer):boolean
kkapi.DzSetUnitAbilityMissileCount = japi.DzSetUnitAbilityMissileCount

---技能 - 设置技能投射物伤害 (弹幕攻击)
---设置单位 ${unit} 当前拥有的弹幕攻击技能 ${id} 的投射物单目标伤害 ${damage} 多目标伤害限制 ${max_damage} 攻击类型 ${attacktype} 伤害类型 ${damagetype} 
---@type fun(u:unit,abil_id:integer,damage:number,max_damage:number,atktp:attacktype,dmgtp:damagetype):boolean
kkapi.DzSetUnitAbilityMissileDamage = japi.DzSetUnitAbilityMissileDamage

---技能 - 设置技能投射物允许自导
---设置单位 ${unit} 当前拥有的技能 ${id} 的投射物允许自导 ${missile_homing} 
---@type fun(u:unit,abil_id:integer,missile_homing:boolean):boolean
kkapi.DzSetUnitAbilityMissileHoming = japi.DzSetUnitAbilityMissileHoming

---技能 - 设置技能投射物速度
---设置单位 ${unit} 当前拥有的技能 ${id} 的投射物速度 ${missile_speed} 
---@type fun(u:unit,abil_id:integer,missile_speed:number):boolean
kkapi.DzSetUnitAbilityMissileSpeed = japi.DzSetUnitAbilityMissileSpeed

---技能 - 设置技能命令ID
---设置单位 ${unit} 当前拥有的技能 ${id} 的命令ID ${order_id} 
---@type fun(u:unit,abil_id:integer,order_id:integer):boolean
kkapi.DzSetUnitAbilityOrderId = japi.DzSetUnitAbilityOrderId

---技能 - 设置技能施法距离
---设置单位 ${unit} 当前拥有的技能 ${id} 的施法距离 ${range} 
---@type fun(Unit:unit,abil_code:integer,value:number):boolean
kkapi.DzSetUnitAbilityRange = japi.DzSetUnitAbilityRange

---技能 - 设置技能等级要求
---设置单位 ${unit} 当前拥有的技能 ${id} 的等级要求 ${ReqLevel} 
---@type fun(Unit:unit,abil_code:integer,value:integer):boolean
kkapi.DzSetUnitAbilityReqLevel = japi.DzSetUnitAbilityReqLevel

---技能 - 设置魔法书技能列表添加新技能
---设置单位 ${unit} 当前拥有的魔法书技能 ${id} 的技能列表 添加新技能 ${abil_id} 
---@type fun(u:unit,abil_id:integer,add_abil_id:integer):boolean
kkapi.DzSetUnitAbilitySpellBookAddAbility = japi.DzSetUnitAbilitySpellBookAddAbility

---技能 - 设置魔法书的技能列表
---设置单位 ${unit} 当前拥有的魔法书技能 ${id} 的技能列表 ${list} 是否保留cd ${save_cool} 
---@type fun(u:unit,abil_id:integer,abil_list:string,save_cooldown:boolean):boolean
kkapi.DzSetUnitAbilitySpellBookList = japi.DzSetUnitAbilitySpellBookList

---技能 - 设置魔法书技能列表移除指定技能
---设置单位 ${unit} 当前拥有的魔法书技能 ${id} 的技能列表 移除指定技能 ${abil_id} 
---@type fun(u:unit,abil_id:integer,remove_abil_id:integer):boolean
kkapi.DzSetUnitAbilitySpellBookRemoveAbility = japi.DzSetUnitAbilitySpellBookRemoveAbility

---技能 - 设置技能目标允许
---设置单位 ${unit} 当前拥有的技能 ${id} 的目标允许 ${Targs} 
---@type fun(Unit:unit,abil_code:integer,value:integer):boolean
kkapi.DzSetUnitAbilityTargs = japi.DzSetUnitAbilityTargs

---技能 - 设置技能科技条件达成
---设置单位 ${unit} 当前拥有的技能 ${id} 的科技条件是否 ${reach} 达成
---@type fun(u:unit,abil_id:integer,reach:boolean):boolean
kkapi.DzSetUnitAbilityTechReach = japi.DzSetUnitAbilityTechReach

---技能 - 设置技能科技条件文本
---设置单位 ${unit} 当前拥有的技能 ${id} 的科技条件的文本为 ${tip}
---@type fun(u:unit,abil_id:integer,tip:string):boolean
kkapi.DzSetUnitAbilityTechReachTip = japi.DzSetUnitAbilityTechReachTip

---技能 - 设置技能提示
---设置单位 ${unit} 当前拥有的技能 ${id} 的提示为 ${tip} 
---@type fun(u:unit,abil_id:integer,tip:string):boolean
kkapi.DzSetUnitAbilityTip = japi.DzSetUnitAbilityTip

---技能 - 设置技能提示扩展
---设置单位 ${unit} 当前拥有的技能 ${id} 的提示扩展为 ${ubertip} 
---@type fun(u:unit,abil_id:integer,ubertip:string):boolean
kkapi.DzSetUnitAbilityUberTip = japi.DzSetUnitAbilityUberTip

---技能 - 设置建造技能单位ID（象牙塔）
---设置单位 ${unit} 当前拥有的技能 ${id} 的单位id ${UnitId} 
---@type fun(Unit:unit,abil_code:integer,value:integer):boolean
kkapi.DzSetUnitAbilityUnitId = japi.DzSetUnitAbilityUnitId

---技能 - 设置刷新数据
---设置单位 ${unit} 当前拥有的技能 ${id} 数据刷新
---@type fun(u:unit,abil_id:integer):boolean
kkapi.DzSetUnitAbilityUpdate = japi.DzSetUnitAbilityUpdate

---单位 - 设置单位作为目标类型
---设置单位 ${单位} 作为目标类型 ${目标允许} 
---@type fun(u:unit,target_type:integer)
kkapi.DzSetUnitAsAttackTargetType = japi.DzSetUnitAsAttackTargetType

---单位 - 设置单位攻击1目标允许
---设置单位 ${单位} 攻击1目标类型 ${目标允许} 
---@type fun(u:unit,target_type:integer)
kkapi.DzSetUnitAttack1TargetType = japi.DzSetUnitAttack1TargetType

---单位 - 设置单位攻击2目标允许
---设置单位 ${单位} 攻击2目标类型 ${目标允许} 
---@type fun(u:unit,target_type:integer)
kkapi.DzSetUnitAttack2TargetType = japi.DzSetUnitAttack2TargetType

---单位 - 设置攻击最大目标数
---设置单位 ${unit} 的攻击 ${index} 最大目标数为 ${value}
---@type fun(whichUnit:unit,index:integer,target_count:integer):boolean
kkapi.DzSetUnitAttackTargetCount = japi.DzSetUnitAttackTargetCount

---单位 - 设置魔法施放回复(后摇)
---设置 ${单位} 的魔法施放回复(后摇)为 ${value}
---@type fun(whichUnit:unit,back_swing:number):boolean
kkapi.DzSetUnitBackSwing = japi.DzSetUnitBackSwing

---单位 - 设置魔法施放点(前摇)
---设置 ${单位} 的魔法施放点(前摇)为 ${value}
---@type fun(whichUnit:unit,cast_point:number):boolean
kkapi.DzSetUnitCastPoint = japi.DzSetUnitCastPoint

---单位 - 修改单位碰撞体积
---修改单位 ${单位} 的碰撞体积为 ${碰撞体积} 
---@type fun(Unit:unit,size:number)
kkapi.DzSetUnitCollisionSize = japi.DzSetUnitCollisionSize

---DzSetUnitDataCacheInteger
---@type fun(uid:integer,id:integer,index:integer,v:integer)
kkapi.DzSetUnitDataCacheInteger = japi.DzSetUnitDataCacheInteger

---设置单位描述
---设置 ${单位} 的描述： ${value} 
---@type fun(whichUnit:unit,value:string)
kkapi.DzSetUnitDescription = japi.DzSetUnitDescription

---单位 - 设置单位屏蔽控制命令(模拟失控)
---设置单位 ${单位} 屏蔽控制命令为 ${屏蔽状态} 
---@type fun(u:unit,is_disable:boolean)
kkapi.DzSetUnitDisableControlOrder = japi.DzSetUnitDisableControlOrder

---单位 - 设置单位屏蔽本地命令(模拟失控)
---设置单位 ${单位} 屏蔽本地命令为 ${屏蔽状态} 
---@type fun(u:unit,is_disable:boolean)
kkapi.DzSetUnitDisableLocalOrder = japi.DzSetUnitDisableLocalOrder

---单位 - 设置单位是否忽略点击
---设置单位 ${单位} 的点击球是否忽略 ${忽略} 
---@type fun(Unit:unit,ignore:boolean)
kkapi.DzSetUnitHitIgnore = japi.DzSetUnitHitIgnore

---单位 - 设置每秒生命恢复
---设置 ${单位} 的每秒生命恢复为 ${value}
---@type fun(whichUnit:unit,regen:number):boolean
kkapi.DzSetUnitLifeRegen = japi.DzSetUnitLifeRegen

---单位 - 设置每秒魔法恢复
---设置 ${单位} 的每秒魔法恢复为 ${value}
---@type fun(whichUnit:unit,regen:number):boolean
kkapi.DzSetUnitManaRegen = japi.DzSetUnitManaRegen

---单位 - 设置最高移动速度
---设置 ${单位} 的最高移动速度为 ${value} 忽略变形术 ${flag}
---@type fun(whichUnit:unit,speed:number,ignore_polymorph:boolean):boolean
kkapi.DzSetUnitMaxSpeed = japi.DzSetUnitMaxSpeed

---单位 - 设置最低移动速度
---设置 ${单位} 的最低移动速度为 ${value} 忽略变形术 ${flag}
---@type fun(whichUnit:unit,speed:number,ignore_polymorph:boolean):boolean
kkapi.DzSetUnitMinSpeed = japi.DzSetUnitMinSpeed

---设置单位普攻弹道弧度
---设置 ${单位} 普攻弹道弧度：${arc} 
---@type fun(whichUnit:unit,arc:number)
kkapi.DzSetUnitMissileArc = japi.DzSetUnitMissileArc

---设置单位普攻弹道自导允许
---设置 ${单位} 普攻弹道自导：${enable} 
---@type fun(whichUnit:unit,enable:boolean)
kkapi.DzSetUnitMissileHoming = japi.DzSetUnitMissileHoming

---设置单位普攻弹道模型
---设置 ${单位} 普攻弹道模型：${modelFile} 
---@type fun(whichUnit:unit,modelFile:string)
kkapi.DzSetUnitMissileModel = japi.DzSetUnitMissileModel

---设置单位普攻弹道速度
---设置 ${单位} 普攻弹道速度：${seed} 
---@type fun(whichUnit:unit,speed:number)
kkapi.DzSetUnitMissileSpeed = japi.DzSetUnitMissileSpeed

---设置单位名字
---设置 ${单位} 名字：${name} 
---@type fun(whichUnit:unit,name:string)
kkapi.DzSetUnitName = japi.DzSetUnitName

---设置单位头像模型
---设置 ${单位} 头像模型：${modelFile} 
---@type fun(whichUnit:unit,modelFile:string)
kkapi.DzSetUnitPortrait = japi.DzSetUnitPortrait

---设置单位的鼠标指向UI和血条显示/隐藏
---设置 ${单位} 的鼠标指向UI和血条 ${显示}
---@type fun(whichUnit:unit,visible:boolean)
kkapi.DzSetUnitPreselectUIVisible = japi.DzSetUnitPreselectUIVisible

---设置英雄称谓
---设置 ${英雄} 称谓：${name} 
---@type fun(whichUnit:unit,name:string)
kkapi.DzSetUnitProperName = japi.DzSetUnitProperName

---单位 - 修改单位选择圈缩放
---修改单位 ${单位} 的选择圈缩放为 ${缩放} 
---@type fun(Unit:unit,scale:number)
kkapi.DzSetUnitSelectScale = japi.DzSetUnitSelectScale

---单位 - 设置XY坐标(不打断命令)
---设置单位 ${unit} 的坐标为 X: ${x} Y: ${y}
---@type fun(whichUnit:unit,x:number,y:number):boolean
kkapi.DzSetUnitXY = japi.DzSetUnitXY

---单位缩放
---设置 ${单位} 的缩放为 ${scale} 
---@type fun(whichUnit:widget,scale:number)
kkapi.DzSetWidgetSpriteScale = japi.DzSetWidgetSpriteScale

---DzSetWidgetTexture
---@type fun(Handle:handle,TexturePath:string,ReplaceId:integer)
kkapi.DzSetWidgetTexture = japi.DzSetWidgetTexture

---显示游戏提示信息
---设置 ${消息界面} 显示 ${消息} 颜色：${颜色}，持续 ${时间} 秒，${是/否}永久显示
---@type fun(whichframe:integer,text:string,color:integer,duration:number,permanent:boolean)
kkapi.DzSimpleMessageFrameAddMessage = japi.DzSimpleMessageFrameAddMessage

---清理游戏提示信息
---清理 ${消息界面} 的游戏提示信息
---@type fun(whichframe:integer)
kkapi.DzSimpleMessageFrameClear = japi.DzSimpleMessageFrameClear

---物品栏 - 设置物品栏格子数量
---设置物品栏格子数量为 ${maxSize}
---@type fun(maxSize:integer):boolean
kkapi.DzStartManageInventory = japi.DzStartManageInventory

---检查字符串是否包含指定的子字符串 [NEW]
---检测 ${targetStr} 是否包含 ${searchStr} 字符串，判定规则：${caseSensitive} 区分大小写
---@type fun(s:string,whichString:string,caseSensitive:boolean):boolean
kkapi.DzStringContains = japi.DzStringContains

---字符串中查找子字符串并返回其位置 [NEW]
---检测 ${targetStr} 包含 ${searchStr} 的位置，从第 ${caseSensitive} 位开始，判定规则：${caseSensitive} 区分大小写
---@type fun(s:string,whichString:string,off:integer,caseSensitive:boolean):integer
kkapi.DzStringFind = japi.DzStringFind

---检查字符串第一个不包含指定字符串里任意字符的位置 [NEW]
---检测 ${targetStr} 第一个不包含 ${searchStr} 里任意字符的位置，从第 ${caseSensitive} 位开始，判定规则：${caseSensitive} 区分大小写
---@type fun(s:string,whichString:string,off:integer,caseSensitive:boolean):integer
kkapi.DzStringFindFirstNotOf = japi.DzStringFindFirstNotOf

---检测字符串里第一个包含指定字符串里任意字符的位置 [NEW]
---检测 ${targetStr} 第一个包含 ${searchStr} 里任意字符的位置，从第 ${caseSensitive} 位开始，判定规则：${caseSensitive} 区分大小写
---@type fun(s:string,whichString:string,off:integer,caseSensitive:boolean):integer
kkapi.DzStringFindFirstOf = japi.DzStringFindFirstOf

---从后往前查找字符串中不包含指定字符串任意字符的所在位置 [NEW]
---从后往前检测 ${targetStr} 不包含指定字符串 ${searchStr} 任意字符的位置，从第 ${caseSensitive} 位开始，判定规则：${caseSensitive} 区分大小写
---@type fun(s:string,whichString:string,off:integer,caseSensitive:boolean):integer
kkapi.DzStringFindLastNotOf = japi.DzStringFindLastNotOf

---从后往前查找字符串中包含指定字符串任意字符的所在位置 [NEW]
---从后往前检测 ${targetStr} 包含指定字符串 ${searchStr} 任意字符的位置，从第 ${caseSensitive} 位开始，判定规则：${caseSensitive} 区分大小写
---@type fun(s:string,whichString:string,off:integer,caseSensitive:boolean):integer
kkapi.DzStringFindLastOf = japi.DzStringFindLastOf

---插入字符串 [NEW]
---在 ${targetStr} 的位置 ${whichPosition} 插入 ${newStr} 
---@type fun(s:string,whichPosition:integer,whichString:string):string
kkapi.DzStringInsert = japi.DzStringInsert

---字符串全局替换 [NEW]
---将字符串 ${targetStr} 中所有 ${oldStr} 替换为 ${newStr}，${caseSensitive} 区分大小写
---@type fun(s:string,whichString:string,replaceWith:string,caseSensitive:boolean):string
kkapi.DzStringReplace = japi.DzStringReplace

---反转字符串 [NEW]
---反转 ${targetStr}
---@type fun(s:string):string
kkapi.DzStringReverse = japi.DzStringReverse

---删除字符串两边的空格 [NEW]
---删除 ${targetStr} 两边的空格
---@type fun(s:string):string
kkapi.DzStringTrim = japi.DzStringTrim

---删除字符串左边的空格 [NEW]
---删除 ${targetStr} 左边的空格
---@type fun(s:string):string
kkapi.DzStringTrimLeft = japi.DzStringTrimLeft

---删除字符串右边的空格 [NEW]
---删除 ${targetStr} 右边的空格
---@type fun(s:string):string
kkapi.DzStringTrimRight = japi.DzStringTrimRight

---获取当前漂浮文字的字体 [NEW]
---漂浮文字的字体
---@type fun():string
kkapi.DzTextTagGetFont = japi.DzTextTagGetFont

---获取漂浮文字的阴影颜色 [NEW]
---获取 ${漂浮文字} 的阴影颜色
---@type fun(t:texttag):integer
kkapi.DzTextTagGetShadowColor = japi.DzTextTagGetShadowColor

---设置漂浮文字字体 [NEW]
---设置漂浮文字字体：${font}
---@type fun(fileName:string)
kkapi.DzTextTagSetFont = japi.DzTextTagSetFont

---设置漂浮文字阴影颜色 [NEW]
---设置 ${漂浮文字} 阴影颜色：${color}
---@type fun(t:texttag,color:integer)
kkapi.DzTextTagSetShadowColor = japi.DzTextTagSetShadowColor

---设置漂浮文字透明度 [NEW]
---设置 ${漂浮文字} 透明度：${alpha}
---@type fun(t:texttag,alpha:integer)
kkapi.DzTextTagSetStartAlpha = japi.DzTextTagSetStartAlpha

---界面 - 获取计时器对话框Frame
---获取计时器对话框 ${计时器对话框} 的Frame
---@type fun(whichTimerDialog:timerdialog):integer
kkapi.DzTimerDialogGetFrame = japi.DzTimerDialogGetFrame

---设置FPS显示/隐藏
---设置 FPS ${显示/隐藏}
---@type fun(show:boolean)
kkapi.DzToggleFPS = japi.DzToggleFPS

---玩家单位事件 - 移动物品栏里的物品
---${whichPlayer} 的单位移动物品栏里的物品
---@type fun(whichTrigger:trigger,whichPlayer:player):event
kkapi.DzTriggerRegisterPlayerUnitSwapItemSlotEvent = japi.DzTriggerRegisterPlayerUnitSwapItemSlotEvent

---解除绑定特效
---解除绑定的特效 ${特效}
---@type fun(whichEffect:effect)
kkapi.DzUnbindEffect = japi.DzUnbindEffect

---Buff - 添加 Buff
---为 ${target} 添加 Buff：来源 ${source} 类型 ${typeId} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 数据 ${data1} ${data2} ${data3} ${data4} ${data5} ${data6} ${data7} ${data8} ${data9} ${data10} ${data11}
---@type fun(target:unit,source:unit,typeId:integer,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number,data4:number,data5:number,data6:number,data7:number,data8:number,data9:number,data10:number,data11:number):boolean
kkapi.DzUnitAddBuff = japi.DzUnitAddBuff

---Buff - 添加反魔法外壳 (额外的) Bam2
---为单位 ${target} 添加 Bam2(反魔法外壳 (额外的)) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 护盾生命 ${shield}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number):boolean
kkapi.DzUnitAddBuffBam2 = japi.DzUnitAddBuffBam2

---Buff - 添加反魔法外壳 Bams
---为单位 ${target} 添加 Bams(反魔法外壳) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBams = japi.DzUnitAddBuffBams

---Buff - 添加嗜血术 Bblo
---为单位 ${target} 添加 Bblo(嗜血术) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 移速增加(%) ${movespeed} 攻速增加(%) ${attackspeed} 模型放大比例(%) ${modelscale}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number):boolean
kkapi.DzUnitAddBuffBblo = japi.DzUnitAddBuffBblo

---Buff - 添加狂战士 Bbsk
---为单位 ${target} 添加 Bbsk(狂战士) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 移速增加(倍数) ${movespeed} 攻速增加(倍数) ${attackspeed} 所受伤害增加(倍数) ${damagetaken}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number):boolean
kkapi.DzUnitAddBuffBbsk = japi.DzUnitAddBuffBbsk

---Buff - 添加霜冻闪电 BCbf
---为单位 ${target} 添加 BCbf(霜冻闪电) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 每秒伤害 ${DPS}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number):boolean
kkapi.DzUnitAddBuffBCbf = japi.DzUnitAddBuffBCbf

---Buff - 添加乌云技能 Bclf
---为单位 ${target} 添加 Bclf(乌云技能) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 移速增加(倍数) ${movespeed} 攻速增加(倍数) ${attackspeed} 禁止类型(整数) ${disabletype} 失误概率(倍数) ${misschance}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:integer,data4:number):boolean
kkapi.DzUnitAddBuffBclf = japi.DzUnitAddBuffBclf

---Buff - 添加控制魔法 Bcmg
---为单位 ${target} 添加 Bcmg(控制魔法) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBcmg = japi.DzUnitAddBuffBcmg

---Buff - 添加诅咒 Bcrs
---为 ${target} 添加诅咒 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 丢失概率 ${missChance} %
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,missChance:number):boolean
kkapi.DzUnitAddBuffBcrsV2 = japi.DzUnitAddBuffBcrsV2

---Buff - 添加雷霆一击 BCtc
---为单位 ${target} 添加 BCtc(雷霆一击) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 移速增加(倍数) ${movespeed} 攻速增加(倍数) ${attackspeed}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number):boolean
kkapi.DzUnitAddBuffBCtc = japi.DzUnitAddBuffBCtc

---Buff - 添加守护卷轴 Bdef
---为 ${target} 添加守护卷轴 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 护甲 ${armor}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,armor:number):boolean
kkapi.DzUnitAddBuffBdef = japi.DzUnitAddBuffBdef

---Buff - 添加被探测到 Bdet
---为 ${target} 添加被探测到 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 探测玩家 ${detectPlayer} 探测类型 ${detectType}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,detectPlayer:player,detectType:integer):boolean
kkapi.DzUnitAddBuffBdet = japi.DzUnitAddBuffBdet

---Buff - 添加吞噬 Bdig
---为 ${target} 添加吞噬 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 每秒伤害 ${dps}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,dps:number):boolean
kkapi.DzUnitAddBuffBdig = japi.DzUnitAddBuffBdig

---Buff - 添加吃树 Beat
---为 ${target} 添加吃树 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 生命恢复 ${health} % 魔法恢复 ${mana} %
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,health:number,mana:number):boolean
kkapi.DzUnitAddBuffBeat = japi.DzUnitAddBuffBeat

---Buff - 添加纠缠根须 BEer
---为 ${target} 添加纠缠根须 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 每秒伤害 ${dps}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,dps:number):boolean
kkapi.DzUnitAddBuffBEer = japi.DzUnitAddBuffBEer

---Buff - 添加自然之力 BEfn
---为 ${target} 添加自然之力 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBEfn = japi.DzUnitAddBuffBEfn

---Buff - 添加献祭(施法者) BEia
---为 ${target} 添加献祭(施法者) Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 伤害 ${damage}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,damage:number):boolean
kkapi.DzUnitAddBuffBEia = japi.DzUnitAddBuffBEia

---Buff - 添加献祭 BEim
---为 ${target} 添加献祭 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 魔法消耗 ${manaCost} 间隔 ${interval} 范围 ${area} 伤害 ${damage} 目标允许 ${targetFlags} 所有者 ${owner}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,manaCost:number,interval:number,area:number,damage:number,targetFlags:integer,owner:player):boolean
kkapi.DzUnitAddBuffBEim = japi.DzUnitAddBuffBEim

---Buff - 添加诱捕 (空中的) Bena
---为 ${target} 添加诱捕 (空中的) Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 所有者 ${owner} 下落时间 ${fallTime} 高度 ${height} 近战范围 ${meleeRange}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,owner:player,fallTime:number,height:number,meleeRange:number):boolean
kkapi.DzUnitAddBuffBena = japi.DzUnitAddBuffBena

---Buff - 添加诱捕 (地面的) Beng
---为 ${target} 添加诱捕 (地面的) Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 所有者 ${owner} 下落时间 ${fallTime} 高度 ${height} 近战范围 ${meleeRange}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,owner:player,fallTime:number,height:number,meleeRange:number):boolean
kkapi.DzUnitAddBuffBeng = japi.DzUnitAddBuffBeng

---Buff - 添加岗哨守卫 Beye
---为 ${target} 添加岗哨守卫 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBeye = japi.DzUnitAddBuffBeye

---Buff - 添加精灵之火 Bfae
---为 ${target} 添加精灵之火 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 所有者 ${owner} 护甲降低 ${armorReduce}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,owner:player,armorReduce:number):boolean
kkapi.DzUnitAddBuffBfae = japi.DzUnitAddBuffBfae

---Buff - 添加召唤出来的物品 BFig
---为 ${target} 添加召唤出来的物品 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBFig = japi.DzUnitAddBuffBFig

---Buff - 添加冰冻 Bfre
---为 ${target} 添加冰冻 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 镜像 ${mirrorImage}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,mirrorImage:integer):boolean
kkapi.DzUnitAddBuffBfre = japi.DzUnitAddBuffBfre

---Buff - 添加被减速的 Bfro
---为 ${target} 添加被减速的 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 移速 ${moveSpeed} % 攻速 ${attackSpeed} %
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,moveSpeed:number,attackSpeed:number):boolean
kkapi.DzUnitAddBuffBfro = japi.DzUnitAddBuffBfro

---Buff - 添加冰冻喷吐 Bfrz
---为单位 ${target} 添加 Bfrz(冰冻喷吐) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBfrz = japi.DzUnitAddBuffBfrz

---Buff - 添加狂热 Bfzy
---为单位 ${target} 添加 Bfzy(狂热) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 移速增加(倍数) ${movespeed} 攻速增加(倍数) ${attackspeed} 模型放大比例(倍数) ${modelscale}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number):boolean
kkapi.DzUnitAddBuffBfzy = japi.DzUnitAddBuffBfzy

---Buff - 添加拔树 Bgra
---为 ${target} 添加拔树 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 攻击次数 ${attackCount} 禁用武器 ${disableWeapon} 启用武器 ${enableWeapon} 树木 ${treeId}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,attackCount:integer,disableWeapon:integer,enableWeapon:integer,treeId:integer):boolean
kkapi.DzUnitAddBuffBgra = japi.DzUnitAddBuffBgra

---Buff - 添加驱散 BHbn
---为单位 ${target} 添加 BHbn(驱散) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 移速增加(倍速) ${movespeed} 攻速增加(倍数) ${attackspeed}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number):boolean
kkapi.DzUnitAddBuffBHbn = japi.DzUnitAddBuffBHbn

---Buff - 添加神圣护甲 BHds
---为 ${target} 添加神圣护甲 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBHds = japi.DzUnitAddBuffBHds

---Buff - 添加医疗 Bhea
---为 ${target} 添加医疗 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBhea = japi.DzUnitAddBuffBhea

---Buff - 添加烈焰风暴 BHfa
---为 ${target} 添加烈焰风暴 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 伤害 ${damage}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,damage:number):boolean
kkapi.DzUnitAddBuffBHfa = japi.DzUnitAddBuffBHfa

---Buff - 添加雷霆一击 BHtc
---为单位 ${target} 添加 BHtc(雷霆一击) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 移速增加(倍数) ${movespeed} 攻速增加(倍数) ${attackspeed}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number):boolean
kkapi.DzUnitAddBuffBHtc = japi.DzUnitAddBuffBHtc

---Buff - 添加治疗守卫 Bhwd
---为 ${target} 添加治疗守卫 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBhwd = japi.DzUnitAddBuffBhwd

---Buff - 添加水元素 BHwe
---为 ${target} 添加水元素 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBHwe = japi.DzUnitAddBuffBHwe

---Buff - 添加腐蚀 BIcb
---为 ${target} 添加腐蚀 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 护甲降低 ${armorReduce}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,armorReduce:number):boolean
kkapi.DzUnitAddBuffBIcb = japi.DzUnitAddBuffBIcb

---Buff - 添加火焰风衣 BIcf
---为 ${target} 添加火焰风衣 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 魔法消耗 ${manaCost} 间隔 ${interval} 范围 ${area} 伤害 ${damage} 目标允许 ${targetFlags} 所有者 ${owner}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,manaCost:number,interval:number,area:number,damage:number,targetFlags:integer,owner:player):boolean
kkapi.DzUnitAddBuffBIcf = japi.DzUnitAddBuffBIcf

---Buff - 添加幻象物品 BIil
---为单位 ${target} 添加 BIil(幻象物品) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 施加伤害(倍数) ${damagedeal} 所受伤害(倍数) ${damagetaken}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number):boolean
kkapi.DzUnitAddBuffBIil = japi.DzUnitAddBuffBIil

---Buff - 添加怪兽诱捕守卫 BImo
---为单位 ${target} 添加 BImo(怪兽诱捕守卫) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 影响区域 ${AOE} 激活延迟 ${delay} 引诱间隔 ${interval}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number):boolean
kkapi.DzUnitAddBuffBImo = japi.DzUnitAddBuffBImo

---Buff - 添加心灵之火 Binf
---为单位 ${target} 添加 Binf(心灵之火) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 攻击增加(%) ${attackincrease} 防御增加 ${armor} 生命恢复速度 ${healthregen} 魔法恢复速度 ${manaregen}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number,data4:number):boolean
kkapi.DzUnitAddBuffBinf = japi.DzUnitAddBuffBinf

---Buff - 添加隐形术 Binv
---为单位 ${target} 添加 Binv(隐形术) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 渐隐时间${fadeduration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number):boolean
kkapi.DzUnitAddBuffBinv = japi.DzUnitAddBuffBinv

---Buff - 添加吸血药水 BIpv
---为 ${target} 添加吸血药水 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 生命偷取值 ${lifeSteal} 伤害奖励 ${damageBonus}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,lifeSteal:number,damageBonus:number):boolean
kkapi.DzUnitAddBuffBIpv = japi.DzUnitAddBuffBIpv

---Buff - 添加再生 BIrb
---为 ${target} 添加再生 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBIrb = japi.DzUnitAddBuffBIrb

---Buff - 添加生命恢复 BIrg
---为 ${target} 添加生命恢复 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 生命 ${health} 魔法 ${mana} 驱散 ${dispel}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,health:number,mana:number,dispel:integer):boolean
kkapi.DzUnitAddBuffBIrg = japi.DzUnitAddBuffBIrg

---Buff - 添加再生物品 BIrl
---为 ${target} 添加再生物品 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 生命 ${health} 驱散 ${dispel}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,health:number,dispel:integer):boolean
kkapi.DzUnitAddBuffBIrl = japi.DzUnitAddBuffBIrl

---Buff - 添加净化药水 BIrm
---为 ${target} 添加净化药水 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 魔法 ${mana} 被攻击时驱散 ${dispel}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,mana:number,dispel:integer):boolean
kkapi.DzUnitAddBuffBIrm = japi.DzUnitAddBuffBIrm

---Buff - 添加液体炸弹 Bliq
---为单位 ${target} 添加 Bliq(液体炸弹) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 每秒伤害 ${DPS} 移速减少(倍数) ${movespeedreduce} 攻速减少(倍数) ${attackspeedreduce} 允许修理 ${allowrepair}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number,data4:integer):boolean
kkapi.DzUnitAddBuffBliq = japi.DzUnitAddBuffBliq

---Buff - 添加闪电护盾 Blsh
---为单位 ${target} 添加 Blsh(闪电护盾) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 伤害间隔 ${interval} 影响范围 ${AOE} 伤害 ${damage}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number):boolean
kkapi.DzUnitAddBuffBlsh = japi.DzUnitAddBuffBlsh

---Buff - 添加闪电护盾 Blsh
---为单位 ${target} 添加 Blsh(闪电护盾) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 伤害间隔 ${interval} 影响范围 ${AOE} 伤害 ${damage} 目标允许 ${targetflags} 玩家 ${player}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number,data4:integer,owner:player):boolean
kkapi.DzUnitAddBuffBlshV2 = japi.DzUnitAddBuffBlshV2

---Buff - 添加机械类的小玩艺 Bmec
---为单位 ${target} 添加 Bmec(机械类的小玩艺) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBmec = japi.DzUnitAddBuffBmec

---Buff - 添加魔力之焰 Bmfl
---为单位 ${target} 添加 Bmfl(魔力之焰) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 影响范围 ${AOE} 每点魔法造成伤害(单位) ${damagepermana} 每点魔法造成伤害(英雄) ${herodamagepermana} 最大伤害(单位) ${maxdamage} 最大伤害(英雄) ${heromaxdamage} 施法距离 ${range} 魔法施法时间 ${cd} 仅溅射伤害有魔法单位 ${onlyunithavemana} 目标允许 ${targetflags} 魔法效果 ${buff}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number,data4:number,data5:number,data6:number,data7:number,data8:integer,data9:integer,data10:integer):boolean
kkapi.DzUnitAddBuffBmfl = japi.DzUnitAddBuffBmfl

---Buff - 添加酸性炸弹 BNab
---为单位 ${target} 添加 BNab(酸性炸弹) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 护甲减少 ${armorreduce} 伤害数值 ${damage} 伤害间隔 ${interval} 移速减少(倍数) ${movespeedreduce} 攻速减少(倍数) ${attackspeedreduce}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number,data4:number,data5:number):boolean
kkapi.DzUnitAddBuffBNab = japi.DzUnitAddBuffBNab

---Buff - 添加黑暗之箭 BNba
---为单位 ${target} 添加 BNba(黑暗之箭) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 玩家 ${player} 召唤单位类型 ${unitID} 召唤单位数量 ${count} 召唤单位持续时间 ${timelife} 魔法效果 ${buff}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,owner:player,data1:integer,data2:integer,data3:number,data4:integer):boolean
kkapi.DzUnitAddBuffBNba = japi.DzUnitAddBuffBNba

---Buff - 添加火焰呼吸 BNbf
---为单位 ${target} 添加 BNbf(火焰呼吸) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 每秒伤害 ${DPS}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number):boolean
kkapi.DzUnitAddBuffBNbf = japi.DzUnitAddBuffBNbf

---Buff - 添加人工地精 BNcg
---为单位 ${target} 添加 BNcg(人工地精) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 中心X ${x} 中心Y ${y} 约束范围 ${range}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number):boolean
kkapi.DzUnitAddBuffBNcg = japi.DzUnitAddBuffBNcg

---Buff - 添加醉酒云雾 BNdh
---为 ${target} 添加醉酒云雾 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 移速 ${moveSpeed} % 攻速 ${attackSpeed} % 禁用类型 ${disableType} 丢失概率 ${missChance} %
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,moveSpeed:number,attackSpeed:number,disableType:integer,missChance:number):boolean
kkapi.DzUnitAddBuffBNdh = japi.DzUnitAddBuffBNdh

---Buff - 添加魔鬼缠身 (奴) BNdi
---为 ${target} 添加魔鬼缠身 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBNdi = japi.DzUnitAddBuffBNdi

---Buff - 添加黑暗之奴 BNdm
---为单位 ${target} 添加 BNdm(黑暗之奴) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBNdm = japi.DzUnitAddBuffBNdm

---Buff - 添加魔鬼缠身 BNdo
---为 ${target} 添加魔鬼缠身 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 每秒伤害 ${dps} 所有者 ${owner} 单位类型 ${unitId} 数量 ${count} 生命周期 ${lifeTime} 召唤 Buff ${summonBuffId}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,dps:number,owner:player,unitId:integer,count:integer,lifeTime:number,summonBuffId:integer):boolean
kkapi.DzUnitAddBuffBNdo = japi.DzUnitAddBuffBNdo

---Buff - 添加口袋工厂 BNfy
---为单位 ${target} 添加 BNfy(口袋工厂) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 生产单位间隔 ${delay} 生产单位类型 ${unitID} 生产单位持续时间 ${timelife} 魔法效果 ${buff} 生产单位位移 ${offset} 约束范围 ${range}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:integer,data3:number,data4:integer,data5:number,data6:number):boolean
kkapi.DzUnitAddBuffBNfy = japi.DzUnitAddBuffBNfy

---Buff - 添加恐怖嚎叫 BNht
---为 ${target} 添加恐怖嚎叫 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 伤害增加 ${damageIncrease} % 护甲 ${armor} 生命恢复 ${healthRegen} 魔法恢复 ${manaRegen}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,damageIncrease:number,armor:number,healthRegen:number,manaRegen:number):boolean
kkapi.DzUnitAddBuffBNht = japi.DzUnitAddBuffBNht

---Buff - 添加地狱火 BNin
---为单位 ${target} 添加 BNin(地狱火) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 目标X ${x} 目标Y ${y}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number):boolean
kkapi.DzUnitAddBuffBNin = japi.DzUnitAddBuffBNin

---Buff - 添加炎魔 BNlm
---为 ${target} 添加炎魔 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 分裂数量 ${splitCount} 分裂延迟 ${splitDelay} 所需攻击 ${attackNeeded} 生命加成 ${healthBonus} 生命周期加成 ${lifeTimeBonus} 最大数量 ${maxCount} 剩余数量 ${remainingCount} 距离 ${distance}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,splitCount:integer,splitDelay:number,attackNeeded:integer,healthBonus:number,lifeTimeBonus:number,maxCount:integer,remainingCount:integer,distance:number):boolean
kkapi.DzUnitAddBuffBNlm = japi.DzUnitAddBuffBNlm

---Buff - 添加魔法护盾 BNms
---为单位 ${target} 添加 BNms(魔法护盾) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 每点魔法抵消的伤害值 ${damageabsorbpermana} 伤害吸收(%) ${absorbpercent}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number):boolean
kkapi.DzUnitAddBuffBNms = japi.DzUnitAddBuffBNms

---Buff - 添加寄生虫 BNpa
---为单位 ${target} 添加 BNpa(寄生虫) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 每秒伤害 ${DPS} 移速减少(%) ${movespeedreduce} 攻速减少(%) ${attackspeedreduce} 叠加类型 ${stacktype} 单位类型 ${unitID} 召唤单位数量 ${count} 召唤单位持续时间 ${timelife} 召唤单位所属玩家 ${player} 魔法效果 ${buff}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number,data4:integer,data5:integer,data6:integer,data7:number,owner:player,data8:integer):boolean
kkapi.DzUnitAddBuffBNpa = japi.DzUnitAddBuffBNpa

---Buff - 添加永久的献祭 BNpi
---为 ${target} 添加永久的献祭 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 魔法消耗 ${manaCost} 间隔 ${interval} 范围 ${area} 伤害 ${damage} 目标允许 ${targetFlags} 所有者 ${owner}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,manaCost:number,interval:number,area:number,damage:number,targetFlags:integer,owner:player):boolean
kkapi.DzUnitAddBuffBNpi = japi.DzUnitAddBuffBNpi

---Buff - 添加寄生虫 BNpm
---为单位 ${target} 添加 BNpm(寄生虫) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBNpm = japi.DzUnitAddBuffBNpm

---Buff - 添加火焰雨 BNrd
---为单位 ${target} 添加 BNrd(火焰雨) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 每秒伤害 ${DPS}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number):boolean
kkapi.DzUnitAddBuffBNrd = japi.DzUnitAddBuffBNrd

---Buff - 添加避难权杖 BNsa
---为单位 ${target} 添加 BNsa(避难权杖) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 回复延迟 ${delay} 每秒生命恢复 ${healthregenpersec} 魔法伤害参数 ${magicdamage}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number):boolean
kkapi.DzUnitAddBuffBNsa = japi.DzUnitAddBuffBNsa

---Buff - 添加熊 BNsg
---为单位 ${target} 添加 BNsg(熊) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBNsg = japi.DzUnitAddBuffBNsg

---Buff - 添加灵魂保存 BNsl
---为单位 ${target} 添加 BNsl(灵魂保存) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBNsl = japi.DzUnitAddBuffBNsl

---Buff - 添加灵魂燃烧 BNso
---为 ${target} 添加灵魂燃烧 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 伤害 ${damage} 间隔 ${interval} 移速降低 ${moveSpeedReduce} 倍 攻速降低 ${attackSpeedReduce} 倍 攻击降低 ${attackReduce} 倍
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,damage:number,interval:number,moveSpeedReduce:number,attackSpeedReduce:number,attackReduce:number):boolean
kkapi.DzUnitAddBuffBNso = japi.DzUnitAddBuffBNso

---Buff - 添加豪猪 BNsq
---为单位 ${target} 添加 BNsq(豪猪) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBNsq = japi.DzUnitAddBuffBNsq

---Buff - 添加战鹰 BNsw
---为单位 ${target} 添加 BNsw(战鹰) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBNsw = japi.DzUnitAddBuffBNsw

---Buff - 添加龙卷风 BNto
---为单位 ${target} 添加 BNto(龙卷风) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBNto = japi.DzUnitAddBuffBNto

---Buff - 添加水奴 BNwm
---为单位 ${target} 添加 BNwm(水奴) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBNwm = japi.DzUnitAddBuffBNwm

---Buff - 添加地震 BOeq
---为 ${target} 添加地震 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 移速 ${moveSpeed} % 攻速 ${attackSpeed} % 
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,moveSpeed:number,attackSpeed:number):boolean
kkapi.DzUnitAddBuffBOeq = japi.DzUnitAddBuffBOeq

---Buff - 添加妖术 BOhx
---为 ${target} 添加妖术 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 单位类型 ${unitId}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,unitId:integer):boolean
kkapi.DzUnitAddBuffBOhx = japi.DzUnitAddBuffBOhx

---Buff - 添加镜像 BOmi
---为单位 ${target} 添加 BOmi(镜像) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 施加伤害(倍数) ${damagedeal} 所受伤害(倍数) ${damagetaken}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number):boolean
kkapi.DzUnitAddBuffBOmi = japi.DzUnitAddBuffBOmi

---Buff - 添加巫毒(施法者) BOvc
---为单位 ${target} 添加 BOvc(巫毒(施法者)) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBOvc = japi.DzUnitAddBuffBOvc

---Buff - 添加巫毒 BOvd
---为单位 ${target} 添加 BOvd(巫毒) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBOvd = japi.DzUnitAddBuffBOvd

---Buff - 添加守卫 BOwd
---为单位 ${target} 添加 BOwd(守卫) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBOwd = japi.DzUnitAddBuffBOwd

---Buff - 添加疾步风 BOwk
---为单位 ${target} 添加 BOwk(疾步风) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 转变时间 ${fadeduration} 移速增加(倍数) ${movespeed} 额外攻击伤害 ${attackbonus} 启用额外攻击伤害 ${enableattackbonus}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number,data3:number,data4:integer):boolean
kkapi.DzUnitAddBuffBOwk = japi.DzUnitAddBuffBOwk

---Buff - 添加永久的献祭 Bpig
---为 ${target} 添加永久的献祭 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 魔法消耗 ${manaCost} 间隔 ${interval} 范围 ${area} 伤害 ${damage} 目标允许 ${targetFlags} 所有者 ${owner}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,manaCost:number,interval:number,area:number,damage:number,targetFlags:integer,owner:player):boolean
kkapi.DzUnitAddBuffBpig = japi.DzUnitAddBuffBpig

---Buff - 添加疾病云雾 Bplg
---为 ${target} 添加疾病云雾 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBplg = japi.DzUnitAddBuffBplg

---Buff - 添加变形术 Bply
---为单位 ${target} 添加 Bply(变形术) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 单位类型 ${unitID}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:integer):boolean
kkapi.DzUnitAddBuffBply = japi.DzUnitAddBuffBply

---Buff - 添加占据 (施法者) Bpoc
---为单位 ${target} 添加 Bpoc(占据 (施法者)) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBpoc = japi.DzUnitAddBuffBpoc

---Buff - 添加占据 Bpos
---为单位 ${target} 添加 Bpos(占据) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 目标无敌 ${invul} 目标魔法免疫 ${immue}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:integer,data2:integer):boolean
kkapi.DzUnitAddBuffBpos = japi.DzUnitAddBuffBpos

---Buff - 添加净化 Bprg
---为 ${target} 添加净化 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 移速更新次数 ${moveSpeedUpdateCount} 攻速更新次数 ${attackSpeedUpdateCount} 暂停持续 ${pauseDuration} 英雄暂停 ${heroPauseDuration}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,moveSpeedUpdateCount:number,attackSpeedUpdateCount:number,pauseDuration:number,heroPauseDuration:number):boolean
kkapi.DzUnitAddBuffBprg = japi.DzUnitAddBuffBprg

---Buff - 添加被击晕的 BPSE
---为 ${target} 添加被击晕的 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBPSE = japi.DzUnitAddBuffBPSE

---Buff - 添加变相移动 Bpsh
---为单位 ${target} 添加 Bpsh(变相移动) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBpsh = japi.DzUnitAddBuffBpsh

---Buff - 添加骷髅战士 Brai
---为 ${target} 添加骷髅战士 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBrai = japi.DzUnitAddBuffBrai

---Buff - 添加生命恢复 Brej
---为 ${target} 添加生命恢复 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 生命 ${health} 魔法 ${mana}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,health:number,mana:number):boolean
kkapi.DzUnitAddBuffBrej = japi.DzUnitAddBuffBrej

---Buff - 添加影子权杖 Bshs
---为 ${target} 添加影子权杖 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 所有者 ${owner}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,owner:player):boolean
kkapi.DzUnitAddBuffBshs = japi.DzUnitAddBuffBshs

---Buff - 添加定时的生命 BTLF
---为 ${target} 添加定时的生命 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBTLF = japi.DzUnitAddBuffBTLF

---Buff - 添加操纵死尸 BUan
---为 ${target} 添加操纵死尸 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 无敌 ${invulnerable}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,invulnerable:integer):boolean
kkapi.DzUnitAddBuffBUan = japi.DzUnitAddBuffBUan

---Buff - 添加腐尸甲虫 BUcb
---为 ${target} 添加腐尸甲虫 Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBUcb = japi.DzUnitAddBuffBUcb

---Buff - 添加霜冻护甲 BUfa
---为 ${target} 添加霜冻护甲 Buff ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 减益持续 ${debuffDuration} 护甲 ${armor}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number,debuffDuration:number,armor:number):boolean
kkapi.DzUnitAddBuffBUfa = japi.DzUnitAddBuffBUfa

---Buff - 添加邪恶狂热 Buhf
---为单位 ${target} 添加 Buhf(邪恶狂热) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 每秒伤害 ${DPS} 攻速增加(%) ${attackspeed}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number):boolean
kkapi.DzUnitAddBuffBuhf = japi.DzUnitAddBuffBuhf

---Buff - 添加穿刺 BUim
---为单位 ${target} 添加 BUim(穿刺) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 伤害 ${damage} 空中停留时间 ${airduration}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number):boolean
kkapi.DzUnitAddBuffBUim = japi.DzUnitAddBuffBUim

---Buff - 添加反召唤 Buns
---为单位 ${target} 添加 Buns(反召唤) 来源为 ${source} 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration} 回收资源率(%) ${recyclerate} 每秒伤害 ${DPS}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,data1:number,data2:number):boolean
kkapi.DzUnitAddBuffBuns = japi.DzUnitAddBuffBuns

---Buff - 添加无敌的 Bvul
---为单位 ${target} 添加 Bvul(无敌的) 显示为 ${buffID} 等级 ${level} 魔法盗取优先级 ${spell_steal_priority} 持续时间 ${duration}
---@type fun(target:unit,buffId:integer,level:integer,priority:integer,duration:number):boolean
kkapi.DzUnitAddBuffBvul = japi.DzUnitAddBuffBvul

---Buff - 添加蛛网 (空中的) Bwea
---为 ${target} 添加蛛网 (空中的) Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 所有者 ${owner} 下落时间 ${fallTime} 高度 ${height} 近战范围 ${meleeRange}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,owner:player,fallTime:number,height:number,meleeRange:number):boolean
kkapi.DzUnitAddBuffBwea = japi.DzUnitAddBuffBwea

---Buff - 添加蛛网 (地面的) Bweb
---为 ${target} 添加蛛网 (地面的) Buff：来源 ${source} 显示 ${buffId} 等级 ${level} 优先级 ${priority} 持续 ${duration} 所有者 ${owner} 下落时间 ${fallTime} 高度 ${height} 近战范围 ${meleeRange}
---@type fun(target:unit,source:unit,buffId:integer,level:integer,priority:integer,duration:number,owner:player,fallTime:number,height:number,meleeRange:number):boolean
kkapi.DzUnitAddBuffBweb = japi.DzUnitAddBuffBweb

---单位 - 是否可以被放置到坐标
---判断单位 ${单位} 是否可以放置到该坐标(${X轴}, ${Y轴})
---@type fun(obj:widget,x:number,y:number):boolean
kkapi.DzUnitCanPlaceAround = japi.DzUnitCanPlaceAround

---创建幻象单位 [NEW]
---为 ${player} 创建一个 ${unitId} 类型的幻象，在坐标(${x},${y}),面向角度：${face}
---@type fun(p:player,unitId:integer,x:number,y:number,face:number):unit
kkapi.DzUnitCreateIllusion = japi.DzUnitCreateIllusion

---为单位创建幻象 [NEW]
---为 ${unit} 创建一个幻象
---@type fun(u:unit):unit
kkapi.DzUnitCreateIllusionFromUnit = japi.DzUnitCreateIllusionFromUnit

---获取单位的指定技能
---查找 ${单位} 的指定技能 ${技能}
---@type fun(whichUnit:unit,abilcode:integer):ability
kkapi.DzUnitFindAbility = japi.DzUnitFindAbility

---技能 - 判断单位是否拥有技能 (包含模版技能)
---单位 ${单位} 是否拥有技能 ${技能id} 
---@type fun(Unit:unit,abil_code:integer):boolean
kkapi.DzUnitHasAbility = japi.DzUnitHasAbility

---清除单位命令队列 [NEW]
---清除单位 ${u} 命令，清理规则： ${b} 仅清理队列里的命令
---@type fun(u:unit,onlyQueued:boolean)
kkapi.DzUnitOrdersClear = japi.DzUnitOrdersClear

---获取单位的命令数量 [NEW]
---获取单位 ${u} 的命令数量
---@type fun(u:unit):integer
kkapi.DzUnitOrdersCount = japi.DzUnitOrdersCount

---执行单位的命令队列 [NEW]
---执行单位 ${u} 的命令队列
---@type fun(u:unit)
kkapi.DzUnitOrdersExec = japi.DzUnitOrdersExec

---强制停止单位当前命令 [NEW]
---强制停止单位 ${u} 的当前命令，${b} 清理队列里的命令
---@type fun(u:unit,clearQueue:boolean)
kkapi.DzUnitOrdersForceStop = japi.DzUnitOrdersForceStop

---反转单位命令队列 [NEW]
---反转 ${u} 命令队列
---@type fun(u:unit)
kkapi.DzUnitOrdersReverse = japi.DzUnitOrdersReverse

---设置单位实例的移动类型
---设置 ${单位} 实例的移动类型为 ${Value}
---@type fun(whichUnit:unit,moveType:string)
kkapi.DzUnitSetMoveType = japi.DzUnitSetMoveType

---DzUnitUIAddLevelArrayInteger
---@type fun(uid:integer,id:integer,lv:integer,v:integer)
kkapi.DzUnitUIAddLevelArrayInteger = japi.DzUnitUIAddLevelArrayInteger

---解锁BLP像素限制
---解锁BLP像素限制：${true}
---@type fun(enable:boolean)
kkapi.DzUnlockBlpSizeLimit = japi.DzUnlockBlpSizeLimit

---解锁JASS字节码限制 [NEW]
--- ${是/否} 解锁JASS字节码限制
---@type fun(enable:boolean)
kkapi.DzUnlockOpCodeLimit = japi.DzUnlockOpCodeLimit

---特效 - 更新坐标
---更新 ${特效} 的坐标
---@type fun(whichEffect:effect):boolean
kkapi.DzUpdateEffectSmartPosition = japi.DzUpdateEffectSmartPosition

---自定义指定单位的小地图图标
---设置指定 ${单位} 的小地图图标：${imagefile}
---@type fun(whichunit:unit,path:string)
kkapi.DzWidgetSetMinimapIcon = japi.DzWidgetSetMinimapIcon

---开启/关闭自定义指定单位的小地图图标
---设置 ${单位} ${On/Off} 自定义小地图图标
---@type fun(whichunit:unit,enable:boolean)
kkapi.DzWidgetSetMinimapIconEnable = japi.DzWidgetSetMinimapIconEnable

---硬件 - 设置游戏窗口位置
---设置游戏窗口位置 屏幕X轴 ${X轴} , 屏幕Y轴 ${Y轴} 
---@type fun(x:integer,y:integer)
kkapi.DzWindowSetPoint = japi.DzWindowSetPoint

---硬件 - 设置游戏窗口大小
---设置游戏窗口大小 屏幕宽度 ${width} , 高度 ${height} 
---@type fun(width:integer,height:integer)
kkapi.DzWindowSetSize = japi.DzWindowSetSize

---打印调试信息到平台日志 [NEW]
---打印 ${信息} 到平台日志
---@type fun(msg:string)
kkapi.DzWriteLog = japi.DzWriteLog

---关闭工作表 [NEW]
---关闭工作表：${docHandle}
---@type fun(docHandle:integer):boolean
kkapi.DzXlsxClose = japi.DzXlsxClose

---打开Excel文件 [NEW]
---打开Excel文件 ${filePath} 
---@type fun(filePath:string):integer
kkapi.DzXlsxOpen = japi.DzXlsxOpen

---工作表的值（布尔值） [NEW]
--- ${docHandle} 里 ${sheetName} 中单元格 (${row}, ${column}) 的布尔值
---@type fun(docHandle:integer,sheetName:string,row:integer,column:integer):boolean
kkapi.DzXlsxWorksheetGetCellBoolean = japi.DzXlsxWorksheetGetCellBoolean

---工作表的值（实数） [NEW]
---${docHandle} 里 ${sheetName} 中单元格 (${row}, ${column}) 的实数值
---@type fun(docHandle:integer,sheetName:string,row:integer,column:integer):number
kkapi.DzXlsxWorksheetGetCellFloat = japi.DzXlsxWorksheetGetCellFloat

---工作表的值（整数） [NEW]
---${docHandle} 里 ${sheetName} 中单元格 (${row}, ${column}) 的整数值
---@type fun(docHandle:integer,sheetName:string,row:integer,column:integer):integer
kkapi.DzXlsxWorksheetGetCellInteger = japi.DzXlsxWorksheetGetCellInteger

---工作表的值（字符串） [NEW]
---${docHandle} 里 ${sheetName} 中单元格 (${row}, ${column}) 的字符串值
---@type fun(docHandle:integer,sheetName:string,row:integer,column:integer):string
kkapi.DzXlsxWorksheetGetCellString = japi.DzXlsxWorksheetGetCellString

---单元格的数据类型 [NEW]
--- ${docHandle} 里 ${sheetName} 中单元格 (${row}, ${column}) 的数据类型
---@type fun(docHandle:integer,sheetName:string,row:integer,column:integer):integer
kkapi.DzXlsxWorksheetGetCellType = japi.DzXlsxWorksheetGetCellType

---工作表的总列数 [NEW]
--- ${docHandle} 里 ${sheetName} 的列数
---@type fun(docHandle:integer,sheetName:string):integer
kkapi.DzXlsxWorksheetGetColumnCount = japi.DzXlsxWorksheetGetColumnCount

---工作表的总行数 [NEW]
--- ${docHandle} 里 ${sheetName} 页的总行数
---@type fun(docHandle:integer,sheetName:string):integer
kkapi.DzXlsxWorksheetGetRowCount = japi.DzXlsxWorksheetGetRowCount

---EXSetUnitArrayString
---@type fun(uid:integer,id:integer,n:integer,name:string):boolean
kkapi.EXSetUnitArrayString = japi.EXSetUnitArrayString

---EXSetUnitInteger
---@type fun(uid:integer,id:integer,n:integer):boolean
kkapi.EXSetUnitInteger = japi.EXSetUnitInteger

---技能按钮 - 鼠标点击技能按钮
---点击技能按钮 ${技能按钮} , 按照鼠标 ${鼠标类型} 类型来点击
---@type fun(btn:integer,mouse_type:integer)
kkapi.KKCommandButtonClick = japi.KKCommandButtonClick

---技能按钮 - 获取按钮上的技能ID
---获取按钮 ${按钮} 上的技能ID
---@type fun(command_button:integer):integer
kkapi.KKCommandButtonGetAbilityId = japi.KKCommandButtonGetAbilityId

---技能按钮 - 获取按钮上的命令ID
---获取按钮 ${按钮} 上的命令ID
---@type fun(command_button:integer):integer
kkapi.KKCommandButtonGetOrderId = japi.KKCommandButtonGetOrderId

---界面 - 获取技能/物品按钮的冷却模型控件
---获取技能/物品按钮 ${command_button} 的冷却模型控件
---@type fun(cmd_btn:integer):integer
kkapi.KKCommandGetCooldownModel = japi.KKCommandGetCooldownModel

---界面 - 设置技能/物品按钮的冷却模型缩放大小
---设置技能/物品按钮 ${comand_button} 的冷却模型缩放大小 ${size} 
---@type fun(cmd_btn:integer,size:number)
kkapi.KKCommandSetCooldownModelSize = japi.KKCommandSetCooldownModelSize

---界面 - 设置技能/物品按钮的冷却模型缩放指定宽高比例
---设置技能/物品按钮 ${comand_button} 的冷却模型缩放宽比例 ${width_size} , 高比例 ${height_size} 
---@type fun(cmd_btn:integer,width:number,height:number)
kkapi.KKCommandSetCooldownModelSize2 = japi.KKCommandSetCooldownModelSize2

---技能按钮 - 目标指示器点击目标单位
---鼠标 ${鼠标类型} 类型点击目标 ${单位} 
---@type fun(mouse_type:integer,target:widget):boolean
kkapi.KKCommandTargetClick = japi.KKCommandTargetClick

---技能按钮 - 目标指示器点击地面坐标
---鼠标 ${鼠标类型} 类型点击坐标 x轴 ${X} , y轴 ${Y} , z轴 ${Z} 
---@type fun(mouse_type:integer,x:number,y:number,z:number):boolean
kkapi.KKCommandTerrainClick = japi.KKCommandTerrainClick

---技能 - 创建技能按钮控件
---创建技能按钮控件
---@type fun():integer
kkapi.KKCreateCommandButton = japi.KKCreateCommandButton

---技能按钮 - 删除技能按钮
---删除技能按钮 ${技能按钮} 
---@type fun(btn:integer)
kkapi.KKDestroyCommandButton = japi.KKDestroyCommandButton

---技能按钮 - 绑定单位技能
---技能按钮 ${技能按钮} 绑定单位 ${单位} 的技能 ${技能id} 
---@type fun(btn:integer,Unit:unit,abil_code:integer)
kkapi.KKSetCommandUnitAbility = japi.KKSetCommandUnitAbility

---界面 - 判断SimpleFrame类型控件是否显示
---判断SimpleFrame类型控件 ${SimpleFrame} 是否显示
---@type fun(simple_frame:integer):boolean
kkapi.KKSimpleFrameIsVisible = japi.KKSimpleFrameIsVisible

---哈希表 - 读取特效组
---从哈希表 ${哈希表} 主Key ${主Key} 子Key ${子Key} 读取特效组
---@type fun(table:hashtable,parentKey:integer,childKey:integer):dzeffectgroup
kkapi.LoadDzEffectGroupHandle = japi.LoadDzEffectGroupHandle

---哈希表 - 保存特效组
---保存特效组到哈希表 ${哈希表} 主Key ${主Key} 子Key ${子Key} 特效组 ${特效组}
---@type fun(table:hashtable,parentKey:integer,childKey:integer,g:dzeffectgroup):boolean
kkapi.SaveDzEffectGroupHandle = japi.SaveDzEffectGroupHandle

-- JASS function 辅助实现
kkapi.bj_lastCreatedDzEffectGroup = nil

function kkapi.DzSetHeroTypeProperName(uid, name) japi.EXSetUnitArrayString(uid, 61, 0, name); japi.EXSetUnitInteger(uid, 61, 1) end
function kkapi.DzSetUnitTypeName(uid, name) japi.EXSetUnitArrayString(uid, 10, 0, name); japi.EXSetUnitInteger(uid, 10, 1) end
function kkapi.DzIsUnitAttackType(u, index, attackType) return jass.ConvertAttackType(jass.R2I(jass.GetUnitState(u, jass.ConvertUnitState(16 + 19 * index)))) == attackType end
function kkapi.DzSetUnitAttackType(u, index, attackType) jass.SetUnitState(u, jass.ConvertUnitState(16 + 19 * index), jass.GetHandleId(attackType)) end
function kkapi.DzIsUnitDefenseType(u, defenseType) return jass.R2I(jass.GetUnitState(u, jass.ConvertUnitState(0x50))) == defenseType end
function kkapi.DzSetUnitDefenseType(u, defenseType) jass.SetUnitState(u, jass.ConvertUnitState(0x50), defenseType) end
function kkapi.KKWESetUnitDataCacheInteger(uid, id, v) kkapi.DzSetUnitDataCacheInteger(uid, id, 0, v) end
function kkapi.KKWEUnitUIAddUpgradesIds(uid, id, v) kkapi.DzUnitUIAddLevelArrayInteger(uid, 94, id, v) end
function kkapi.KKWEUnitUIAddBuildsIds(uid, id, v) kkapi.DzUnitUIAddLevelArrayInteger(uid, 100, id, v) end
function kkapi.KKWEUnitUIAddResearchesIds(uid, id, v) kkapi.DzUnitUIAddLevelArrayInteger(uid, 112, id, v) end
function kkapi.KKWEUnitUIAddTrainsIds(uid, id, v) kkapi.DzUnitUIAddLevelArrayInteger(uid, 106, id, v) end
function kkapi.KKWEUnitUIAddSellsUnitIds(uid, id, v) kkapi.DzUnitUIAddLevelArrayInteger(uid, 118, id, v) end
function kkapi.KKWEUnitUIAddSellsItemIds(uid, id, v) kkapi.DzUnitUIAddLevelArrayInteger(uid, 124, id, v) end
function kkapi.KKWEUnitUIAddMakesItemIds(uid, id, v) kkapi.DzUnitUIAddLevelArrayInteger(uid, 130, id, v) end
function kkapi.KKWEUnitUIAddRequiresUnitCode(uid, id, v) kkapi.DzUnitUIAddLevelArrayInteger(uid, 166, id, v) end
function kkapi.KKWEUnitUIAddRequiresTechcode(uid, id, v) kkapi.DzUnitUIAddLevelArrayInteger(uid, 166, id, v) end
function kkapi.KKWEUnitUIAddRequiresAmounts(uid, id, v) kkapi.DzUnitUIAddLevelArrayInteger(uid, 172, id, v) end
local timestampCache = {}
local function isLeapYear(y) return (y % 4 == 0 and y % 100 ~= 0) or y % 400 == 0 end
function kkapi.DzIsLeapYear(y) return isLeapYear(y) end
local function timestampDate(ts)
 ts = math.max(0, math.floor(ts or 0)) + 28800; local days = math.floor(ts / 86400); local sec = ts % 86400; local y = 1970
 while true do local n = isLeapYear(y) and 366 or 365; if days < n then break end; days = days - n; y = y + 1 end
 local md={31,isLeapYear(y) and 29 or 28,31,30,31,30,31,31,30,31,30,31}; local m=1; while days >= md[m] do days=days-md[m]; m=m+1 end
 local d=days+1; local h=math.floor(sec/3600); local mi=math.floor((sec%3600)/60); local s=sec%60; return y,m,d,string.format("%d-%d-%d %d:%d:%d",y,m,d,h,mi,s)
end
function kkapi.DzGetTimeDateFromTimestamp(ts) local y,m,d,v=timestampDate(ts); local k=math.max(0,math.floor(ts or 0)); timestampCache[k]={year=y,month=m,day=d,value=v}; return v end
function kkapi.KKAPIGetTimeDateFromTimestamp(ts) local k=math.max(0,math.floor(ts or 0)); if not timestampCache[k] then kkapi.DzGetTimeDateFromTimestamp(k) end; return timestampCache[k].value end
function kkapi.KKAPIGetTimestampYear(ts) local k=math.max(0,math.floor(ts or 0)); if not timestampCache[k] then kkapi.DzGetTimeDateFromTimestamp(k) end; return timestampCache[k].year end
function kkapi.KKAPIGetTimestampMonth(ts) local k=math.max(0,math.floor(ts or 0)); if not timestampCache[k] then kkapi.DzGetTimeDateFromTimestamp(k) end; return timestampCache[k].month end
function kkapi.KKAPIGetTimestampDay(ts) local k=math.max(0,math.floor(ts or 0)); if not timestampCache[k] then kkapi.DzGetTimeDateFromTimestamp(k) end; return timestampCache[k].day end
function kkapi.KKConvertInt2AbilId(i) return i end
function kkapi.KKConvertAbilId2Int(i) return i end
function kkapi.KKConvertInt2Color(i) return i end
function kkapi.KKConvertColor2Int(i) return i end
function kkapi.KKFrameBindItem(frame,u,wx,wy,wz,sx,sy,fog,item) return japi.DzFrameBindWidget(frame,u,wx,wy,wz,sx,sy,fog,item,false) end
function kkapi.KKUnitCanPlaceAroundLoc(obj,loc) return japi.DzUnitCanPlaceAround(obj,jass.GetLocationX(loc),jass.GetLocationY(loc)) end
function kkapi.kkUnitCanPlaceAroundItem(obj,x,y) return japi.DzUnitCanPlaceAround(obj,x,y) end
function kkapi.KKUnitCanPlaceAroundLocItem(obj,loc) return japi.DzUnitCanPlaceAround(obj,jass.GetLocationX(loc),jass.GetLocationY(loc)) end
function kkapi.KKPositionCanPlaceAroundLoc(loc,size,typ) return japi.DzPositionCanPlaceAround(jass.GetLocationX(loc),jass.GetLocationY(loc),size,typ) end
function kkapi.KKConvertStr2Targs(s) return japi.DzConvertStr2Targs(s) end
function kkapi.DzEffectGroupCreateBJ() kkapi.bj_lastCreatedDzEffectGroup=japi.DzEffectGroupCreate(); return kkapi.bj_lastCreatedDzEffectGroup end
function kkapi.DzEffectGroupCreateEnumRangeBJ(x,y,r) kkapi.bj_lastCreatedDzEffectGroup=japi.DzEffectGroupCreate(); japi.DzEffectGroupEnumRange(kkapi.bj_lastCreatedDzEffectGroup,x,y,r,false,false); return kkapi.bj_lastCreatedDzEffectGroup end
function kkapi.DzEffectGroupCreateEnumRectBJ(rect) kkapi.bj_lastCreatedDzEffectGroup=japi.DzEffectGroupCreate(); japi.DzEffectGroupEnumRect(kkapi.bj_lastCreatedDzEffectGroup,rect,false,false); return kkapi.bj_lastCreatedDzEffectGroup end
function kkapi.DzEffectGroupAddBJ(e,g,dup) return japi.DzEffectGroupAdd(g,e,dup) end
function kkapi.DzEffectGroupEnumRangeBJ(x,y,r,g,c,d) return japi.DzEffectGroupEnumRange(g,x,y,r,c,d) end
function kkapi.DzEffectGroupEnumRectBJ(rect,g,c,d) return japi.DzEffectGroupEnumRect(g,rect,c,d) end
function kkapi.DzRemoveEffectTimedBJ(t,e) return japi.DzRemoveEffectTimed(e,t) end
function kkapi.DzDieEffectTimedBJ(t,e) return japi.DzDieEffectTimed(e,t) end
function kkapi.DzGetEffectGroupIdBJ(g) return jass.GetHandleId(g) end

return kkapi
