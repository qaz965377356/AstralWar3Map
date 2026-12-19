shader_type spatial;
render_mode cull_disabled,depth_draw_never,unshaded,blend_add,shadows_disabled;
uniform vec4 tint : source_color;
uniform float open=0.;
uniform float counter=0.;
uniform float timer=0.;
uniform sampler2D scene_z : hint_depth_texture,filter_nearest,repeat_disable;
float edge(float d,float w) {
    return 1.-smoothstep(w,w+clamp(fwidth(d),.001,.037),abs(d));
}
void fragment() {
    float z=textureLod(scene_z,SCREEN_UV,0.).r;
    vec4 view=INV_PROJECTION_MATRIX*vec4(SCREEN_UV*2.-1.,z,1.);
    float gap=VERTEX.z-view.z/view.w;
    float intersection=1.-smoothstep(.013,.26,gap);
    float rim=pow(1.-clamp(abs(dot(normalize(NORMAL),VIEW)),0.,1.),2.);
    vec2 p=UV*2.-1.;
    float az=atan(p.y,p.x+.0001);
    float radius=length(vec2(p.x,p.y*.78));
    float side=abs(p.x);
    float altitude=abs(p.y);
    float shell=edge(side-.972,.006)+edge(altitude-.967,.008);
    float lace=edge(altitude-.83-.039*cos(9.4*p.x+timer),.003);
    float flute=edge(radius-.27-.122*cos(6.*az+timer),.005);
    float heart=edge(radius-.446,.004)+edge(radius-.41,.004);
    float spear=edge(abs(p.y)*.31+side-.147,.006);
    float spine=edge(abs(fract(p.x*3.5+.5)-.5),.008);
    float sheen=pow(.5+.5*cos(p.x*4.78+timer*2.+p.y*.81),5.);
    vec3 metal=mix(tint.rgb,vec3(1.74,.872,.22),.58+.42*counter);
    vec3 field=tint.rgb*(.056+.159*rim+.107*sheen+.16*spine+.56*intersection);
    ALBEDO=field+metal*(.71*shell+.33*lace+.42*flute+.59*heart+.81*spear);
    ALPHA=open*smoothstep(.0,.037,gap)*(.67+.31*counter);
}
