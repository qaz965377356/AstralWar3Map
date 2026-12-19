shader_type spatial;
render_mode unshaded,cull_front,shadows_disabled,fog_disabled;
uniform vec3 ink : source_color=vec3(.085,.042,.118);
uniform float weight=1.;
uniform bool guided=false;
void vertex(){
    vec4 v=MODELVIEW_MATRIX*vec4(VERTEX,1.);
    vec3 n=normalize(MODELVIEW_NORMAL_MATRIX*NORMAL);
    vec4 clip=PROJECTION_MATRIX*v;
    vec2 outward=n.xy/max(.35,length(n.xy));
    float px=weight*clamp(VIEWPORT_SIZE.y/930.,.77,2.42)*clamp(1.69+v.z*.069,.62,1.48);
    // The pressure is part of the skinned surface, not a screen-space mask.
    if(guided) px*=mix(.24,1.08,smoothstep(.035,.87,UV2.y));
    clip.xy+=outward*2.*px*clip.w/VIEWPORT_SIZE;
    // Push the shell behind the original in reverse Z, avoiding interior ink
    // through the nose, lashes and the fine part lines on the costumes.
    clip.z-=.00012;
    POSITION=clip;
}
void fragment(){ALBEDO=ink;}
