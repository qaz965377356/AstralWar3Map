package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local w = dofile("tests/spire_world_fixture.lua")({0})
local motion = w.load("ui_core.ui_motion")
local kit = w.load("ui_core.ui_kit")
local pool = w.load("ui_core.ui_pool")
w.B.UI.setAlpha = function(f,a) f.alpha=a end
motion.start()
motion.start()
assert(#w.timers==1)
local frame = {}
pool.register("probe",frame,{layer=3})
pool.open("probe")
local a=frame.alpha
w.step(.10)
assert(a<frame.alpha and frame.alpha<255)
pool.close("probe")
w.step(.20)
assert(not frame.visible and frame.alpha==255)
pool.open("probe")
assert(frame.visible and frame.alpha==a)
local bar=kit.CreateProgressBar({name="probeBar",w=.10,h=.01,animate=true})
bar.setRatio(.2)
local start = bar.fill.w
bar.setRatio(.9)
w.step(.1)
local middle = bar.fill.w
bar.setRatio(.9)
w.step(.2)
assert(start<middle and middle<bar.fill.w)
bar.setRatio(.1)
assert(bar.fill.w<start and #w.timers==1)
print("PASS  modal animation, interruption and progress easing on a shared clock")
