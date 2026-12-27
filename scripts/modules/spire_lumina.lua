-- H009 R 的蓄能沿本次施法的时间推进，扫过空地或更换目标不会重置。
-- 伤害与表现使用同一二次曲线。只改变每一段的分配，不改变满引导基础总量。
local Lumina = {}

function Lumina.schedule(dur, flat)
    -- 含 t=0 的第一段。4.0 / 4.5 / 5.0 / 5.5 秒分别结算 21 / 23 / 26 / 28 次。
    local n = math.max(1, math.floor(dur*5 + 1e-6))
    local count, square = n+1, n*n
    local total = count*flat
    local divisor = count*square + n*count*(2*n+1)/2
    local out,used = {},0
    for i=0,n do
        local damage = math.floor(total*(square+3*i*i)/divisor)
        out[i+1],used = damage,used+damage
    end
    -- 最后若干段各补回一点取整差，保证相邻两段不会倒退。
    for i=count-(total-used)+1,count do out[i]=out[i]+1 end
    return out
end

function Lumina.power(seconds,duration)
    local u = math.min(1,math.max(0,seconds/duration))
    return u*u
end

function Lumina.width(seconds,duration,rank)
    local u = math.min(1,math.max(0,seconds/duration))
    local maxWidth = rank>=2 and 2.84 or 2.32
    -- Keep the first ray readable. The bright shell expands inside a fixed aim corridor.
    return 1+(maxWidth-1)*(.34*u+.66*Lumina.power(seconds,duration))
end

return Lumina
