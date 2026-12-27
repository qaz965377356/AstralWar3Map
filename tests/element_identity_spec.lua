package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
-- Expected outcomes are independent of the key used inside the reaction table.
local identity = {
    {"fire","frost","融化",2}, {"fire","water","蒸发",1.8},
    {"fire","thunder","超载",1.7}, {"frost","water","冻结",1.5},
    {"frost","thunder","超导",1.6}, {"light","frost","极光",1.5},
    {"light","fire","燎原",1.6}, {"light","thunder","天罚",1.8},
    {"light","water","圣泉",1.5}, {"thunder","water","感电",1.7},
}
for _, muted in ipairs({false,true}) do
    local w = makeWorld({0})
    local U, FX, buffs = w.B.Unit, w.B.Effect, w.load("core.buff_manager")
    local elements, entity = w.load("core.element_system"), w.load("core.entity")
    local hits, paths = {}, {}
    w.load("core.event_bus").on("ON_ELEMENT_REACT",function(e) hits[#hits+1]=e end,1)
    buffs.init()
    FX.attach=function(path,u,point,opts)
        assert(opts.core==false and (point=="overhead" or point=="chest"))
        if not muted then return FX.create(path,u.x,u.y) end
    end
    if muted then FX.timed = function() return nil end end
    for _,row in ipairs(identity) do
        local a,b,expected,mult=table.unpack(row)
        local def=assert(elements.getReaction(a,b))
        assert(def==elements.getReaction(b,a) and def.name==expected and def.mult==mult)
        assert(not paths[def.fx] and not elements.getReaction(a,a))
        paths[def.fx]=true
        local f=assert(io.open("map/resource/"..def.fx:gsub("\\","/"),"rb"))
        assert(f:read(4)=="MDLX"); f:close()
        for i=1,2 do
            local u=U.create(12,"nfoo",100,0)
            if i==2 then entity.register(u,{kind="enemy",tags={elite=true}}) end
            elements.afterDamage(u,a)
            elements.afterDamage(u,a)
            assert(elements.getBuff(u)==a)
            assert(FX._active==(muted and 0 or i))
            local count=#FX._timed
            assert(elements.beforeDamage(u,b)==mult)
            assert(not elements.getBuff(u) and FX._active==0)
            assert(hits[#hits].reaction==expected and (muted or #FX._timed==count+1))
            if not muted then assert(FX._timed[#FX._timed].path==def.fx) end
            if expected=="冻结" then
                local fz=assert(buffs.get(u,"element_frozen"))
                assert(def.freeze==.7 and buffs.isPaused(u))
                w.step(.60)
                assert(buffs.isPaused(u))
                w.step(.1)
                assert(not buffs.isPaused(u))
            end
            elements.afterDamage(u,b)
            assert(elements.beforeDamage(u,a)==1)
            buffs.removeAll(u)
            assert(FX._active==0)
            a,b=b,a
        end
    end
    assert(#hits==20)
end
print("PASS  10 reactions in both orders, freeze timing, ICD, status counts and no-effect fallback")
