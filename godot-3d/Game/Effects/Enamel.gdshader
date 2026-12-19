shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
uniform float impact = 0.;
uniform float gather = 0.;
uniform float dissolve = 0.;
uniform vec3 rune : source_color = vec3(1., .20, .32);
varying vec3 local_position;
void vertex(){
    local_position=VERTEX;
}
void fragment(){
    vec3 n=normalize(NORMAL);
    if(dot(VIEW,n)<0.) n=-n;
    float rim=pow(1.-clamp(dot(n,VIEW),0.,1.),3.);
    vec3 key=normalize(vec3(-.60,.72,.47));
    float d=dot(n,key);
    float light=.48+.35*smoothstep(-.32,.08,d)+.35*smoothstep(.23,.56,d);
    vec3 base=clamp(COLOR.rgb,vec3(.0),vec3(1.));
    float power=clamp(UV.x*1.85,0.,1.7);
    float gold=step(base.b*1.85+.04,base.r)*step(.17,base.g);
    vec3 sheen=vec3(1.0,.91,.73)*pow(max(0.,dot(n,normalize(key+VIEW))),28.)*(.18+gold*.69);
    if(dissolve>0.){
        vec3 c=floor(local_position*32.);
        float noise=fract(sin(dot(c,vec3(47.2,32.7,69.1)))*21837.5);
        if(noise<dissolve) discard;
        if(noise<dissolve+.17) base+=rune*1.5;
    }
    float edge_light=pow(clamp(1.-abs(dot(n,VIEW)),0.,1.),4.);
    ALBEDO=clamp(base*(light*.84+power*.64)+sheen+edge_light*vec3(.18,.15,.27)+
            (rune*.26+base*.49)*rim*(.66+gather*1.3)+gather*power*rune*1.5+
            impact*(vec3(.85,.57,.41)+rim*vec3(.98,.84,.67)),vec3(.0),vec3(3.1));
}
