extends "res://art/battle.gd"

const Run = preload("res://game/run.gd")
const Content = preload("res://game/content.gd")
const Cues = preload("res://game/audio.gd")
const FONT = preload("res://art/hall.ttf")
const START = Rect2(112,412,284,62)
const REPLAY = Rect2(498,450,284,62)
const PAUSE = Rect2(1148,22,72,44)
const MUTED = Color("acc1d4")
var run := Run.new()
var audio := Cues.new()
var paused := false
var clock := 0.0
var manual := false
@onready var sky := $"../Sky"


func _ready() -> void:
	add_child(audio)
	run.sound.connect(audio.cue)


func _move() -> Vector2:
	return Vector2(
		int(Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT)) -
		int(Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT)),
		int(Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN)) -
		int(Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP)))


func _physics_process(dt: float) -> void:
	if not paused:
		clock += dt
		run.tick(dt,_move(),get_local_mouse_position(),manual)
	sky.arena = run.phase != Run.Phase.TITLE
	queue_redraw()


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT and run and run.phase == Run.Phase.BATTLE:
		paused = true
		manual = false


func _card(index: int) -> Rect2:
	return Rect2(142+index*340,235,316,262)


func _input(event: InputEvent) -> void:
	var key := KEY_NONE
	var click := false
	var p := get_local_mouse_position()
	if event is InputEventKey and event.pressed and not event.echo:
		key = event.keycode
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if not event.pressed:
			manual = false
			return
		click = true
	else:
		return
	var accept := key == KEY_ENTER or key == KEY_KP_ENTER
	match run.phase:
		Run.Phase.TITLE, Run.Phase.WON, Run.Phase.LOST:
			var title := run.phase == Run.Phase.TITLE
			if accept or (click and (START if title else REPLAY).has_point(p)):
				manual = false
				run.start(randi())
			elif not title and key == KEY_ESCAPE:
				run.phase = Run.Phase.TITLE
		Run.Phase.REWARD:
			for i in 3:
				if key == KEY_1+i or (click and _card(i).has_point(p)):
					manual = false
					run.choose(i)
					break
		Run.Phase.BATTLE:
			if key in [KEY_ESCAPE,KEY_P] or (click and PAUSE.has_point(p)) or (
					paused and (accept or (click and REPLAY.has_point(p)))):
				paused = not paused
				manual = false
			elif not paused:
				if key == KEY_SPACE:
					run.dash(_move())
				elif key == KEY_Q:
					run.pierce(run.aim(p,manual))
				elif click:
					manual = true


func _text(x: float, y: float, s: String, size: int, color := WHITE, center := false) -> void:
	var w := FONT.get_string_size(s,HORIZONTAL_ALIGNMENT_LEFT,-1,size).x if center else 0.0
	draw_string(FONT,Vector2(round(x-w/2),y),s,HORIZONTAL_ALIGNMENT_LEFT,-1,size,color)


func _button(box: Rect2, label: String) -> void:
	var hover := box.has_point(get_local_mouse_position())
	var c := WHITE if hover else GOLD
	draw_rect(box.grow(4),Color(c,0.6),false,1.0)
	draw_rect(box,c)
	for side in [-1,1]:
		gem(box.get_center()+Vector2(side*114,0),4,8,INK)
	_text(box.get_center().x,box.position.y+39,label,22,INK,true)


func _title() -> void:
	for j in 44:
		var p := Vector2(640+fmod(j*161.2,605.0),570-fmod(j*46.3+clock*12,510.0))
		var lum := 0.5+0.4*sin(clock*1.6+j)
		gem(p,1.8,4,Color(WHITE,lum))
	glow(Vector2(874,89),34+sin(clock*2)*6,GOLD)
	draw_line(Vector2(108,186),Vector2(160,186),GOLD,1.5)
	_text(176,192,"A S T R A L    S P I R E",17,GOLD)
	for i in 4:
		_text(102+i*101,309,"星穹回廊"[i],92,WHITE)
	_text(112,361,"逐风游侠   /   四重试炼   /   双首领挑战",19,MUTED)
	_button(START,"进入回廊")
	_text(112,519,"按 Enter 开始",16,GOLD)
	_text(110,622,"WASD   移动      Q   穿云箭      空格   逐风步",17,WHITE)
	_text(110,659,"自动射击最近敌人，按住鼠标左键手动瞄准",16,MUTED)


func _bar(box: Rect2, ratio: float, c: Color) -> void:
	draw_rect(box,Color("334158"))
	draw_rect(Rect2(box.position,Vector2(box.size.x*clampf(ratio,0,1),box.size.y)),c)


func _hud() -> void:
	draw_rect(Rect2(0,0,1280,78),Color("071224ed"))
	draw_rect(Rect2(0,620,1280,100),Color("071224f0"))
	_text(60,38,"逐风游侠",19)
	_text(195,38,"%d / %d" % [run.hp,run.max_hp],17,MINT)
	_bar(Rect2(60,51,230,8),run.hp/run.max_hp,MINT)
	var room: Dictionary = Content.ROOMS[run.room]
	var boss := room.has("boss")
	var banner := room.name as String
	if boss and not run.enemies.is_empty():
		var e := run.enemies[0]
		if e.hp <= e.max*0.5:
			banner += "   ·   狂暴"
		_bar(Rect2(440,53,400,7),e.hp/e.max,RED)
	elif not boss:
		banner += "    %d / %d" % [run.spawned-run.enemies.size(),room.count]
		for i in 4:
			gem(Vector2(605+i*23,56),6,6,GOLD if i<=run.room else MUTED.darkened(0.5))
	_text(640,37,"0%d    /    " % (run.room+1) + banner,20,GOLD,true)
	_text(975,49,"击破   %02d" % run.kills,18)
	draw_rect(PAUSE,Color("283e57"))
	_text(1184,50,"暂停",16,WHITE,true)
	_text(60,658,"WASD   移动",18)
	_text(60,689,"手动瞄准" if manual else "自动射击",16,MINT)
	for i in 2:
		var x := 265+260*i
		var cd := run.pierce_cd if i==0 else run.dash_cd
		var tip := "Q    穿云箭" if i==0 else "空格    逐风步"
		_text(x,658,tip,18)
		_text(x,689,"可用" if cd<=0 else "%.1f 秒" % cd,16,MINT if cd<=0 else MUTED)
		var total := Run.PIERCE_CD if i==0 else Run.STEP_CD*(0.6 if "wind" in run.gifts else 1.0)
		_bar(Rect2(x+65,681,115,4),1.0-cd/total,MINT)
	_text(835,658,"星辉祝福",17,GOLD)
	var buffs := PackedStringArray()
	for item in run.gifts:
		buffs.append(Content.GIFTS[item][0])
	_text(835,689,"清关后选择" if buffs.is_empty() else "   /   ".join(buffs),16,MUTED)


func _rewards() -> void:
	_text(640,142,"选择星辉祝福",39,GOLD,true)
	_text(640,185,"通过第 %d 关     /     进入下关恢复 28 点生命" % (run.room+1),18,MUTED,true)
	for i in 3:
		var box := _card(i)
		var x := box.get_center().x
		var data: Array = Content.GIFTS[run.choices[i]]
		var hover := box.has_point(get_local_mouse_position())
		var c: Color = [MINT,GOLD,ICE][i]
		draw_rect(box,Color("1e364d") if hover else Color("0d1d34"))
		draw_rect(box,c if hover else Color(c,0.48),false,2)
		glow(Vector2(x,306),49,c)
		for j in 4:
			var p := Vector2(x,306)+Vector2.from_angle(j*PI/2+clock*0.6)*30
			gem(p,3,5,c)
		gem(Vector2(x,306),12,24,c)
		_text(x,385,data[0],26,c,true)
		for j in range(1,data.size()):
			_text(x,404+j*27,data[j],17,WHITE,true)
		_text(x,545,"[ %d ]" % (i+1),18,GOLD,true)
	_text(640,590,"点击卡片 或 按 1 / 2 / 3",17,MUTED,true)


func _draw() -> void:
	if run.phase == Run.Phase.TITLE:
		_title()
		return
	if run.phase == Run.Phase.BATTLE:
		battle(run,clock)
		_hud()
		if not paused:
			return
	draw_rect(Rect2(0,0,1280,720),Color("071021e2"))
	if run.phase == Run.Phase.REWARD:
		_rewards()
		return
	var won := run.phase == Run.Phase.WON
	_text(640,235,"A S T R A L    S P I R E",17,GOLD,true)
	_text(640,314,"战斗暂停" if paused else ("回廊已征服" if won else "星火熄灭"),48,WHITE,true)
	_text(640,374,"第 %d 关      /      击破 %d      /      用时 %d 秒" % [run.room+1,run.kills,run.elapsed],20,MUTED,true)
	_button(REPLAY,"继续战斗" if paused else "再次挑战")
	_text(640,560,"按 P 或 Esc 继续" if paused else "Enter 再战      Esc 返回标题",16,MUTED,true)
