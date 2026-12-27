---《碎渊高塔 / Astral Spire》构筑内容库：35 遗物 + 5 大羁绊 + 祝福池 + 4 格基础装备模板
local Content = {}

---五大流派羁绊（2 / 4 / 6 件激活质变）
Content.synergies = {
    flame = {
        id = "flame",
        name = "炽焰焚灭",
        color = "ff6b35",
        vfx = [[common\models\VfxSpellFireBurst.mdx]],
        tiers = {
            [2] = { desc = "强化所有技能的伤害。", attrs = { spellAmp = 14 }, burnPct = 0.12 },
            [4] = { desc = "每施法 3 次，在目标点引发烈焰爆震，倍率 55%。", attrs = { spellAmp = 28, dmgPct = 10 }, burnPct = 0.22, burstEvery = 3, burstMult = 0.55 },
            [6] = { desc = "每施法 2 次，在目标点引发烈焰爆震，倍率 95%。", attrs = { spellAmp = 45, spellCrit = 18, dmgPct = 18 }, burnPct = 0.35, burstEvery = 2, burstMult = 0.95 },
        },
    },
    thunder = {
        id = "thunder",
        name = "疾雷连斩",
        color = "5ce1e6",
        vfx = [[common\models\VfxSlashCross.mdx]],
        tiers = {
            [2] = { desc = "每施法 4 次，落雷击中 1 个目标，倍率 45%。", attrs = { aspd = 18 }, boltEvery = 4, boltMult = 0.45 },
            [4] = { desc = "每施法 3 次，落雷击中 1 个目标，倍率 72%，冷却减少 0.3 秒。", attrs = { aspd = 32, crit = 12, atkIntervalReduce = 0.08 }, boltEvery = 3, boltMult = 0.72, cdrRefund = 0.3 },
            [6] = { desc = "每施法 2 次，落雷最多击中 3 个目标，倍率 105%，冷却减少 0.5 秒。", attrs = { aspd = 50, crit = 22, critDmg = 30, atkIntervalReduce = 0.16 }, boltEvery = 2, boltMult = 1.05, cdrRefund = 0.5 },
        },
    },
    frost = {
        id = "frost",
        name = "极寒霜狱",
        color = "74c0fc",
        vfx = [[common\models\VfxSpellFrostNova.mdx]],
        tiers = {
            [2] = { desc = "同时强化攻击、物理抗性与魔法抗性。", attrs = { armor = 4, physRes = 12, magRes = 6, dmgPct = 12 }, novaEvery = 0 },
            [4] = { desc = "每施法 4 次，在自身周围释放寒霜新星，倍率 65%。", attrs = { armor = 8, physRes = 26, magRes = 12, critDmg = 28, spellCritDmg = 28, dmgPct = 20 }, novaEvery = 4, novaMult = 0.65 },
            [6] = { desc = "每施法 3 次，寒霜新星冻结周围敌人 1.2 秒，倍率 105%。", attrs = { armor = 14, physRes = 45, magRes = 18, dmgReduce = 16, critDmg = 45, spellCritDmg = 45, dmgPct = 32 }, novaEvery = 3, novaMult = 1.05 },
        },
    },
    blood = {
        id = "blood",
        name = "嗜血狂战",
        color = "e03131",
        vfx = [[common\models\VfxSlashHeavyCleave.mdx]],
        tiers = {
            [2] = { desc = "击杀回复最大生命的 4%。", attrs = { leech = 6, hp = 180 }, killHealPct = 0.04 },
            [4] = { desc = "击杀回血 7%。生命越低，额外伤害越高，最高 30%。", attrs = { leech = 12, hp = 380, dmgPct = 18 }, killHealPct = 0.07, lowHpAmp = 0.30 },
            [6] = { desc = "击杀回血 10%，残血增伤至多 50%。首次阵亡时复活并恢复 25% 生命。", attrs = { leech = 18, hp = 680, dmgPct = 32, armor = 6 }, killHealPct = 0.10, lowHpAmp = 0.50, cheatDeath = true },
        },
    },
    arcane = {
        id = "arcane",
        name = "秘法洪流",
        color = "cc5de8",
        vfx = [[common\models\VfxSpellArcaneOrb.mdx]],
        tiers = {
            [2] = { desc = "缩短技能冷却并提高技能伤害。", attrs = { cdr = 10, spellAmp = 12 }, echoChance = 0 },
            [4] = { desc = "每施法 3 次，奥术齐射最多击中 3 个目标，倍率 60%。", attrs = { cdr = 20, spellAmp = 25, spellCrit = 10 }, echoEvery = 3, echoMult = 0.60 },
            [6] = { desc = "每施法 2 次，奥术齐射最多击中 5 个目标，倍率 90%。", attrs = { cdr = 32, spellAmp = 44, spellCrit = 20 }, echoEvery = 2, echoMult = 0.90 },
        },
    },
}

Content.synergyOrder = { "flame", "thunder", "frost", "blood", "arcane" }

---35 件遗物（每流派 6 件单标签 + 5 件传说双标签）
Content.relics = {
    -- 炽焰 (6)
    { id = "r_flame_1", name = "余烬火石", tags = { "flame" }, rarity = 1, attrs = { dmg = 14, spellAmp = 8 }, desc = "攻击 +14，技能增伤 +8%" },
    { id = "r_flame_2", name = "火蜥蜴之牙", tags = { "flame" }, rarity = 1, attrs = { str = 8, int = 8, spellAmp = 10 }, desc = "力/智 +8，技能增伤 +10%" },
    { id = "r_flame_3", name = "熔核吊坠", tags = { "flame" }, rarity = 2, attrs = { dmg = 26, spellCrit = 8 }, desc = "攻击 +26，法术暴击 +8%" },
    { id = "r_flame_4", name = "炎魔指环", tags = { "flame" }, rarity = 2, attrs = { spellAmp = 18, hp = 160 }, desc = "技能增伤 +18%，生命 +160" },
    { id = "r_flame_5", name = "烈日圣杯", tags = { "flame" }, rarity = 3, attrs = { dmgPct = 14, spellAmp = 22 }, desc = "攻击 +14%，技能增伤 +22%" },
    { id = "r_flame_6", name = "焚天龙鳞", tags = { "flame" }, rarity = 4, attrs = { dmgPct = 22, spellAmp = 30, physRes = 10 }, desc = "攻击 +22%，技能增伤 +30%，物抗 +10" },
    -- 疾雷 (6)
    { id = "r_thunder_1", name = "静电护腕", tags = { "thunder" }, rarity = 1, attrs = { aspd = 12, agi = 8, atkIntervalReduce = 0.04 }, desc = "攻速 +12%，敏捷 +8，攻间 -0.04s" },
    { id = "r_thunder_2", name = "雷鸟羽箭", tags = { "thunder" }, rarity = 1, attrs = { crit = 7, dmg = 12 }, desc = "暴击 +7%，攻击 +12" },
    { id = "r_thunder_3", name = "风暴线圈", tags = { "thunder" }, rarity = 2, attrs = { aspd = 20, crit = 9, atkIntervalReduce = 0.07 }, desc = "攻速 +20%，暴击 +9%，攻间 -0.07s" },
    { id = "r_thunder_4", name = "雷霆战鼓", tags = { "thunder" }, rarity = 2, attrs = { spd = 28, dmg = 24, aspd = 14 }, desc = "移速 +28，攻击 +24，攻速 +14%" },
    { id = "r_thunder_5", name = "苍穹雷印", tags = { "thunder" }, rarity = 3, attrs = { crit = 14, critDmg = 28, aspd = 18, atkIntervalReduce = 0.10 }, desc = "暴击 +14%，暴伤 +28%，攻速 +18%，攻间 -0.10s" },
    { id = "r_thunder_6", name = "灭世雷核", tags = { "thunder" }, rarity = 4, attrs = { crit = 18, critDmg = 40, dmgPct = 18 }, desc = "暴击 +18%，暴伤 +40%，攻击 +18%" },
    -- 极寒 (6)
    { id = "r_frost_1", name = "霜纹徽章", tags = { "frost" }, rarity = 1, attrs = { armor = 3, physRes = 8, magRes = 4, hp = 140 }, desc = "物抗 +8，魔抗 +4%，生命 +140" },
    { id = "r_frost_2", name = "冰晶棱镜", tags = { "frost" }, rarity = 1, attrs = { int = 10, spellCrit = 6 }, desc = "智力 +10，法术暴击 +6%" },
    { id = "r_frost_3", name = "永冻胸针", tags = { "frost" }, rarity = 2, attrs = { armor = 5, physRes = 15, magRes = 6, hp = 260, dmgReduce = 6 }, desc = "物抗 +15，魔抗 +6%，生命 +260，减伤 +6%" },
    { id = "r_frost_4", name = "凛冬号角", tags = { "frost" }, rarity = 2, attrs = { critDmg = 24, spellCritDmg = 24, armor = 4, physRes = 12 }, desc = "双暴伤 +24%，物抗 +12" },
    { id = "r_frost_5", name = "冰霜之心", tags = { "frost" }, rarity = 3, attrs = { hp = 420, armor = 7, physRes = 24, magRes = 10, spellAmp = 18 }, desc = "生命 +420，物抗 +24，魔抗 +10%，技伤 +18%" },
    { id = "r_frost_6", name = "极北王冠", tags = { "frost" }, rarity = 4, attrs = { hp = 560, armor = 10, physRes = 35, magRes = 15, dmgReduce = 12, spellAmp = 24 }, desc = "生命 +560，物抗 +35，魔抗 +15%，减伤 +12%，技伤 +24%" },
    -- 嗜血 (6)
    { id = "r_blood_1", name = "血狼之牙", tags = { "blood" }, rarity = 1, attrs = { leech = 4, dmg = 14 }, desc = "吸血 +4%，攻击 +14" },
    { id = "r_blood_2", name = "铁血绑带", tags = { "blood" }, rarity = 1, attrs = { hp = 180, str = 9 }, desc = "生命 +180，力量 +9" },
    { id = "r_blood_3", name = "猩红圣契", tags = { "blood" }, rarity = 2, attrs = { leech = 7, hp = 260, dmg = 18 }, desc = "吸血 +7%，生命 +260，攻击 +18" },
    { id = "r_blood_4", name = "狂战头骨", tags = { "blood" }, rarity = 2, attrs = { dmgPct = 14, crit = 8 }, desc = "攻击 +14%，暴击 +8%" },
    { id = "r_blood_5", name = "饮血战旗", tags = { "blood" }, rarity = 3, attrs = { leech = 9, dmgPct = 18, hp = 360 }, desc = "吸血 +9%，攻击 +18%，生命 +360" },
    { id = "r_blood_6", name = "不灭魔血", tags = { "blood" }, rarity = 4, attrs = { hp = 680, dmgPct = 24, leech = 10 }, desc = "生命 +680，攻击 +24%，吸血 +10%" },
    -- 秘法 (6)
    { id = "r_arcane_1", name = "秘法沙漏", tags = { "arcane" }, rarity = 1, attrs = { cdr = 6, int = 8 }, desc = "冷却缩减 +6%，智力 +8" },
    { id = "r_arcane_2", name = "星尘卷轴", tags = { "arcane" }, rarity = 1, attrs = { spellAmp = 12, mp = 80, magRes = 6 }, desc = "技能增伤 +12%，法力 +80，魔抗 +6%" },
    { id = "r_arcane_3", name = "虚空法球", tags = { "arcane" }, rarity = 2, attrs = { cdr = 10, spellAmp = 16 }, desc = "冷却缩减 +10%，技能增伤 +16%" },
    { id = "r_arcane_4", name = "共鸣魔典", tags = { "arcane" }, rarity = 2, attrs = { spellCrit = 10, spellCritDmg = 24 }, desc = "法术暴击 +10%，法术暴伤 +24%" },
    { id = "r_arcane_5", name = "星界法典", tags = { "arcane" }, rarity = 3, attrs = { cdr = 14, spellAmp = 26, int = 18, magRes = 12 }, desc = "冷却缩减 +14%，技伤 +26%，智力 +18，魔抗 +12%" },
    { id = "r_arcane_6", name = "时空秘钥", tags = { "arcane" }, rarity = 4, attrs = { cdr = 18, spellAmp = 34, spellCrit = 14 }, desc = "冷却缩减 +18%，技能增伤 +34%，法暴 +14%" },
    -- 传说双标签遗物 (5)
    { id = "r_dual_1", name = "雷火太极印", tags = { "flame", "thunder" }, rarity = 4, attrs = { dmgPct = 16, spellAmp = 24, aspd = 18 }, desc = "[炽焰+疾雷] 攻击 +16%，技伤 +24%，攻速 +18%" },
    { id = "r_dual_2", name = "冰火双生冠", tags = { "flame", "frost" },   rarity = 4, attrs = { spellAmp = 28, physRes = 16, hp = 320 }, desc = "[炽焰+极寒] 技伤 +28%，物抗 +16，生命 +320" },
    { id = "r_dual_3", name = "血雷战斧纹", tags = { "blood", "thunder" }, rarity = 4, attrs = { dmgPct = 20, crit = 14, leech = 8 }, desc = "[嗜血+疾雷] 攻击 +20%，暴击 +14%，吸血 +8%" },
    { id = "r_dual_4", name = "寒渊秘法镜", tags = { "frost", "arcane" },  rarity = 4, attrs = { cdr = 14, physRes = 16, spellCritDmg = 32 }, desc = "[极寒+秘法] 冷却缩减 +14%，物抗 +16，法暴伤 +32%" },
    { id = "r_dual_5", name = "绯红奥术核", tags = { "blood", "arcane" },  rarity = 4, attrs = { hp = 420, spellAmp = 28, leech = 8 }, desc = "[嗜血+秘法] 生命 +420，技伤 +28%，吸血 +8%" },
}

---通用技能祝福 + 5 位英雄专属改造祝福
Content.blessings = {
    -- 通用祝福 (8)
    { id = "b_gen_power",   hero = nil, title = "战意凝聚", rarity = 2, attrs = { dmgPct = 15, dmg = 18 }, desc = "攻击 +18，总攻击 +15%" },
    { id = "b_gen_arcane",  hero = nil, title = "秘能涌动", rarity = 2, attrs = { spellAmp = 22, cdr = 8 }, desc = "技能增伤 +22%，冷却缩减 +8%" },
    { id = "b_gen_vital",   hero = nil, title = "巨灵体魄", rarity = 2, attrs = { hp = 320, armor = 5, physRes = 14 }, desc = "最大生命 +320，物抗 +14" },
    { id = "b_gen_crit",    hero = nil, title = "弱点洞悉", rarity = 3, attrs = { crit = 12, spellCrit = 12, critDmg = 25 }, desc = "双暴击 +12%，暴伤 +25%" },
    { id = "b_gen_swift",   hero = nil, title = "疾行韵律", rarity = 2, attrs = { aspd = 22, atkIntervalReduce = 0.08, spd = 30, cdr = 6 }, desc = "攻速 +22%，攻间 -0.08s，移速 +30，CDR +6%" },
    { id = "b_gen_leech",   hero = nil, title = "汲魂刃纹", rarity = 2, attrs = { leech = 7, hp = 200 }, desc = "吸血 +7%，最大生命 +200" },
    { id = "b_gen_aegis",   hero = nil, title = "圣殿加护", rarity = 3, attrs = { dmgReduce = 10, armor = 7, physRes = 20, magRes = 12, hp = 280 }, desc = "减伤 +10%，物抗 +20，魔抗 +12%，生命 +280" },
    { id = "b_gen_mastery", hero = nil, title = "武艺精进", rarity = 3, grantSkillPoint = 1, attrs = { dmgPct = 10, spellAmp = 10 }, desc = "立刻获得 +1 技能点，全伤害 +10%" },

    -- 通用机制祝福与高风险禁忌契约 (10，全部带实战主动触发机制！)
    { id = "b_mech_chain",      hero = nil, pool = "tactical", title = "【机制】雷链传导", rarity = 3, flag = "mech_chain_bolt", attrs = { spellAmp = 10 }, icon = [[common\icons\BTNCommonArcaneStaff.blp]], desc = "技能增伤 +10%\n命中后向附近敌人传导 45% 雷伤\n每 0.5 秒最多一次" },
    { id = "b_mech_execute",    hero = nil, pool = "tactical", title = "【机制】星穹斩杀", rarity = 3, flag = "mech_execute", attrs = { crit = 8 }, icon = [[common\icons\BTNCommonBattleAxe.blp]], desc = "暴击率 +8%\n敌人生命低于 32% 时增伤 42%\n对首领改为增伤 20%" },
    { id = "b_mech_nova",       hero = nil, pool = "tactical", title = "【机制】寒霜施法环", rarity = 2, flag = "mech_cast_nova", attrs = { physRes = 6 }, icon = [[common\icons\BTNCommonRubyRing.blp]], desc = "物抗 +6\n每施放 3 次技能引爆霜环\n周围 360 码敌人减速 35%，持续 2 秒" },
    { id = "b_mech_overclock",  hero = nil, pool = "tactical", title = "【机制】星核超频", rarity = 3, flag = "mech_crit_cdr", attrs = { cdr = 12 }, icon = [[common\icons\BTNCommonRuneBelt.blp]], desc = "冷却缩减 +12%\n法术暴击缩短技能冷却 0.45 秒\n每 0.5 秒最多一次" },
    { id = "b_mech_glass",      hero = nil, pool = "tactical", title = "【禁忌】狂厄双刃", rarity = 4, flag = "mech_glass_cannon", attrs = { dmgPct = 34, spellAmp = 34, hp = -140 }, icon = [[common\icons\BTNCommonLongsword.blp]], desc = "攻击与技伤各 +34%\n最大生命 -140\n与「星甲反震」互斥" },
    { id = "b_mech_thorns",     hero = nil, pool = "tactical", title = "【机制】星甲反震", rarity = 2, flag = "mech_thorns_burst", attrs = { physRes = 10, dmgReduce = 6 }, icon = [[common\icons\BTNCommonTowerShield.blp]], desc = "物抗 +10，减伤 +6%\n受击后反震周围 260 码敌人\n与「狂厄双刃」互斥" },
    { id = "b_mech_orbit",      hero = nil, pool = "tactical", title = "【机制】御星追猎", rarity = 3, flag = "mech_auto_orb", attrs = { spd = 25 }, icon = [[common\icons\BTNCommonWarBow.blp]], desc = "移速 +25\n每 3 秒自动轰击最近敌人\n范围 950 码" },
    { id = "b_mech_siphon",     hero = nil, pool = "tactical", title = "【机制】灵能虹吸", rarity = 2, flag = "mech_kill_siphon", attrs = { mp = 60 }, icon = [[common\icons\BTNCommonHealthPotion.blp]], desc = "法力上限 +60\n击杀回 7% 血、14% 蓝，提速 2 秒\n与「极速咏唱」互斥" },
    { id = "b_mech_bosskiller", hero = nil, pool = "tactical", title = "【机制】破阵弑神", rarity = 3, flag = "mech_boss_slayer", attrs = { dmgPct = 10 }, icon = [[common\icons\BTNCommonSunAmulet.blp]], desc = "攻击 +10%\n对精英、首领和共振核心\n额外造成 26% 伤害" },
    { id = "b_mech_mana_surge", hero = nil, pool = "tactical", title = "【禁忌】极速咏唱", rarity = 4, flag = "mech_mana_surge", attrs = { cdr = 18, spellCrit = 14, physRes = -6 }, icon = [[common\icons\BTNCommonManaPotion.blp]], desc = "冷却缩减 +18%，法暴 +14%\n耗蓝 -25%，物抗 -6\n与「灵能虹吸」互斥" },

    -- H001 斗神·破军专属
    { id = "b_h001_q", hero = "H001", title = "【觉醒】浴血狂澜", rarity = 4, flag = "warlord_q_wave", attrs = { dmgPct = 16 }, desc = "Q 断岳蓄力斩附带额外烈焰冲击波，伤害 +30%" },
    { id = "b_h001_w", hero = "H001", title = "【觉醒】余震碎岳", rarity = 4, flag = "warlord_w_aftershock", attrs = { hp = 260 }, desc = "W 破阵跃击落地后触发二次余震，碎甲易伤 +12%" },

    -- H004 铁幕统帅·霍克专属（主角或 AI 均可受益）
    { id = "b_h004_w", hero = "H004", title = "【觉醒】不朽壁垒", rarity = 4, flag = "hawke_w_fortress", attrs = { armor = 8, hp = 360 }, desc = "W 圣盾壁垒护盾与群疗效果提升 40%" },
    { id = "b_h004_e", hero = "H004", title = "【觉醒】震慑战吼", rarity = 4, flag = "hawke_e_shatter", attrs = { dmgReduce = 10 }, desc = "E 威慑破甲使目标承受全队伤害额外 +18%" },

    -- H005 赤龙骑士专属
    { id = "b_h005_d", hero = "H005", title = "【觉醒】永燃龙心", rarity = 4, flag = "dk_endless_flame", attrs = { spellAmp = 20 }, desc = "龙形态技能伤害 +28%，击杀回复 12% 法力延长变身" },
    { id = "b_h005_q", hero = "H005", title = "【觉醒】双翼风暴", rarity = 4, flag = "dk_breath_nova", attrs = { int = 16 }, desc = "Q 技能必定附着烈焰并额外引发一次范围火爆" },

    -- H007 逐风游侠专属
    { id = "b_h007_q", hero = "H007", title = "【觉醒】回旋箭羽", rarity = 4, flag = "ranger_q_return", attrs = { agi = 16 }, desc = "Q 穿风贯矢折返造成 60% 二次伤害并自动叠印" },
    { id = "b_h007_e", hero = "H007", title = "【觉醒】猎手本能", rarity = 4, flag = "ranger_e_reset", attrs = { crit = 14 }, desc = "E 灵风步期间技能暴击率 +20%，W 箭雨伤害 +25%" },

    -- H008 青莲剑仙专属
    { id = "b_h008_q", hero = "H008", title = "【觉醒】一剑破虚", rarity = 4, flag = "si_q_instant_giant", attrs = { spellAmp = 22 }, desc = "Q 一剑开莲每次都召唤巨剑，巨剑伤害再提高 15%" },
    { id = "b_h008_w", hero = "H008", title = "【觉醒】太极剑轮", rarity = 4, flag = "si_w_twin_blades", attrs = { aspd = 20 }, desc = "W 两仪引潮同时释放雷火双旋，追加离火伤害触发过载" },

    -- H009 星穹圣女·露米娜专属
    { id = "b_h009_q", hero = "H009", title = "【觉醒】万花折射", rarity = 4, flag = "astral_q_prism", attrs = { spellAmp = 22 }, desc = "Q 星芒折射光束翻倍且对主目标触发二次折射，伤害 +30%" },
    { id = "b_h009_w", hero = "H009", title = "【觉醒】星陨引力", rarity = 4, flag = "astral_w_burn", attrs = { spellAmp = 16, cdr = 8 }, desc = "W 星穹引力环范围 +30%，引爆后留下 3 段灼烧星阵持续伤害" },
    { id = "b_h009_r", hero = "H009", title = "【觉醒】永恒极光", rarity = 4, flag = "astral_r_eternal", attrs = { int = 18, spellCrit = 10 }, desc = "R 头部光波扫射持续 +1.0 秒（最高 5.0 秒），每段叠加 6% 易伤" },

    -- H010 深海蓝鲸·大肥鱼专属（DeepSeek 思维链 × 水系流派觉醒）
    { id = "b_h010_q", hero = "H010", title = "【觉醒】并行推理", rarity = 4, flag = "dafeiyu_q_parallel", attrs = { spellAmp = 20 }, desc = "Q 涌泉激流额外扇形齐射 2 道高压副水箭，Q 伤害 +28%" },
    { id = "b_h010_w", hero = "H010", title = "【觉醒】长上下文漩涡", rarity = 4, flag = "dafeiyu_w_context", attrs = { spellAmp = 16, cdr = 8 }, desc = "W 思维漩涡范围 +28%，引爆后保留 3 段深海余波持续水系轰击" },
    { id = "b_h010_r", hero = "H010", title = "【觉醒】满血 R1·鲸吞万象", rarity = 4, flag = "dafeiyu_r_r1", attrs = { int = 18, spellCrit = 10 }, desc = "R 巨鲸吞海终段附加 35% 深渊易伤并返还 25% R 冷却" },

    { id = "b_h011_w", hero = "H011", title = "【觉醒】龙鳞", rarity = 4, flag = "jinhsi_scale", attrs = { cdr = 8 }, desc = "游龙护身的护盾提高至最大生命的 22%" },
    { id = "b_h011_e", hero = "H011", title = "【觉醒】贯日", rarity = 4, flag = "jinhsi_sun", attrs = { int = 14 }, desc = "贯日龙息每枚印增伤提升至 40%" },
    { id = "b_h012_q", hero = "H012", title = "【觉醒】流光缀影", rarity = 4, flag = "sg_glint", attrs = { agi = 12 }, desc = "Q 命中多得 1 点剑势，明心境 Q 增伤提高至 60%" },
    { id = "b_h012_w", hero = "H012", title = "【觉醒】双影映月", rarity = 4, flag = "sg_mirror", attrs = { cdr = 8 }, desc = "W 命中多得 1 点剑势，照影护盾增至最大生命的 22%" },
    { id = "b_h012_e", hero = "H012", title = "【觉醒】青溟无尽", rarity = 4, flag = "sg_return", attrs = { spellCrit = 10 }, desc = "E 每点剑势增伤提高至 16%，满势施放后保留 2 点剑势" },
    { id = "b_h013_q", hero = "H013", title = "【觉醒】余翎", rarity = 4, flag = "wing_trail", attrs = { agi = 14 }, desc = "Q 回切使沿途小怪减速 30%，持续 1 秒" },
    { id = "b_h013_w", hero = "H013", title = "【觉醒】啄心", rarity = 4, flag = "wing_hunt", attrs = { cdr = 8 }, desc = "回切命中精英或首领，返还 W 两秒冷却，每次限一次" },
    { id = "b_h014_w", hero = "H014", title = "【觉醒】斜照", rarity = 4, flag = "lamp_diagonal", attrs = { int = 14 }, desc = "W 在 0.4 秒后追加倾斜 45° 的十字光路，造成 45% 伤害" },
    { id = "b_h014_e", hero = "H014", title = "【觉醒】定星", rarity = 4, flag = "lamp_focus", attrs = { spellAmp = 16 }, desc = "W 或 R 光路中心命中首领，返还 E 两秒冷却，每次施法限一次" },
    { id = "b_h020_q", hero = "H020", title = "【觉醒】并流", rarity = 4, flag = "rain_twin", attrs = { agi = 14 }, desc = "Q 倒影的伤害由 65% 提升至 100%" },
    { id = "b_h020_r", hero = "H020", title = "【觉醒】龙门", rarity = 4, flag = "rain_golden", attrs = { spellAmp = 16 }, desc = "W 接住金珠后，R 的追加伤害由 35% 提升至 60%" },
    { id = "b_h019_e", hero = "H019", title = "【觉醒】星陨", rarity = 4, flag = "sky_singularity", attrs = { int = 14 }, desc = "E 引爆星痕每层增伤由 25% 提升至 40%" },
    { id = "b_h019_r", hero = "H019", title = "【觉醒】天裁", rarity = 4, flag = "sky_verdict", attrs = { spellAmp = 16 }, desc = "R 天穹圣裁每层星痕增伤由 10% 提升至 20%" },
    { id = "b_h018_e", hero = "H018", title = "【觉醒】穿心棘", rarity = 4, flag = "red_briar", attrs = { agi = 14 }, desc = "E 对血印目标额外伤害由 50% 提升至 90%" },
    { id = "b_h018_r", hero = "H018", title = "【觉醒】月蚀", rarity = 4, flag = "red_eclipse", attrs = { spellAmp = 14 }, desc = "R 光柱伤害由 75% 提升至 105%" },
    { id = "b_h017_e", hero = "H017", title = "【觉醒】绾心", rarity = 4, flag = "fox_knot", attrs = { agi = 14 }, desc = "E 对 Q 标记目标的额外伤害由 50% 提升到 90%" },
    { id = "b_h017_r", hero = "H017", title = "【觉醒】千灯", rarity = 4, flag = "fox_finale", attrs = { spellAmp = 14 }, desc = "R 第三轮伤害由 50% 提升至 80%" },
    { id = "b_h016_q", hero = "H016", title = "【觉醒】熔芯", rarity = 4, flag = "axe_melt", attrs = { str = 14 }, desc = "Q 引爆火种的追加伤害从 55% 提升到 100%" },
    { id = "b_h016_r", hero = "H016", title = "【觉醒】复燃", rarity = 4, flag = "crown_afterburn", attrs = { spellAmp = 16 }, desc = "R 弹道再爆伤害翻倍" },
    { id = "b_h015_q", hero = "H015", title = "【觉醒】腐毒", rarity = 4, flag = "frost_claw", attrs = { agi = 14 }, desc = "Q 爪击扇面由 110° 扩大至 170°" },
    { id = "b_h015_r", hero = "H015", title = "【觉醒】崩解", rarity = 4, flag = "frost_isolate", attrs = { spellAmp = 16 }, desc = "R 末轮只命中一名敌人时，该轮增伤 50%" },
}

---4 格基础装备视觉模板（100% 复用 assets/common 16 套厚涂图标与 6 套地面模型）
Content.equipTemplates = {
    weapon = {
        slot = "weapon",
        slotName = "武器",
        names = { "精铁长剑", "符文战剑", "暗铁战斧", "秘法魔杖", "星穹圣刃" },
        icons = {
            [[common\icons\BTNCommonLongsword.blp]],
            [[common\icons\BTNCommonLongsword.blp]],
            [[common\icons\BTNCommonBattleAxe.blp]],
            [[common\icons\BTNCommonArcaneStaff.blp]],
            [[common\icons\BTNCommonLongsword.blp]],
        },
        model = [[common\models\CommonRuneSword.mdx]],
    },
    armor = {
        slot = "armor",
        slotName = "护甲",
        names = { "铁卫头盔", "纹章钢盾", "圣钢胸甲", "曜石战甲", "星辉神铠" },
        icons = {
            [[common\icons\BTNCommonIronHelm.blp]],
            [[common\icons\BTNCommonTowerShield.blp]],
            [[common\icons\BTNCommonPlateArmor.blp]],
            [[common\icons\BTNCommonPlateArmor.blp]],
            [[common\icons\BTNCommonTowerShield.blp]],
        },
        model = [[common\models\CommonKiteShield.mdx]],
    },
    trinket = {
        slot = "trinket",
        slotName = "饰品",
        names = { "红宝石戒指", "符文腰带", "烈阳护符", "星界秘戒", "碎渊护符" },
        icons = {
            [[common\icons\BTNCommonRubyRing.blp]],
            [[common\icons\BTNCommonRuneBelt.blp]],
            [[common\icons\BTNCommonSunAmulet.blp]],
            [[common\icons\BTNCommonRubyRing.blp]],
            [[common\icons\BTNCommonSunAmulet.blp]],
        },
        model = [[common\models\CommonLootChest.mdx]],
    },
    boots = {
        slot = "boots",
        slotName = "机动",
        names = { "疾行皮靴", "暗影披风", "踏风战靴", "虚空斗篷", "流光神靴" },
        icons = {
            [[common\icons\BTNCommonLeatherBoots.blp]],
            [[common\icons\BTNCommonShadowCloak.blp]],
            [[common\icons\BTNCommonLeatherBoots.blp]],
            [[common\icons\BTNCommonShadowCloak.blp]],
            [[common\icons\BTNCommonLeatherBoots.blp]],
        },
        model = [[common\models\CommonLootBeam.mdx]],
    },
}

local LEGENDARY_ICONS = {
    r_dual_1 = [[common\icons\BTNCommonSunAmulet.blp]],
    r_dual_2 = [[common\icons\BTNCommonIronHelm.blp]],
    r_dual_3 = [[common\icons\BTNCommonBattleAxe.blp]],
    r_dual_4 = [[common\icons\BTNCommonArcaneStaff.blp]],
    r_dual_5 = [[common\icons\BTNCommonRubyRing.blp]],
}
local SYNERGY_ICONS = {
    flame   = [[common\icons\BTNCommonSunAmulet.blp]],
    thunder = [[common\icons\BTNCommonLongsword.blp]],
    frost   = [[common\icons\BTNCommonTowerShield.blp]],
    blood   = [[common\icons\BTNCommonBattleAxe.blp]],
    arcane  = [[common\icons\BTNCommonArcaneStaff.blp]],
}
for i = 1, #Content.relics do
    local r = Content.relics[i]
    if not r.icon then
        local tag = r.tags and r.tags[1] or "arcane"
        r.icon = LEGENDARY_ICONS[r.id] or SYNERGY_ICONS[tag] or [[common\icons\BTNCommonScrollTome.blp]]
    end
end
for i = 1, #Content.blessings do
    local b = Content.blessings[i]
    if not b.icon then
        b.icon = b.hero ~= nil
            and [[common\icons\BTNCommonTreasureChest.blp]]
            or [[common\icons\BTNCommonScrollTome.blp]]
    end
end

return Content
