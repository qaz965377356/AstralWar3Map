shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled;
varying vec3 world_pos;
uniform float scarlet = 0.0;
void vertex() { world_pos=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz; }
void fragment(){
    vec2 p=world_pos.xy;
    float t=clamp(p.y*.055,0.,1.);
    vec3 sky=mix(vec3(.38,.505,.58),vec3(.019,.045,.14),pow(t,.69));
    float d=length(p-vec2(-1.12,12.57));
    float haze=exp(-d*.22);
    float disc=1.-smoothstep(2.69,2.78,d);
    vec2 s=p*3.;
    float seed=fract(sin(dot(floor(s),vec2(13.849,79.19)))*44282.);
    float stars=step(.976,seed)*(1.-smoothstep(.01,.09,length(fract(s)-.5)));
    vec3 base=sky+haze*vec3(.53,.64,.71)+disc*vec3(1.65,1.41,.96);
    vec3 rose=sky*vec3(.63,.24,.45)+haze*vec3(.78,.096,.145)+disc*vec3(2.6,.30,.23);
    ALBEDO=mix(base,rose,scarlet)+stars*.85;
}
