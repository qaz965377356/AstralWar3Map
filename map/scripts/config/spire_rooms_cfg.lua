---《碎渊高塔 / Astral Spire》12 房间坐标、怪物池、精英词缀与奇遇事件配置
---所有房间坐标与 docs/terrain/blueprint_astral_spire.json 严格一致。
local Rooms = {}

local function makeRoom(id, label, act, kind, cx, cy, hx, hy)
    return {
        id = id,
        label = label,
        act = act,
        kind = kind,
        cx = cx,
        cy = cy,
        hx = hx,
        hy = hy,
        heroSpawn = { x = cx, y = cy - 640 },
        aiSpawn = { x = cx + 160, y = cy - 600 },
        cameraBounds = {
            minX = cx - hx + 96,
            minY = cy - hy + 96,
            maxX = cx + hx - 96,
            maxY = cy + hy - 96,
        },
        portals = {
            { x = cx - 420, y = cy + 680 },
            { x = cx,       y = cy + 680 },
            { x = cx + 420, y = cy + 680 },
        },
        enemySpawns = {
            { x = cx - 520, y = cy + 320 },
            { x = cx,       y = cy + 380 },
            { x = cx + 520, y = cy + 320 },
            { x = cx - 480, y = cy - 60  },
            { x = cx + 480, y = cy - 60  },
        },
    }
end

Rooms.byId = {
    hub_hall       = makeRoom("hub_hall",       "塔底大厅",       0, "hub",    -4352, -3968, 1024, 1152),
    act1_courtyard = makeRoom("act1_courtyard", "第一幕·古庭石阵", 1, "combat", -4352,  3968, 1024, 1024),
    act1_bridge    = makeRoom("act1_bridge",    "第一幕·断桥水渠", 1, "combat", -1450,  3968, 1024, 1024),
    act2_gallery   = makeRoom("act2_gallery",   "第二幕·白玉回廊", 2, "combat",  1450,  3968, 1024, 1024),
    act2_octagon   = makeRoom("act2_octagon",   "第二幕·圣坛八角台", 2, "combat", 4352,  3968, 1024, 1024),
    act3_obsidian  = makeRoom("act3_obsidian",  "第三幕·黑曜祭坛", 3, "combat", -4352,     0, 1024, 1024),
    act3_fourgates = makeRoom("act3_fourgates", "第三幕·炼狱四门", 3, "combat", -1450,     0, 1024, 1024),
    shop_camp      = makeRoom("shop_camp",      "黑市营地",       0, "shop",    1450,     0, 1024, 1024),
    event_sanctum  = makeRoom("event_sanctum",  "虚空秘室",       0, "event",   4352,     0, 1024, 1024),
    boss_act1      = makeRoom("boss_act1",      "5F · 骸骨墓室",  1, "boss",   -1450, -3968, 1088, 1152),
    boss_act2      = makeRoom("boss_act2",      "10F · 极寒玉殿", 2, "boss",    1450, -3968, 1088, 1152),
    boss_act3      = makeRoom("boss_act3",      "15F · 深渊王座", 3, "boss",    4352, -3968, 1088, 1152),
}

Rooms.combatByAct = {
    [1] = { "act1_courtyard", "act1_bridge" },
    [2] = { "act2_gallery", "act2_octagon" },
    [3] = { "act3_obsidian", "act3_fourgates" },
}

Rooms.bossByAct = {
    [1] = "boss_act1",
    [2] = "boss_act2",
    [3] = "boss_act3",
}

---三幕怪物物编池（全部采用主动进攻且非魔免的陆地怪物，禁 ugrm 石像形态、纯空军与 ninf 魔免地狱火）
Rooms.mobPoolsByAct = {
    [1] = { "ugho", "uske", "ucry" },
    [2] = { "uabo", "ucry", "unec" },
    [3] = { "uabo", "unec", "nfgb" },
}

---精英词缀池
Rooms.eliteAffixes = {
    { key = "furious",       name = "狂暴",   atkMult = 1.25, color = "ff4444" },
    { key = "swift",         name = "迅捷",   spdBonus = 55,  color = "66ddff" },
    { key = "tough",         name = "坚韧",   hpMult = 1.28,  armorBonus = 4, color = "ffcc44" },
    { key = "elementshield", name = "元素盾", shieldPct = 0.25, color = "5ce1e6" },
    { key = "thorns",        name = "荆棘",   reflectPct = 0.08, color = "ff8a5c" },
    { key = "regenaura",     name = "再生",   regenPct = 0.02, color = "66ff88" },
}

---战斗房间交互奇观机制池（按楼层轮换，每房赋予鲜明走位/目标/收益交互！）
Rooms.roomMechanics = {
    {
        id = "mana_fountain",
        name = "星能泉涌阵",
        color = "5ce1e6",
        desc = "战场中央降下蓝色星阵：英雄站入阵内每秒回蓝 +8% 并加速全技能冷却 0.35s！",
    },
    {
        id = "power_orb",
        name = "星辉狂潮",
        color = "ffd24a",
        desc = "每 7.5 秒刷新星辉增幅光柱：抢先拾取获 6 秒【全伤 +28% · 移速 +45】并震退周身敌群！",
    },
    {
        id = "sky_lightning",
        name = "天穹雷暴",
        color = "c066ff",
        desc = "每 6 秒落下双红圈落雷（敌我通吃！）：走位躲避并把精英引入雷区借刀杀人！",
    },
    {
        id = "shield_pylon",
        name = "深渊护佑水晶",
        color = "ff6b6b",
        desc = "场上出现敌方护佑水晶（存活时敌方减伤 18%）：优先击破引发全屏星爆重创全房敌军并回血 15%！",
    },
}

---6 类房间元信息（供传送门与 HUD 渲染）
Rooms.kindMeta = {
    combat    = { label = "常规试炼", color = "ffd24a", desc = "击败守卫，获得星尘、经验与技能祝福三选一" },
    elite     = { label = "精英悬赏", color = "ff5e5e", desc = "35s 限时击败词缀精英，额外获得高阶装备与稀有遗物" },
    elemental = { label = "元素试炼", color = "5ce1e6", desc = "战斗中触发元素反应达成试炼，获得专属元素遗物" },
    shop      = { label = "黑市营地", color = "66ff88", desc = "消耗星尘购买遗物、高阶基础装备、生命回复或技能书" },
    event     = { label = "虚空奇遇", color = "c066ff", desc = "高风险高回报的随机事件或虚空契约" },
    boss      = { label = "守层首领", color = "ff3333", desc = "击败守层首领，获得传说遗物并进入下一幕" },
}

---虚空奇遇房事件池（3 选 1 风险收益抉择）
Rooms.events = {
    {
        id = "blood_altar",
        title = "鲜血祭坛",
        desc = "献祭 30% 当前生命，立刻获得 1 件随机稀有/传说遗物",
        costHpPct = 0.30,
        reward = { kind = "relic", minRarity = 3 },
    },
    {
        id = "void_forge",
        title = "虚空锻炉",
        desc = "消耗 80 星尘，立刻获得 1 点额外技能点并回复 35% 生命",
        costGold = 80,
        reward = { kind = "skill_point", amount = 1, healPct = 0.35 },
    },
    {
        id = "greedy_chest",
        title = "鎏金秘匣",
        desc = "免费开启宝箱，获得 180 星尘与 1 件当前层高阶基础装备",
        reward = { kind = "gold_and_equip", gold = 180 },
    },
    {
        id = "void_pact",
        title = "虚空契约",
        desc = "接下来 2 层敌方攻击 +25%，但下 2 次三选一额外获得 +180 星尘与稀有保底",
        pact = { floors = 2, enemyAtkBonus = 0.25, bonusGold = 180, minRarity = 3 },
    },
    {
        id = "spring_sanctuary",
        title = "星辉圣泉",
        desc = "全队（含 AI 伙伴）恢复 100% 生命与法力，并永久 +120 最大生命",
        reward = { kind = "full_heal_and_hp", maxHpBonus = 120 },
    },
}

return Rooms
