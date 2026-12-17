shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never;
uniform vec4 tint : source_color = vec4(0.3,0.86,1.0,1.0);
uniform float age : hint_range(0,1) = 0.0;
uniform float half_arc = 3.141593;
uniform bool warning = false;
void fragment(){
    vec2 p = UV * 2.0 - 1.0;
    float r = length(p);
    float a = atan(p.x, p.y);
    if (r > 1.0 || abs(a)>half_arc) discard;
    float border = smoothstep(0.968,0.987,r);
    float edge = smoothstep(half_arc-0.025,half_arc,abs(a));
    float sweep = exp(-abs(r-age)*29.0);
    float spokes = pow(max(0.0,cos(18.0*a-10.0*r+age*6.0)),9.0);
    float feather = spokes * smoothstep(0.45,0.95,r);
    float light = warning ? 0.13+0.8*border+0.7*sweep : (0.07+border+edge+0.7*sweep+feather)*(1.0-age);
    ALBEDO=tint.rgb * 1.8;
    ALPHA=clamp(light,0.0,1.0);
}
