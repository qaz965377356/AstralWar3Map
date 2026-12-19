shader_type spatial;
render_mode unshaded,blend_add,cull_disabled,depth_draw_never,shadows_disabled;
void vertex(){
    vec3 s=vec3(length(MODEL_MATRIX[0].xyz),length(MODEL_MATRIX[1].xyz),length(MODEL_MATRIX[2].xyz));
    MODELVIEW_MATRIX=VIEW_MATRIX*mat4(INV_VIEW_MATRIX[0]*s.x,INV_VIEW_MATRIX[1]*s.y,INV_VIEW_MATRIX[2]*s.z,MODEL_MATRIX[3]);
}
void fragment(){
    vec2 p=UV*2.-1.;
    float d=length(p);
    float r=exp(-4.1*d)*(1.-smoothstep(.65,1.,d));
    ALBEDO=pow(COLOR.rgb,vec3(2.15))*1.64;
    ALPHA=COLOR.a*r;
}
