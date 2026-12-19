shader_type spatial;
render_mode unshaded, cull_disabled, blend_mix, depth_draw_never, shadows_disabled;
uniform float age=0.;
uniform int mode=0;
uniform float band=.12;
float hash(vec2 p){
    vec3 q=fract(vec3(p.xyx)*vec3(.1031,.11369,.13787));
    q+=dot(q,q.yzx+19.19);
    return fract((q.x+q.y)*q.z);
}
float mist(vec2 p){
    vec2 i=floor(p),f=fract(p);
    f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
float turbulence(vec2 p){
    return .55*mist(p)+.28*mist(2.37*p-1.1)+.17*mist(p*5.6);
}
float edge(float d,float r){
    return 1.-smoothstep(r,r+max(.003,min(.022,fwidth(d))),abs(d));
}
void fragment(){
    vec2 p=UV*2.-1.;
    float r=length(p),a=atan(p.x,p.y+.00001);
    float t=age;
    vec3 black=vec3(.018,.001,.011);
    vec3 red=vec3(1.68,.003,.046);
    vec3 hot=vec3(3.64,.44,.34);
    vec3 colour;
    float alpha;
    if (mode==0) {
        // World-space annulus. Both rims lie on the two radial hit thresholds.
        float f=r-(1.-band);
        float uv=abs(f)/max(band,.001);
        float n=turbulence(p*9.-t*vec2(1.7,.1));
        float ink=(1.-smoothstep(.57,1.,uv))*(.4+.58*n);
        float rim=edge(abs(f)-band*.97,.006);
        float fire=edge(f+band*.54*(n-.5),.011);
        colour=mix(black,red,clamp(ink+.23*n,0.,1.))+hot*fire+red*rim;
        alpha=clamp(ink+rim*.67+fire*.98,0.,1.);
    } else if(mode==1){
        vec2 q=vec2(p.x,p.y*6.);
        float n=turbulence(3.*q+vec2(.7*t,.8*t));
        float j=abs(p.x+.23*(turbulence(q*6.)-.5));
        float crack=edge(j,.014)+.56*edge(j-.18*n,.012);
        float z=1.-smoothstep(.28,.94,j+.47*(.5-n));
        colour=mix(black,vec3(.138,.005,.036),n)+red*(1.-t)*(z*max(0.,n-.41)*2.+crack);
        colour+=hot*exp(-14.*j)*exp(-t*6.);
        alpha=z*(1.-smoothstep(.38,1.,t))*smoothstep(-1.,-.89,p.y);
    } else if (mode==2){
        float n=turbulence(p*6.5-t*1.28);
        float s=abs(sin(9.*a+1.7*r+3.*n));
        float m=r-(n-.5)*.57-.17*s;
        float star=pow(max(0.,cos(17.*a+2.*n)),9.)*exp(-r*1.9);
        float z=(1.-smoothstep(.56,.9,m))*(1.-smoothstep(.42,1.,t));
        colour=black+red*(.36*pow(n,3.)+star*1.6+exp(-43.*abs(m-.56))*1.17)*(1.-t);
        colour+=hot*exp(-t*8.)*2.*exp(-r);
        alpha=z;
    } else {
        float q=abs(fract(a*6./TAU+t*.82)-.5)*TAU/6.;
        float v=abs(fract(a*6./TAU-t*1.11)-.5)*TAU/6.;
        float seal=edge(r-.935,.006)+edge(r-.875,.003)+edge(r-.61,.006);
        seal+=edge(r*cos(q)-.575,.006)+edge(r*cos(v)-.553,.005);
        seal+=edge(r*(cos(q)+.71*sin(q))-.78,.005);
        float ring=exp(-16.*abs(r-.77))*(.35+.29*sin(a*12.+t*19.));
        float n=turbulence(p*3.-t*3.);
        float flare=pow(max(0.,sin(22.*a-4.*r+7.*t)),14.)*(.15+.7*n);
        colour=black+red*(.29*n+flare+ring+seal*.75)+hot*(seal*.54+exp(-r*6.)*(1.+t));
        alpha=(1.-smoothstep(.93,1.,r))*clamp(.46+ring+seal+flare,0.,1.);
    }
    ALBEDO=colour;
    ALPHA=alpha;
}
