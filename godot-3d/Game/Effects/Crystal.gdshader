shader_type spatial;
render_mode unshaded,cull_disabled,shadows_disabled;
uniform bool bullet=false;
void fragment(){
    float n=clamp(abs(dot(normalize(NORMAL),normalize(VIEW))),0.,1.);
    float rim=pow(1.-n,2.);
    float glint=smoothstep(.83,.98,dot(normalize(NORMAL),normalize(vec3(-.26,.42,.86))));
    vec3 pigment=pow(COLOR.rgb,vec3(2.1));
    vec3 c=pigment*(.44+1.28*n)+vec3(.26,.33,.43)*rim;
    if (bullet) {
        c=pigment*(.32+1.74*n);
        c=mix(c,vec3(2.2,1.18,1.1),smoothstep(.83,.998,n)*.88);
        c+=vec3(.32,.011,.035)*rim;
    }
    ALBEDO=c+vec3(1.2,.92,.77)*glint;
}
