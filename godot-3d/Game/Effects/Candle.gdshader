shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;
varying float seed;
void vertex(){
    seed=MODEL_MATRIX[3].x*6.1+MODEL_MATRIX[3].z*2.8;
    float scale=length(MODEL_MATRIX[0].xyz);
    MODELVIEW_MATRIX=VIEW_MATRIX*mat4(INV_VIEW_MATRIX[0]*scale,INV_VIEW_MATRIX[1]*scale,INV_VIEW_MATRIX[2]*scale,MODEL_MATRIX[3]);
}
void fragment(){
    vec2 p=UV*2.-1.;
    float r=length(p);
    float fan=exp(-17.*abs(p.x))*exp(-5.*abs(p.y));
    float brightness=.69+.034*sin(seed+TIME*2.17)+.018*sin(.45*seed+TIME*4.11);
    float bloom=(exp(-5.6*r)+.24*fan)*(1.-smoothstep(.74,1.,r));
    ALBEDO=vec3(1.86,.494,.111)*bloom+vec3(2.06,1.26,.4)*exp(-27.*r);
    ALPHA=brightness;
}
