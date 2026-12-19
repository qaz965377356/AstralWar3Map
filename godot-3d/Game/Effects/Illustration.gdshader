shader_type spatial;
render_mode cull_disabled,ambient_light_disabled;

uniform sampler2D paint : source_color, hint_default_white, filter_linear_mipmap_anisotropic;
uniform vec4 pigment : source_color=vec4(1.);
uniform float metal=0.;
uniform bool face=false;
uniform bool flesh=false;
uniform bool hair=false;
uniform bool eye=false;
uniform bool cutout=false;
uniform bool colour_mesh=true;
uniform vec3 reflection : source_color=vec3(.83,.87,1.);
uniform float impact=0.;

float step_ink(float threshold,float value,float soft){
    float aa=min(.155,max(soft,.56*fwidth(value)));
    return smoothstep(threshold-aa,threshold+aa,value);
}
void fragment(){
    vec4 dye=texture(paint,UV)*pigment;
    if(cutout && dye.a<.43) discard;
    vec3 source=dye.rgb*(colour_mesh ? COLOR.rgb : vec3(1.));
    float luminance=dot(source,vec3(.25,.67,.08));
    // Anchor the illustration key above the viewing direction. The travelling
    // contact lights are added separately in light(), so the action stays legible.
    vec3 n=normalize(NORMAL);
    if(dot(VIEW,n)<0.) n=-n;
    NORMAL=n;
    vec3 key=normalize(vec3(-.48,.66,.59));
    float front=clamp(dot(n,VIEW),0.,1.);
    float rim=1.-front;
    float grad=dot(n,key);
    float shade=step_ink(face ? -.12 : .235,grad,face ? .119 : .032);
    float lit=step_ink(.738,grad,.032);
    vec3 low=flesh ? vec3(.72,.389,.454) : hair ? vec3(.318,.266,.511) : vec3(.266,.212,.397);
    vec3 midtone=flesh ? vec3(1.05,.917,.899) : vec3(.837,.803,.939);
    vec3 bright=flesh ? vec3(1.14,1.04,.963) : vec3(1.245,1.168,1.106);
    vec3 ramp=mix(mix(low,midtone,shade),bright,lit);
    if(face) ramp=mix(ramp,vec3(1.125,.978,.958),.53);
    if(eye) ramp=vec3(1.17,1.18,1.24);
    vec3 colour=max(vec3(0.),mix(vec3(luminance),source,1.12));
    vec3 value=colour*ramp;
    float silhouette=step_ink(.69,rim,.037);
    float edge=step_ink(.24,-n.x*.76+n.y*.87,.06)*silhouette;
    float lobe=dot(normalize(VIEW+key),n);
    float hard=step_ink(.94,lobe,.019);
    if(hair){
        float a=n.y-.19*n.x+.014*cos(46.*UV.x+5.*UV.y);
        float band=1.-step_ink(.075,abs(a-.322),.018);
        float thin=1.-step_ink(.021,abs(a-.446),.009);
        float tapered=step_ink(-.18,.88*n.z-.32*n.x,.061);
        float striation=.73+.27*cos(41.*UV.x+.83*sin(UV.y*9.5));
        vec3 polaris=mix(reflection,vec3(1.22,.923,.891),shade);
        value+=polaris*(.34*band+.13*thin)*tapered*striation*(.47+.53*shade);
    }
    if(metal>.21){
        float bounce=step_ink(.673,abs(n.y+n.x*.3),.026);
        vec3 gilded=mix(colour*.32,colour*1.37,step_ink(.22,grad,.041));
        value=mix(value,gilded+vec3(.97,.646,.32)*bounce*.29+vec3(1.6,1.37,.79)*hard,.84);
    } else if(!face && !flesh && !eye && !hair) {
        value+=colour*hard*.17;
    }
    value*=1.-silhouette*(flesh ? .062 : .19);
    value+=reflection*edge*(hair ? .31 : .125);
    value+=vec3(.97,.36,.19)*impact;
    EMISSION=value*.94;
    ALBEDO=colour;
    ROUGHNESS=1.;
    SPECULAR=0.;
}
void light(){
    float d=dot(NORMAL,LIGHT);
    float strength=smoothstep(.19,.26,d);
    // The broad chromatic bounce is held low. Small moving skill lights
    // keep their spatial falloff and a two-level reflection.
    if(LIGHT_IS_DIRECTIONAL){
        DIFFUSE_LIGHT+=LIGHT_COLOR*(.025+.07*strength)*ATTENUATION/PI;
    }else{
        DIFFUSE_LIGHT+=LIGHT_COLOR*(.14+.57*strength)*ATTENUATION/PI;
    }
}
