-- No UI, network, update, user settings or disk writes.
arg = {}
package.path = "./lua/?.lua;./lua/?/init.lua;./?.lua"
package.cpath = "./?.dll"
local open = io.open
function io.open(file, mode)
    if (mode and mode ~= "r" and mode ~= "rb") or file:match("Settings%.xml$")
        or file:match("first%.run$") then return nil, "No such file or directory", 2 end
    return open(file,mode)
end
os.execute, os.remove, os.rename, io.popen = nil, nil, nil, nil
GetScriptPath = function() return "." end
GetRuntimePath = GetScriptPath
ConPrintf = function() end
print = function() end
local requireModule = require
function require(name)
    if name == "lcurl.safe" then return nil end
    return requireModule(name)
end
__callbackTable__ = {}
function runCallback(name,...)
    if __callbackTable__[name] then return __callbackTable__[name](...) end
    if __mainObject__ and __mainObject__[name] then return __mainObject__[name](__mainObject__,...) end
end
dofile("Launch.lua")
launch.CheckForUpdate = function() end
local function frame()
    assert(not launch.promptMsg, launch.promptMsg)
    runCallback("OnFrame")
    assert(not launch.promptMsg, launch.promptMsg)
end
runCallback("OnInit")
frame()
local build = launch.main.modes.BUILD
local json = require("dkjson")
local function rankPaths(env, depth)
    local calc, base = build.calcsTab:GetMiscCalculator()
    local list = {}
    for id,node in pairs(build.spec.nodes) do
        if not node.alloc and node.path and #node.path>0 and #node.path<=depth and node.pathRoot
            and (node.pathRoot.allocMode or 0)==0 and not node.pathRoot.ascendancyName
            and not env.grantedPassives[id] and node.modKey~="" then
            local path, add, valid = {}, {}, true
            for _,p in ipairs(node.path) do
                if p.alloc or p.ascendancyName or p.isAttribute or p.isSwitchable or p.isQuestReward
                    or p.isOnlyWeaponSet or p.type=="Socket" or p.type=="Mastery" or p.unlockConstraint
                    or p.isOnlyImage or p.isMultipleChoice or p.isMultipleChoiceOption then valid=false break end
                add[p]=true
                table.insert(path,p.id)
            end
            if valid and add[node] then
                if path[1]==id then
                    for j=1,math.floor(#path/2) do path[j],path[#path-j+1]=path[#path-j+1],path[j] end
                end
                local new = calc({addNodes=add},false)
                table.insert(list,{node=id, name=node.name, from=node.pathRoot.id, path=path,
                    dps=new.TotalDPS, life=new.Life, evasion=new.Evasion, es=new.EnergyShield,
                    stats=node.stats})
            end
        end
    end
    return {baseline=base.TotalDPS, candidates=list}
end
-- Marginal probes are for shortlisting only. Reload the final trees from XML.
local function probeTree(result, payload)
    result.allocations = {}
    for id,node in pairs(build.spec.allocNodes) do
        result.allocations[tostring(id)] = node.allocMode or 0
    end
    local probes = assert(json.decode(payload))
    if #probes == 0 then return end
    local calc, base = build.calcsTab:GetMiscCalculator()
    result.probeBase = base.TotalDPS
    result.probes = {}
    for _,change in ipairs(probes) do
        local add, remove = {}, {}
        for _,id in ipairs(change.add) do add[assert(build.spec.nodes[id])] = true end
        for _,id in ipairs(change.drop) do remove[assert(build.spec.nodes[id])] = true end
        local new = calc({addNodes=add, removeNodes=remove},false)
        table.insert(result.probes, {dps=new.TotalDPS,combined=new.CombinedDPS,poison=new.TotalPoisonDPS or 0,life=new.Life,es=new.EnergyShield,evasion=new.Evasion})
    end
end

function atlas(xml, depth, extra)
    if GlobalCache and GlobalCache.cachedData then wipeGlobalCache() end
    launch.main:SetMode("BUILD", false, "Atlas", xml)
    frame()
    frame()
    local env = assert(build.calcsTab.mainEnv, "Missing PoB calculations")
    local out = env.player.output
    local result = {version=launch.versionNumber, skill=env.player.mainSkill.activeEffect.grantedEffect.name,
        set=env.weaponSet, group=build.mainSocketGroup, supports={},
        partIndex=env.player.mainSkill.activeEffect.statSet.index}
    local sets = env.player.mainSkill.activeEffect.grantedEffect.statSets
    result.part = sets[result.partIndex] and sets[result.partIndex].label
    result.enemy = build.configTab.input.enemyIsBoss
    for i, effect in ipairs(env.player.mainSkill.effectList) do
        if i>1 then table.insert(result.supports, effect.grantedEffect.name) end
    end
    result.sharedNodes = {}
    for id,node in pairs(build.spec.nodes) do
        if node.alloc and (node.allocMode or 0)==0 and not node.ascendancyName then
            table.insert(result.sharedNodes,id)
        end
    end
    table.sort(result.sharedNodes)
    result.weapons = {}
    result.equipment = {}
    result.unparsed = {}
    for slot,item in pairs(env.player.itemList) do
        if type(slot)=="string" then
            result.equipment[slot] = item.title
            for _,kind in ipairs({"explicitModLines","implicitModLines","runeModLines","enchantModLines"}) do
                for _,mod in ipairs(item[kind] or {}) do
                    if mod.extra and mod.extra~="" then
                        result.unparsed[slot] = result.unparsed[slot] or {}
                        table.insert(result.unparsed[slot],mod.line)
                    end
                end
            end
        end
    end
    for i=1,2 do
        local item = env.player.itemList["Weapon "..i]
        result.weapons[i] = item and (item.title ~= "" and item.title or item.baseName) or "-"
    end
    for _, key in ipairs({"TotalDPS","CombinedDPS","TotalDotDPS","TotalPoisonDPS","ImpaleDPS","AverageDamage","Speed","ManaCost","HitChance",
        "CritChance","Life","Mana","Spirit","SpiritUnreserved","EnergyShield","Evasion","Armour",
        "FireResist","ColdResist","LightningResist","ChaosResist","Str","Dex","Int","ReqStr","ReqDex","ReqInt"}) do
        result[key] = out[key]
    end
    -- PoB only writes ReqX for positive requirements. A zero display value
    -- distinguishes a computed zero from an unavailable requirement.
    for _,attr in ipairs({"Str","Dex","Int"}) do
        local key = "Req"..attr
        if out[key] == nil and out[key.."String"] == 0 then result[key] = 0 end
    end
    if tonumber(depth)>0 then result.tree=rankPaths(env,tonumber(depth)) end
    if extra and extra ~= "" then probeTree(result,extra) end
    return json.encode(result)
end
