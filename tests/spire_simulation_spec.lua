package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local balance = require "config.spire_balance_cfg"
local simulate = assert(loadfile("tools/damage_calc/survival.lua"))("module")

local function check(id, diff, humans, ai, rate)
    local rows, result = simulate(id, diff, humans, ai, rate)
    assert(#rows == 4 and result == "victory", id .. " " .. result)
    local last = 0
    for i, row in ipairs(rows) do
        local cfg = balance.survival.bossSchedule[i]
        local scale = balance.survival.bossPartyHp[humans] or balance.getPartyScale(humans, ai).hp
        assert(row.hp == math.floor(cfg.hp * balance.difficulties[diff].hpMult * scale))
        assert(row.minute*60 == cfg.time and row.kills > last and row.tactics == i)
        assert(row.level <= 15 and row.gear <= 60 and row.gear > 0 and row.evolutions >= 1)
        assert(row.seconds and row.seconds >= 2 and row.seconds <= 180, id .. " boss " .. i .. " " .. tostring(row.seconds))
        assert(row.heavy > 0 and row.heavy <= 48)
        last = row.kills
    end
    return rows
end
for _, id in ipairs(balance.heroOrder) do check(id, 1, 1, true, 90) end
local slower = check("H004", 1, 1, false, 35)
local pairRun = check("H008", 2, 2, false, 80)
local group = check("H007", 4, 4, false, 120)
assert(slower[1].gear < pairRun[1].gear and pairRun[1].gear < group[1].gear)
print(("PASS  survival benchmark: %d heroes + solo, pair and full party, %d boss encounters")
    :format(#balance.heroOrder, (#balance.heroOrder + 3) * #balance.survival.bossSchedule))
