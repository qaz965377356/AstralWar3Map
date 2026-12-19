shader_type spatial;
render_mode cull_disabled,diffuse_burley;
uniform int act=1;
float hash(vec2 p){return fract(52.982*fract(dot(p,vec2(.06711056,.00583715))));}
float noise(vec2 p){
    vec2 i=floor(p),t=fract(p);t=t*t*(3.-2.*t);
    return mix(mix(hash(i),hash(i+vec2(1.,0.)),t.x),mix(hash(i+vec2(0.,1.)),hash(i+1.),t.x),t.y);
}
float stone(vec2 p){
    return .52*noise(p)+.25*noise(p*2.17+1.6)+.14*noise(p*4.37-3.)+.065*noise(p*9.01)+.025*noise(p*17.06);
}
float line(float d,float w){return 1.-smoothstep(w,w+max(.005,fwidth(d)*.84),abs(d));}
void fragment(){
    vec2 p=(UV-.5)*28.;
    float r=length(p);
    float a=atan(p.x,p.y+.00002);
    vec2 q=mat2(vec2(.8575,.5145),vec2(-.5145,.8575))*p;
    float n=stone(q*1.53);
    float cloud=stone(q*.63+2.24*n);
    float small=noise(q*27.);
    vec2 tile=q/1.73+.5;
    float tint=hash(floor(tile));
    vec2 u=abs(fract(tile)-.5);
    float grout=smoothstep(.488,.498,max(u.x,u.y)+.0035*n);
    float wear=smoothstep(.468,.493,max(u.x,u.y));
    float vein=line(cloud-.527,.003);
    float crack=line(n-.504,.003);
    vec3 rock=act==3 ? vec3(.064,.068,.132) : act==2 ? vec3(.064,.029,.073) : vec3(.054,.045,.093);
    rock*=.47+.46*n+.32*cloud+.26*tint+.10*small;
    rock+=vec3(.029,.024,.039)*(vein*.46+crack*.25+wear*.37);
    rock*=1.-grout*.39;
    float border=fract(a*12./TAU+.5)-.5;
    float hour=abs(fract(a*8./TAU+.5)-.5);
    float vine=abs(r-3.11)-.23*exp(-23.*hour);
    float scroll=line(vine+.067*sin(48.*a),.008)*step(hour,.174);
    scroll+=line(abs(r-8.77)-.58*exp(-19.*abs(border)),.009)*step(abs(border),.171);
    float crosshair=line(hour,.002)*smoothstep(1.32,2.47,r)*(1.-smoothstep(2.92,3.,r));
    float fleck=line(abs(r-8.41)+abs(border)*2.4-.13,.011);
    float settings=line(length(vec2(r-2.97,border*1.54))-.072,.012);
    float dial=line(r-2.98,.018)+line(r-3.044,.006)+line(r-2.883,.006);
    float crest=line(abs(r-2.98)+abs(border)*.97-.24,.018)*step(abs(border),.274);
    float spoke=abs(fract(a*8./TAU+.5)-.5);
    float star=line(r*(.83+spoke*5.4)-1.16,.018)+line(r*(.77+spoke*5.)-.81,.013);
    float band=line(r-8.79,.024)+line(r-8.94,.009)+line(r-12.6,.032)+line(r-12.48,.012);
    float needle=line(abs(r-8.79)+abs(border)*1.7-.34,.019)+line(abs(r-12.56)+abs(border)*1.3-.24,.028);
    float filigree=line(abs(r-3.0)-.055-.052*cos(36.*a),.007)*step(.74,cos(12.*a));
    float moon=line(r-1.73,.012)+line(r-.22,.03);
    float gilded=min(1.,dial+crest+star+band+needle+filigree+moon+scroll+crosshair+fleck+settings);
    vec3 gold=vec3(.61,.274,.094)*(.48+n*.37+tint*.13);
    float patina=smoothstep(.12,.78,cloud+.26*n);
    vec3 pigment=mix(rock,gold,gilded*(.47+.36*patina));
    float reflection=smoothstep(5.6,13.4,r);
    float window=abs(fract(a*24./TAU+.5+.011*cloud)-.5);
    float beam=(1.-smoothstep(.095,.32,window))*(.34+.76*cloud);
    float glass=pow(max(0.,cos(a*24.+cloud*.49)),7.)*reflection;
    vec3 glow=vec3(.083,.145,.53)*glass*(.19+.30*small)+vec3(.031,.028,.076)*beam*reflection;
    float flame=pow(max(0.,cos(a*24.+2.57)),13.)*smoothstep(8.1,13.7,r);
    glow+=vec3(1.,.37,.11)*flame*(.07+.21*cloud);
    vec2 uvGlass=vec2(a*24./TAU+.047*(n-.5),r*.219+.064*cloud);
    float leaded=abs(fract((uvGlass.x+uvGlass.y)*4.)-.5);
    float leaded2=abs(fract((uvGlass.x-uvGlass.y)*4.)-.5);
    float pane=smoothstep(.042,.12,min(leaded,leaded2))*smoothstep(.06,.29,window);
    float dapple=smoothstep(.411,.56,cloud);
    glow+=vec3(.029,.069,.35)*pane*dapple*smoothstep(.48,1.,r/10.);
    glow+=vec3(.042,.029,.077)*pow(max(0.,sin(p.x*1.19+p.y*.86+.3*n)),4.)*cloud;
    // Broken reflections from the tall lancets, the two window rails and candles.
    vec2 bounced=vec2(p.x+.031*(n-.5)+.034*(cloud-.5),p.y);
    float bars=abs(fract((bounced.x+.18*bounced.y)/2.47+.51)-.5);
    float strip=pow(max(0.,1.-bars*3.31),3.)*smoothstep(2.2,10.7,r);
    float tile_light=pow(clamp(.62*cloud+.48*n,0.,1.),2.);
    float vertical=sin(6.42*bounced.y+cloud*3.48)*.12+.83;
    glow+=vec3(.085,.134,.362)*strip*tile_light*vertical*(1.-wear*.55);
    glow+=vec3(.276,.084,.018)*smoothstep(.569,.74,cloud)*pow(max(0.,cos(24.*a+1.48)),31.)*reflection;
    glow+=vec3(.174,.067,.028)*crack*vein*.32;
    glow*=1.-grout*.4;
    float wash=smoothstep(.365,.405,.58*cloud+.42*n);
    float sky=smoothstep(.574,.616,.68*n+.32*cloud);
    ALBEDO=pigment*.485*(.78+.181*wash+.175*sky);
    glow*=.81+.11*wash+.076*sky;
    ROUGHNESS=.42+n*.16+grout*.29;
    METALLIC=.26+.43*gilded;
    SPECULAR=.09;
    EMISSION=glow+gold*gilded*.13+vec3(.049,.026,.022)*vein*n*.24;
}
