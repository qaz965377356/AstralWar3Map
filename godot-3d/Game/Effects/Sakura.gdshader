shader_type spatial;
render_mode unshaded, cull_disabled;
varying vec3 garden_point;
void vertex() {
    float wave=.81*TIME+.26*VERTEX.x+VERTEX.z*.55;
    VERTEX+=vec3(.054*sin(wave),.044*cos(wave),.023*sin(1.6*wave));
    garden_point=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
}
void fragment() {
    // Look down the actual camera ray. A blossom can be outside the rail in
    // world space and still hide a projectile on the near edge of the court.
    if (CAMERA_POSITION_WORLD.y>5.) {
        vec3 ray=garden_point-CAMERA_POSITION_WORLD;
        vec2 floor_point=garden_point.xz+ray.xz*garden_point.y/max(.1,-ray.y);
        float clearance=smoothstep(12.96,14.1,length(floor_point));
        if (clearance<fract(dot(floor(garden_point.xz*3.),vec2(.367,.713)))+.001) discard;
    }
    vec2 p=(UV-.5)*2.;
    float a=atan(p.x,p.y+.00001);
    float r=length(p);
    float petal=pow(.5+.5*cos(5.*a),.43);
    float contour=.61+.39*petal-.067*smoothstep(.991,1.,petal);
    if (r>contour) discard;
    float stamens=step(.68,cos(10.*a))*smoothstep(.05,.12,r)*(1.-smoothstep(.21,.27,r));
    vec3 tissue=mix(COLOR.rgb*vec3(.48,.27,.49),COLOR.rgb*1.19,smoothstep(.02,.92,r));
    tissue+=COLOR.rgb*.17*smoothstep(.35,1.,petal);
    ALBEDO=mix(tissue,vec3(1.05,.49,.18),.76*stamens);
}
