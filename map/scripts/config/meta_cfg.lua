---《碎渊高塔 / Astral Spire》局外存档与温和成长配置（64B 自动分片，联机防篡改）
return {
    mapKey = "astral_spire",
    version = 1,
    maxClears = 50,
    allStatsPerClear = 2,
    attrSourceKey = "meta_progression",
    winResult = "victory",
    schema = {
        clears         = { type = "int", default = 0, min = 0, max = 50 },
        maxFloor       = { type = "int", default = 0, min = 0, max = 999 },
        ascension      = { type = "int", default = 1, min = 1, max = 4 },
        soulShards     = { type = "int", default = 0, min = 0, max = 99999 },
        talentHpLv     = { type = "int", default = 0, min = 0, max = 10 },
        talentGoldLv   = { type = "int", default = 0, min = 0, max = 5 },
        talentRerollLv = { type = "int", default = 0, min = 0, max = 3 },
    },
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
