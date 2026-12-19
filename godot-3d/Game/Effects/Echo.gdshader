shader_type spatial;
render_mode unshaded,blend_mix,depth_draw_never,cull_back,shadows_disabled;
uniform vec4 tint : source_color;
uniform float age = 0.;
varying float h;
void vertex() { h=(MODEL_MATRIX*vec4(VERTEX,1.)).y; }
void fragment() {
    float rim=1.-clamp(abs(dot(normalize(VIEW),normalize(NORMAL))),0.,1.);
    float streaks=.6+.4*sin(32.*h+4.*age);
    ALBEDO=tint.rgb*(.44+.7*rim*rim+.23*streaks);
    ALPHA=.27*(1.-age)*(1.-age);
}
