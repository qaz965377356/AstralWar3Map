shader_type spatial;
render_mode unshaded,cull_disabled,depth_draw_never,blend_mix,shadows_disabled;
varying vec3 local;
void vertex(){local=VERTEX;}
float thread(float d,float width){
    float aa=clamp(fwidth(d),.001,.17);
    return 1.-smoothstep(width,width+aa*.76,abs(d));
}
void fragment(){
    vec3 n=normalize(NORMAL);
    if(dot(VIEW,n)<0.) n=-n;
    float rim=pow(1.-abs(dot(VIEW,n)),2.);
    float cap=UV2.y;
    float half_light=.5+.5*dot(n,normalize(vec3(-.61,.72,.53)));
    float face=smoothstep(.36,.86,half_light);
    float grain=local.x*1.92+local.y*2.23+local.z;
    float crystal=sin(grain*6.8+sin(local.z*6.7+local.y*3.6));
    float vein=thread(crystal,.018)*(1.-smoothstep(.08,.71,fwidth(crystal)));
    float edge=thread(UV.x,.013)+thread(UV.x-1.,.013);
    float seam=thread(UV.y-.72,.012)+.56*thread(UV.y-.23,.007);
    float spark=pow(max(0.,dot(n,normalize(vec3(.48,.11,.58)))),12.);
    float heart=smoothstep(.45,.94,UV.y);
    vec3 dye=pow(COLOR.rgb,vec3(2.13));
    vec3 inside=mix(dye*vec3(.087,.116,.31),dye*vec3(.56,.83,1.42),.16+.68*face+.16*crystal);
    inside=mix(inside,vec3(.66,1.01,1.34),cap*.67+heart*.19);
    vec3 luster=vec3(.93,1.46,1.96)*(.86*edge+.36*seam+.16*vein+.26*rim+.41*spark);
    ALBEDO=inside+luster+vec3(.19,.42,.74)*heart;
    ALPHA=COLOR.a*clamp(.71+.16*face+.19*edge+.08*seam,0.,.98);
}
