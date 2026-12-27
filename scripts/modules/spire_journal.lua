-- 档案序号固定，禁止随英雄展示顺序或抽卡权重调整。
local Archive = require "core.archive"
local Relics = require "systems.relic_system"
local Content = require "config.spire_content_cfg"
local Journal = {}

local heroes = {"H001","H004","H005","H007","H008","H009","H010","H011","H012","H013","H014","H015","H016","H017","H018","H019","H020"}
local names = {"破军","霍克","龙骑","游侠","剑仙","圣女","大肥鱼","今汐","叶瞬光","鸦翎","弥萝","杀生丸","琴里","铃绡","蕾咪","瑟蕾娅","听澜"}
local groups = {"flame","thunder","frost","blood","arcane","dual"}
local titles = {"独行者","不屈者","专精者","巡星者","收藏家","群星之主"}
local relics, offsets = {}, {}
for _, item in ipairs(Content.relics) do relics[item.id] = item.name end
for i, tag in ipairs(groups) do
    for j=1,(i == 6 and 5 or 6) do
        offsets["r_" .. tag .. "_" .. j] = (i-1)*6+j
    end
end

local function wins(rec, i)
    return tonumber((rec.wins or ""):sub(i*2-1, i*2)) or 0
end

local function counts(rec)
    local heroesWon, collected = 0, 0
    for i=1,#heroes do if wins(rec, i) > 0 then heroesWon = heroesWon+1 end end
    for i=1,35 do if (rec.book or ""):sub(i,i) == "1" then collected = collected+1 end end
    return heroesWon, collected
end

function Journal.settle(state, pid, won)
    local rec = Archive.getAll(pid)
    local data = {}
    for i, id in ipairs(heroes) do
        local add = won and state.heroChoices[pid] == id and 1 or 0
        data[i] = string.format("%02d", math.min(99, wins(rec, i) + add))
    end
    rec.wins = table.concat(data)
    local book = ((rec.book or "") .. string.rep("0",35)):sub(1,35)
    for _, item in ipairs(Relics.list(pid)) do
        local i = offsets[item.id]
        if i then book = book:sub(1,i-1) .. "1" .. book:sub(i+1) end
    end
    rec.book = book
    local cleared, collected = counts(rec)
    local earned = {
        won and state.soloStart == true,
        won and not state.fallen[pid],
        won and not state.changedHero[pid],
        state.eventsWon >= 5,
        collected == 35,
        cleared >= 8,
    }
    local badge, new = rec.badges or 0, {}
    for i = 1, #titles do
        local flag = 1 << (i-1)
        if earned[i] and badge & flag == 0 then
            new[#new+1] = titles[i]
            badge = badge | flag
        end
    end
    Archive.set(pid, "wins", rec.wins)
    Archive.set(pid, "book", book)
    Archive.set(pid, "badges", badge)
    Archive.set(pid, "streak", math.max(rec.streak or 0, state.resonance[pid].best))
    return new
end

local function color(text, unlocked)
    return (unlocked and "|cff8cd5bc" or "|cff9eacbb") .. text .. "|r"
end

function Journal.pages(rec)
    local cleared, collected = counts(rec)
    local pages = {string.format("最长生存 %d 分钟   ·   塔魂 %d   ·   最高连斩 %d|n通关英雄 %d/%d   ·   收集遗物 %d/35|n通关终焉魔王永久获得全属性 +2，最多 50 次。",
        rec.maxFloor or 0, rec.soulShards or 0, rec.streak or 0, cleared, #heroes, collected)}
    local goals = {"孤狼通关","零阵亡通关","不转职通关","单局完成5事件","集齐35遗物","8英雄通关"}
    local badges = {}
    for i, name in ipairs(titles) do
        badges[i] = color(name, (rec.badges or 0) & (1 << (i-1)) ~= 0) .. " " .. goals[i]
    end
    for i=1,6,3 do
        pages[#pages+1] = badges[i] .. "|n" .. badges[i+1] .. "|n" .. badges[i+2]
    end
    local rows = {}
    for i, name in ipairs(names) do
        local n = wins(rec,i)
        rows[i] = color(name .. " " .. n, n > 0)
    end
    local split = math.ceil(#rows / 2)
    pages[#pages+1] = "英雄战绩  ·  以通关时的英雄计次|n" .. table.concat(rows,"  ",1,split)
        .. "|n" .. table.concat(rows,"  ",split+1,#rows)
    for i, tag in ipairs(groups) do
        local items = {}
        for j=1,(i == 6 and 5 or 6) do
            local id = "r_" .. tag .. "_" .. j
            local pos = offsets[id]
            items[j] = color(relics[id], (rec.book or ""):sub(pos,pos) == "1")
        end
        local name = tag == "dual" and "双系传说" or Content.synergies[tag].name
        pages[#pages+1] = name .. "  ·  绿色为已收集|n" .. table.concat(items,"   ",1,3)
            .. "|n" .. table.concat(items,"   ",4)
    end
    return pages
end
return Journal
