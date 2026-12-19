shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never, shadows_disabled;
uniform float pulse = 0.;
uniform vec3 edge : source_color = vec3(.82,.65,1.);
uniform vec3 tint : source_color = vec3(1.,.24,.18);
void fragment() {
    vec3 n=normalize(NORMAL);
    float grazing=1.-clamp(abs(dot(VIEW,n)),0.,1.);
    float contour=smoothstep(.61,.79,grazing);
    vec3 key=normalize(vec3(-.73,.56,.42));
    float silk=pow(clamp(abs(dot(n,normalize(VIEW+key))),0.,1.),32.);
    float shoulder=smoothstep(.17,.88,-n.x*.72+n.y*.73);
    float stroke=UV.x*68.+UV.y*27.;
    float ribbon=abs(n.y-.19*n.x-.28+.016*sin(stroke*.62));
    float thread=exp(-19.*ribbon)*(.50+.34*sin(stroke)*exp(-fwidth(stroke)));
    vec3 glaze=mix(edge,vec3(1.,.73,.42),shoulder);
    vec3 glint=glaze*(contour*(.031+.179*shoulder)+.023*silk+.026*thread);
    glint+=vec3(.64,.81,1.)*pow(grazing,4.)*max(0.,n.x)*.115;
    ALBEDO=glint+pulse*(tint*(.42+1.48*contour)+vec3(.48,.35,.24)*contour);
    ALPHA=.88;
}
