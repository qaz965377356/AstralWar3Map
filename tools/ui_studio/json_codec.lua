--- Lightweight zero-dependency JSON encoder/decoder (Lua 5.3+ / 5.5 compatible)
--- Supports explicit empty JSON objects via json.object(tbl).

local json = {}

local OBJECT_MT = { __json_object = true }

function json.object(t)
    return setmetatable(t or {}, OBJECT_MT)
end

local ESCAPE_MAP = {
    ['"']  = '\\"',
    ['\\'] = '\\\\',
    ['\b'] = '\\b',
    ['\f'] = '\\f',
    ['\n'] = '\\n',
    ['\r'] = '\\r',
    ['\t'] = '\\t',
}

local function escapeStr(s)
    return (s:gsub('[%z\1-\31\\"]', function(c)
        return ESCAPE_MAP[c] or string.format('\\u%04x', string.byte(c))
    end))
end

local function isArray(t)
    local mt = getmetatable(t)
    if mt == OBJECT_MT then
        return false
    end
    local maxIdx = 0
    local count = 0
    for k in pairs(t) do
        if type(k) ~= "number" or k <= 0 or math.floor(k) ~= k then
            return false
        end
        if k > maxIdx then
            maxIdx = k
        end
        count = count + 1
    end
    if count == 0 then
        return true
    end
    return maxIdx == count
end

local function encodeVal(v, out)
    local tv = type(v)
    if v == nil then
        out[#out + 1] = "null"
    elseif tv == "boolean" then
        out[#out + 1] = v and "true" or "false"
    elseif tv == "number" then
        if v ~= v or v == math.huge or v == -math.huge then
            out[#out + 1] = "null"
        else
            out[#out + 1] = string.format("%.10g", v)
        end
    elseif tv == "string" then
        out[#out + 1] = '"'
        out[#out + 1] = escapeStr(v)
        out[#out + 1] = '"'
    elseif tv == "table" then
        if isArray(v) then
            out[#out + 1] = "["
            for i = 1, #v do
                if i > 1 then
                    out[#out + 1] = ","
                end
                encodeVal(v[i], out)
            end
            out[#out + 1] = "]"
        else
            out[#out + 1] = "{"
            local keys = {}
            for k in pairs(v) do
                if type(k) == "string" or type(k) == "number" then
                    keys[#keys + 1] = k
                end
            end
            table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
            local first = true
            for i = 1, #keys do
                local k = keys[i]
                local val = v[k]
                if val ~= nil then
                    if not first then
                        out[#out + 1] = ","
                    end
                    first = false
                    out[#out + 1] = '"'
                    out[#out + 1] = escapeStr(tostring(k))
                    out[#out + 1] = '":'
                    encodeVal(val, out)
                end
            end
            out[#out + 1] = "}"
        end
    else
        out[#out + 1] = "null"
    end
end

function json.encode(v)
    local out = {}
    encodeVal(v, out)
    return table.concat(out)
end

-- ============================================================================
-- Decoder
-- ============================================================================

local function codepointToUtf8(cp)
    if cp <= 0x7F then
        return string.char(cp)
    elseif cp <= 0x7FF then
        return string.char(
            0xC0 + math.floor(cp / 0x40),
            0x80 + (cp % 0x40)
        )
    elseif cp <= 0xFFFF then
        return string.char(
            0xE0 + math.floor(cp / 0x1000),
            0x80 + (math.floor(cp / 0x40) % 0x40),
            0x80 + (cp % 0x40)
        )
    else
        return string.char(
            0xF0 + math.floor(cp / 0x40000),
            0x80 + (math.floor(cp / 0x1000) % 0x40),
            0x80 + (math.floor(cp / 0x40) % 0x40),
            0x80 + (cp % 0x40)
        )
    end
end

function json.decode(str)
    if type(str) ~= "string" then
        error("json.decode expects string")
    end
    local pos = 1
    local len = #str

    local function skipWs()
        while pos <= len do
            local b = str:byte(pos)
            if b == 32 or b == 9 or b == 10 or b == 13 then
                pos = pos + 1
            else
                break
            end
        end
    end

    local parseValue

    local function parseString()
        pos = pos + 1 -- skip opening quote
        local chunks = {}
        while pos <= len do
            local c = str:sub(pos, pos)
            if c == '"' then
                pos = pos + 1
                return table.concat(chunks)
            elseif c == '\\' then
                pos = pos + 1
                local esc = str:sub(pos, pos)
                if esc == '"' or esc == '\\' or esc == '/' then
                    chunks[#chunks + 1] = esc
                    pos = pos + 1
                elseif esc == 'b' then
                    chunks[#chunks + 1] = '\b'; pos = pos + 1
                elseif esc == 'f' then
                    chunks[#chunks + 1] = '\f'; pos = pos + 1
                elseif esc == 'n' then
                    chunks[#chunks + 1] = '\n'; pos = pos + 1
                elseif esc == 'r' then
                    chunks[#chunks + 1] = '\r'; pos = pos + 1
                elseif esc == 't' then
                    chunks[#chunks + 1] = '\t'; pos = pos + 1
                elseif esc == 'u' then
                    local hex = str:sub(pos + 1, pos + 4)
                    local cp = tonumber(hex, 16) or 0
                    pos = pos + 5
                    -- Surrogate pair support
                    if cp >= 0xD800 and cp <= 0xDBFF and str:sub(pos, pos + 1) == '\\u' then
                        local lo = tonumber(str:sub(pos + 2, pos + 5), 16) or 0
                        if lo >= 0xDC00 and lo <= 0xDFFF then
                            cp = 0x10000 + (cp - 0xD800) * 0x400 + (lo - 0xDC00)
                            pos = pos + 6
                        end
                    end
                    chunks[#chunks + 1] = codepointToUtf8(cp)
                else
                    error("invalid escape at pos " .. pos)
                end
            else
                local nextSpecial = str:find('[\\"]', pos)
                if not nextSpecial then
                    error("unterminated string")
                end
                chunks[#chunks + 1] = str:sub(pos, nextSpecial - 1)
                pos = nextSpecial
            end
        end
        error("unterminated string")
    end

    local function parseNumber()
        local s, e = str:find('^-?%d+%.?%d*[eE]?[+-]?%d*', pos)
        if not s then
            error("invalid number at pos " .. pos)
        end
        local n = tonumber(str:sub(s, e))
        if not n then
            error("malformed number at pos " .. pos)
        end
        pos = e + 1
        return n
    end

    local function parseArray()
        pos = pos + 1
        local arr = {}
        skipWs()
        if str:sub(pos, pos) == ']' then
            pos = pos + 1
            return arr
        end
        while true do
            skipWs()
            arr[#arr + 1] = parseValue()
            skipWs()
            local c = str:sub(pos, pos)
            if c == ']' then
                pos = pos + 1
                return arr
            elseif c == ',' then
                pos = pos + 1
            else
                error("expected ',' or ']' at pos " .. pos)
            end
        end
    end

    local function parseObject()
        pos = pos + 1
        local obj = {}
        skipWs()
        if str:sub(pos, pos) == '}' then
            pos = pos + 1
            return obj
        end
        while true do
            skipWs()
            if str:sub(pos, pos) ~= '"' then
                error("expected string key at pos " .. pos)
            end
            local k = parseString()
            skipWs()
            if str:sub(pos, pos) ~= ':' then
                error("expected ':' at pos " .. pos)
            end
            pos = pos + 1
            skipWs()
            obj[k] = parseValue()
            skipWs()
            local c = str:sub(pos, pos)
            if c == '}' then
                pos = pos + 1
                return obj
            elseif c == ',' then
                pos = pos + 1
            else
                error("expected ',' or '}' at pos " .. pos)
            end
        end
    end

    parseValue = function()
        skipWs()
        local c = str:sub(pos, pos)
        if c == '"' then
            return parseString()
        elseif c == '{' then
            return parseObject()
        elseif c == '[' then
            return parseArray()
        elseif c == 't' and str:sub(pos, pos + 3) == 'true' then
            pos = pos + 4; return true
        elseif c == 'f' and str:sub(pos, pos + 4) == 'false' then
            pos = pos + 5; return false
        elseif c == 'n' and str:sub(pos, pos + 3) == 'null' then
            pos = pos + 4; return nil
        elseif c == '-' or (c >= '0' and c <= '9') then
            return parseNumber()
        else
            error("unexpected char '" .. tostring(c) .. "' at pos " .. pos)
        end
    end

    local val = parseValue()
    return val
end

return json
