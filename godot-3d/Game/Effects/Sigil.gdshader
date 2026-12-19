shader_type spatial;
render_mode unshaded, cull_disabled, blend_mix, depth_draw_never, shadows_disabled;
uniform int mode = 0;
uniform float spin = 0.;
uniform float power = 0.;
float stroke(float d, float width) {
    float aa = clamp(fwidth(d)*.76, .001, .014);
    return 1. - smoothstep(width, width + aa, abs(d));
}
float rune(vec2 p, float r, float a, float time) {
    float rays = abs(fract((a + time) * 1.90985932 + .5) - .5);
    float petals = stroke(abs(r-.78) + rays*.30, .005);
    float cog = stroke(r-.842+abs(sin(12.*a+time*12.))*.077, .004);
    float star = stroke(abs(r-.84) + rays*.29-.072,.006);
    return star + .64*cog + petals;
}
void fragment() {
    vec2 p=UV*2.-1.;
    float r=length(p);
    float a=atan(p.x,p.y+.000001);
    float alpha=0.;
    vec3 col=vec3(1.);
    if (mode==0) {
        float rim=stroke(r-.79,.018);
        float mark=step(.66,cos(4.*a+spin))*stroke(r-.91,.026);
        col=mix(vec3(.036,.002,.026),vec3(1.88,.044,.14),clamp(rim+mark,0.,1.));
        alpha=.57*(1.-smoothstep(.18,.83,r))+.9*rim+.8*mark;
    } else if (mode==1) {
        float arcs=stroke(r-.944,.005)+stroke(r-.912,.003);
        float points=abs(fract((a-spin*.4)*1.2732395+.5)-.5);
        float gems=1.-smoothstep(.038,.052,abs(r-.944)+points*.34);
        float filigree=rune(p,r,a,spin*.43);
        float ticks=step(.8,cos(a*72.+spin*24.))*stroke(r-.89,.012);
        float bloom=exp(-32.*abs(r-.94));
        alpha=(arcs+filigree*.59+gems+ticks+.17*bloom)*power;
        col=mix(vec3(2.8,.045,.185),vec3(3.7,1.54,.53),clamp(gems+ticks+filigree*.42,0.,1.));
    } else if (mode==2) {
        // Locked capsule axis. The longitudinal coordinate increases along +Z.
        float side=abs(p.x);
        float edge=stroke(side-.969,.012);
        float limit=stroke(side-power*.94,.008);
        float band=exp(-16.*abs(side-.94));
        float cell=p.y*5.-spin*.42;
        float arrow=stroke(fract(cell+side*.43)-.5,.011)*smoothstep(.53,.78,side);
        float smoke=(.5+.5*sin(6.*p.y+.81*sin(4.*side+spin)-spin))*exp(-3.2*side);
        float spike=stroke(side,.008);
        float crown=stroke(abs(fract(cell)-.5)*.62+abs(side-.81)-.097,.009);
        float needle=stroke(abs(fract(cell)-.5)*.37+side-.061,.008);
        float metal=clamp(needle+.89*crown+.68*arrow+limit,0.,1.);
        float filament=clamp(.83*edge+.47*band+.55*spike,0.,1.);
        float rush=smoothstep(.70,.995,power);
        alpha=.079+.082*power+.081*smoke+.078*rush+.82*filament+.61*metal;
        col=mix(vec3(.44,.001,.044),vec3(2.12,.012,.126),filament+.27*rush);
        col+=vec3(1.64,.94,.39)*metal+vec3(.49,.006,.044)*smoke;
    } else {
        if (r>1.) discard;
        float edge=stroke(r-.972,.017);
        float meet=stroke(r-(1.-power)*.947,.016);
        float inner=stroke(r-.88,.004);
        float bloom=exp(-19.*abs(r-.96));
        float petal=stroke(r-(.62+.2*cos(a*6.+spin)),.009);
        float motif=rune(p,r,a,spin*.4);
        float ticks=stroke(r-.916,.025)*step(.67,cos(a*32.));
        float ink=mode==3 ? .31+.18*power : .09;
        alpha=ink+.67*edge+.45*meet+.27*inner+.34*motif+.33*ticks+.11*bloom;
        if (mode==4) alpha+=petal*.64;
        col=vec3(.82,.008,.086)+vec3(1.21,.07,.055)*(bloom+edge+motif+.5*petal);
        col+=vec3(1.4,1.03,.47)*(meet+ticks);
    }
    ALBEDO=col;
    ALPHA=clamp(alpha,0.,1.);
}
