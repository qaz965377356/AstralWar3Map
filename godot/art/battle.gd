extends Node2D

const INK = Color("071325")
const WHITE = Color("edfff8")
const MINT = Color("6aefdb")
const GOLD = Color("f2d395")
const RED = Color("ff687f")
const ICE = Color("86cdff")


func gem(p: Vector2, w: float, h: float, tint: Color) -> void:
	var top := p + Vector2(0,-h)
	var bottom := p + Vector2(0,h)
	draw_colored_polygon([top,p+Vector2(-w,0),bottom],tint.lightened(0.24))
	draw_colored_polygon([top,p+Vector2(w,0),bottom],tint.darkened(0.24))


func glow(p: Vector2, radius: float, tint: Color) -> void:
	for i in range(5,0,-1):
		draw_circle(p,radius*i/5,Color(tint,0.08))


func _ranger(p: Vector2, aim: Vector2, protected: bool, t: float) -> void:
	glow(p,38,MINT)
	draw_circle(p,17,INK)
	draw_arc(p,18,0,TAU,36,Color(MINT,0.75),1.6,true)
	if protected:
		draw_arc(p,26,0,TAU,48,WHITE,1.8,true)
	draw_set_transform(p,aim.angle())
	var tail := sin(t*9)*5
	draw_colored_polygon([Vector2(-4,-8),Vector2(-42,tail-5),Vector2(-26,tail+2),
		Vector2(-35,tail+10),Vector2(-4,9)], Color("38c9b7"))
	draw_colored_polygon([Vector2(-11,-12),Vector2(16,0),Vector2(-11,12),Vector2(-5,0)],WHITE)
	draw_arc(Vector2(-3,0),25,-0.94,0.94,24,GOLD,3,true)
	draw_polyline([Vector2(12,-20),Vector2(4,0),Vector2(12,20)],GOLD,1,true)
	draw_line(Vector2(5,0),Vector2(32,0),WHITE,2)
	draw_set_transform(Vector2.ZERO)


func _enemy(e: Dictionary, t: float) -> void:
	var p: Vector2 = e.p
	var c := RED if e.kind == "wisp" else Color("ce94ff")
	if e.boss:
		c = ICE if e.kind == "lich" else Color("c39dff")
		if e.hp <= e.max*0.5:
			c = Color("ff678c")
	if e.flash > 0:
		c = WHITE
	glow(p,e.r*1.65,c)
	draw_circle(p,e.r,INK)
	if e.kind == "weaver":
		for side in [-1,1]:
			for i in 4:
				var v := Vector2(side*26, (i-1.5)*15)
				var knee := v*1.65 + Vector2(0,sin(t*5+i)*6-7)
				var tip := v*2.35 + Vector2(-side*7,16)
				draw_polyline([p+v*0.55,p+knee,p+tip],c,5,true)
				gem(p+knee,4,7,WHITE)
		gem(p,24,37,c)
		gem(p,16,25,INK)
		for i in 4:
			draw_circle(p+Vector2((i-1.5)*7,7-absf(i-1.5)*3),3,RED)
		gem(p+Vector2(0,-10),6,11,WHITE)
	elif e.kind == "lich":
		for i in 8:
			var v := Vector2.from_angle(i*PI/4+t*0.55)
			gem(p+v*53,6,12,c)
		draw_arc(p,53,0,TAU,64,c,1.3,true)
		draw_set_transform(p)
		draw_colored_polygon([Vector2(-34,32),Vector2(-23,-18),Vector2(23,-18),Vector2(34,32),
			Vector2(0,16)],c.darkened(0.48))
		for i in range(-1,2):
			gem(Vector2(i*16,-26),10,27-abs(i)*7,GOLD)
		gem(Vector2.ZERO,23,29,c)
		gem(Vector2(0,-4),15,17,INK)
		gem(Vector2(0,-4),10,3,WHITE)
		draw_set_transform(Vector2.ZERO)
	else:
		for i in (3 if e.kind == "wisp" else 4):
			var n := 3 if e.kind == "wisp" else 4
			var v := Vector2.from_angle(i*TAU/n + t)
			draw_colored_polygon([p+v.rotated(-0.9)*10,p+v*20,p+v.rotated(0.9)*10],c)
		draw_circle(p,9,INK)
		gem(p,5,7,c)
		if e.hp < e.max:
			draw_rect(Rect2(p.x-14,p.y-26,28*e.hp/e.max,3),c)


func _zone(a: Vector2, b: Vector2, r: float, progress: float, c: Color) -> void:
	if a == b:
		draw_circle(a,r,Color(c,0.17))
		draw_arc(a,r,0,TAU,64,c,2,true)
		draw_arc(a,r*progress,0,TAU,64,c,3,true)
	else:
		var v := a.direction_to(b).orthogonal()*r
		draw_line(a,b,Color(c,0.22),r*2,true)
		for side in [-1,1]:
			draw_line(a+v*side,b+v*side,c,2,true)
		draw_line(a,b,Color(c,0.36),maxf(1,r*progress*2),true)


func battle(run, time: float) -> void:
	for w in run.warnings:
		_zone(w.a,w.b,w.r,1.0-w.t/w.total,RED)
	for e in run.enemies:
		_enemy(e,time)
	for s in run.shots:
		var c := RED if s.hostile else MINT
		draw_line(s.p-s.v.normalized()*20,s.p,c,3,true)
		glow(s.p,12,c)
		draw_circle(s.p,6 if s.hostile else 3,c)
		draw_circle(s.p,2,WHITE)
	for fx in run.effects:
		var t: float = fx.life/fx.total
		match fx.style:
			"burst","nova":
				var radius := 110 if fx.style == "nova" else 36
				draw_arc(fx.a,radius*(1-t),0,TAU,48,Color(GOLD,t),3,true)
				for j in 8:
					var v := Vector2.from_angle(TAU*j/8)*radius
					draw_line(fx.a+v*(1-t),fx.a+v*(1.3-t),Color(WHITE,t),2,true)
			"strike":
				_zone(fx.a,fx.b,fx.r,1,Color(1,0.71,0.75,t))
			_:
				draw_line(fx.a,fx.b,Color(MINT,t*0.3),46*t,true)
				draw_line(fx.a,fx.b,Color(WHITE,t),7*t,true)
	_ranger(run.pos,run.facing,run.grace>0,time)
