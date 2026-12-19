shader_type particles;
render_mode disable_force, disable_velocity;
uniform bool curl=false;

// The CPU supplies an event position, velocity and colour exactly once.
// CUSTOM = elapsed seconds, gravity, signed turn rate, life in seconds.
void start(){
    if(RESTART_CUSTOM) ACTIVE=false;
}
void process(){
    CUSTOM.x+=DELTA;
    float t=clamp(CUSTOM.x/max(.001,CUSTOM.w),0.,1.);
    float spin=CUSTOM.z*DELTA*(1.-.45*t);
    float c=cos(spin);
    float s=sin(spin);
    VELOCITY.xz=mat2(vec2(c,s),vec2(-s,c))*VELOCITY.xz;
    VELOCITY*=exp(-DELTA*(curl ? 1.19 : 1.79));
    VELOCITY.y-=CUSTOM.y*DELTA;
    TRANSFORM[3].xyz+=VELOCITY*DELTA;
    if(TRANSFORM[3].y<.025 && VELOCITY.y<0.) {
        TRANSFORM[3].y=.025;
        VELOCITY*=vec3(.76,-.32,.76);
    }
    float progress=1.-smoothstep(.43,1.,t);
    vec3 f=normalize(VELOCITY+vec3(.0001,0.,.0002));
    vec3 right=normalize(cross(f,abs(f.z)<.96 ? vec3(0.,0.,1.) : vec3(1.,0.,0.)));
    vec3 across=normalize(cross(right,f));
    float phase=CUSTOM.z*(.47+CUSTOM.x*1.89);
    vec3 a=right*cos(phase)+across*sin(phase);
    vec3 b=across*cos(phase)-right*sin(phase);
    float size=(.57+.39*abs(sin(float(INDEX)*9.72)))*(.12+.88*progress);
    TRANSFORM[0].xyz=a*size;
    TRANSFORM[1].xyz=f*size;
    TRANSFORM[2].xyz=b*size;
    COLOR.a=progress;
    if(t>=1.) ACTIVE=false;
}
