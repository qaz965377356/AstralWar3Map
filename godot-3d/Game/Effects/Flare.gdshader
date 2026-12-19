shader_type spatial;
render_mode unshaded,blend_add,depth_draw_never,cull_disabled,shadows_disabled;
void vertex(){
    float scale=length(MODEL_MATRIX[0].xyz);
    MODELVIEW_MATRIX=VIEW_MATRIX*mat4(INV_VIEW_MATRIX[0]*scale,INV_VIEW_MATRIX[1]*scale,INV_VIEW_MATRIX[2]*scale,MODEL_MATRIX[3]);
}
void fragment(){
    vec2 p=abs(UV*2.-1.);
    float r=length(p);
    float core=exp(-17.*r);
    float halo=exp(-6.1*r)*.38;
    float feather=clamp(fwidth(p.x)*.38,.015,.25);
    float ray=max(exp(-p.x/(.023+feather))*exp(-p.y*3.2),exp(-p.y/(.018+feather))*exp(-p.x*4.6));
    vec3 tint=pow(COLOR.rgb,vec3(2.18));
    ALBEDO=tint*(halo+1.5*ray)+vec3(1.88,1.74,1.59)*(core+.28*ray);
    ALPHA=COLOR.a*(1.-smoothstep(.47,1.,r));
}
