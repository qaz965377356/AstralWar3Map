---《碎渊高塔 / Astral Spire》局外存档与温和成长配置（64B 自动分片，联机防篡改）
return {
    mapKey = "astral_spire",
    version = 1,
    maxClears = 50,
    allStatsPerClear = 2,
    attrSourceKey = "meta_progression",
    winResult = "victory",
    schema = {
        -- 每位英雄两位十进制，旧 18/26/28/30/32 位记录沿用原顺序，缺失的尾部视为 0。
        wins = { type = "str", default = "", maxLen = 34 },
        book = { type = "str", default = "", maxLen = 35 },
        badges = { type = "int", default = 0, min = 0, max = 63 },
        streak = { type = "int", default = 0, min = 0, max = 99999 },
        clears         = { type = "int", default = 0, min = 0, max = 50 },
        maxFloor       = { type = "int", default = 0, min = 0, max = 999 },
        ascension      = { type = "int", default = 1, min = 1, max = 4 },
        soulShards     = { type = "int", default = 0, min = 0, max = 99999 },
        talentHpLv     = { type = "int", default = 0, min = 0, max = 10 },
        talentGoldLv   = { type = "int", default = 0, min = 0, max = 5 },
        talentRerollLv = { type = "int", default = 0, min = 0, max = 3 },
    },
    talents = {
        {
            key = "talentHpLv",
            name = "星穹体魄",
            desc = "每级开局最大生命 +35",
            maxLv = 10,
            baseCost = 60,
            stepCost = 35,
            perLvText = "+35 生命",
        },
        {
            key = "talentGoldLv",
            name = "星尘契约",
            desc = "每级开局金币 +50",
            maxLv = 5,
            baseCost = 80,
            stepCost = 50,
            perLvText = "+50 初始金币",
        },
        {
            key = "talentRerollLv",
            name = "命运骰子",
            desc = "每级每次进化可重随 +1 次",
            maxLv = 3,
            baseCost = 120,
            stepCost = 90,
            perLvText = "+1 重随次数",
        },
    },
    getTalentCost = function(self, talentKey, curLv)
        local list = self.talents or {}
        for i = 1, #list do
            local t = list[i]
            if t.key == talentKey then
                local lv = math.max(0, math.floor(tonumber(curLv) or 0))
                if lv >= (t.maxLv or 0) then
                    return nil
                end
                return (t.baseCost or 60) + lv * (t.stepCost or 30)
            end
        end
        return nil
    end,
    ---每次通关 +2 全属性（上限 50 次 = +100，与框架契约一致，首通即有明确正反馈）
    computeBonus = function(rec)
        local c = math.min(50, math.max(0, tonumber(rec.clears) or 0))
        local hpLv = math.min(10, math.max(0, tonumber(rec.talentHpLv) or 0))
        return {
            str = c * 2,
            agi = c * 2,
            int = c * 2,
            hp  = hpLv > 0 and (hpLv * 35) or nil,
        }
    end,
}
