shader_type spatial;
render_mode cull_disabled, unshaded;
void vertex(){
    float id=float(INSTANCE_ID);
    float f=TIME*(.45+.24*fract(id*.179))+id;
    VERTEX.y+=.58*sin(f*2.)+1.24-mod(f,2.48);
    VERTEX.x+=sin(f+id)*.65;
    VERTEX.z+=sin(f*1.2+id*.12)*.7;
}
void fragment(){
    if (VERTEX.z> -5.15) discard;
    float d=length((UV-.5)*vec2(1.0,1.52));
    if (d>.49) discard;
    ALBEDO=vec3(1.23,.54,.55)*(1.25-d);
}
