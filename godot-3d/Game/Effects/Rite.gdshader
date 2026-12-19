shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never, shadows_disabled;
uniform int school=0;
uniform float age=0.;
uniform float intensity=1.;
float line(float a, float w) {
    return 1.-smoothstep(w,w+max(fwidth(a),.0013),abs(a));
}
float orbit(float a, float r, float freq, float offset) {
    float x=abs(fract(a*freq/TAU+.5)-.5);
    float k=abs(r-offset);
    return line(.14*x+k-.039,.002)+.68*line(x,.008)*line(k,.052);
}
void fragment() {
    vec2 p=UV*2.-1.;
    float r=length(p);
    if (r>1.) discard;
    float a=atan(p.x,p.y+.00001);
    float spin=a+age*1.07;
    vec3 dye=vec3(.054,.59,1.);
    vec3 gold=vec3(1.69,.86,.29);
    float paper=0.;
    float filigree=0.;
    float c=0.;
    if(school==0) {
        // Six ice crystals and the curved ribs of an opening umbrella.
        float polar=abs(fract((a-.17*age)*6./TAU+.5)-.5)*TAU/6.;
        vec2 q=vec2(cos(polar),sin(polar))*r;
        float branch=.0;
        for(int i=0;i<3;i++){
            float lam=.33+float(i)*.154;
            branch+=line(q.x-q.y*.91-lam,.004)*(1.-smoothstep(.119,.135,q.y));
        }
        float stem=line(q.y,.003)*(1.-smoothstep(.71,.73,r))*smoothstep(.21,.27,r);
        paper=branch*.6+stem*.9+.13*exp(-13.*abs(r-.85));
        paper+=line(r-(.72+.13*cos(a*6.-age)),.0025);
        filigree=orbit(spin,r,12.,.84)+.41*line(r-.95,.0028);
        c=line(r-(.24+.13*cos(6.*spin)),.003);
    } else if(school==1) {
        dye=vec3(.99,.025,.16);
        float blade=fract(spin*4./TAU+.6);
        float q=.28+.53*blade;
        paper=line(r-q,.012)*sin(blade*PI)+.4*exp(-18.*abs(r-q));
        filigree=orbit(a-age*2.,r,12.,.87);
        c=line(r-.96,.004)+line(r-.76,.003);
    } else {
        dye=vec3(.77,.164,1.52);
        float x=.5+.5*cos(9.*spin);
        float leaf=.31+.44*pow(x,.4);
        float small=.21+.31*pow(1.-x,.5);
        paper=line(r-leaf,.007)+line(r-small,.005)+.33*exp(-17.*abs(r-leaf));
        filigree=orbit(a-age,r,9.,.865)+line(r-.803,.005);
        c=line(r-.935,.004);
    }
    float fade=smoothstep(0.,.13,age)*(1.-smoothstep(.67,1.,age));
    float glints=smoothstep(.81,.97,cos(a*54.+14.*age))*line(r-.905,.008);
    ALBEDO=(gold*(filigree*.65+.72*glints)+dye*(paper+.87*c))*.83;
    ALPHA=fade*intensity;
}
