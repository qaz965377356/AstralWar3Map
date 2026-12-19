shader_type spatial;
render_mode cull_disabled,depth_draw_never,unshaded,blend_mix,shadows_disabled;
uniform float age=0.;
varying vec2 strand;
varying float opacity;
vec3 centre(float t,float s,float k,float life){
    float beat=sin(age*12.61+s*4.);
    float f=abs(s);
    float wave=sin(t*PI);
    float bend=t*t;
    vec3 p=vec3(s*(2.61*t+.41*wave)+.22*t*sin(age*8.+6.*t+s*4.),
        (.48+(1.-f)*1.19+.46*beat)*t+.59*wave+.39*bend*sin(7.*s+age*6.),
        (1.12+1.48*(1.-f))*t+.49*wave+.27*beat*t);
    float curl=k*2.094+t*4.1+s*2.4;
    if(k>.1) p+=vec3(cos(curl),sin(curl),.1)*(.039+.103*wave)*smoothstep(.02,.62,t);
    return life*p;
}
void vertex(){
    float s=UV2.x;
    float k=UV2.y;
    float t=UV.y;
    strand=UV2;
    float progress=age-.049*(1.-abs(s));
    float life=smoothstep(0.,.206,progress)*(1.-smoothstep(.71,.97,progress+.019*abs(s)));
    opacity=life;
    vec3 p=centre(t,s,k,life);
    vec3 tangent=normalize(centre(t+.01,s,k,life)-centre(t-.01,s,k,life)+vec3(0.,0.,.0001));
    vec3 x=normalize(cross(vec3(0.,1.,0.),tangent));
    vec3 y=normalize(cross(tangent,x));
    float thickness=.206*pow(max(.00005,sin(PI*pow(t,1.28))),.65);
    float width=life*(.012+thickness*(k<.1 ? 1. : .33));
    vec3 normal=normalize(VERTEX.x*x+VERTEX.y*y);
    VERTEX=p+normal*width;
    NORMAL=normal;
}
void fragment(){
    float t=UV.y;
    float a=UV.x*TAU;
    float flow=sin(9.*a+8.*t+strand.x*2.14+age*3.);
    float rim=pow(1.-clamp(abs(dot(normalize(NORMAL),VIEW)),0.,1.),1.82);
    float tip=smoothstep(.56,.94,t+.049*sin(6.*a+4.*t));
    float edge=abs(t-.78-.045*cos(6.*a+t*2.));
    float braids=1.-smoothstep(.006,.011+.66*fwidth(edge),edge);
    float line=.5+.5*cos(3.*a+6.*t+age*2.);
    vec3 root=mix(vec3(.112,.008,.287),vec3(.54,.029,.41),.5+.5*strand.x);
    vec3 mid=mix(root,vec3(.57,.162,.95),.5*t+.23*line+.12*flow);
    vec3 fur=mix(mid,vec3(1.25,.81,1.37),tip);
    vec3 sheen=vec3(.67,.35,.89)*rim+vec3(1.72,.87,.33)*braids;
    ALBEDO=fur+sheen+vec3(.23,.084,.26)*max(0.,flow);
    ALPHA=(.74+.16*tip+.059*rim)*opacity*(strand.y>.1 ? .76 : 1.);
}
