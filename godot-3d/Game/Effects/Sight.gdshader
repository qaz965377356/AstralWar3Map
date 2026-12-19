shader_type spatial;
render_mode blend_mix, unshaded, depth_draw_never, depth_test_disabled, cull_back, shadows_disabled;
uniform sampler2D depth_buffer : hint_depth_texture, repeat_disable, filter_nearest;
uniform vec4 tint : source_color;
void fragment() {
    float z=textureLod(depth_buffer,SCREEN_UV,0.).r;
    vec4 actual=INV_PROJECTION_MATRIX*vec4(SCREEN_UV*2.-1.,z,1.);
    float gap=actual.z/actual.w - VERTEX.z;
    if(gap<.22) discard;
    float edge=1.-clamp(abs(dot(normalize(VIEW),normalize(NORMAL))),0.,1.);
    ALBEDO=mix(vec3(.046,.27,.42),vec3(.23,.94,1.),edge*edge);
    ALPHA=smoothstep(.22,.49,gap)*(.37+.39*edge);
}
