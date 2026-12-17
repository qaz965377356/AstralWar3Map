extends RefCounted

const Content = preload("res://game/content.gd")
const FIELD = Rect2(78, 106, 1124, 484)
const STEP_CD = 2.0
const PIERCE_CD = 3.5
enum Phase { TITLE, BATTLE, REWARD, LOST, WON }

signal sound(cue: String)
var rng := RandomNumberGenerator.new()
var phase := Phase.TITLE
var room := 0
var kills := 0
var spawned := 0
var elapsed := 0.0
var pos := FIELD.get_center()
var facing := Vector2.RIGHT
var hp := 100.0
var max_hp := 100.0
var grace := 0.0
var dash_cd := 0.0
var pierce_cd := 0.0
var attack_cd := 0.0
var spawn_cd := 0.0
var enemies: Array[Dictionary] = []
var shots: Array[Dictionary] = []
var warnings: Array[Dictionary] = []
var effects: Array[Dictionary] = []
var choices: Array = []
var gifts: Array = []


func start(run_seed: int) -> void:
	rng.seed = run_seed
	kills = 0
	elapsed = 0
	max_hp = 100
	hp = max_hp
	gifts.clear()
	choices.clear()
	_enter(0)


func _clear_field() -> void:
	enemies.clear()
	shots.clear()
	warnings.clear()
	effects.clear()


func _enter(index: int) -> void:
	_clear_field()
	room = index
	phase = Phase.BATTLE
	pos = FIELD.get_center() + Vector2(-160, 0)
	facing = Vector2.RIGHT
	spawned = 0
	spawn_cd = 0.0
	grace = 0.75
	attack_cd = 0.2
	dash_cd = 0.0
	pierce_cd = 0.0
	var data: Dictionary = Content.ROOMS[room]
	if data.has("boss"):
		_spawn(data.boss, Vector2(920, 348), data.hp, 40.0, 0.9)
	else:
		for i in range(4):
			_spawn_mob()
		spawn_cd = 1.1
	sound.emit("enter")


func _spawn(kind: String, at: Vector2, health: float, radius: float, delay: float) -> void:
	enemies.append({"kind": kind, "p": at, "hp": health, "max": health,
		"r": radius, "cd": delay, "cycle": 0, "flash": 0.0, "boss": radius > 25})
	spawned += 1


func _spawn_mob() -> void:
	var bounds := FIELD.grow(-18)
	var at := bounds.get_center()
	while at.distance_to(pos) < 285:
		at = bounds.position + Vector2(rng.randf(), rng.randf()) * bounds.size
		if rng.randi() % 2 == 0:
			at.x = bounds.position.x if at.x < 640 else bounds.end.x
		else:
			at.y = bounds.position.y if at.y < 348 else bounds.end.y
	var ranged := (spawned + 1) % int(Content.ROOMS[room].ranged_every) == 0
	_spawn("seer" if ranged else "wisp", at, 42 + room * 8, 15, 1.4)


func choose(index: int) -> void:
	if phase != Phase.REWARD or index < 0 or index >= choices.size():
		return
	var gift: String = choices[index]
	gifts.append(gift)
	choices.clear()
	if gift == "heart":
		max_hp += 45
		hp = max_hp
	hp = minf(max_hp, hp + 28)
	_enter(room + 1)


func _complete() -> void:
	_clear_field()
	if room == Content.ROOMS.size() - 1:
		phase = Phase.WON
		sound.emit("win")
		return
	phase = Phase.REWARD
	var pool := Content.GIFTS.keys()
	for item in gifts:
		pool.erase(item)
	for i in range(3):
		choices.append(pool.pop_at(rng.randi_range(0, pool.size() - 1)))
	sound.emit("gift")


func _fx(a: Vector2, b: Vector2, style: String, duration := 0.22) -> void:
	effects.append({"a": a, "b": b, "style": style, "life": duration, "total": duration})


func _hurt(damage: float) -> void:
	if grace > 0 or phase != Phase.BATTLE:
		return
	hp = maxf(0, hp - damage)
	grace = 0.65
	sound.emit("hurt")
	if hp <= 0:
		phase = Phase.LOST


func _hit(enemy: Dictionary, amount: float) -> void:
	if enemy.hp <= 0:
		return
	enemy.hp -= amount * (1.35 if "force" in gifts else 1.0)
	enemy.flash = 0.10
	if enemy.hp <= 0:
		kills += 1
		_fx(enemy.p, enemy.p, "burst")


func dash(direction: Vector2) -> void:
	if phase != Phase.BATTLE or dash_cd > 0:
		return
	var old := pos
	pos = (pos + (facing if direction.is_zero_approx() else direction.normalized()) * 154).clamp(
		FIELD.position, FIELD.end)
	_fx(old, pos, "step")
	grace = maxf(grace, 0.32)
	dash_cd = STEP_CD
	if "wind" in gifts:
		dash_cd *= 0.6
		pierce_cd = 0
	sound.emit("dash")


func aim(pointer: Vector2, manual: bool) -> Vector2:
	var target := pos + facing
	var best := INF
	if manual:
		target = pointer
	else:
		for e in enemies:
			var d := pos.distance_squared_to(e.p)
			if e.hp > 0 and d < best:
				best = d
				target = e.p
	return facing if pos.is_equal_approx(target) else pos.direction_to(target)


func pierce(direction: Vector2) -> void:
	if phase != Phase.BATTLE or pierce_cd > 0:
		return
	pierce_cd = PIERCE_CD
	var end := pos + direction.normalized() * 1280
	_fx(pos, end, "pierce", 0.3)
	sound.emit("pierce")
	for e in enemies:
		if e.hp > 0 and _on_line(e.p, pos, end, 23 + e.r):
			_hit(e, 95)
			if "nova" in gifts:
				_fx(e.p, e.p, "nova")
				for other in enemies:
					if other.p.distance_to(e.p) <= 110:
						_hit(other, 60)


func _on_line(p: Vector2, a: Vector2, b: Vector2, width: float) -> bool:
	return Geometry2D.get_closest_point_to_segment(p, a, b).distance_to(p) <= width


func _fire(at: Vector2, velocity: Vector2, damage: float, hostile: bool) -> void:
	shots.append({"p": at, "v": velocity, "damage": damage, "hostile": hostile})


func _warn(a: Vector2, b: Vector2, width: float, duration: float) -> void:
	warnings.append({"a": a, "b": b, "r": width, "t": duration, "total": duration})


func _cast(e: Dictionary) -> void:
	var fierce: bool = e.hp <= e.max * 0.5
	var dir: Vector2 = e.p.direction_to(pos)
	if e.kind == "seer":
		_fire(e.p, dir * 190, 10, true)
		e.cd = 2.4
		return
	var spider: bool = e.kind == "weaver"
	if e.cycle % 2 == 0:
		if spider:
			_warn(pos, pos, 92, 1.05)
			for side in [-1, 1]:
				var p := pos + dir.orthogonal() * 155 * float(side)
				_warn(p, p, 72, 1.05)
		else:
			for angle in ([0.0, 0.9, -0.9] if fierce else [0.0, PI / 2]):
				var axis := dir.rotated(angle) * 1350
				_warn(pos - axis, pos + axis, 34, 1.15)
	else:
		var n := 16 if fierce else 10
		for i in range(n):
			_fire(e.p, dir.rotated(i * TAU / n) * (205 if fierce else 155), 13, true)
		if not spider or fierce:
			_warn(pos, pos, 100, 1.2)
	e.cycle += 1
	e.cd = 1.65 if fierce else 2.15
	sound.emit("cast")


func _enemies_tick(dt: float) -> void:
	for e in enemies:
		if e.hp <= 0:
			continue
		e.flash = maxf(0, e.flash - dt)
		var dist := pos.distance_to(e.p)
		var speed := 87.0 + room * 11
		if e.boss:
			speed = 47 if dist > 220 else 0
		elif e.kind == "seer":
			speed = 55 if dist > 320 else 0
		e.p = e.p.move_toward(pos, speed * dt)
		if dist <= e.r + 11:
			_hurt(17 if e.boss else 9)
		if e.kind != "wisp":
			e.cd -= dt
			if e.cd <= 0:
				_cast(e)


func _projectiles_tick(dt: float) -> void:
	for i in range(shots.size() - 1, -1, -1):
		var s := shots[i]
		var prev: Vector2 = s.p
		s.p += s.v * dt
		var spent := false
		if s.hostile:
			if _on_line(pos, prev, s.p, 17):
				_hurt(s.damage)
				spent = true
		else:
			for e in enemies:
				if e.hp > 0 and _on_line(e.p, prev, s.p, e.r + 5):
					_hit(e, s.damage)
					spent = true
					break
		if spent or not FIELD.grow(45).has_point(s.p):
			shots.remove_at(i)
	for i in range(warnings.size() - 1, -1, -1):
		var w := warnings[i]
		w.t -= dt
		if w.t <= 0:
			var hit: bool = pos.distance_to(w.a) <= w.r if w.a == w.b else _on_line(pos, w.a, w.b, w.r)
			if hit:
				_hurt(21)
			_fx(w.a, w.b, "strike", 0.16)
			effects.back()["r"] = w.r
			warnings.remove_at(i)


func tick(dt: float, move: Vector2, pointer: Vector2, manual := false) -> void:
	if phase != Phase.BATTLE:
		return
	elapsed += dt
	pos = (pos + move.limit_length() * 258 * dt).clamp(FIELD.position, FIELD.end)
	grace = maxf(0, grace - dt)
	dash_cd = maxf(0, dash_cd - dt)
	pierce_cd = maxf(0, pierce_cd - dt)
	attack_cd -= dt
	spawn_cd -= dt
	for i in range(effects.size() - 1, -1, -1):
		effects[i].life -= dt
		if effects[i].life <= 0:
			effects.remove_at(i)
	var total: int = Content.ROOMS[room].get("count", 1)
	if spawn_cd <= 0 and spawned < total:
		_spawn_mob()
		spawn_cd = 0.72 if room == 0 else 0.52
	facing = aim(pointer, manual)
	if attack_cd <= 0 and not enemies.is_empty():
		_fire(pos, facing * 870, 25, false)
		if "split" in gifts:
			_fire(pos + facing.orthogonal() * 10, facing * 800, 12.5, false)
		attack_cd = 0.21 if "haste" in gifts else 0.28
	_enemies_tick(dt)
	_projectiles_tick(dt)
	if phase == Phase.LOST:
		_clear_field()
		return
	for i in range(enemies.size() - 1, -1, -1):
		if enemies[i].hp <= 0:
			enemies.remove_at(i)
	if spawned >= total and enemies.is_empty():
		_complete()
