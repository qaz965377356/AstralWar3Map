extends RefCounted

# A positive count creates a swarm. A boss room has a single named opponent.
const ROOMS = [
	{"name": "雾隐前庭", "count": 12, "ranged_every": 4},
	{"name": "冰丝蛛后 · 织夜", "boss": "weaver", "hp": 1550.0},
	{"name": "碎星长阶", "count": 21, "ranged_every": 3},
	{"name": "寒霜巫妖 · 凛烬", "boss": "lich", "hp": 3200.0},
]

const GIFTS = {
	"haste": ["流星连弩", "缩短 25% 普攻间隔"],
	"force": ["破晓锋芒", "所有箭矢伤害提高 35%"],
	"split": ["双月弦", "普攻追加一支平行箭", "造成 50% 伤害"],
	"wind": ["踏风", "逐风步冷却缩短 40%", "闪避后立即重置穿云箭"],
	"nova": ["星陨", "穿云箭命中时引爆星尘", "对周围敌人追加 60 伤害"],
	"heart": ["不熄星火", "生命上限增加 45", "立即回满生命"],
}
