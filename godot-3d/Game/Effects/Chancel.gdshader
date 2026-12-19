shader_type spatial;
render_mode cull_disabled,shadows_disabled,diffuse_burley;
varying vec3 place;
void vertex(){place=VERTEX;}
void fragment(){
    vec3 base=pow(max(COLOR.rgb,vec3(0.)),vec3(2.19));
    float gold=smoothstep(.075,.37,base.g)*smoothstep(.0,.32,base.r-base.b);
    float flame=step(.93,base.r)*step(.93,base.g);
    float petal=smoothstep(.068,.23,base.r)*smoothstep(.029,.14,base.b-base.g*.87)*(1.-gold);
    float ox=.5+.5*sin(place.y*13.28+sin(place.x*13.21+place.z*3.45));
    float scuff=.5+.5*sin(54.*place.y+13.*sin(4.8*place.z)+.48*sin(28.*place.x));
    float height=smoothstep(-.14,2.72,place.y);
    vec3 n=normalize(NORMAL);
    if(dot(VIEW,n)<0.) n=-n;
    float trim=smoothstep(.34,.75,n.y);
    float rim=pow(1.-clamp(dot(VIEW,n),0.,1.),2.);
    vec3 bronze=mix(vec3(.089,.034,.019),vec3(.55,.26,.083),.18+.46*ox+.23*trim+.12*scuff);
    vec3 stone=mix(base,bronze,.86*gold);
    stone*=.64+.24*height+.11*scuff;
    stone*=1.-.21*petal;
    float shade=smoothstep(.34,.425,dot(n,normalize(vec3(-.5,.61,.63))));
    ALBEDO=stone*(.43+.22*shade);
    NORMAL=n;
    METALLIC=gold*.63;
    ROUGHNESS=.61-.27*gold+.09*ox;
    SPECULAR=.27;
    EMISSION=gold*bronze*(.072+.23*trim+.19*rim)+stone*.048+
        base*flame*vec3(5.42,2.27,.82)+vec3(.017,.021,.048)*rim;
}
