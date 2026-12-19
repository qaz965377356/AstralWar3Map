shader_type spatial;
render_mode unshaded,cull_disabled,shadows_disabled;
uniform bool dial=false;
uniform int act=1;
float stroke(float d,float s){return 1.-smoothstep(s,s+max(fwidth(d),.001),abs(d));}
float segment(vec2 p,vec2 a,vec2 b){vec2 q=b-a;return length(p-a-q*clamp(dot(p-a,q)/dot(q,q),0.,1.));}
float clock_letter(float a,float r) {
    float sector=a*12./TAU;
    float k=mod(floor(sector+.5)+12.,12.);
    if (k<.1) k=12.;
    vec2 q=vec2((fract(sector+.5)-.5)*.442,r-.84);
    float anchor=k==4. || k==9. ? -.048 : 0.;
    float crossbar=0.;
    if(k>=9.) {
        float shift=k==9. ? .03 : (k-10.)*(-.029);
        crossbar=stroke(abs(q.x-shift)-abs(q.y)*.58,.007);
        anchor=shift+.074;
        if(k==9.) anchor=-.033;
    } else if (k>=4.) {
        float shift=k==4. ? .03 : (k-5.)*(-.025);
        crossbar=stroke(abs(q.x-shift)-.51*(q.y+.052),.007);
        anchor=k==4. ? -.046 : shift+.07;
    }
    float count=k<4. ? k : k==4. || k==9. ? 1. : k<9. ? k-5. : k-10.;
    if(k<4.) anchor=(count-1.)*(-.022);
    float strokes=0.;
    for(int i=0;i<3;i++) {
        if(float(i)<count){
            float x=q.x-anchor-float(i)*.044;
            strokes+=stroke(x,.005)+stroke(abs(q.y)-.046,.004)*stroke(x,.014);
        }
    }
    return clamp((crossbar+strokes)*stroke(q.y,.047),0.,1.);
}
float marble(vec2 p) {
    return .48*sin(3.23*p.x+sin(4.8*p.y))+.27*cos(8.18*p.y+sin(6.3*p.x))+
        .15*sin(19.64*p.x+1.7*cos(p.y*16.3))+.1*cos(p.x*36.68-p.y*47.71);
}
void fragment(){
    vec2 p=(UV-.5)*2.;
    float r=length(p);
    float a=atan(p.x,-p.y+.000001);
    vec3 au=vec3(1.22,.61,.16);
    if(dial){
        if(r>1.) discard;
        float hour=abs(fract(a*12./TAU+.5)-.5);
        float teeth=abs(fract(a*72./TAU+.5)-.5);
        float crack=abs(sin(8.*a+.65*sin(17.*r+3.*a)+.16*sin(53.*r+a)));
        float ray=stroke(crack,.018)*smoothstep(.27,.85,r);
        float halo=stroke(r-.962,.009)+stroke(r-.93,.003)+stroke(r-.77,.007)+stroke(r-.746,.002);
        float marks=stroke(teeth,.031)*stroke(r-.908,.011)+clock_letter(a,r);
        float inset=stroke(abs(r-.698)+hour*.055-.019,.0025);
        float rose=stroke(r-.38-.26*cos(6.*a),.0035);
        float field=marble(p*1.87);
        float scar=abs(sin(9.*p.x+2.61*marble(p*2.6))+sin(8.*p.y+.8*field));
        float seam=stroke(scar,.021)*(1.-smoothstep(.69,.75,r));
        float time=TIME*.052;
        vec2 n=vec2(sin(time),-cos(time));
        vec2 m=vec2(sin(-1.9+time*.083),-cos(-1.9+time*.083));
        float hands=stroke(segment(p,-n*.13,n*.726),.009)+stroke(segment(p,-m*.11,m*.495),.016);
        vec3 face=act==3 ? vec3(.093,.042,.18) : vec3(.36,.012,.058);
        face*=.39+.63*exp(-r*1.77)+.37*sin(a*6.+r*6.)*sin(6.*a+r*6.);
        face+=vec3(.95,.017,.085)*(.12*exp(-crack*5.)+ray+.26*exp(-38.*abs(r-.713)));
        face*=.48+.47*field+.24*marble(p*3.23);
        face+=vec3(.79,.007,.032)*(1.-smoothstep(.36,.743,r))*(.49+.24*field);
        face+=vec3(.91,.037,.09)*exp(-12.*scar)*(1.-smoothstep(.66,.75,r));
        face*=1.-.87*seam;
        if(r>.765) face*=.24;
        ALBEDO=face+au*(.75*halo+.76*marks+.44*inset+hands+.21*rose+stroke(r-.097,.011));
    } else {
        float h=1.-UV.y;
        float top=1.-pow(abs(p.x),1.54)*.42;
        vec2 q=vec2(p.x,(h-.7)*3.75);
        float d=length(q);
        float ang=atan(q.y,q.x+.0001);
        float lead=stroke(fract((p.x+h*2.45)*3.)-.5,.029)+stroke(fract((p.x-h*2.45)*3.)-.5,.029);
        float pane=mod(floor((p.x+h*2.45)*3.)+floor((p.x-h*2.45)*3.),3.);
        vec3 color=mix(vec3(.061,.092,.34),vec3(.13,.48,1.54),h*.71+pane*.15);
        color=mix(color,vec3(.52,.21,.91),.46*smoothstep(.12,.84,abs(p.x)));
        if(act==2) color=mix(color,vec3(.53,.027,.175),.37);
        color*=.38+.62*smoothstep(.06,.366,h);
        color*=1.-.82*clamp(lead,0.,1.);
        float trim=stroke(d-.497,.016)+stroke(d-.57,.014)+stroke(d-.26-.18*cos(8.*ang),.016);
        color=mix(color,vec3(.095,.048,.153),1.-smoothstep(.42,.56,d));
        color+=trim*au*.71+exp(-d*6.)*vec3(.66,.76,2.);
        if(h>top) color=vec3(.024,.014,.041);
        float tracer=stroke(abs(q.x)-.22-.15*cos(12.*h),.008)*smoothstep(.15,.54,h);
        float petals=stroke(d-.22-.14*cos(12.*ang),.009)+stroke(d-.35,.01);
        float rivets=stroke(d-.52,.027)*step(.55,cos(18.*ang));
        float grain=marble(p*2.81)*.5+.5;
        vec2 c=vec2((abs(p.x)-.47)*2.24,(h-.326)*6.2);
        float arch=length(c);
        float gothic=stroke(arch-.71-.09*cos(6.*atan(c.x,c.y+.0001)),.014);
        float leaf=stroke(arch-.41-.24*cos(4.*atan(c.x,c.y+.0001)),.019);
        color*=.68+.28*marble(p*2.14);
        color+=vec3(.06,.21,.47)*(leaf+.7*gothic);
        color+=vec3(.071,.23,.61)*exp(-2.6*arch);
        color*=.77+.21*grain+.08*sin(p.x*29.+sin(p.y*23.));
        color+=au*(.53*tracer+.43*petals+.61*rivets);
        ALBEDO=color*.62;
    }
}
