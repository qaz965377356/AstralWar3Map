shader_type spatial;
render_mode cull_disabled,unshaded,depth_draw_never,blend_mix,shadows_disabled;
uniform float cycle=0.;
uniform float weight=1.;
varying vec2 part;
varying vec3 posed;
mat2 rotate_2d(float a){
    return mat2(vec2(cos(a),sin(a)),vec2(-sin(a),cos(a)));
}
void vertex(){
    part=UV2;
    float k=UV2.x;
    if(k>.5 && k<1.5){
        float side=sign(VERTEX.z);
        float reach=abs(VERTEX.z);
        float beat=cycle-.42*reach-.23*UV2.y;
        float lift=.64*sin(beat)+.13*sin(2.*beat)-.13;
        float wrist=smoothstep(.64,1.72,reach);
        float curl=.22*wrist*sin(beat-1.32);
        vec2 w=vec2(reach,VERTEX.y);
        w=rotate_2d(lift+curl)*w;
        VERTEX.y=w.y;
        VERTEX.z=w.x*side;
        VERTEX.x-=.15*wrist*cos(beat);
    }
    if(k>1.5 && k<2.5){
        VERTEX.y+=.12*UV.y*sin(cycle*.87-UV.y*3.+UV2.y);
        VERTEX.z+=.063*UV.y*cos(cycle*.71-UV.y*3.+UV2.y);
    }
    if(k>2.5 && k<3.5){
        float s=sign(VERTEX.z);
        float beat=cycle-UV.y*.68;
        float bend=.53+.64*sin(beat);
        vec2 w=rotate_2d(bend)*vec2(abs(VERTEX.z),VERTEX.y);
        VERTEX.y=w.y; VERTEX.z=w.x*s;
        VERTEX.x+=.093*UV.y*sin(beat);
    }
    if(k>4.5) {
        float opening=.81+.19*cos(cycle*2.-UV2.y*1.5);
        VERTEX.xz*=opening;
        VERTEX.y+=.26*UV.y*(1.-opening);
    }
    posed=VERTEX;
}
float ink(float d,float r){
    return 1.-smoothstep(r,r+max(.002,min(.11,fwidth(d))),abs(d));
}
void fragment(){
    float k=part.x;
    float u=abs(2.*UV.x-1.);
    float v=UV.y;
    vec3 gold=vec3(1.82,.88,.226);
    vec3 base=pow(max(COLOR.rgb,vec3(.0)),vec3(2.1));
    float view=abs(dot(normalize(NORMAL),normalize(VIEW)));
    float edge=pow(1.-clamp(view,0.,1.),2.);
    float shimmer=.5+.5*sin(posed.x*4.51+posed.z*3.26+cycle*1.39);
    float opacity=.93;
    vec3 out_light=base*(.81+.18*shimmer)+edge*vec3(.39,.64,.92);
    if(k>.5 && k<2.5 || k>4.5){
        float shaft=ink(u,.026);
        float outline=ink(u-1.,.048);
        float ribs=abs(fract((v-.13*u)*16.+part.y)-.5);
        float vane=ink(ribs,.045)*smoothstep(.12,.63,u);
        float glint=smoothstep(.83,.99,shimmer);
        vec3 vein=k>4.5 ? vec3(1.84,.91,1.47) : vec3(1.11,1.63,2.42);
        vec3 shade=k>4.5 ? vec3(.38,.033,.28) : vec3(.049,.17,.61);
        out_light=mix(shade,base,.14+v*.69);
        if(k<2.5) {
            float chevron=ink(v-.68-.15*u,.009)+.58*ink(v-.73-.15*u,.005);
            float barb=ink(v-.27-.14*u,.016)*(1.-u);
            out_light*=vec3(.70,.94,1.14);
            out_light+=vein*(.31*chevron+.16*barb)+vec3(.19,.45,.86)*smoothstep(.56,.98,v);
        }
        out_light+=vein*(.26*shaft+.58*outline+.12*vane+.16*v*v+.12*glint);
        opacity=.71+.21*v+.04*outline;
        if(k>4.5){
            out_light+=vec3(.46,.13,.31)*ink(v-.83-.13*cos(u*2.31),.012);
            opacity*=.83;
        }
    } else if(k>2.5 && k<3.5){
        float scallop=sin(UV.x*PI*6.);
        float vein=abs(fract((UV.x+.046*sin(v*3.)*(1.-v))*8.)-.5);
        float cells=ink(vein,.022);
        float margin=1.-smoothstep(.79,.858,v-.031*scallop);
        float dots=ink(length(vec2(vein*.28,v-.91))-.029,.013);
        float fine=ink(v-.813-.032*scallop,.012);
        float tips=ink(v-.976,.009);
        out_light=mix(vec3(.119,.004,.044),base*(.57+v),margin);
        out_light*=1.-.78*cells;
        out_light+=gold*(.23*cells+.86*dots+.81*fine+tips);
        out_light+=vec3(1.31,.027,.22)*shimmer*.39;
        opacity=.89+.08*margin;
    } else if(k<.5){
        float plume=ink(posed.y-.064*sin(posed.x*8.8)-.014,.013);
        float face=smoothstep(.58,1.,posed.x);
        float back=smoothstep(-.24,.24,posed.y);
        vec3 shade=mix(vec3(.148,.354,.77),vec3(1.23,1.61,1.94),back);
        out_light=mix(shade,base,.29+.26*face)+vec3(.47,.78,1.03)*(edge*.73+plume*.21);
        opacity=.89;
    } else if(k>3.5 && k<4.5) {
        out_light=base*(1.29+edge*.36);
        opacity=1.;
    }
    ALBEDO=out_light;
    ALPHA=opacity*weight;
}
