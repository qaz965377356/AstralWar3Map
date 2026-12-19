shader_type spatial;
render_mode cull_disabled,shadows_disabled,ambient_light_disabled;
uniform float blood=0.;
uniform float flash=0.;
uniform float flight=0.;
varying vec3 rest;
void vertex(){rest=VERTEX;}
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
    vec3 ink=vec3(.014,.004,.026);
    vec3 brass=vec3(.91,.448,.14);
    vec3 molten=vec3(1.92,.678,.21);
    float lace=0.;
    float edge=0.;
    float glass=0.;
    float emissive=0.;
    if (u>1.5 && u<3.5){
        // Four leaded panes per wing. The repeated local field follows the
        // skinned membrane all the way through the wing fold.
        float x=fract((u-2.)*4.);
        float w=x-.5;
        float arch=sin(PI*x);
        float arc=abs(w);
        float cell=abs(fract((x+.24*y)*4.)-.5);
        float rib=thread(y-.186-.48*pow(max(arch,0.),.78),.017);
        float festoon=thread(y-.74-.148*arch,.013);
        float drop=thread(arc-.45*y+.025,.012);
        float tracery=thread(abs(y-.515)-.076-.256*arc,.013);
        float primary=thread(arc-.5,.019)+thread(y,.036)+thread(y-1.,.024);
        float point=flower(vec2(w*.71,(y-.469)*1.36),6.);
        float scallop=thread(y-.925-.026*cos(x*25.1327),.008);
        float metal=thread(y-.165-.48*pow(max(arch,0.),.78),.003);
        lace=clamp(rib+festoon+drop+primary+tracery*.69,0.,1.);
        edge=clamp(metal*.79+scallop*.83+point*.68,0.,1.);
        vec3 ruby=mix(vec3(.091,.006,.035),vec3(.48,.009,.096),.5*arch+.48*y);
        float burst=.5+.5*cos(12.566*x+1.71*y+flight);
        float pane=arch*.51+.29*burst+.33*cell;
        base=mix(ink,ruby,(.59+.39*pane)*(1.-.92*lace));
        glass=pane*(.16+.39*blood)*(1.-lace);
        emissive=(.84+.51*blood)*pow(max(arch,0.),.62)*(.32+y*.73)*(1.-lace);
    }else if(u>3.5 && u<5.5){
        // Embroidered outer skirt, gold filigree and ruby scallops.
        float x=abs(fract((u-4.)*8.+.5)-.5);
        float curve=sin(PI*x*2.);
        float fold=.53+.47*cos((u-4.)*TAU*16.);
        float window=thread(y-.363-.31*sin(PI*x),.008);
        float floret=flower(vec2(x-.25,(y-.661)*1.19),5.);
        float seam=thread(y-.768-.055*curve,.006)+thread(y-.799-.047*curve,.004);
        float piping=thread(x-.111*y,.004)*smoothstep(.33,.47,y);
        float hem=thread(y-.946,.012);
        vec3 velvet=mix(vec3(.062,.006,.039),vec3(.49,.018,.072),.14+.55*fold+.21*y);
        float panel=smoothstep(.20,.245,y+.19*cos(x*6.28318))*(1.-smoothstep(.86,.93,y));
        base=mix(base*.74,velvet,panel*.93);
        edge=clamp(window+floret*.78+seam+piping+hem,0.,1.);
    }else if(u>5.5 && u<7.5){
        float x=(u-6.)*22.;
        float ribbon=sin(TAU*x)*.055;
        edge=thread(y-.76+ribbon,.011)+thread(y-.87+ribbon,.009);
        base=mix(base*.77,vec3(.15,.007,.044),.39*(1.-smoothstep(.38,.8,y)));
    }else if (u>7.5){
        float x=(u-8.)*22.;
        edge=thread(y-.71+.04*cos(TAU*x),.009);
        base*=vec3(.92,.77,.82);
    }else{
        // Keep silver hair, rose ribbons, satin puff sleeves and hat distinct.
        float deep=smoothstep(.29,.68,base.r-base.b);
        base*=mix(vec3(.91,.76,.84),vec3(.81,.52,.57),deep);
    }
    base=mix(base,brass,edge);
    vec3 spec=molten*(edge*(.19+.38*rim));
    spec+=vec3(.27,.014,.045)*emissive+vec3(.78,.055,.18)*glass;
    ALBEDO=base;
    NORMAL=n;
    ROUGHNESS=.55-.25*edge-.12*glass;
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
