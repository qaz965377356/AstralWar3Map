extends SceneTree

const Run = preload("res://game/run.gd")
const DT = 1.0/60
var failures := 0


func check(condition: bool, message: String) -> void:
	if not condition:
		failures += 1
		push_error(message)


func _initialize() -> void:
	call_deferred("_suite")


func _suite() -> void:
	_cooldowns()
	_boss()
	_rewards()
	_full_run()
	_input_smoke()
	# Allow the audio mixer to release stopped voices before terminating the tree.
	await create_timer(0.22).timeout
	if failures == 0:
		print("PASS run_spec | cooldowns, telegraphs, rewards, victory, defeat, restart, controls")
	quit(1 if failures else 0)


func _cooldowns() -> void:
	var r := Run.new()
	r.start(10)
	var origin := r.pos
	r.dash(Vector2.RIGHT)
	r.dash(Vector2.RIGHT)
	check(r.pos == origin+Vector2(154,0),"dash ignores repeated input")
	r._hurt(99)
	check(r.hp == 100,"dash grants invulnerability")
	r._enter(1)
	var boss := r.enemies[0]
	r.pierce(Vector2.LEFT)
	r.pierce(Vector2.RIGHT)
	check(boss.hp == boss.max,"miss and cooldown")
	r.gifts.append("wind")
	r.dash(Vector2.RIGHT)
	r.pierce(Vector2.RIGHT)
	check(boss.hp == boss.max-95,"wind resets pierce")


func _boss() -> void:
	var r := Run.new()
	r.start(5)
	r._enter(1)
	r.grace = 0
	r._cast(r.enemies[0])
	check(r.warnings.size() == 3,"weaver telegraphs three circles")
	r._projectiles_tick(1.0)
	check(r.hp == 100,"no damage during warning")
	r._projectiles_tick(0.06)
	check(r.hp == 79 and r.warnings.is_empty(),"one impact on expiry")
	r._enter(3)
	r.grace = 0
	var lich := r.enemies[0]
	lich.hp = lich.max*0.5
	r._cast(lich)
	check(r.warnings.size() == 3,"enraged lich adds third line")
	r.pos += Vector2(0,150)
	r._projectiles_tick(1.2)
	check(r.hp == 79,"walking out of lines prevents damage")
	r._cast(lich)
	check(r.shots.size() == 16,"enraged volley")
	r._hurt(100)
	check(r.phase == Run.Phase.LOST,"lethal damage")
	r.start(5)
	check(r.hp == 100 and r.shots.is_empty() and r.warnings.is_empty(),"clean restart")


func _rewards() -> void:
	var r := Run.new()
	r.start(3)
	r.hp = 50
	r._complete()
	var timer := r.elapsed
	r.tick(1.0,Vector2.RIGHT,Vector2.ZERO)
	r.choose(-1)
	check(r.phase == Run.Phase.REWARD and r.elapsed == timer,"reward freezes battle")
	check(r.choices.size() == 3 and r.choices[0] != r.choices[1] and
		r.choices[1] != r.choices[2] and r.choices[0] != r.choices[2],"unique gifts")
	var first: String = r.choices[0]
	r.choose(0)
	r.choose(1)
	check(r.room == 1 and r.gifts == [first] and r.hp >= 78,"one gift, heal and advance")
	r._complete()
	check(first not in r.choices,"no repeats across rooms")


func _full_run() -> void:
	# No edits to HP, waves or cooldowns. A moving player uses Q on cooldown.
	var r := Run.new()
	r.start(2)
	for i in 7200:
		if r.phase == Run.Phase.REWARD:
			r.choose(0)
		if r.phase != Run.Phase.BATTLE:
			break
		var t := (i+1)*DT
		var dest := Vector2(640+325*cos(t*0.8),348+179*sin(t*0.8))
		r.pierce(r.aim(Vector2.ZERO,false))
		r.tick(DT,r.pos.direction_to(dest),Vector2.ZERO)
	check(r.phase == Run.Phase.WON and r.kills == 35 and r.gifts.size() == 3,"full run")
	check(r.enemies.is_empty() and r.warnings.is_empty() and r.shots.is_empty(),"cleanup")
	r.start(2)
	check(r.room == 0 and r.kills == 0 and r.gifts.is_empty() and r.max_hp == 100,"reset")
	for i in 7200:
		if r.phase == Run.Phase.REWARD:
			r.choose(0)
		if r.phase != Run.Phase.BATTLE:
			break
		r.tick(DT,Vector2.ZERO,Vector2.ZERO)
	check(r.phase == Run.Phase.LOST and r.enemies.is_empty(),"idle player dies")


func _key(game, key: Key) -> void:
	var event := InputEventKey.new()
	event.keycode = key
	event.pressed = true
	game._input(event)


func _input_smoke() -> void:
	var scene := preload("res://scenes/main.tscn").instantiate()
	root.add_child(scene)
	var game := scene.get_node("Game")
	_key(game,KEY_ENTER)
	_key(game,KEY_P)
	_key(game,KEY_Q)
	check(game.paused and game.run.pierce_cd == 0,"pause blocks casts")
	_key(game,KEY_ESCAPE)
	_key(game,KEY_Q)
	_key(game,KEY_SPACE)
	check(game.run.pierce_cd > 0 and game.run.dash_cd > 0,"key bindings")
	game.run._complete()
	_key(game,KEY_2)
	check(game.run.room == 1,"keyboard reward")
	game.audio.stop()
	scene.free()
