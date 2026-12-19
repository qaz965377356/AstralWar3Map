shader_type spatial;
render_mode unshaded, cull_disabled, blend_mix, depth_draw_never, shadows_disabled;
uniform int chapter=0;
float hair(float d,float r) {
    return 1.-smoothstep(r,r+max(.00052,fwidth(d)*.88),abs(d));
}
float facet(float d,float a,float n) {
    float k=abs(fract(a*n/TAU+.5)-.5);
    return hair(abs(d)+k*.11-.008,.00062);
}
void fragment() {
    vec2 p=(UV-.5)*2.;
    float r=length(p);
    if(r>.992 || chapter==0) discard;
    float a=atan(p.x,p.y+.00001);
    float minute=abs(fract(a*120./TAU+.5)-.5);
    float tick=hair(minute,.022)*hair(r-.433,.008);
    float thick=hair(abs(fract(a*24./TAU+.5)-.5),.007)*hair(r-.428,.017);
    float inside=hair(r-.42,.00073)+hair(r-.447,.00042)+.57*tick+thick;
    float outer=hair(r-.900,.0015)+.68*hair(r-.894,.0004)+facet(r-.904,a,48.);
    float t=abs(fract(a*12./TAU+.5)-.5);
    float arches=hair(r-.802+.144*t*t*4.,.00084)+.42*hair(r-.792+.144*t*t*4.,.0004);
    float petal=hair(abs(r-.632)+t*.238-.117,.0007)*.5;
    float gems=facet(r-.799,a,12.)+facet(r-.453,a,12.);
    float dial=hair(r-.228,.0007)+hair(r-.235,.00049);
    float crest=abs(fract(a*8./TAU+.5)-.5);
    float lace=hair(abs(r-.278)+crest*.181-.083,.00064);
    float phi=TIME*.13;
    float shine=pow(max(cos(4.*a-phi),0.),18.);
    float reflected=.08*pow(.5+.5*cos(a*4.+1.),2.)*smoothstep(.36,.94,r);
    vec3 ink=chapter==3 ? vec3(.20,.55,.85) : chapter==2 ? vec3(.94,.08,.16) : vec3(.76,.29,.42);
    float brilliant=chapter==2 ? .57 : .34;
    vec3 metal=mix(vec3(.51,.36,.18),vec3(1.57,.87,.26),shine*.71);
    float fine=.33*inside+.27*(arches+petal)+.35*(dial+lace)+.76*gems+.89*outer;
    float veil=.07*smoothstep(.23,.69,r)+reflected;
    ALBEDO=mix(ink*.13,metal+ink*brilliant,clamp(fine*3.,0.,1.));
    ALPHA=clamp(veil+fine*(.19+shine*.08),0.,.42);
}
