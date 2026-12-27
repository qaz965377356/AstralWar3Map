---《碎渊高塔 / Astral Spire》核心数值与平衡曲线配置（AS8 唯一事实源）
---全部数值均为纯数据与纯计算函数，无任何引擎副作用。
local Balance = {}

---属性硬上限（防无尽层溢出或永动机）
Balance.attrCaps = {
    crit = 80,           -- 物理暴击率上限 (%)
    spellCrit = 80,      -- 法术暴击率上限 (%)
    cdr = 50,            -- 冷却缩减上限 (%)
    leech = 25,          -- 全能吸血上限 (%)
    dmgReduce = 65,      -- 伤害减免上限 (%)
    magRes = 75,         -- 魔法抗性上限 (%)
    aspd = 400,          -- 攻击速度上限 (%)
    atkIntervalReduce = 1.00, -- 基础攻击间隔缩减上限 (秒)
}

---伤害乘区基准常量
Balance.combat = {
    autoMult = 1.30, autoEliteMult = 1.55,
    thirdHitMult = 1.65, thirdHitMana = 8,
    primaryDivisor = 65.0,     -- 主属性伤害缩放除数: 1 + primary / 65
    baseCritMult = 1.65,       -- 基础暴击倍率
    armorK = 0.06,             -- War3 护甲减伤系数
    minArmorMit = 0.22,        -- 最高护甲封顶减伤（不免疫）
    maxNegArmorMult = 1.30,    -- 负甲最高增伤 30%
    useCustomResist = true,    -- 启用物抗直减 + 魔抗百分比双抗机制
    minPhysicalDamage = 1,     -- 物理抗性直减后保底伤害
    minAtkInterval = 0.25,     -- 实时基础攻击间隔下限 (秒)
    maxAtkInterval = 3.00,     -- 实时基础攻击间隔上限 (秒)
    clearRoomHealPct = 0.25,   -- 清房回复最大生命比例
    clearRoomManaPct = 0.40,   -- 清房回复最大法力比例
    clearRoomRCdrPct = 0.60,   -- 清房缩短 R 冷却比例
}

---全英雄通用空间闪步配置（F 键 / 快捷按钮，固定冷却防无脑连闪）
Balance.dash = {
    cd = 5.0,
    minCd = 2.5,
    distance = 340,
    shieldPct = 0.12,
    shieldDur = 0.75,
    speedBurst = 45,
}

---联机协作与互救墓碑配置
Balance.coop = {
    rescueRadius = 240,
    rescueDuration = 2.5,
    maxRescuesPerRoom = 2,
}

---渐进技能解锁与等级体系（AS4：严禁开局解锁全技能）
Balance.skillProgression = {
    maxHeroLevel = 15,
    unlockLevels = {
        q = 1,
        w = 2,
        e = 4,
        d = 4, -- 赤龙骑士化龙形态随 4 级解锁
        r = 6,
    },
    maxSkillLevels = {
        q = 5,
        w = 5,
        e = 5,
        r = 3,
        d = 1,
    },
    ---Q/W/E 各级倍率（Lv.3 / Lv.5 附带质变突破）
    basicMultipliers = { 1.00, 1.24, 1.52, 1.82, 2.20 },
    ---R 终极技能各级倍率（Lv.2 / Lv.3 附带质变突破）
    ultMultipliers = { 1.00, 1.45, 2.00 },
    ---升级所需累计经验（确保 1F=1级, 2F=2级, 4F=4级, 5F Boss=6级, 10F Boss=11级, 15F Boss=15级）
    expToNext = {
        100, 120, 145, 175, 210,
        250, 295, 345, 400, 460,
        525, 595, 670, 750, 0,
    },
    ---每层房间通关经验产出
    roomExpBase = function(floor, roomKind)
        local exp = 95 + floor * 38
        if roomKind == "boss" then
            return math.floor(exp * 1.65)
        elseif roomKind == "miniboss" then
            return math.floor(exp * 1.45)
        elseif roomKind == "elite" then
            return math.floor(exp * 1.32)
        elseif roomKind == "gauntlet" then
            return math.floor(exp * 1.30)
        elseif roomKind == "survival" then
            return math.floor(exp * 1.25)
        elseif roomKind == "elemental" then
            return math.floor(exp * 1.18)
        end
        return math.floor(exp)
    end,
}

---八位英雄与同目标连招
-- 贴边闪避只奖一次反击，保留大幅跑开的安全选项。
Balance.graze = {
    key = "spire_graze", outer = 1.45, seconds = 6, search = 420,
    slots = {q=true,w=true,e=true,r=true},
    base = 22, perLevel = 3, attackRatio = .58, minimum = 45, maximum = 210,
}

Balance.statusEffects = {
    caps = {total=8, perKey=4},
    visuals = {
        spire_graze = {
            name="掠星", kind="buff", icon=[[common\icons\BTNCommonSunAmulet.blp]],
            model=[[starcourt\vfx\HeldStar.mdx]], point="overhead",
            tip="6 秒内施放 Q/W/E/R，反击落点 420 码内最近的敌人。没有目标时保留。最多一颗。",
        },
        boss_frost_share_boon = {
            name="共鸣冰晶", kind="buff", icon=[[common\icons\BTNH007W.blp]],
            tip="分摊成功。4 秒内技伤 +18%，移速 +35。",
        },
    },
}

Balance.heroes = {
    H001 = {
        id = "H001",
        name = "斗神·破军",
        role = "bruiser",
        roleLabel = "近战狂战",
        combatStyle = "melee",
        styleLabel = "近战",
        tag = "力量 · 蓄力破阵 · 血燃狂战",
        evoPassive = {
            id = "evo_h001",
            name = "破军血战体",
            shortName = "破军血怒",
            icon = [[warlord\icons\BTNWarlordBloodStance.blp]],
            desc = "攻击 +14%、力量 +14、吸血 +4%。击杀回血 3%，每 5 连斩震地",
            stats = { dmgPct = 14, str = 14, leech = 4, hp = 180 },
            procKey = "evo_warlord_kill_heal",
        },
        icon = [[warlord\icons\BTNRiftMarshalHero.blp]],
        specWidget = "warlord",
        primary = "str",
        recommendedForAI = false,
        base = { hp = 640, mp = 260, dmg = 36, armor = 4, physRes = 16, magRes = 10, atkInterval = 1.50, spd = 305, str = 22, agi = 14, int = 12 },
        perLevel = { hp = 98, mp = 16, dmg = 5.8, armor = 0.95, physRes = 11.0, magRes = 1.0, str = 4.8, agi = 2.0, int = 1.6 },
        aiScale = { hp = 0.78, dmg = 0.56, armor = 0.80, healPower = 0.55, floorGrowth = 0.05 },
        combo = { opener = "w", finisher = "q", name = "浴血", tip = "恢复 6% 最大生命" },
        skills = {
            q = { id = "A005", castRange = 650, animation = "attack", name = "断岳蓄力斩", icon = [[common\icons\BTNH001Q.blp]], cd = 5.5, mp = 25, baseDmg = 92, radius = 340, element = "fire", tip = "向目标劈出烈焰斩 · Lv.3 增伤 18% · Lv.5 转为真实伤害" },
            w = { id = "A006", aim = "leap", castRange = 620, animation = "spell slam", name = "破阵跃击", icon = [[common\icons\BTNH001W.blp]], cd = 8.0, mp = 35, baseDmg = 105, radius = 300, sunderPct = 0.18, tip = "跃至可通行的落点，碎甲 5 秒 · Lv.3 落地聚敌 · Lv.5 碎甲使敌人受到的伤害提高 20%" },
            e = { id = "A007", castRange = 0, animation = "spell", radius = 320, name = "燃血战体", icon = [[common\icons\BTNH001E.blp]], cd = 12.0, mp = 20, shieldPct = 0.24, hpCostPct = 0.12, dur = 6.0, tip = "消耗当前生命的 12% 换取护盾 · Lv.3 立即反震 · Lv.5 提速并减伤" },
            r = { id = "A008", castRange = 560, animation = "spell channel", name = "斗神天崩斩", icon = [[common\icons\BTNH001R.blp]], cd = 26.0, mp = 70, baseDmg = 265, radius = 380, element = "fire", tip = "Lv.2 终段引爆碎甲 · Lv.3 击杀返还 30% 冷却" },
        },
    },
    H004 = {
        id = "H004",
        name = "铁幕统帅·霍克",
        role = "guardian_support",
        roleLabel = "专职抗伤·辅助",
        combatStyle = "melee",
        styleLabel = "近战",
        tag = "力量 · 圣盾护卫 · 群疗破甲",
        evoPassive = {
            id = "evo_h004",
            name = "铁幕壁垒之心",
            shortName = "铁幕圣盾",
            icon = [[ui\aegis_crest.blp]],
            desc = "生命 +320、物抗 +22、魔抗 +10%、减伤 +8%；每 8 秒自动获得 12% 生命护盾",
            stats = { hp = 320, physRes = 22, magRes = 10, dmgReduce = 8, armor = 5 },
            procKey = "evo_hawke_auto_shield",
        },
        icon = [[aegis\icons\BTNSunBastionHero.blp]],
        specWidget = "hawke",
        primary = "str",
        recommendedForAI = true, -- 默认推荐给 AI 伙伴
        base = { hp = 780, mp = 340, dmg = 26, armor = 6, physRes = 18, magRes = 15, atkInterval = 1.65, spd = 300, str = 24, agi = 12, int = 18 },
        perLevel = { hp = 122, mp = 24, dmg = 4.1, armor = 1.35, physRes = 13.0, magRes = 1.5, str = 5.0, agi = 1.6, int = 2.8 },
        ---专职抗伤辅助 AI：定位扎实前排但可被精英/Boss 击倒，需玩家配合走位与清场（不再是打不死的神坦）
        aiScale = { hp = 0.88, dmg = 0.72, armor = 0.85, healPower = 0.45, floorGrowth = 0.09 },
        combo = { opener = "e", finisher = "q", name = "震慑", tip = "震晕破甲的非首领敌人 0.8 秒" },
        skills = {
            q = { id = "A017", castRange = 550, animation = "attack", name = "裂阵盾击", icon = [[common\icons\BTNH004Q.blp]], cd = 6.0, mp = 25, baseDmg = 66, radius = 290, healPct = 0.08, shieldPct = 0.14, tip = "盾击地面，为自己施加护盾并治疗友军" },
            w = { id = "A018", castRange = 0, animation = "spell slam", name = "圣盾壁垒", icon = [[common\icons\BTNH004W.blp]], cd = 9.5, mp = 40, baseDmg = 72, radius = 340, allyShieldPct = 0.18, allyHealPct = 0.12, dur = 5.5, tip = "为全队施加护盾，恢复生命" },
            e = { id = "A019", castRange = 0, animation = "spell", name = "威慑破甲", icon = [[common\icons\BTNH004E.blp]], cd = 10.5, mp = 30, baseDmg = 58, radius = 420, tauntDur = 3.2, vulnPct = 0.22, tip = "嘲讽敌人，使其受到全队的伤害提高 22%" },
            r = { id = "A020", castRange = 0, animation = "spell channel", name = "不屈号令", icon = [[common\icons\BTNH004R.blp]], cd = 28.0, mp = 75, baseDmg = 140, radius = 560, teamShieldPct = 0.28, teamDmgAmp = 0.22, dur = 7.0, tip = "为全队施加护盾，伤害提高 22%，持续 7 秒" },
        },
    },
    H005 = {
        id = "H005",
        name = "炽焰龙裔·赤龙骑士",
        role = "hybrid_mage",
        roleLabel = "双形态龙法",
        combatStyle = "ranged",
        styleLabel = "远程",
        tag = "智力 · 双形态变龙 · 烈焰轰炸",
        evoPassive = {
            id = "evo_h005",
            name = "炽焰龙裔血脉",
            shortName = "炽焰龙血",
            icon = [[dragonknight\icons\BTNDragonFormToggle.blp]],
            desc = "智力 +14、技伤 +20%、攻速 +12%。击杀引爆敌人，每 1 秒最多一次",
            stats = { int = 14, spellAmp = 20, aspd = 12 },
            procKey = "evo_dk_ember_nova",
        },
        icon = [[dragonknight\icons\BTNEmberHeirHero.blp]],
        specWidget = "dragonknight",
        primary = "int",
        recommendedForAI = false,
        base = { hp = 590, mp = 360, dmg = 33, armor = 4, physRes = 14, magRes = 12, atkInterval = 1.55, spd = 308, str = 16, agi = 14, int = 23 },
        perLevel = { hp = 88, mp = 28, dmg = 5.2, armor = 0.85, physRes = 10.0, magRes = 1.2, str = 2.4, agi = 1.8, int = 5.0 },
        aiScale = { hp = 0.74, dmg = 0.56, armor = 0.76, healPower = 0.55, floorGrowth = 0.04 },
        combo = { opener = "q", finisher = "w", name = "焰心", tip = "人形回复 24 法力，龙形对连招目标增伤 20%" },
        skills = {
            q = { id = "A029", dragonId = "A035", aim = "unit", dragonAim = "breath", dragonStartWidth = 55, castRange = 350, animation = "attack", dragonRange = 750, dragonWidth = 335, name = "炎刃斩/龙息吐息", icon = [[common\icons\BTNH005Q.blp]], cd = 5.0, mp = 24, baseDmg = 88, radius = 330, element = "fire", dragonMult = 1.32, tip = "人形时积蓄法力，龙形时向前方扇形区域喷吐烈焰" },
            w = { id = "A030", dragonId = "A036", castRange = 0, animation = "spell slam", dragonRange = 800, name = "灼魂突刺/龙翼陨石", icon = [[common\icons\BTNH005W.blp]], cd = 7.5, mp = 34, baseDmg = 98, radius = 310, element = "fire", dragonMult = 1.35, tip = "人形环身突刺回复法力，龙形以三颗陨石轰击目标区域" },
            e = { id = "A031", dragonId = "A037", castRange = 0, animation = "spell", dragonRange = 0, name = "龙焰领域", icon = [[common\icons\BTNH005E.blp]], cd = 11.5, mp = 30, baseDmg = 76, radius = 380, shieldPct = 0.18, dur = 6.0, tip = "灼烧周围敌人，获得龙鳞护盾，持续 6 秒" },
            d = { id = "A033", castRange = 0, animation = "spell", name = "真龙降临", icon = [[common\icons\BTNH005D.blp]], cd = 4.0, minManaPct = 0.50, drainPerSec = 18, tip = "法力达到 50% 时可化龙，转为远程攻击" },
            r = { id = "A032", dragonId = "A038", castRange = 650, animation = "spell channel", dragonRange = 850, name = "炽焰天灾", icon = [[common\icons\BTNH005R.blp]], cd = 28.0, mp = 80, baseDmg = 275, radius = 440, element = "fire", dragonMult = 1.25,
                phases = {{time=0, share=40}, {time=.25, share=10}, {time=.50, share=10},
                    {time=.75, share=10}, {time=1, share=10}, {time=1.25, share=20}},
                tip = "锁定目标区域，首击造成 40% 伤害，每 0.25 秒再落一轮。中间四轮各 10%，末轮 20%" },
        },
    },
    H007 = {
        id = "H007",
        name = "逐风游侠·希尔维娅",
        role = "marksman",
        roleLabel = "敏捷射手",
        combatStyle = "ranged",
        styleLabel = "远程",
        tag = "敏捷 · 普攻贯穿 · 霜印爆发",
        evoPassive = {
            id = "evo_h007",
            name = "逐风贯星矢",
            shortName = "逐风连矢",
            icon = [[ui\wind_crest.blp]],
            desc = "敏捷 +14、攻速 +22%、攻间 -0.08 秒、暴击 +8%。每 3 次普攻齐射 3 支风矢",
            stats = { agi = 14, aspd = 22, atkIntervalReduce = 0.08, crit = 8 },
            procKey = "evo_ranger_split",
        },
        icon = [[ranger\icons\BTNWindKestrelHero.blp]],
        specWidget = "ranger",
        primary = "agi",
        recommendedForAI = false,
        base = { hp = 515, mp = 280, dmg = 38, armor = 2.5, physRes = 12, magRes = 10, atkInterval = 1.35, spd = 325, str = 13, agi = 24, int = 14 },
        perLevel = { hp = 74, mp = 18, dmg = 6.2, armor = 0.70, physRes = 9.0, magRes = 1.0, str = 1.8, agi = 5.2, int = 1.8 },
        aiScale = { hp = 0.72, dmg = 0.58, armor = 0.74, healPower = 0.55, floorGrowth = 0.04 },
        combo = { opener = "w", finisher = "q", name = "碎霜", tip = "穿云裂箭对霜印目标增伤 35%" },
        skills = {
            q = { id = "A041", aim = "pierce", castRange = 920, animation = "attack", halfWidth = 92, name = "穿云裂箭", icon = [[common\icons\BTNH007Q.blp]], cd = 4.5, mp = 20, baseDmg = 84, radius = 260, markBonus = 0.35, tip = "贯穿 920 码并在选点炸开 · Lv.3 增伤 20% · Lv.5 必定暴击" },
            w = { id = "A042", castRange = 850, animation = "spell", name = "霜风箭雨", icon = [[common\icons\BTNH007W.blp]], cd = 7.5, mp = 35, baseDmg = 104, radius = 340, element = "frost", tip = "落下冰霜箭雨，给命中的敌人留下霜印" },
            e = { id = "A043", castRange = 800, animation = "spell", radius = 320, name = "逐风步", icon = [[common\icons\BTNH007E.blp]], cd = 9.5, mp = 22, aspdPct = 35, spdBonus = 60, dur = 4.5,
                charges = {4,4,5,5,6}, reach = 1000, pierceWidth = 68, pierceRatio = .75, primaryBonus = .20,
                tip = "向选点附近至多 3 敌发射分裂箭，攻速和移速提高 4.5 秒。接下来 4 次普攻主目标增伤 20%，沿直线贯穿 1000 码，对其余敌人造成 75% 物理伤害。Lv.3 / 5 增至 5 / 6 次，重放刷新" },
            r = { id = "A044", castRange = 900, animation = "spell", name = "星陨万箭", icon = [[common\icons\BTNH007R.blp]], cd = 24.0, mp = 68, baseDmg = 260, radius = 420, tip = "星陨箭雨在选点爆发，五轮箭影覆盖区域，伤害结算一次" },
        },
    },
    H008 = {
        id = "H008",
        name = "青莲剑仙·清玄",
        role = "spellblade",
        roleLabel = "剑气法战",
        combatStyle = "melee",
        styleLabel = "近战",
        tag = "敏捷 · 双剑追击 · 聚敌落剑",
        flyingSwords = { id = "A050", name = "双剑随心", baseDmg = 46, hitTime = 0.24, returnTime = 3, seekRadius = 850,
            tip = "身后常驻两把灵剑。每次施法遣出一剑追击选点附近的敌人，额外造成 46 基础法术伤害。每剑独立计时，离身 3 秒归位。无剑时仍可施法。" },
        evoPassive = {
            id = "evo_h008",
            name = "青莲剑意诀",
            shortName = "青莲剑意",
            icon = [[swordimmortal\icons\BTNSwordImmortalHero.blp]],
            desc = "攻击 +12%、技伤 +14%、暴伤 +28%。施法或每 3 次普攻落下剑雨",
            stats = { dmgPct = 12, spellAmp = 14, critDmg = 28, agi = 10 },
            procKey = "evo_sword_qi",
        },
        icon = [[swordimmortal\icons\BTNSwordImmortalHero.blp]],
        specWidget = "swordimmortal",
        primary = "agi",
        recommendedForAI = false,
        base = { hp = 545, mp = 320, dmg = 36, armor = 3.0, physRes = 14, magRes = 12, atkInterval = 1.40, spd = 318, str = 15, agi = 22, int = 20 },
        perLevel = { hp = 80, mp = 22, dmg = 5.8, armor = 0.78, physRes = 9.5, magRes = 1.2, str = 2.1, agi = 4.6, int = 3.6 },
        aiScale = { hp = 0.74, dmg = 0.57, armor = 0.76, healPower = 0.55, floorGrowth = 0.04 },
        combo = { opener = "w", finisher = "q", name = "并蒂", tip = "直接召下巨剑" },
        skills = {
            q = { id = "A046", castRange = 850, animation = "attack", name = "一剑开莲", icon = [[common\icons\BTNH008Q.blp]], cd = 5.2, mp = 26, baseDmg = 86, radius = 320, giantSwordBonus = 0.55, tip = "在选点斩开青莲。每第 2 次施放改为巨剑，伤害提高 55%" },
            w = { id = "A047", castRange = 900, animation = "spell slam", name = "两仪引潮", icon = [[common\icons\BTNH008W.blp]], cd = 6.8, mp = 32, baseDmg = 96, radius = 300, pullRatio = .65, elements = { "thunder", "fire" }, tip = "以雷火交替的剑旋聚拢敌人，首领只受伤害。接 Q 可直接落下巨剑" },
            e = { id = "A048", castRange = 0, animation = "spell", name = "御风还真", icon = [[common\icons\BTNH008E.blp]], cd = 11.0, mp = 24, aspdPct = 30, speed = 45, shieldPct = .16, refund = 12, dur = 5, tip = "获得 16% 最大生命护盾、30% 攻速和 45 移速，持续 5 秒。飞剑自动追击近敌，期间每剑归位回复 12 法力" },
            r = { id = "A049", castRange = 850, animation = "spell channel", name = "万剑归宗", icon = [[common\icons\BTNH008R.blp]], cd = 27.0, mp = 75, baseDmg = 310, radius = 430, element = "thunder",
                phases = { { time = 0, ratio = .22 }, { time = .45, ratio = .26 }, { time = 1.05, ratio = .52 } },
                tip = "锁定地面，两轮剑阵后巨剑镇落。三次分别造成 22%、26%、52% 伤害，施法后可自由移动" },
        },
    },
    H009 = {
        id = "H009",
        name = "星穹圣女·露米娜",
        role = "beam_mage",
        roleLabel = "星光炮台",
        combatStyle = "ranged",
        styleLabel = "远程",
        tag = "智力 · 升空扫射 · 折射光波",
        evoPassive = {
            id = "evo_h009",
            name = "星穹圣光折射",
            shortName = "星穹折射",
            icon = [[astral\icons\BTNAstralMaidenHero.blp]],
            desc = "技伤 +22%、冷却缩减 +10%、法暴 +10%。施法折射 3 道星芒",
            stats = { spellAmp = 22, cdr = 10, spellCrit = 10, int = 12 },
            procKey = "evo_astral_refract",
        },
        icon = [[astral\icons\BTNAstralMaidenHero.blp]],
        specWidget = "astral",
        primary = "int",
        recommendedForAI = false,
        base = { hp = 520, mp = 380, dmg = 34, armor = 3.0, physRes = 12, magRes = 16, atkInterval = 1.55, spd = 315, str = 14, agi = 16, int = 26 },
        perLevel = { hp = 76, mp = 30, dmg = 5.4, armor = 0.72, physRes = 9.0, magRes = 1.5, str = 1.9, agi = 2.2, int = 5.4 },
        aiScale = { hp = 0.72, dmg = 0.57, armor = 0.75, healPower = 0.55, floorGrowth = 0.04 },
        combo = { opener = "q", finisher = "w", name = "坍缩", tip = "禁锢聚拢的非首领敌人 1 秒" },
        skills = {
            q = { id = "A055", aim = "lane", castRange = 680, animation = "attack", halfWidth = 135, bounceRange = 400, name = "星芒折射", icon = [[common\icons\BTNH009Q.blp]], cd = 4.8, mp = 24, baseDmg = 88, radius = 340, element = "light", tip = "光束穿透 680 码，命中后向 400 码内的敌人折射 2 次 · Lv.3 额外折射 2 道 · Lv.5 星印使大招伤害提高 28%" },
            w = { id = "A056", castRange = 820, animation = "spell", name = "星穹引力环", icon = [[common\icons\BTNH009W.blp]], cd = 8.0, mp = 34, baseDmg = 102, radius = 320, element = "light", tip = "八芒星环将敌人拉向中心，随后引爆 · Lv.3 范围扩大 25% · Lv.5 施加 2 秒易伤" },
            e = { id = "A057", aim = "leap", impactRadius = 260, castRange = 620, animation = "spell", name = "光翼瞬步", icon = [[common\icons\BTNH009E.blp]], cd = 10.0, mp = 22, shieldPct = 0.22, spdBonus = 55, spellCritPct = 18, dur = 4.5, tip = "展翼瞬移，获得星盾 · Lv.3 落地时光爆击退 · Lv.5 返还 Q 的 50% 冷却" },
            r = { id = "A058", castRange = 0, animation = "spell channel", name = "天穹极光·星冠扫射", icon = [[common\icons\BTNH009R.blp]], cd = 26.0, mp = 75, baseDmg = 285, radius = 680, sweepDur = 4.0, element = "light", tip = "升空扫射 4 秒，每 0.2 秒持续增伤，末段约为起手 4 倍，切换目标保留蓄能 · Lv.2 延至 4.5 秒 · Lv.3 引爆超新星" },
        },
    },
    H010 = {
        id = "H010",
        name = "深海蓝鲸·大肥鱼",
        role = "tide_weaver",
        roleLabel = "水系思维法",
        combatStyle = "ranged",
        styleLabel = "远程",
        tag = "智力 · 深海蓝鲸 · 思维链水法",
        evoPassive = {
            id = "evo_h010",
            name = "深海共振思维",
            shortName = "深海共振",
            icon = [[dafeiyu\icons\BTNDeepSeekWhaleHero.blp]],
            desc = "技伤 +20%、冷却缩减 +12%、魔抗 +10%。施法引发寒潮，短暂冻结小怪",
            stats = { spellAmp = 20, cdr = 12, magRes = 10, int = 14 },
            procKey = "evo_whale_tide",
        },
        icon = [[dafeiyu\icons\BTNDeepSeekWhaleHero.blp]],
        specWidget = "dafeiyu",
        primary = "int",
        recommendedForAI = false,
        base = { hp = 540, mp = 400, dmg = 33, armor = 3.2, physRes = 13, magRes = 16, atkInterval = 1.55, spd = 316, str = 15, agi = 15, int = 27 },
        perLevel = { hp = 78, mp = 32, dmg = 5.3, armor = 0.76, physRes = 9.5, magRes = 1.5, str = 2.0, agi = 2.1, int = 5.5 },
        aiScale = { hp = 0.74, dmg = 0.56, armor = 0.76, healPower = 0.55, floorGrowth = 0.04 },
        combo = { opener = "q", finisher = "w", name = "回潮", tip = "每个连招目标回复 8 法力，最多 32 点" },
        skills = {
            q = { id = "A060", aim = "lane", parallelAngle = 22, castRange = 720, animation = "attack", halfWidth = 145, name = "涌泉激流", icon = [[common\icons\BTNH010Q.blp]], cd = 4.6, mp = 22, baseDmg = 86, radius = 340, element = "water", tip = "深海激流穿透沿途的敌人 · Lv.3 潮湿减速，溅射 2 枚水泡 · Lv.5 思维标记使 W / R 增伤 28%" },
            w = { id = "A061", castRange = 820, animation = "spell", name = "思维漩涡", icon = [[common\icons\BTNH010W.blp]], cd = 7.8, mp = 34, baseDmg = 104, radius = 330, element = "water", tip = "漩涡聚拢敌人，随后喷发水柱 · Lv.3 范围扩大 25%，水泡定身 · Lv.5 施加 22% 易伤，持续 3 秒" },
            e = { id = "A062", aim = "leap", impactRadius = 280, castRange = 620, animation = "spell", name = "鲸尾潜跃", icon = [[common\icons\BTNH010E.blp]], cd = 9.6, mp = 22, shieldPct = 0.24, spdBonus = 55, spellCritPct = 16, dur = 4.5, element = "water", tip = "瞬移并获得深海泡盾 · Lv.3 落地时水爆击退 · Lv.5 获得 2 层灵感，返还 Q 的 45% 冷却" },
            r = { id = "A063", castRange = 780, animation = "spell channel", name = "巨鲸吞海·深度共振", icon = [[common\icons\BTNH010R.blp]], cd = 25.0, mp = 75, baseDmg = 290, radius = 450, element = "water", tip = "召唤蓝鲸跃出海面，连续冲击三次 · Lv.2 追加第 4 波，范围扩大 22% · Lv.3 冻结 1 秒，恢复法力与灵感" },
        },
    },
    H011 = {
        id = "H011",
        name = "岁华令尹·今汐",
        role = "mage", roleLabel = "双印龙息",
        combatStyle = "ranged", styleLabel = "远程", tag = "智力 · 突进护身 · 双印龙息",
        evoPassive = {
            id = "evo_h011", name = "岁华回流", shortName = "岁华回流",
            icon = [[jinhsi\icons\PASBTNJinhsiPassive.blp]],
            desc = "智力 +16、技伤 +10%。施放大招回复 36 点法力",
            card = { benefit = "智力 +16    技伤 +10%", trigger = "施放 R 回复 36 点法力" },
            stats = { int = 16, spellAmp = 10 }, procKey = "evo_tide_return",
        },
        icon = [[jinhsi\icons\BTNJinhsiHero.blp]], specWidget = "jinhsi",
        primary = "int",
        recommendedForAI = false,
        base = { hp = 530, mp = 390, dmg = 35, armor = 3.0, physRes = 13, magRes = 16, atkInterval = 1.50, spd = 318, str = 15, agi = 17, int = 27 },
        perLevel = { hp = 78, mp = 30, dmg = 5.4, armor = 0.75, physRes = 9.5, magRes = 1.5, str = 2.0, agi = 2.3, int = 5.5 },
        aiScale = { hp = 0.74, dmg = 0.58, armor = 0.76, healPower = 0.55, floorGrowth = 0.04 },
        combo = { opener = "q", finisher = "w", name = "合璧", tip = "额外回复 25 点法力" },
        skills = {
            q = { id = "A065", name = "踏光斩", animation = "spell throw", aim = "dash", castRange = 520, halfWidth = 150,
                icon = [[jinhsi\icons\BTNJinhsiQ.blp]], cd = 4.5, mp = 22, baseDmg = 88, element = "light",
                tip = "突进斩击沿途敌人。命中点亮光印，同印不叠加" },
            w = { id = "A066", name = "游龙护身", animation = "spell", castRange = 0, radius = 345, shieldPct = .14,
                icon = [[jinhsi\icons\BTNJinhsiW.blp]], cd = 8, mp = 32, baseDmg = 90, element = "light",
                tip = "盘龙震击周围敌人，命中点亮龙印。获得最大生命 14% 的护盾，持续 4 秒" },
            e = { id = "A067", name = "贯日龙息", animation = "spell slam", aim = "field", castRange = 880, flightWidth = 95, radius = 210,
                icon = [[jinhsi\icons\BTNJinhsiE.blp]], cd = 9, mp = 40, baseDmg = 124, element = "light",
                tip = "龙息贯穿至落点并炸开，同一目标只受伤一次。消耗双印，每枚增伤 25%" },
            r = { id = "A068", name = "岁龙天降", animation = "spell channel", castRange = 800, radius = 455, impactStep = 13,
                icon = [[jinhsi\icons\BTNJinhsiR.blp]], cd = 27, mp = 80, baseDmg = 315, element = "light",
                tip = "锁定地面，0.65 秒后岁龙俯冲。命中补满双印，可再接强化龙息" },
        },
    },
    H012 = {
        id = "H012", name = "青溟剑主·叶瞬光", role = "spellblade", roleLabel = "瞬步剑阵",
        combatStyle = "melee", styleLabel = "近战", tag = "敏捷 · 青溟剑势 · 明心境",
        evoPassive = {
            id = "evo_h012", name = "青溟回响", shortName = "青溟回响",
            icon = [[shunguang\icons\PASBTNH012.blp]],
            desc = "敏捷 +14、技伤 +12%。每次施法回复 5 点法力",
            card = { benefit = "敏捷 +14    技伤 +12%", trigger = "施放 Q/W/E/R 回复 5 点法力" },
            stats = { agi = 14, spellAmp = 12 }, procKey = "evo_qingming",
        },
        icon = [[shunguang\icons\BTNYeShunguang.blp]], specWidget = "shunguang",
        primary = "agi", recommendedForAI = false,
        base = { hp = 550, mp = 320, dmg = 36, armor = 3, physRes = 14, magRes = 12, atkInterval = 1.4, spd = 320, str = 15, agi = 23, int = 19 },
        perLevel = { hp = 80, mp = 22, dmg = 5.8, armor = 0.78, physRes = 9.5, magRes = 1.2, str = 2.1, agi = 4.6, int = 3.6 },
        aiScale = { hp = 0.74, dmg = 0.57, armor = 0.76, healPower = 0.55, floorGrowth = 0.04 },
        combo = { opener = "q", finisher = "w", name = "照影", tip = "额外获得 2 点剑势，护盾持续 4 秒" },
        skills = {
            q = { id = "A070", castRange = 600, animation = "attack slam", name = "斩流光", icon = [[shunguang\icons\BTNH012Q.blp]], cd = 4.6, mp = 22, baseDmg = 86, radius = 240, element = "light", tip = "命中获得 2 点剑势。满 6 点后再施放可入明心境，境内 Q 增伤 30%" },
            w = { id = "A071", aim = "leap", castRange = 520, animation = "spell", name = "踏影双飞", icon = [[shunguang\icons\BTNH012W.blp]], cd = 7.5, mp = 28, baseDmg = 92, radius = 265, element = "light", tip = "瞬步至目标处，双影夹击，命中获得 2 点剑势。接 Q 标记可满势并获得 12% 护盾" },
            e = { id = "A072", aim = "field", castRange = 740, animation = "spell throw", name = "飞光剑阵", realmName = "飞光", flightWidth = 90, icon = [[shunguang\icons\BTNH012E.blp]], cd = 10, mp = 36, baseDmg = 115, radius = 330, element = "light", tip = "消耗全部剑势，每点增伤 12%。满势返还 25 法力。0.45 秒后落剑，境内飞光额外贯穿沿途敌人并保持明心境" },
            r = { id = "A073", castRange = 800, animation = "spell channel", name = "逐云惊霆", realmName = "斩妄开天", icon = [[shunguang\icons\BTNH012R.blp]], cd = 26, mp = 75, baseDmg = 275, radius = 465, element = "light", tip = "常态充满剑势并入境。境内改为斩妄开天，三段重击后退境。两式共用冷却，Lv.2 和 Lv.3 强化终击" },
        },
    },
    H013 = {
        id = "H013", name = "暮翼·鸦翎", role = "skirmisher", roleLabel = "穿身回切",
        combatStyle = "melee", styleLabel = "近战", tag = "敏捷 · 翼影回切 · 合翼护身",
        evoPassive = {
            id = "evo_h013", name = "栖羽", shortName = "栖羽", icon = [[common\icons\PASBTNH013.blp]],
            desc = "敏捷 +14、攻击 +10%。每 3 次普攻击中，下次技能命中恢复 3% 最大生命",
            card = { benefit = "敏捷 +14    攻击 +10%", trigger = "每 3 次普攻后技能命中回血 3%" },
            stats = { agi = 14, dmgPct = 10 }, procKey = "evo_roost",
        },
        icon = [[common\icons\BTNH013Hero.blp]], primary = "agi", specWidget = "wave", recommendedForAI = false,
        base = { hp = 575, mp = 315, dmg = 36, armor = 4, physRes = 15, magRes = 12, atkInterval = 1.42, spd = 320, str = 17, agi = 23, int = 16 },
        perLevel = { hp = 82, mp = 22, dmg = 5.8, armor = 0.8, physRes = 9.5, magRes = 1.2, str = 2.4, agi = 4.6, int = 3.0 },
        aiScale = { hp = 0.74, dmg = 0.57, armor = 0.76, healPower = 0.55, floorGrowth = 0.04 },
        combo = { opener = "w", finisher = "q", name = "归羽", tip = "回切再中同一目标，恢复 5% 最大生命" },
        skills = {
            q = { id = "A075", aim = "wing", castRange = 300, animation = "attack", name = "剪羽", icon = [[common\icons\BTNH013Q.blp]], cd = 4, mp = 20, baseDmg = 84, radius = 300, halfAngle = 55, halfWidth = 75, tip = "向前扇扫，召回翼影另斩沿途敌人。横移可改变回切路径" },
            w = { id = "A076", aim = "dash", castRange = 360, animation = "spell three", name = "留翎", icon = [[common\icons\BTNH013W.blp]], cd = 8, mp = 30, baseDmg = 98, radius = 75, halfWidth = 75, tip = "穿过敌群，在起点留下 4 秒翼影。Q 回切再中可回血" },
            e = { id = "A077", castRange = 0, animation = "spell two", name = "合翼", icon = [[common\icons\BTNH013E.blp]], cd = 12, mp = 35, baseDmg = 0, radius = 0, shieldPct = 0.14, dur = 2, tip = "获得 14% 最大生命的护盾，移速 +60，持续 2 秒" },
            r = { id = "A078", castRange = 0, animation = "spell slam", name = "暮鸦归巢", icon = [[common\icons\BTNH013R.blp]], cd = 26, mp = 70, baseDmg = 295, radius = 450, halfWidth = 75, center = 160, tip = "三翼在 0.8 秒后锁定你的位置，再过 0.2 秒合拢。中心增伤 25%" },
        },
    },
    H014 = {
        id = "H014", name = "灯棋师·弥萝", role = "formation_mage", roleLabel = "灯阵控场",
        combatStyle = "ranged", styleLabel = "远程", tag = "智力 · 灯偶布阵 · 十字光路",
        evoPassive = {
            id = "evo_h014", name = "灯芯", shortName = "灯芯", icon = [[common\icons\PASBTNH014.blp]],
            desc = "智力 +14、技伤 +12%。每 3 次主动施法命中回复 10 法力，多段只记一次",
            card = { benefit = "智力 +14    技伤 +12%", trigger = "每 3 次施法命中回复 10 法力" },
            stats = { int = 14, spellAmp = 12 }, procKey = "evo_wick",
        },
        icon = [[common\icons\BTNH014Hero.blp]], primary = "int", specWidget = "wave", recommendedForAI = false,
        base = { hp = 510, mp = 380, dmg = 30, armor = 3, physRes = 12, magRes = 14, atkInterval = 1.60, spd = 305, str = 14, agi = 15, int = 25 },
        perLevel = { hp = 78, mp = 30, dmg = 5.4, armor = 0.75, physRes = 9.5, magRes = 1.5, str = 2.0, agi = 2.3, int = 5.5 },
        aiScale = { hp = 0.74, dmg = 0.57, armor = 0.76, healPower = 0.55, floorGrowth = 0.04 },
        combo = { opener = "q", finisher = "w", name = "照影成局", tip = "十字光路再中落子目标，增伤 20%" },
        skills = {
            q = { id = "A080", castRange = 800, animation = "attack", name = "落子", icon = [[common\icons\BTNH014Q.blp]], cd = 4.5, mp = 20, baseDmg = 94, radius = 210, element = "light", tip = "在目标点落下灯偶，攻击周围敌人。灯偶持续 8 秒，同时存在一枚" },
            w = { id = "A081", castRange = 0, animation = "spell", name = "照局", icon = [[common\icons\BTNH014W.blp]], cd = 7, mp = 30, baseDmg = 120, radius = 450, halfWidth = 65, element = "light", tip = "以灯偶为中心打出十字光路。绕灯走位可改变朝向，无灯时在脚下补灯" },
            e = { id = "A082", castRange = 800, animation = "spell", name = "移灯", icon = [[common\icons\BTNH014E.blp]], cd = 9, mp = 25, baseDmg = 0, radius = 210, tip = "移动或补放灯偶，减速落点附近小怪 2 秒。可在大招两轮间移灯" },
            r = { id = "A083", castRange = 0, animation = "spell slam", name = "长明局", icon = [[common\icons\BTNH014R.blp]], cd = 25, mp = 65, baseDmg = 339, radius = 450, halfWidth = 65, element = "light", tip = "连续三轮十字照射，每轮提前 0.2 秒锁定灯位和方向。走位可改变下一轮角度" },
        },
    },
    H015 = {
        id = "H015", name = "杀生丸", role = "demon_lord", roleLabel = "风刃崩坏",
        combatStyle = "melee", styleLabel = "近战", tag = "敏捷 · 持续崩坏 · 风刃破阵",
        evoPassive = {
            id = "evo_h015", name = "大妖之躯", shortName = "大妖之躯", icon = [[common\icons\PASBTNH015.blp]],
            desc = "敏捷 +14、生命 +220。生命降至 40% 时加速并减伤 20%，持续 2 秒，冷却 25 秒",
            card = { benefit = "敏捷 +14    生命 +220", trigger = "低血加速并减伤 20%，持续 2 秒" },
            stats = { agi = 14, hp = 220 }, procKey = "evo_frostguard",
        },
        icon = [[common\icons\BTNH015Hero.blp]], primary = "agi", specWidget = "wave", recommendedForAI = false,
        base = { hp = 600, mp = 310, dmg = 35, armor = 4, physRes = 15, magRes = 12, atkInterval = 1.48, spd = 315, str = 18, agi = 22, int = 17 },
        perLevel = { hp = 84, mp = 22, dmg = 5.8, armor = 0.8, physRes = 9.5, magRes = 1.2, str = 2.5, agi = 4.5, int = 3.0 },
        aiScale = { hp = 0.74, dmg = 0.57, armor = 0.76, healPower = 0.55, floorGrowth = 0.04 },
        combo = { opener = "w", finisher = "q", name = "毒痕", tip = "毒华爪再中光鞭目标，立即引发第一段侵蚀" },
        skills = {
            q = { id = "A085", aim = "fang", castRange = 280, animation = "attack one", name = "毒华爪", icon = [[common\icons\BTNH015Q.blp]], cd = 4, mp = 20, baseDmg = 68, radius = 0, halfAngle = 55, awakenedHalfAngle = 85, tip = "爪击前方 280 码扇区，随后 2 秒再侵蚀两次，重复命中刷新持续时间" },
            w = { id = "A086", aim = "fang", castRange = 680, animation = "spell throw", name = "光鞭", icon = [[common\icons\BTNH015W.blp]], cd = 7, mp = 30, baseDmg = 103, radius = 0, halfAngle = 30, tip = "横扫前方 680 码扇区，每人只中一次。4 秒内接 Q 提前引发侵蚀" },
            e = { id = "A087", aim = "fang", castRange = 760, animation = "attack slam", name = "风之伤", icon = [[common\icons\BTNH015E.blp]], cd = 16, mp = 35, baseDmg = 160, radius = 0, halfAngle = 24, travelFrames = 10, tip = "挥出五道风刃，0.5 秒内撕裂前方 760 码扇区，每名敌人只受一次伤害" },
            r = { id = "A088", aim = "fang", castRange = 650, animation = "spell slam", name = "爆碎牙", icon = [[common\icons\BTNH015R.blp]], cd = 26, mp = 70, baseDmg = 130, radius = 0, halfWidth = 110, spreadRadius = 170, tip = "前斩长 650、宽 220 码。每隔 0.4 秒在命中者周围 170 码崩坏，共 3 轮，同轮不叠伤" },
        },
    },
    H016 = {
        id = "H016", name = "第五精灵·五河琴里", role = "flame_spirit", roleLabel = "炎斧重炮",
        combatStyle = "melee", styleLabel = "近战", tag = "力量 · 跳砸引爆 · 蓄力重炮",
        evoPassive = {
            id = "evo_h016", name = "不灭之焰", shortName = "不灭之焰", icon = [[common\icons\PASBTNH016.blp]],
            desc = "力量 +14、生命 +180。每三次技能命中，回复最大生命的 6% 并获得等量护盾，持续 3 秒。每次施法只计一次",
            card = { benefit = "力量 +14    生命 +180", trigger = "每三次施法命中，回 6% 生命并获等量护盾 3 秒" },
            stats = { str = 14, hp = 180 }, procKey = "evo_rekindle",
        },
        icon = [[common\icons\BTNH016Hero.blp]], primary = "str", specWidget = "wave", recommendedForAI = false,
        base = { hp = 650, mp = 325, dmg = 36, armor = 4, physRes = 16, magRes = 12, atkInterval = 1.58, spd = 305, str = 23, agi = 16, int = 17 },
        perLevel = { hp = 88, mp = 24, dmg = 5.8, armor = 0.8, physRes = 9.5, magRes = 1.2, str = 4.5, agi = 2.5, int = 3.0 },
        aiScale = { hp = 0.74, dmg = 0.57, armor = 0.76, healPower = 0.55, floorGrowth = 0.04 },
        combo = { opener = "w", finisher = "q", name = "爆芯", tip = "Q 引爆 W 留下的火种，追加 55% 斩击伤害" },
        skills = {
            q = { id = "A090", name = "灼烂歼鬼", icon = [[common\icons\BTNH016Q.blp]], animation = "spell three",
                element = "fire", aim = "fang", castRange = 340, radius = 0, halfAngle = 55, step = 6, comboBonus = .55,
                cd = 4, mp = 20, baseDmg = 112, tip = "挥动巨斧，横斩前方 340 码、110 度扇区。斧刃扫过时引爆火种" },
            w = { id = "A091", name = "落日震地", icon = [[common\icons\BTNH016W.blp]], animation = "spell one",
                element = "fire", aim = "leap", castRange = 560, radius = 265, step = 17,
                cd = 8, mp = 32, baseDmg = 122, tip = "跃向落点，0.85 秒后砸裂周围 265 码地面。受击者留下火种，普通敌人减速 30% 持续 1 秒" },
            e = { id = "A092", name = "焰弹三连", icon = [[common\icons\BTNH016E.blp]], animation = "spell two",
                element = "fire", aim = "lane", castRange = 810, halfWidth = 92, radius = 0, interval = 7,
                cd = 11, mp = 36, baseDmg = 160, tip = "向前方 810 码、宽 184 码连射三发贯穿焰弹。每隔 0.35 秒一发，末发威力翻倍" },
            r = { id = "A093", name = "炮之冠·日轮", icon = [[common\icons\BTNH016R.blp]], animation = "spell four",
                element = "fire", aim = "lane", castRange = 1060, halfWidth = 160, radius = 0, step = 47, echo = 8,
                cd = 28, mp = 78, baseDmg = 380, tip = "原地留下锁向炮阵，2.35 秒后轰穿前方 1060 码、宽 320 码。0.4 秒后沿弹道再爆，分别造成 75% 和 25% 伤害。可离阵移动" },
        },
    },
    H017 = {
        id = "H017", name = "绯契天狐·铃绡", role = "fox_spirit", roleLabel = "式神收网",
        combatStyle = "melee", styleLabel = "近战", tag = "敏捷 · 灵火布点 · 游走收网",
        evoPassive = {
            id = "evo_h017", name = "三响铃", shortName = "三响铃", icon = [[common\icons\PASBTNH017.blp]],
            desc = "敏捷 +14、法力 +60。每三次施法命中，回复 12 法力并缩短 W 冷却 2 秒。每次施法只计一次",
            card = { benefit = "敏捷 +14    法力 +60", trigger = "每三次施法命中，回 12 法力并减 W 冷却 2 秒" },
            stats = { agi = 14, mp = 60 }, procKey = "evo_chimes",
        },
        icon = [[common\icons\BTNH017Hero.blp]], primary = "agi", specWidget = "wave", recommendedForAI = false,
        base = { hp = 575, mp = 345, dmg = 34, armor = 4, physRes = 15, magRes = 12, atkInterval = 1.46, spd = 320, str = 17, agi = 23, int = 16 },
        perLevel = { hp = 82, mp = 24, dmg = 5.6, armor = 0.8, physRes = 9.5, magRes = 1.2, str = 2.4, agi = 4.6, int = 3.0 },
        aiScale = { hp = 0.74, dmg = 0.57, armor = 0.76, healPower = 0.55, floorGrowth = 0.04 },
        combo = { opener = "q", finisher = "e", name = "结契", tip = "E 对 Q 标记的敌人增伤 50%" },
        skills = {
            q = { id = "A095", name = "狐火寄灵", icon = [[common\icons\BTNH017Q.blp]], animation = "spell",
                element = "fire", aim = "area", castRange = 620, radius = 210, cd = 4, mp = 21, baseDmg = 105,
                tip = "点燃目标周围 210 码，留下式神 4 秒。再次施放替换旧式神" },
            w = { id = "A096", name = "流萤步", icon = [[common\icons\BTNH017W.blp]], animation = "spell one",
                element = "fire", aim = "dash", castRange = 460, halfWidth = 85, radius = 85, cd = 8, mp = 29, baseDmg = 86,
                tip = "向指定方向跨步至多 460 码，灼伤路径两侧 85 码内的敌人。式神留在原处" },
            e = { id = "A097", name = "赤绳回契", icon = [[common\icons\BTNH017E.blp]], animation = "spell two",
                element = "fire", castRange = 0, radius = 235, halfWidth = 110, cd = 9, mp = 32, baseDmg = 115, comboBonus = .50,
                tip = "回身扫过周围 235 码。若有式神，同时收回它，扫过连线两侧各 110 码。重叠处只命中一次" },
            r = { id = "A098", name = "百灯夜行", icon = [[common\icons\BTNH017R.blp]], animation = "spell channel",
                element = "fire", aim = "area", castRange = 720, radius = 330, cd = 26, mp = 72, baseDmg = 350, interval = 12,
                tip = "在指定位置展开半径 330 码的灯阵，立即、0.6 秒、1.2 秒依次落火，造成 25%、25%、50% 伤害。可离阵移动" },
        },
    },
    H018 = {
        id = "H018", name = "红月之主·蕾咪", role = "vampire", roleLabel = "血印爆发",
        model = "Remilia", requiresClears = 1, -- 自机、挑战首领和工坊共用。
        combatStyle = "melee", styleLabel = "近战", tag = "敏捷 · 夜蝠留印 · 红月处刑",
        evoPassive = {
            id = "evo_h018", name = "夜宴", shortName = "夜宴", icon = [[common\icons\PASBTNH018.blp]],
            desc = "敏捷 +14、生命 +80。每三次施法命中，回复 6% 最大生命。群体和多段只记一次",
            card = { benefit = "敏捷 +14    生命 +80", trigger = "每三次施法命中，回复 6% 最大生命" },
            stats = { agi = 14, hp = 80 }, procKey = "evo_feast",
        },
        icon = [[common\icons\BTNH018Hero.blp]], primary = "agi", specWidget = "wave", recommendedForAI = false,
        base = { hp = 590, mp = 340, dmg = 34, armor = 4, physRes = 15, magRes = 12, atkInterval = 1.46, spd = 325, str = 18, agi = 23, int = 15 },
        perLevel = { hp = 82, mp = 24, dmg = 5.6, armor = 0.8, physRes = 9.5, magRes = 1.2, str = 2.4, agi = 4.6, int = 3.0 },
        aiScale = { hp = .74, dmg = .57, armor = .76, healPower = .55, floorGrowth = .04 },
        combo = { opener = "q", finisher = "e", name = "穿心", tip = "E 对血印目标增伤 50%" },
        skills = {
            q = { id = "A100", name = "夜蝠回廊", icon = [[common\icons\BTNH018Q.blp]], animation = "attack",
                element = "fire", aim = "area", castRange = 620, radius = 245, cd = 4.5, mp = 22, baseDmg = 106,
                tip = "蝠群掠过指定位置，对半径 245 码内的敌人造成伤害，留下 4 秒血印" },
            w = { id = "A101", name = "绯影瞬身", icon = [[common\icons\BTNH018W.blp]], animation = "spell three",
                element = "fire", aim = "dash", castRange = 480, halfWidth = 90, radius = 90, cd = 8, mp = 28, baseDmg = 88,
                tip = "化作绯影突进至多 480 码，撕裂路径两侧 90 码内的敌人" },
            e = { id = "A102", name = "绯棘庭园", icon = [[common\icons\BTNH018E.blp]], animation = "spell two",
                element = "fire", aim = "area", castRange = 650, radius = 270, cd = 10, mp = 34, baseDmg = 128, step = 9, comboBonus = .5,
                tip = "指定位置展开星阵，0.45 秒后荆棘刺穿半径 270 码内的敌人" },
            r = { id = "A103", name = "红月加冕", icon = [[common\icons\BTNH018R.blp]], animation = "spell slam",
                element = "fire", aim = "area", castRange = 730, radius = 380, cd = 28, mp = 78, baseDmg = 365, step = 19,
                tip = "展开红月双翼，蝠群先造成 25% 伤害。0.95 秒后光柱轰击半径 380 码内的敌人，造成 75% 伤害。施放后可移动" },
        },
    },
    H019 = {
        id = "H019", name = "苍穹圣剑·瑟蕾娅", role = "sky_valkyrie", roleLabel = "回旋星枪",
        model = "Serea",
        combatStyle = "ranged", styleLabel = "远程", tag = "智力 · 星痕叠层 · 天穹裁决",
        evoPassive = {
            id = "evo_h019", name = "星辉", shortName = "星辉", icon = [[common\icons\PASBTNH019.blp]],
            desc = "智力 +16、法力 +60。星痕每层使敌人受到你的技能伤害提高 7%（最多 3 层）",
            card = { benefit = "智力 +16    法力 +60", trigger = "星痕每层使技能伤害 +7%，最多 3 层" },
            stats = { int = 16, mp = 60 }, procKey = "evo_star",
        },
        icon = [[common\icons\BTNH019Hero.blp]], primary = "int", specWidget = "wave", recommendedForAI = false,
        base = { hp = 570, mp = 380, dmg = 35, armor = 3, physRes = 15, magRes = 12, atkInterval = 1.55, spd = 320, str = 16, agi = 18, int = 27 },
        perLevel = { hp = 80, mp = 28, dmg = 5.4, armor = 0.8, physRes = 9.5, magRes = 1.2, str = 2.3, agi = 3.4, int = 5.3 },
        aiScale = { hp = .74, dmg = .57, armor = .76, healPower = .55, floorGrowth = .04 },
        combo = { opener = "q", finisher = "e", name = "星落", tip = "E 引爆星痕，每层增伤 25%" },
        skills = {
            q = { id = "A105", name = "逐星回枪", icon = [[common\icons\BTNH019Q.blp]], animation = "spell one",
                element = "light", aim = "lane", castRange = 680, halfWidth = 135, radius = 0, cd = 4.4, mp = 22, baseDmg = 72,
                step = 8, markDur = 6, maxMarks = 3,
                tip = "向前掷出星枪 680 码，0.4 秒后折返至你的位置。去程与回程各命中一次，每次附加 1 层星痕（最多 3 层，持续 6 秒）" },
            w = { id = "A106", name = "星翼裁断", icon = [[common\icons\BTNH019W.blp]], animation = "spell three",
                element = "light", aim = "dash", castRange = 480, halfWidth = 95, radius = 95, cd = 8.0, mp = 28, baseDmg = 88,
                tip = "振翼突进至多 480 码并斩过路径，对命中的敌人附加 1 层星痕" },
            e = { id = "A107", name = "星陨环", icon = [[common\icons\BTNH019E.blp]], animation = "spell two",
                element = "light", aim = "area", castRange = 650, radius = 260, cd = 10, mp = 34, baseDmg = 108, step = 8, markBonus = .25,
                tip = "在指定位置召落星陨，0.4 秒后命中半径 260 码。引爆星痕，每层使本次伤害 +25% 并消耗层数" },
            r = { id = "A108", name = "天穹圣裁", icon = [[common\icons\BTNH019R.blp]], animation = "spell four",
                element = "light", aim = "area", castRange = 750, radius = 420, cd = 27, mp = 78, baseDmg = 318, step = 14, markBonus = .10,
                tip = "0.7 秒后巨剑贯落半径 420 码。每层星痕使本次伤害 +10%（觉醒 +20%），不消耗星痕" },
        },
    },
    H020 = {
        id = "H020", name = "渡雨使·听澜", model = "Tinglan", role = "rainweaver", roleLabel = "伞反合流",
        combatStyle = "melee", styleLabel = "近战", tag = "敏捷 · 倒影合斩 · 接雨化鲤",
        evoPassive = {
            id = "evo_h020", name = "集露", shortName = "集露", icon = [[common\icons\PASBTNH020.blp]],
            desc = "敏捷 +14、生命 +60。每三次技能命中获得 6% 生命护盾，持续 3 秒，E 冷却缩短 1 秒。每次施法最多计一次",
            card = { benefit = "敏捷 +14    生命 +60", trigger = "三次技能命中获得 6% 护盾，E 冷却 -1 秒" },
            stats = { agi = 14, hp = 60 }, procKey = "evo_dew",
        },
        icon = [[common\icons\BTNH020Hero.blp]], primary = "agi", specWidget = "wave", recommendedForAI = true,
        base = { hp = 606, mp = 326, dmg = 34, armor = 3, physRes = 16, magRes = 13, atkInterval = 1.40, spd = 336, str = 20, agi = 24, int = 15 },
        perLevel = { hp = 83, mp = 22, dmg = 5.60, armor = .80, physRes = 9.6, magRes = 1.25, str = 2.55, agi = 4.70, int = 2.34 },
        aiScale = { hp = .79, dmg = .56, armor = .79, healPower = .55, floorGrowth = .04 },
        combo = { opener = "e", finisher = "q", name = "合流", freeAim = true, tip = "倒影朝准星补一刃，交点可吃满两击" },
        skills = {
            q = { id = "A110", name = "剪雨", icon = [[common\icons\BTNH020Q.blp]], animation = "spell one",
                element = "water", aim = "lane", castRange = 640, halfWidth = 134, radius = 0, cd = 4.2, mp = 20, baseDmg = 108,
                echoRatio = .65, echoAwake = 1, echoReach = 1080, first = 3, steps = 5,
                tip = "挥伞向前送出穿透雨刃。消耗踏镜留下的倒影，由它朝准星补一刃，造成 65% 伤害。两刃可命中同一目标" },
            w = { id = "A111", name = "回澜伞", icon = [[common\icons\BTNH020W.blp]], animation = "spell two",
                element = "water", castRange = 0, radius = 294, cd = 7.5, mp = 22, baseDmg = 78,
                guardFrames = 11, reduction = .85, parryMult = 1.65,
                tip = "立刻开伞 0.55 秒，结束时挥出水浪。首击减伤 85% 并提前反击。格挡或接住金珠时水浪增伤 65%，刷新 Q" },
            e = { id = "A112", name = "踏镜", icon = [[common\icons\BTNH020E.blp]], animation = "spell three",
                element = "water", aim = "dash", castRange = 440, halfWidth = 88, radius = 0, cd = 7.8, mp = 22, baseDmg = 84,
                mirrorFrames = 80,
                tip = "踏水穿过敌人，原处留下 4 秒倒影。下一次 Q 与倒影合击。即使没有穿过敌人也能留影" },
            r = { id = "A113", name = "天河开阙", icon = [[common\icons\BTNH020R.blp]], animation = "spell four",
                element = "water", aim = "area", castRange = 675, radius = 400, cd = 27, mp = 75, baseDmg = 356,
                first = 5, second = 18, cue = 21, catch = 32, impact = 45, endFrame = 68,
                goldRatio = .35, goldAwake = .60,
                tip = "召出双鲤，0.25、0.90 和 2.25 秒各涌一波。首波刷新施法前冷却中的 W。金珠亮时开 W 接雨，终浪追加总伤害的 35%" },
        },
    },
}

-- 有明确半径的点目标默认画落点圈。单位锁定 / 自身施放无自由选点阶段。
function Balance.aimShape(skill, dragon)
    if not skill then return end
    local reach = dragon and skill.dragonRange or skill.castRange
    if not reach or reach <= 0 then return end
    local shape = dragon and skill.dragonAim or skill.aim
    if shape == "unit" then return end
    return shape or ((skill.radius or 0) > 0 and "area" or nil)
end

-- H015 从英雄当前位置出手，鼠标只定方向。物编圆形半径为零，R 的溅射半径另计。
-- 运行时预瞄、判定及离线 MDX 生成器均读取同一组尺寸。
Balance.fangAimOrder = {"q", "qWide", "w", "e", "r"}
function Balance.fangAim(slot, awakened)
    local key = (slot == "q" and awakened) and "qWide" or slot
    local cfg = Balance.heroes.H015.skills[key == "qWide" and "q" or key]
    if not cfg then return end
    return key, cfg.castRange, key == "qWide" and cfg.awakenedHalfAngle or cfg.halfAngle, cfg.halfWidth
end

Balance.comboWindow = 4
Balance.heroOrder = { "H001", "H004", "H005", "H007", "H008", "H009", "H010", "H011", "H012", "H013", "H014", "H015", "H016", "H017", "H018", "H019", "H020" }
Balance.defaultHeroId = "H008"
Balance.defaultAIPartnerId = "H004"

-- 手动选人可检查待改造英雄，伙伴、进化、验算与连招只使用技能齐备的英雄。
Balance.skillHeroOrder = {}
for _, id in ipairs(Balance.heroOrder) do
    if not Balance.heroes[id].reservedSkills then
        Balance.skillHeroOrder[#Balance.skillHeroOrder+1] = id
    end
end

-- 允许保留退场英雄的旧配置，选人、进化和伙伴候选只认当前上阵名单。
function Balance.isSelectableHero(hid)
    if not Balance.heroes[hid] then return false end
    for _, id in ipairs(Balance.heroOrder) do
        if id == hid then return true end
    end
    return false
end

-- UI 高亮与同步开局共用同一个结果。与霍克重名时优先用默认玩家英雄（剑仙）。
function Balance.getPartnerHeroId(requested, playerHero)
    if requested ~= playerHero and Balance.isSelectableHero(requested) and not Balance.heroes[requested].reservedSkills then return requested end
    for _, id in ipairs({Balance.defaultAIPartnerId, Balance.defaultHeroId}) do
        if id ~= playerHero and Balance.isSelectableHero(id) and not Balance.heroes[id].reservedSkills then return id end
    end
    for _, id in ipairs(Balance.skillHeroOrder) do
        if id ~= playerHero and Balance.heroes[id] then return id end
    end
end

---1F ~ 15F 精确怪物锚点（单人 + 1 AI 伙伴 = 1.0x 基准，经 1-25F 仿真闭环标定）
Balance.floorTable = {
    [1]  = { act = 1, mobHp = 420,   mobAtk = 36,  armor = 1,  count = 8,  eliteHp = 2.6, eliteAtk = 1.30 },
    [2]  = { act = 1, mobHp = 820,   mobAtk = 58,  armor = 2,  count = 9,  eliteHp = 2.7, eliteAtk = 1.32 },
    [3]  = { act = 1, mobHp = 1120,  mobAtk = 76,  armor = 3,  count = 10, eliteHp = 2.8, eliteAtk = 1.34 },
    [4]  = { act = 1, mobHp = 1650,  mobAtk = 100, armor = 4,  count = 11, eliteHp = 2.9, eliteAtk = 1.36 },
    [5]  = { act = 1, mobHp = 1950,  mobAtk = 115, armor = 5,  count = 4,  boss = { id = "Ucrl", name = "地穴暴君·噬骨领主", hp = 18500,  atk = 215, armor = 7,  shockMult = 2.15 } },
    [6]  = { act = 2, mobHp = 3100,  mobAtk = 148, armor = 6,  count = 12, eliteHp = 3.0, eliteAtk = 1.38 },
    [7]  = { act = 2, mobHp = 4050,  mobAtk = 178, armor = 7,  count = 13, eliteHp = 3.1, eliteAtk = 1.40 },
    [8]  = { act = 2, mobHp = 4350,  mobAtk = 225, armor = 8,  count = 14, eliteHp = 3.2, eliteAtk = 1.42 },
    [9]  = { act = 2, mobHp = 5400,  mobAtk = 265, armor = 9,  count = 15, eliteHp = 3.3, eliteAtk = 1.44 },
    [10] = { act = 2, mobHp = 5900,  mobAtk = 290, armor = 10, count = 5,  boss = { id = "Ulic", name = "霜骸大巫妖·克尔苏加德", hp = 62000,  atk = 470, armor = 12, shockMult = 2.25 } },
    [11] = { act = 3, mobHp = 6800,  mobAtk = 335, armor = 11, count = 15, eliteHp = 3.4, eliteAtk = 1.45 },
    [12] = { act = 3, mobHp = 8600,  mobAtk = 395, armor = 12, count = 16, eliteHp = 3.5, eliteAtk = 1.48 },
    [13] = { act = 3, mobHp = 10400, mobAtk = 455, armor = 13, count = 17, eliteHp = 3.6, eliteAtk = 1.50 },
    [14] = { act = 3, mobHp = 11400, mobAtk = 520, armor = 14, count = 18, eliteHp = 3.7, eliteAtk = 1.52 },
    [15] = { act = 3, mobHp = 12200, mobAtk = 550, armor = 15, count = 6,  boss = { id = "Nplh", name = "深渊魔王·玛诺洛斯", hp = 118000, atk = 760, armor = 17, shockMult = 2.30, phaseShieldPct = 0.50, shieldHpPct = 0.22 } },
}

---难度阶梯（N1 ~ N4）
Balance.difficulties = {
    [1] = { key = "N1", name = "N1 常规", hpMult = 1.00, atkMult = 1.00, shardMult = 1.00, earlyElite = false },
    [2] = { key = "N2", name = "N2 噩梦", hpMult = 1.25, atkMult = 1.15, shardMult = 1.25, earlyElite = false },
    [3] = { key = "N3", name = "N3 炼狱", hpMult = 1.55, atkMult = 1.32, shardMult = 1.55, earlyElite = true  },
    [4] = { key = "N4", name = "N4 深渊", hpMult = 1.95, atkMult = 1.52, shardMult = 2.00, earlyElite = true  },
}

---队伍规模缩放（humanCount, hasAI）
function Balance.getPartyScale(humanCount, hasAI)
    local h = math.max(1, math.floor(tonumber(humanCount) or 1))
    if h == 1 and not hasAI then
        return { hp = 0.76, count = 0.80, atk = 0.92, label = "孤狼模式", shardBonus = 0.20 }
    elseif h == 1 and hasAI then
        return { hp = 1.00, count = 1.00, atk = 1.00, label = "单人+AI伙伴", shardBonus = 0.00 }
    elseif h == 2 then
        return { hp = 1.12, count = 1.25, atk = 1.04, label = "双人协战", shardBonus = 0.08 }
    elseif h == 3 then
        return { hp = 1.42, count = 1.45, atk = 1.09, label = "三人协战", shardBonus = 0.14 }
    else
        return { hp = 1.72, count = 1.65, atk = 1.14, label = "四人满编", shardBonus = 0.20 }
    end
end

---获取任意层（含 16F+ 无尽层）的缩放后数值
function Balance.getFloorStats(floor, diffLevel, humanCount, hasAI)
    local f = math.max(1, math.floor(tonumber(floor) or 1))
    local diff = Balance.difficulties[diffLevel or 1] or Balance.difficulties[1]
    local party = Balance.getPartyScale(humanCount, hasAI)

    local row = Balance.floorTable[f]
    local mobHp, mobAtk, armor, count, eliteHp, eliteAtk, act, boss
    if row then
        act = row.act
        mobHp, mobAtk, armor, count = row.mobHp, row.mobAtk, row.armor, row.count
        eliteHp, eliteAtk = row.eliteHp or 3.2, row.eliteAtk or 1.45
        boss = row.boss
    else
        local ex = f - 15
        act = 3
        mobHp = math.floor(11400 * (1.24 ^ ex))
        mobAtk = math.floor(520 * (1.15 ^ ex))
        armor = math.floor(14 + ex * 1.5)
        count = math.min(26, 18 + ex)
        eliteHp, eliteAtk = 3.8, 1.55
        if f % 5 == 0 then
            boss = {
                id = "Nplh",
                name = "无尽渊主 · " .. tostring(f) .. "F",
                hp = math.floor(118000 * (1.32 ^ ex)),
                atk = math.floor(760 * (1.16 ^ ex)),
                armor = math.floor(17 + ex * 1.6),
                shockMult = 2.30,
                phaseShieldPct = 0.50,
                shieldHpPct = 0.24,
            }
        end
    end

    local scaledBoss = nil
    if boss then
        scaledBoss = {
            id = boss.id,
            name = boss.name,
            hp = math.max(100, math.floor(boss.hp * diff.hpMult * party.hp)),
            atk = math.max(10, math.floor(boss.atk * diff.atkMult * party.atk)),
            armor = boss.armor,
            physRes = math.floor((boss.armor or 5) * 3.0),
            magRes = math.min(45, math.floor((boss.armor or 5) * 1.8)),
            shockMult = boss.shockMult or 2.0,
            phaseShieldPct = boss.phaseShieldPct,
            shieldHpPct = boss.shieldHpPct,
        }
    end

    return {
        floor = f,
        act = act,
        isEndless = f > 15,
        mobHp = math.max(50, math.floor(mobHp * diff.hpMult * party.hp)),
        mobAtk = math.max(5, math.floor(mobAtk * diff.atkMult * party.atk)),
        armor = armor,
        physRes = math.floor(armor * 2.0),
        magRes = math.min(35, math.floor(armor * 1.4)),
        count = math.min(32, math.max(3, math.floor(count * party.count + 0.5))),
        eliteHpMult = eliteHp,
        eliteAtkMult = eliteAtk,
        boss = scaledBoss,
        stardustReward = math.floor((110 + f * 24) * (1 + (diffLevel or 1) * 0.08)),
    }
end

---4 格低权重基础装备 5 档数值表（AS6：只撑基础面板，总战力占比目标 20%~32%）
Balance.equipTiers = {
    [1] = { name = "普通", color = "cccccc", salvage = 40,  minFloor = 1,  maxFloor = 3 },
    [2] = { name = "优秀", color = "66ff66", salvage = 80,  minFloor = 2,  maxFloor = 6 },
    [3] = { name = "精良", color = "4fa8ff", salvage = 150, minFloor = 5,  maxFloor = 10 },
    [4] = { name = "史诗", color = "c066ff", salvage = 260, minFloor = 8,  maxFloor = 14 },
    [5] = { name = "传说", color = "ffaa00", salvage = 420, minFloor = 12, maxFloor = 999 },
}

Balance.equipSlotStats = {
    weapon = {
        [1] = { dmg = 10, primary = 3, atkIntervalReduce = 0.03 },
        [2] = { dmg = 18, primary = 6, atkIntervalReduce = 0.06 },
        [3] = { dmg = 28, primary = 9, atkIntervalReduce = 0.10 },
        [4] = { dmg = 42, primary = 13, atkIntervalReduce = 0.14 },
        [5] = { dmg = 56, primary = 18, atkIntervalReduce = 0.18 },
    },
    armor = {
        [1] = { hp = 110, armor = 1.5, physRes = 8,  magRes = 5 },
        [2] = { hp = 200, armor = 2.8, physRes = 16, magRes = 9 },
        [3] = { hp = 320, armor = 4.2, physRes = 28, magRes = 13 },
        [4] = { hp = 460, armor = 5.8, physRes = 44, magRes = 18 },
        [5] = { hp = 620, armor = 7.2, physRes = 65, magRes = 24 },
    },
    trinket = {
        [1] = { spellAmp = 5,  primary = 3,  magRes = 3 },
        [2] = { spellAmp = 9,  primary = 5,  crit = 2, magRes = 5 },
        [3] = { spellAmp = 13, primary = 7,  crit = 3, magRes = 8 },
        [4] = { spellAmp = 18, primary = 10, crit = 4, magRes = 11 },
        [5] = { spellAmp = 22, primary = 13, crit = 6, magRes = 15 },
    },
    boots = {
        [1] = { spd = 15, aspd = 5 },
        [2] = { spd = 24, aspd = 8 },
        [3] = { spd = 34, aspd = 12, cdr = 3 },
        [4] = { spd = 44, aspd = 15, cdr = 5 },
        [5] = { spd = 54, aspd = 18, cdr = 6 },
    },
}

---黑市商店与刷新定价
Balance.shop = {
    healFullCost = 90,
    reviveTokenCost = 220,
    skillPointTomeCost = 260,
    rerollDraftBaseCost = 60,
    rerollShopCost = 75,
    relicPriceByRarity = { [1] = 140, [2] = 210, [3] = 320, [4] = 460 },
    equipPriceByTier = { [1] = 90, [2] = 150, [3] = 240, [4] = 360, [5] = 520 },
}

---20 分钟无限刷潮生存进化总表（唯一事实源）
Balance.survival = {
    durationSec = 1200, -- 20 分钟总时长
    -- 多人围攻单体的效率高于清潮，给守关首领独立的队伍系数。
    bossPartyHp = { [2] = 1.55, [3] = 2.10, [4] = 2.70 },
    remi = { act = 3, id = "U0RM", name = Balance.heroes.H018.name, optional = true,
        hp = 820000, atk = 615, armor = 13, scale = 1.72, goldReward = 850 },
    bossSchedule = {
        { time = 300, act = 1, id = "U0SW", name = "冰丝蛛后·织夜", scale = 1.42,
          hp = 108000, atk = 215, armor = 6, shockMult = 2.05, goldReward = 420 },
        { time = 600, act = 2, id = "U0FR", name = "寒霜巫妖·凛烬", scale = 1.65,
          hp = 440000, atk = 465, armor = 11, shockMult = 2.15, goldReward = 650 },
        { time = 900, act = 3, id = "Nplh", name = "炼狱督军·深渊行刑者", scale = 1.44,
          hp = 950000, atk = 740, armor = 15, shockMult = 2.25, goldReward = 900 },
        { time = 1200, act = 3, isFinal = true, id = "Udre", name = "深渊魔王·终焉主宰", scale = 1.85,
          hp = 1950000, atk = 990, armor = 18, shockMult = 2.35, phaseShieldPct = 0.50, shieldHpPct = 0.22, goldReward = 1500 },
    },
    evolutionKills = { 30, 120, 240, 390, 570, 780 },
    evolutionRepeatStep = 240,
    evolutionTierBonus = { str = 6, agi = 6, int = 6, dmgPct = 8, spellAmp = 10, hp = 120 },
    skipEvolutionBonus = { str = 10, agi = 10, int = 10, hpPct = 6, spellAmp = 6 },
    awakenings = {
        H001 = { flag = "warlord_q_wave", label = "断岳", text = "Q 伤害提高 30%" },
        H004 = { flag = "hawke_e_shatter", label = "破甲", text = "E 额外造成 18% 易伤" },
        H005 = { flag = "dk_endless_flame", label = "龙心", text = "龙形技伤提高 28%，技能击杀回蓝" },
        H007 = { flag = "ranger_e_reset", label = "猎手", text = "W 增伤 25%，E 期间双暴率提高 20%" },
        H008 = { flag = "si_q_instant_giant", label = "破虚", text = "每次 Q 都召唤太虚巨剑" },
        H009 = { flag = "astral_q_prism", label = "棱镜", text = "Q 折射上限翻倍，增伤 30%" },
        H010 = { flag = "dafeiyu_q_parallel", label = "分流", text = "Q 同时射出三道激流" },
        H011 = { flag = "jinhsi_sun", label = "贯日", text = "龙息每枚印增伤提升至 40%" },
        H012 = { flag = "sg_mirror", label = "映月", text = "W 命中获得额外剑势，护盾强化" },
        H013 = { flag = "wing_trail", label = "余翎", text = "Q 回切为沿途敌人施加 1 秒减速" },
        H014 = { flag = "lamp_diagonal", label = "斜照", text = "W 在 0.4 秒后追加一次倾斜光路" },
        H018 = { flag = "red_eclipse", label = "月蚀", text = "R 光柱伤害由 75% 提升至 105%" },
        H020 = { flag = "rain_golden", label = "龙门", text = "接雨后 R 追加伤害由 35% 提升至 60%" },
    H019 = { flag = "sky_verdict", label = "天裁", text = "R 星痕每层增伤由 10% 提升至 20%" },
        H017 = { flag = "fox_finale", label = "千灯", text = "R 第三轮伤害由 50% 提升至 80%" },
        H016 = { flag = "crown_afterburn", label = "复燃", text = "R 弹道再爆伤害翻倍" },
        H015 = { flag = "frost_isolate", label = "崩解", text = "R 末轮只命中一名敌人时，该轮增伤 50%" },
    },
    events = {
        {time=25, duration=34, name="先遣猎杀", kind="twins",
            goal=2, gold=150, hint="追击头顶标有悬赏的两名精英，全队各得 150 金。"},
        {time=120, duration=40, name="流金星轨", kind="gold", route={1,2}, randomStart=true,
            goal=2, gold=420, hint="依次触碰两盏金灯，全队各得 420 金。"},
        {time=185, duration=34, name="守护星盘", kind="hold", route={5},
            goal=12, gold=240, hint="在中央收缩的青瓷环内累计驻守 12 秒，全队各得 240 金。"},
        {time=240, duration=45, name="裂隙封印", kind="rift", route={5},
            goal=8, radius=760, gold=300, reward="elite", hint="中央紫环 760 码内击杀 8 个普通敌人，逐个点亮封印。"},
        {time=420, duration=35, name="献祭之坛", kind="altar", route={4},
            channel=1.5, cost=.25, hint="西侧红晶内停留 1.5 秒，献出最大生命的 25% 换遗物。离圈取消，每人一次。"},
        {time=540, duration=45, name="双煞悬赏", kind="twins",
            goal=2, gold=700, reward="elite", hint="限时击杀两名标记精英，赢取遗物。"},
        {time=720, duration=42, name="星环收缩", kind="hold", route={5},
            goal=12, gold=900, hint="在中央接力驻守 12 秒，范围从 850 码缩至 300 码。"},
        {time=840, duration=45, name="深渊宝库", kind="vault", route={1,2,3}, randomStart=true,
            goal=3, gold=500, reward="boss", hint="按顺序点亮三盏金灯，全队获得双系遗物。"},
        {time=1020, duration=40, name="首领残影", kind="echo",
            goal=4, gold=1200, reward="elite", hint="轮流躲开四次追击，命中损失 15% 生命，最低保留 1 点。"},
        {time=1140, duration=40, name="终焉前夕", kind="hold", route={5},
            goal=8, gold=1500, reward="boss", hint="中央累计驻守 8 秒，争取决战前最后一件双系遗物。"},
    },
    tacticalTimes = { 60, 360, 660, 960 },
    comboWindow = 5,
    draftShieldPct = 0.30,
    draftShieldDuration = 4,
    masteryExp = 5000,
    masteryCap = 20,
    forgeCost = 5000,
    eliteRelicInterval = 3,
    horde = {
        spawnInterval = 2.5,
        initialBatchCount = 8,
        openingHpRatio = 0.30,
        reinforcementHpRatio = 0.62,
        maxAliveBase = 72,
        maxAliveCap = 96,
        eliteInterval = 20.0,
        fountainRadius = 260.0,
        fountainHpPctPerSec = 0.12,
        fountainMpPctPerSec = 0.15,
    },
}

---计算给定进化阶数对应的下一次杀敌阈值
function Balance.getNextEvolutionKills(stage)
    local st = math.max(0, math.floor(tonumber(stage) or 0))
    local tbl = Balance.survival.evolutionKills
    local idx = st + 1
    if tbl[idx] ~= nil then
        return tbl[idx]
    end
    local last = tbl[#tbl] or 600
    return last + (idx - #tbl) * (Balance.survival.evolutionRepeatStep or 400)
end

---计算 0..20 分钟任意时刻的无限刷潮与精英缩放数值
function Balance.getSurvivalStats(elapsedSec, diffLevel, humanCount, hasAI)
    local sec = math.max(0, tonumber(elapsedSec) or 0)
    local minute = math.min(20, math.floor(sec / 60) + 1)
    local act = minute <= 5 and 1 or (minute <= 12 and 2 or 3)
    local diff = Balance.difficulties[diffLevel or 1] or Balance.difficulties[1]
    local party = Balance.getPartyScale(humanCount, hasAI)

    local baseMobHp = 260 * (1.235 ^ (minute - 1))
    local baseMobAtk = 30 * (1.168 ^ (minute - 1))
    local armor = math.floor(1 + (minute - 1) * 0.8)
    local batchCount = math.min(17, 6 + math.floor((minute - 1) * 0.6))
    local maxAlive = math.min(Balance.survival.horde.maxAliveCap,
        math.floor((Balance.survival.horde.maxAliveBase + minute * 1.1) * math.min(1.45, 0.85 + party.count * 0.25)))
    local killGold = math.floor((10 + minute * 2.5) * (1 + (diffLevel or 1) * 0.08))
    local killExp = minute == 1 and 25 or math.floor(18 + minute * 5.5)

    return {
        minute = minute,
        act = act,
        mobHp = math.max(80, math.floor(baseMobHp * diff.hpMult * party.hp)),
        mobAtk = math.max(8, math.floor(baseMobAtk * diff.atkMult * party.atk)),
        armor = armor,
        physRes = math.floor(armor * 2.0),
        magRes = math.min(35, math.floor(armor * 1.4)),
        batchCount = math.max(3, math.floor(batchCount * math.max(1, party.count) + 0.5)),
        maxAlive = maxAlive,
        killGold = killGold,
        killExp = killExp,
        eliteHpMult = 5.0 + minute * 0.12,
        eliteAtkMult = 1.35 + minute * 0.02,
    }
end

---6 件极简金币直升装备（点击购买 Lv.1 -> 点击升级至 Lv.10 MAX）
Balance.simpleEquipOrder = { "weapon", "aspd_glove", "armor", "vamp_mask", "arcane_staff", "boots" }
Balance.simpleEquipMaxLevel = 10
Balance.simpleEquips = {
    weapon = {
        slot = "weapon",
        name = "狂战巨斧",
        shortName = "巨斧",
        icon = [[common\icons\BTNCommonBattleAxe.blp]],
        buyCost = 80,
        upgradeBaseCost = 100,
        upgradeStepCost = 65,
        perLevelStats = { dmg = 16, primary = 5 },
        maxBonusStats = { dmgPct = 18, crit = 10 },
        desc = "提升基础攻击与主属性",
        maxDesc = "MAX突破：额外攻击 +18%，暴击 +10%",
    },
    aspd_glove = {
        slot = "aspd_glove",
        name = "疾风战刃",
        shortName = "战刃",
        icon = [[common\icons\BTNCommonLongsword.blp]],
        buyCost = 80,
        upgradeBaseCost = 100,
        upgradeStepCost = 65,
        perLevelStats = { aspd = 14, atkIntervalReduce = 0.03 },
        maxBonusStats = { aspd = 40, atkIntervalReduce = 0.12 },
        desc = "大幅提升攻速并缩短基础攻击间隔",
        maxDesc = "MAX突破：攻速额外 +40%，攻间再降 0.12s",
    },
    armor = {
        slot = "armor",
        name = "泰坦重甲",
        shortName = "重甲",
        icon = [[common\icons\BTNCommonPlateArmor.blp]],
        buyCost = 80,
        upgradeBaseCost = 95,
        upgradeStepCost = 60,
        perLevelStats = { hp = 160, armor = 2, physRes = 10, magRes = 3 },
        maxBonusStats = { hp = 600, dmgReduce = 10 },
        desc = "提升最大生命与物抗/魔抗",
        maxDesc = "MAX突破：生命额外 +600，全伤减免 +10%",
    },
    vamp_mask = {
        slot = "vamp_mask",
        name = "嗜血魔面",
        shortName = "血面",
        icon = [[common\icons\BTNCommonIronHelm.blp]],
        buyCost = 90,
        upgradeBaseCost = 110,
        upgradeStepCost = 70,
        perLevelStats = { leech = 1.6, hp = 70, dmg = 5 },
        maxBonusStats = { leech = 6, dmgPct = 10 },
        desc = "提供全能吸血与续航生存",
        maxDesc = "MAX突破：全能吸血再 +6%，攻击 +10%",
    },
    arcane_staff = {
        slot = "arcane_staff",
        name = "秘法星杖",
        shortName = "星杖",
        icon = [[common\icons\BTNCommonArcaneStaff.blp]],
        buyCost = 90,
        upgradeBaseCost = 110,
        upgradeStepCost = 70,
        perLevelStats = { spellAmp = 9, cdr = 2.5, mp = 35 },
        maxBonusStats = { spellAmp = 25, spellCrit = 12, cdr = 8 },
        desc = "提升技能增伤、冷却缩减与法力上限",
        maxDesc = "MAX突破：技伤再 +25%，法暴 +12%，CDR +8%",
    },
    boots = {
        slot = "boots",
        name = "迅影神靴",
        shortName = "神靴",
        icon = [[common\icons\BTNCommonLeatherBoots.blp]],
        buyCost = 70,
        upgradeBaseCost = 90,
        upgradeStepCost = 55,
        perLevelStats = { spd = 12, crit = 2.5, spellCrit = 2.0 },
        maxBonusStats = { spd = 35, critDmg = 30, spellCritDmg = 30 },
        desc = "提升移动速度与物理/法术暴击率",
        maxDesc = "MAX突破：移速再 +35，双暴伤 +30%",
    },
}

---获取极简装备当前升至下一级所需金币（Lv.0->1 为 buyCost，满级返回 nil）
function Balance.getSimpleEquipCost(slot, curLevel)
    local def = Balance.simpleEquips[slot]
    if not def then
        return nil
    end
    local lv = math.max(0, math.floor(tonumber(curLevel) or 0))
    if lv >= Balance.simpleEquipMaxLevel then
        return nil
    end
    if lv == 0 then
        return def.buyCost
    end
    return def.upgradeBaseCost + (lv - 1) * def.upgradeStepCost
end

---计算指定槽位和等级（0..10）的极简装备累计属性表
function Balance.getSimpleEquipStats(slot, level, primaryAttr)
    local def = Balance.simpleEquips[slot]
    local lv = math.max(0, math.min(Balance.simpleEquipMaxLevel, math.floor(tonumber(level) or 0)))
    local out = {}
    if not def or lv <= 0 then
        return out
    end
    local pk = primaryAttr or "str"
    for k, v in pairs(def.perLevelStats) do
        local key = (k == "primary") and pk or k
        out[key] = (out[key] or 0) + v * lv
    end
    if lv >= Balance.simpleEquipMaxLevel and def.maxBonusStats then
        for k, v in pairs(def.maxBonusStats) do
            local key = (k == "primary") and pk or k
            out[key] = (out[key] or 0) + v
        end
    end
    return out
end

---属性商店（底部 6 格行囊）：三维属性装备与杀敌成长装备
Balance.armoryOrder = { "giant_belt", "wind_feather", "sage_diadem", "soul_edge", "shadow_quiver", "arcane_orb" }
Balance.armoryKillCap = 60
Balance.armoryItems = {
    giant_belt = {
        id = "giant_belt",
        name = "巨力腰带",
        shortName = "力量",
        icon = [[common\icons\BTNCommonRuneBelt.blp]],
        kind = "level",
        maxLevel = 5,
        buyCost = 90,
        upgradeBaseCost = 90,
        upgradeStepCost = 55,
        perLevelStats = { str = 10 },
        desc = "每级提升力量 +10，满级共 +50。",
    },
    wind_feather = {
        id = "wind_feather",
        name = "逐风羽饰",
        shortName = "敏捷",
        icon = [[common\icons\BTNCommonWarBow.blp]],
        kind = "level",
        maxLevel = 5,
        buyCost = 90,
        upgradeBaseCost = 90,
        upgradeStepCost = 55,
        perLevelStats = { agi = 10 },
        desc = "每级提升敏捷 +10，满级共 +50。",
    },
    sage_diadem = {
        id = "sage_diadem",
        name = "贤者星冠",
        shortName = "智力",
        icon = [[common\icons\BTNCommonSunAmulet.blp]],
        kind = "level",
        maxLevel = 5,
        buyCost = 90,
        upgradeBaseCost = 90,
        upgradeStepCost = 55,
        perLevelStats = { int = 10 },
        desc = "每级提升智力 +10，满级共 +50。",
    },
    soul_edge = {
        id = "soul_edge",
        name = "噬魂战刃",
        shortName = "力魂",
        icon = [[common\icons\BTNCommonBattleAxe.blp]],
        kind = "kill",
        stat = "str",
        perKill = 1,
        cap = 60,
        cost = 140,
        desc = "购买后每击杀 1 个敌人永久 +1 力量（上限 +60）。",
    },
    shadow_quiver = {
        id = "shadow_quiver",
        name = "影猎箭袋",
        shortName = "敏魂",
        icon = [[common\icons\BTNCommonLongsword.blp]],
        kind = "kill",
        stat = "agi",
        perKill = 1,
        cap = 60,
        cost = 140,
        desc = "购买后每击杀 1 个敌人永久 +1 敏捷（上限 +60）。",
    },
    arcane_orb = {
        id = "arcane_orb",
        name = "秘魂法珠",
        shortName = "智魂",
        icon = [[common\icons\BTNCommonArcaneStaff.blp]],
        kind = "kill",
        stat = "int",
        perKill = 1,
        cap = 60,
        cost = 140,
        desc = "购买后每击杀 1 个敌人永久 +1 智力（上限 +60）。",
    },
}

---获取属性商店装备当前升至下一级/购入所需金币（满级或已拥有返回 nil）
function Balance.getArmoryItemCost(itemId, curLevel)
    local def = Balance.armoryItems[itemId]
    if not def then
        return nil
    end
    local lv = math.max(0, math.floor(tonumber(curLevel) or 0))
    if def.kind == "kill" then
        if lv >= 1 then
            return nil
        end
        return def.cost
    end
    local maxLv = def.maxLevel or 5
    if lv >= maxLv then
        return nil
    end
    if lv == 0 then
        return def.buyCost
    end
    return (def.upgradeBaseCost or 80) + (lv - 1) * (def.upgradeStepCost or 50)
end

---计算属性商店单件装备在给定等级/击杀数下提供的三维属性
function Balance.getArmoryItemStats(itemId, level, kills)
    local def = Balance.armoryItems[itemId]
    local out = {}
    if not def then
        return out
    end
    local lv = math.max(0, math.floor(tonumber(level) or 0))
    if lv <= 0 then
        return out
    end
    if def.kind == "kill" then
        local cap = def.cap or Balance.armoryKillCap or 60
        local stacks = math.max(0, math.min(cap, math.floor(tonumber(kills) or 0) * (def.perKill or 1)))
        if stacks > 0 and def.stat then
            out[def.stat] = (out[def.stat] or 0) + stacks
        end
        return out
    end
    local maxLv = def.maxLevel or 5
    local eff = math.min(lv, maxLv)
    if def.perLevelStats then
        for k, v in pairs(def.perLevelStats) do
            out[k] = (out[k] or 0) + v * eff
        end
    end
    return out
end

---护甲减伤计算工具（供战斗与数值测试共用）
function Balance.armorMitigation(armor)
    local a = tonumber(armor) or 0
    if a >= 0 then
        local mit = 1.0 / (1.0 + Balance.combat.armorK * a)
        return math.max(Balance.combat.minArmorMit, mit)
    end
    local mult = 2.0 - (1.0 / (1.0 + Balance.combat.armorK * (-a)))
    return math.min(Balance.combat.maxNegArmorMult, mult)
end

return Balance
