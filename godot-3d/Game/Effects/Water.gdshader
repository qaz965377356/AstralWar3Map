shader_type spatial;
render_mode unshaded;
varying vec2 plane;
void vertex() { plane=(MODEL_MATRIX*vec4(VERTEX,1.0)).xz; }
void fragment(){
    vec2 p=plane;
    float wave=sin(p.x*1.7+p.y*14.0+TIME)*0.035+sin(2.4*p.x+TIME*1.3)*.03;
    float caustic=pow(max(0.,cos((length(p)+wave)*36.-TIME*1.4)),14.);
    float moon=pow(max(0.,cos(wave+p.x*.08)),54.)*.4;
    vec3 water=mix(vec3(.009,.038,.069),vec3(.035,.19,.23),moon+wave);
    vec2 ray=vec2(sin(atan(p.y,p.x)*12.+wave*5.),length(p)-10.15);
    float lamps=exp(-ray.y*.92-abs(ray.x)*4.);
    ALBEDO=water+vec3(.02,.1,.11)*caustic+vec3(.48,.13,.026)*min(1.,lamps)*(.52+wave*7.);
}
