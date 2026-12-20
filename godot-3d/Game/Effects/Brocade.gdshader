shader_type spatial;
render_mode cull_disabled,shadows_disabled,ambient_light_disabled;
uniform float blood=0.;
uniform float flash=0.;
uniform float flight=0.;
float thread(float d,float w) {
    float aa=clamp(fwidth(d),.0009,.055);
    return 1.-smoothstep(w,w+aa*.79,abs(d));
}
float flower(vec2 p,float petals) {
    float r=length(p);
    float a=atan(p.y,p.x+.00001);
    return thread(r-.074-.028*cos(petals*a),.004)+.82*thread(r-.031,.005);
}
void fragment(){
    float u=UV.x;
    float y=UV.y;
    vec3 base=clamp(COLOR.rgb,vec3(.0),vec3(1.));
    vec3 n=normalize(NORMAL);
    if(dot(n,VIEW)<0.)n=-n;
    float rim=pow(1.-clamp(dot(VIEW,n),0.,1.),2.35);
    vec3 brass=vec3(.91,.448,.14);
    vec3 molten=vec3(1.92,.678,.21);
    float edge=0.;
    float glass=0.;
    if(u>1.5 && u<3.5){
        // Dark open membranes frame the face against the illuminated clock.
        // Light only the leading vein and the trailing edge in phase two.
        float bay=fract((u-2.)*4.);
        float arch=sin(PI*bay);
        float boundary=thread(y-.924+.035*arch,.004);
        float vein=thread(y-.096-.04*arch,.004);
        float pulse=.67+.33*cos(flight+u*9.);
        glass=(boundary+.42*vein)*(.34+.62*blood)*pulse;
        base*=vec3(.76,.65,.93)+vec3(.24,.06,.12)*blood;
    }else if(u>3.5 && u<5.5){
        // A narrow double border on the pale underskirt.
        float x=fract((u-4.)*12.);
        float hem=.904-.048*sin(PI*x);
        edge=thread(y-hem,.004)+thread(y-hem+.026,.002);
    }else if(u>5.5){
        // Garnet overskirt. Fade the chain into the waist at the front split.
        float x=fract((u-6.)*8.);
        float arch=sin(PI*x);
        float link=thread(y-.64-.15*arch,.004);
        float bud=flower(vec2((x-.5)*.75,y-.73),5.);
        float clarity=1.-smoothstep(.015,.073,fwidth(x));
        edge=(link+.82*bud)*clarity*(1.-smoothstep(.28,.48,abs(u-6.5)))*.71;
        edge+=thread(y-.9,.006)+thread(y-.858,.0035);
    }
    edge=clamp(edge,0.,1.);
    base=mix(base,brass,edge);
    vec3 spec=molten*(edge*(.19+.38*rim))+vec3(.66,.018,.052)*glass;
    ALBEDO=base;
    NORMAL=n;
    ROUGHNESS=.55-.25*edge-.08*glass;
    METALLIC=.58*edge;
    SPECULAR=.26+.22*edge;
    float cel=dot(n,normalize(vec3(-.51,.66,.58)));
    float softness=clamp(fwidth(cel)*.54,.036,.134);
    vec3 shade=mix(vec3(.408,.268,.484),vec3(.904,.775,.847),smoothstep(.12-softness,.12+softness,cel));
    shade=mix(shade,vec3(1.19,1.09,.963),smoothstep(.69-softness,.69+softness,cel));
    EMISSION=base*shade+spec*.81+rim*(base*.12+vec3(.029,.008,.038))+
        vec3(.47,.21,.16)*flash;
}

void light(){
    float band=smoothstep(.27,.33,dot(NORMAL,LIGHT));
    DIFFUSE_LIGHT+=LIGHT_COLOR*ATTENUATION*(LIGHT_IS_DIRECTIONAL ? .079 : .51)*band/PI;
}
