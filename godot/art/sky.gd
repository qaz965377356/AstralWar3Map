extends Node2D
## Static illustration. Only redraw when switching between the title and arena.
var arena := false:
	set(value):
		if arena != value:
			arena = value
			queue_redraw()

const MOON = Vector2(874, 266)
const GOLD = Color("edcc8e")
var random := RandomNumberGenerator.new()


func _draw() -> void:
	random.seed = 29
	var colors := [Color("080f29"), Color("20365b"), Color("5497a5"), Color("fac89c"), Color("30667f"), Color("09172d")]
	var stops := [0, 190, 380, 460, 461, 720]
	for i in range(colors.size() - 1):
		for y in range(stops[i], stops[i + 1]):
			var t := inverse_lerp(stops[i], stops[i + 1], y)
			draw_rect(Rect2(0, y, 1280, 1), colors[i].lerp(colors[i + 1], t))
	for i in 520:
		var at := Vector2(random.randf_range(0,1280), random.randf_range(0,410))
		draw_circle(at, random.randf_range(0.4,1.65), Color(0.85,0.97,1,random.randf_range(0.25,0.95)))
	for i in 28:
		var p := Vector2(random.randf_range(0,1280), random.randf_range(0,310))
		draw_line(p, p + Vector2(1, -0.39) * random.randf_range(30,180), Color("4cd5ee28"), 1,true)
	for i in range(48,0,-1):
		draw_circle(MOON, 134+i*5, Color(0.48,0.98,1,0.018))
	draw_circle(MOON, 147, Color("dcfbeb"))
	for r in [163, 170, 211]:
		draw_arc(MOON, r, 0, TAU, 160, Color(GOLD,0.58), 1.1,true)
	for i in 60:
		var v := Vector2.from_angle(TAU*i/60)
		draw_line(MOON + v*170, MOON+v*(180 if i%5 == 0 else 173),GOLD,1,true)
	for i in 180:
		var y := random.randf_range(464,719)
		var x := random.randfn(874, (y-440)*0.6)
		draw_line(Vector2(x-15,y),Vector2(x+random.randf_range(20,75),y),Color(0.67,1,0.96,random.randf_range(0.08,0.44)),1.5)
	_ridge(462, 138, Color("547b90"), Color("75a3aa"))
	_ridge(466, 104, Color("315374"), Color("3e6784"))
	for i in range(-3,4):
		var h := [300,180,110,78][absi(i)] as int
		_spire(874+i*45,410+absi(i)*7,h, 28 if i == 0 else 21)
	draw_colored_polygon([Vector2(690,409),Vector2(854,388),Vector2(1058,409),
		Vector2(964,452),Vector2(876,504),Vector2(789,452)],Color("122643"))
	for i in 31:
		var x := 695+i*12
		var y := 416 + (1.0-absf(x-875)/180)*random.randf_range(38,109)
		draw_colored_polygon([Vector2(x,409),Vector2(x+14,409),Vector2(x+4,y)], Color("254865") if i%2 else Color("152b4e"))
	for side in [-1,1]:
		for i in 3:
			var x: int = 874 + side*(210+i*47)
			var y: int = 206 + i*54 + side*18
			_crystal(Vector2(x,y), 12-i*2)
	for i in 250:
		var x := random.randf_range(0,1280)
		var y := random.randf_range(295,425)
		draw_line(Vector2(x,y),Vector2(x+random.randf_range(14,158),y),Color(0.89,1,1,0.11),random.randf_range(0.6,2.7))
	_foreground()
	for x in range(0,850,2):
		draw_rect(Rect2(x,0,2,720),Color(0.017,0.039,0.108,0.94*smoothstep(850,265,x)))
	if arena:
		_floor()


func _ridge(base: int, height: int, dark: Color, light: Color) -> void:
	for x in range(-90,1350,49):
		var peak := Vector2(x, base-random.randf_range(0.25,1.0)*height)
		var foot := Vector2(x-24,base)
		draw_colored_polygon([Vector2(x-165,base),peak,foot],dark)
		draw_colored_polygon([foot,peak,Vector2(x+123,base)],light)


func _spire(x: int, y: int, h: int, w: int) -> void:
	draw_set_transform(Vector2(x,y))
	var cap := Vector2(0,-h)
	var roof := -h*0.59
	draw_rect(Rect2(-w,roof,w*2,-roof),Color("1a3855"))
	draw_rect(Rect2(-w,roof,w,-roof),Color("245374"))
	draw_colored_polygon([Vector2(-w-6,roof),cap,Vector2(0,roof)],Color("367494"))
	draw_colored_polygon([Vector2(0,roof),cap,Vector2(w+6,roof)],Color("11203c"))
	draw_line(Vector2(-w-6,roof),cap,GOLD,1.5,true)
	draw_line(cap,Vector2(w+6,roof),GOLD,1.5,true)
	for offset in [-0.68,0.0,0.68]:
		var a := Vector2(offset*w,roof+14)
		draw_line(a,a+Vector2(0,h*0.22),Color("84e6dc"),2,true)
	for level in [roof,roof+6,roof*0.42]:
		draw_line(Vector2(-w-4,level),Vector2(w+4,level),GOLD,1.5)
	draw_line(cap,cap-Vector2(0,18),GOLD,1.5)
	_crystal(cap-Vector2(0,21),6)
	draw_set_transform(Vector2.ZERO)


func _crystal(p: Vector2, r: float) -> void:
	var a := p + Vector2(0,-2*r)
	var b := p + Vector2(0,2*r)
	draw_colored_polygon([a,p+Vector2(-r,0),b],Color("9bfff2"))
	draw_colored_polygon([a,p+Vector2(r,0),b],Color("3987a1"))
	draw_polyline([a,p+Vector2(-r,0),b,p+Vector2(r,0),a],GOLD,1,true)


func _foreground() -> void:
	for side in [1,-1]:
		draw_set_transform(Vector2(0 if side==1 else 1280,0),0,Vector2(side,1))
		for i in 78:
			var x := i*6
			var y := 458.0+0.5*x+sin(x*0.017)*18
			var h := random.randf_range(42,230)*(1.0-i/80.0)
			var c := Color("0b192f") if i%3 else Color("122641")
			for j in 5:
				var w := h*(0.06+j*0.026)
				var top := y-h+j*h*0.155
				draw_colored_polygon([Vector2(x-w,top+h*0.40),Vector2(x,top),Vector2(x+w,top+h*0.40)],c)
		draw_colored_polygon([Vector2(0,390),Vector2(310,584),Vector2(555,671),Vector2(740,720),Vector2(0,720)],Color("071026"))
	draw_set_transform(Vector2.ZERO)


func _floor() -> void:
	draw_rect(Rect2(0,0,1280,720),Color("050d22ab"))
	var rect := Rect2(62,90,1156,516)
	var center := rect.get_center()
	draw_rect(rect,Color("112036f8"))
	for x in range(-480,1218,64):
		for k in [-1,1]:
			var a := Vector2(x,90 if k==1 else 606)
			var b := a + Vector2(516,516*k)
			if a.x < 62:
				a.y += (62-a.x)*k
				a.x = 62
			if b.x > 1218:
				b.y -= (b.x-1218)*k
				b.x = 1218
			if a.x < b.x:
				draw_line(a,b,Color("2d8baf25"),1,true)
	for r in [82, 92, 200, 211, 239]:
		draw_arc(center,r,0,TAU,160,Color("5ca5b638"),1.5,true)
	for j in 12:
		var dir := Vector2.from_angle(TAU*j/12)
		draw_line(center+dir*93,center+dir*199,Color("5ca5b62c"),1,true)
		draw_line(center+dir*211,center+dir.rotated(PI/3)*211,Color("5ca5b626"),1,true)
	for size in [0,6,10]:
		draw_rect(rect.grow(size),Color("83c4c799"),false,1.5)
	for p in [rect.position,rect.end,Vector2(62,606),Vector2(1218,90)]:
		_crystal(p,10)
