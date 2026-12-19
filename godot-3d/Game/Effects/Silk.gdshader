shader_type spatial;
render_mode unshaded,blend_add,cull_disabled,depth_draw_never,shadows_disabled;
void fragment(){
    float w=UV.y;
    float light=exp(-abs(w-.82)*24.);
    float line=exp(-abs(w-.63)*55.);
    float lace=exp(-abs(w-.25-.055*sin(UV.x*19.))*29.);
    float body=smoothstep(.0,.8,w)*(1.-smoothstep(.80,1.,w));
    float ends=smoothstep(.0,.08,UV.x)*(1.-smoothstep(.86,1.,UV.x));
    float filament=exp(-abs(w-.49-.116*sin(UV.x*9.4))*79.);
    float grain=sin(w*193.+18.*sin(UV.x*9.));
    float wisps=pow(max(0.,sin(w*54.+4.7*sin(UV.x*12.))),7.)*smoothstep(.27,.83,w);
    float sparks=smoothstep(.92,1.,sin(539.*UV.x+grain*1.5))*filament;
    ALBEDO=pow(COLOR.rgb,vec3(2.3))*(.63*body+light*1.86+.46*line+.52*lace+.59*wisps)+
        vec3(1.12,.91,.68)*(light+.39*filament+sparks*.84);
    ALPHA=COLOR.a*ends;
}
