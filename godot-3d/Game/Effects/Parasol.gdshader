shader_type spatial;
render_mode cull_disabled;
void fragment() {
    float u=UV.x*16.;
    float r=UV.y;
    float s=abs(fract(u+.5)-.5);
    float spoke=1.-smoothstep(.008,.021,s*r);
    float trim=1.-smoothstep(.0,.009,abs(r-.95));
    float inner=1.-smoothstep(.0,.006,abs(r-.72));
    vec2 p=vec2((fract(u)-.5)*.47,(r-.84));
    float flower=1.-smoothstep(.044,.051,length(p)+.014*cos(5.*atan(p.y,p.x+.00001)));
    vec3 paper=mix(vec3(.21,.005,.029),vec3(.83,.024,.076),.14+.58*sin(s*PI)+.24*r);
    vec3 inlay=vec3(1.23,.64,.2);
    float gilded=clamp(spoke+trim+inner+.89*flower+1.-smoothstep(.064,.105,r),0.,1.);
    ALBEDO=mix(paper,inlay,gilded);
    METALLIC=gilded*.46;
    ROUGHNESS=.5-gilded*.21;
    EMISSION=paper*.23+inlay*gilded*.53;
}
