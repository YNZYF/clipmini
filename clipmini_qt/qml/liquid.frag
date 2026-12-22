#version 440
layout(location=0) in vec2 qt_TexCoord0;
layout(location=0) out vec4 fragColor;
layout(std140,binding=0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float phase;
    float aspect;
    float strength;
    float night;
    float spread;
    float pulse;
    float ripple;
    vec2 pointer;
    vec2 origin;
    vec4 porcelain;
    vec4 cobalt;
    vec4 lapis;
    vec4 gold;
    vec4 jade;
    vec4 clay;
    vec4 tail;
    float effect;
    float beat;
    float impact;
};
float hash21(vec2 p){
    vec3 q=fract(p.xyx*vec3(.1031,.1030,.0973));
    q+=dot(q,q.yzx+33.33);
    return fract((q.x+q.y)*q.z);
}
float band(float d,float w){return 1.-smoothstep(w*.24,w,abs(d));}
vec3 glaze(vec2 p,float t,float edge,float touch){
    float veins=sin(10.*p.x+cos(p.y*15.+t))*.016;
    float pool=.5+.5*sin(p.x*7.+2.*sin(p.y*5.-t)+t+veins);
    float wash=.5+.5*cos(p.y*7.+sin(8.*p.x+t)+t*.6);
    vec3 c=mix(porcelain.rgb,cobalt.rgb,edge*(.032+.072*pool*wash));
    if(effect==2. || (effect==0. && strength>1.5)){
        vec2 q=p+.11*touch*(pointer-p);
        float field=0.;
        for(int i=0;i<4;i++){
            float k=float(i);
            vec2 center=vec2(.20+.12*sin(t*1.7+k*1.9),.035+.04*cos(t+k));
            if(i>1)center=1.-center;
            vec2 d=(q-center)*vec2(aspect,.94+.23*sin(t+k));
            field+=.0028/(dot(d,d)+.00035);
        }
        float rim=band(field-1.,.12);
        c=mix(c,mix(jade.rgb,cobalt.rgb,pool),edge*.14*smoothstep(.52,1.4,field));
        c+=vec3(.046)*rim*edge;
        float dist=length((p-pointer)*vec2(aspect,1.));
        c+=.038*edge*band(dist-ripple*.26,.018)*(1.-ripple);
    }
    return c+vec3(.027)*edge*pow(pool,6.)*wash;
}
vec3 silk(vec2 p,float t,float edge,float touch){
    vec2 q=p+.07*touch*(pointer-p);
    vec3 c=lapis.rgb;
    float crest=sin(q.x*8.+t)+.43*sin(19.*q.x-t*.73);
    float y=q.y-.065-.035*crest;
    c=mix(c,jade.rgb,edge*(.09+.22*band(y,.087)));
    c=mix(c,clay.rgb,edge*.23*band(y+.052+.021*sin(t+q.x*13.),.033));
    c=mix(c,gold.rgb,edge*(.29*band(y-.02,.0045)+.09*band(y-.022,.026)));
    if(effect==4. || (effect==0. && strength>1.5)){
        for(int i=0;i<3;i++){
            float k=float(i);
            float wave=1.-q.y-.027-.026*k-.025*sin(7.*q.x+t*(.5+k*.34)+k)-.008*crest;
            vec3 dye=i==0?clay.rgb:(i==1?jade.rgb:gold.rgb);
            c=mix(c,dye,edge*(.13*band(wave,.046)+.19*band(wave,.003)));
        }
        vec2 dust=(p+vec2(-.018*t,.009*t))*vec2(80.*aspect,80.);
        float id=hash21(floor(dust));
        float sparkle=smoothstep(.966,1.,id)*band(length(fract(dust)-.5),.14);
        c+=edge*gold.rgb*sparkle*(.23+.22*sin(t*4.+id*440.));
    }
    return c;
}
// Each pixel evaluates a bounded local field. No particle state or CPU simulation.
float noise2(vec2 p){
    vec2 i=floor(p),u=fract(p);u=u*u*(3.-2.*u);
    return mix(mix(hash21(i),hash21(i+vec2(1,0)),u.x),
               mix(hash21(i+vec2(0,1)),hash21(i+1.),u.x),u.y);
}
mat2 turn(float a){float s=sin(a),c=cos(a);return mat2(c,s,-s,c);}
float metalHeight(float x,float t){
    float k=x*26.*aspect+.12*sin(x*28.+t);
    float tip=pow(max(0.,1.-abs(fract(k)-.5)*2.),3.);
    float h=.038+.143*noise2(vec2(floor(k),t*.23))+.012*sin(k+t);
    return .026+h*tip*(1.+.72*beat*exp(-95.*pow(abs(x-impact),2.)));
}
vec3 metal(vec2 p,float t){
    float h=metalHeight(p.x,t),d=p.y+h-1.;
    float slope=(metalHeight(p.x+.0005,t)-h)*500.;
    float spec=pow(.5+.5*cos(atan(slope)*3.2+1.6),10.);
    vec3 c=mix(vec3(.043,.052,.072),vec3(.21,.25,.29),exp(-abs(d)*13.));
    c=mix(c,vec3(.014,.021,.033)+spec*vec3(.42,.47,.53)*exp(-abs(d)*22.),smoothstep(-.001,.001,d));
    return c+vec3(.55,.69,.8)*band(d,.0035)*(.35+.65*spec);
}
vec3 rain(vec2 p,float t,float edge){
    vec2 uv=p*vec2(aspect,1.);
    vec3 c=vec3(.041,.079,.118);
    float shine=0.;
    for(int i=0;i<2;i++){
        float k=float(i);
        vec2 r=uv*(10.+8.*k)+k*14.1;
        float col=hash21(vec2(floor(r.x),k));
        r.y-=t*(.23+.52*col)+.28*sin(t*.67+col*30.);
        vec2 id=floor(r),q=fract(r)-.5;
        float seed=hash21(id);
        float life=.5+.5*sin(t*.69+seed*30.);
        float x=q.x+.09*sin(uv.y*22.+col*17.)+(seed-.5)*.47;
        float dx=length(vec2(x,q.y*.84));
        float size=.052+.083*life;
        float mask=smoothstep(.79-.72*edge,.94,seed);
        float bead=band(dx,size*1.38);
        float trail=band(x,.023)*smoothstep(-.5,-.12,q.y)*(1.-step(0.,q.y))*life;
        shine+=mask*(.42*band(dx-size,.020)*smoothstep(-.05,.08,q.y)+
           .58*band(length(vec2(x+.025,q.y+.04)),.021)+.17*trail-.054*bead);
        uv+=mask*bead*.08*vec2(x,q.y);
    }
    for(int i=0;i<7;i++){
        float k=float(i);
        vec2 center=vec2(aspect*(.04+.92*fract(.72*k)),.065+.87*fract(k*.38)+.028*sin(k+t*.14));
        float d=length(uv-center);
        c+=mix(vec3(.025,.48,.45),vec3(.94,.43,.09),step(.49,fract(.51*k)))*
            (.59*exp(-32.*d*d)+.25*(1.-smoothstep(.045,.115,d)))*(.32+.68*edge);
    }
    return c+shine;
}
vec3 stars(vec2 p,float t){
    vec2 v=(p-vec2(.88,.135))*vec2(aspect,1.);
    float r=length(v);
    vec2 q=turn(t*.056-4.*sqrt(r))*v;
    float arm=pow(abs(q.y)/max(.0001,r),4.);
    vec3 c=vec3(.026,.045,.112)+vec3(.21,.115,.36)*exp(-r*4.)*(.28+.72*arm);
    for(int i=0;i<2;i++){
        float k=float(i);
        vec2 g=q*(81.+k*82.)+71.;
        vec2 id=floor(g);
        float seed=hash21(id);
        float d=length(fract(g)-.22-.56*vec2(seed,hash21(id+77.)));
        float intensity=(.35+.65*seed)*(.77+.23*sin(t*.82+seed*80.));
        c+=mix(vec3(.7,.82,1.),vec3(1.,.85,.54),seed)*intensity*
             band(d,.12+.17*seed)*(.33+.67*arm)*exp(-3.6*r);
    }
    vec2 streak=turn(.42)*(v+vec2(.48,.04));
    float head=mod(t,29.)*.88-.72;
    c+=vec3(.8,.9,1.)*band(streak.y,.002)*band(streak.x-head,.14)*step(streak.x,head);
    return c+vec3(.33,.24,.18)*exp(-55.*r);
}
vec3 dunes(vec2 p,float t,float touch){
    vec2 q=p+(pointer-p)*touch*.08;
    float h=q.y+.18*sin(q.x*5.2+t*.11)+.24*noise2(q*3.+vec2(.08*t,0.))+.23*q.x;
    float a=fract(h*7.4+.24*sin(h*17.+t*.15));
    return mix(vec3(1.,.948,.842),vec3(.71,.396,.206),.23+.52*sqrt(a))
        +.092*band(a-.05,.065)-.04*band(a-.93,.08);
}
vec3 lava(vec2 p,float t){
    float f=0.,heat=0.;
    for(int i=0;i<7;i++){
        float k=float(i);
        float y=.5+.48*sin(t*(.102+.006*k)+k*2.48);
        float x=.09+.073*sin(k*3.37+t*.165);
        vec2 d=(p-vec2(i<4?x:1.-x,y))*vec2(aspect,1.);
        float l=(.009+.005*sin(k+1.))/(dot(d,d)+.0008);
        f+=l;heat+=l*(.5+.5*sin(k*8.1+t*.12));
    }
    vec3 dye=mix(vec3(.47,.09,.84),vec3(1.,.28,.053),heat/max(f,.001));
    return vec3(.092,.022,.101)+dye*(.13*sqrt(min(f,2.))+.46*smoothstep(.75,1.34,f))+
        vec3(.34,.07,.11)*band(f-1.23,.48)+vec3(.14,.06,.03)*smoothstep(2.,7.,f);
}
vec3 iridescent(vec2 p,float t,float touch){
    vec2 q=p*vec2(aspect,1.);
    vec2 d=(p-tail.xy)*vec2(aspect,1.);
    q+=(turn(2.5*tail.z*exp(-24.*dot(d,d)))-mat2(1.))*d;
    q+=(p-pointer)*.18*touch;
    float u=noise2(q*2.+.07*t);
    float h=noise2(q*3.2+vec2(2.5*u,.17*t))+u*.55;
    vec3 film=.5+.5*cos(vec3(21.,25.,31.)*h+vec3(.8,2.1,3.5));
    vec3 hue=film.r*vec3(.70,.22,.57)+film.g*vec3(.22,.64,.64)+film.b*vec3(.47,.34,.67);
    return vec3(.017,.032,.052)+mix(hue*.27,film*film*.39,.39)+.24*pow(max(0.,cos(h*17.+.35)),32.);
}
vec3 abyss(vec2 p,float t){
    vec3 c=vec3(.01,.075,.135);
    float ray=sin((p.x-.4)/(p.y+.52)*24.+t*.13);
    c+=vec3(.045,.235,.27)*exp(-5.*p.y)*pow(.5+.5*ray,6.);
    for(int i=0;i<4;i++){
        float k=float(i);
        vec2 q=(p-vec2((i<2?.087:.921)+.05*sin(t*.12+k*5.),.082+.276*k+.053*cos(t*.14+5.*k)))*vec2(aspect,1.);
        float breath=.5+.5*cos(t*.6+k);
        float size=.065+.032*breath;
        float bell=length(q*vec2(1.,1.35));
        float glow=band(bell-size,.012)*.38+band(bell,.12)*.65;
        float threads=band(q.x+.008*sin(t+q.y*63.),size)*pow(.5+.5*sin(280.*q.x+sin(61.*q.y+t)),6.);
        c+=vec3(.26,.84,.71)*(.72+.28*breath)*mix(glow,threads*.42*exp(-abs(q.y)*22.),smoothstep(-.002,.006,q.y));
    }
    vec2 uv=vec2(p.x*aspect,p.y+.008*t)*41.;
    float h=hash21(floor(uv));
    return c+vec3(.28,.72,.63)*step(.76,h)*band(length(fract(uv)-.5),.092)*(.5+.5*sin(h*72.+t));
}
vec3 amber(vec2 p,float t){
    float x=min(p.x,1.-p.x);
    float level=.037+.034*sin(16.*p.x+.24*t)+.027*cos(26.*p.x-.13*t);
    float f=.046/(abs(p.y-level)+.013)+.088/(1.023-p.y+.024*cos(11.*p.x+.3*t));
    for(int i=0;i<4;i++){
        float k=float(i);
        float age=fract(t*.037+k*.273);
        float y=.06+.98*age*age;
        vec2 q=vec2((x-.031-.051*k)*aspect,p.y-y);
        f+=.0019/(dot(q,q)+.00035)+.37*band(q.x,.018)*step(p.y,y)*(1.-smoothstep(.16,.65,age));
    }
    vec3 c=mix(vec3(1.,.962,.854),mix(vec3(1.,.768,.215),vec3(.79,.365,.03),smoothstep(.7,4.,f)),smoothstep(.79,1.05,f));
    vec2 bubble=vec2(p.x*aspect,p.y+t*.012)*36.;
    float h=hash21(floor(bubble));
    return c+.24*band(f-1.07,.16)+.28*step(1.,f)*step(.72,h)*band(length(fract(bubble)-.5)-.12,.041);
}

void main(){
    vec2 p=qt_TexCoord0;
    vec2 d=min(p,1.-p);
    float edge=1.-smoothstep(.0,.225,min(d.x,d.y));
    float t=phase+.15*pulse;
    float touch=strength>1.5?exp(-18.*dot(p-pointer,p-pointer)):0.;
    vec2 q=p+(p-.5)*(.035*pulse*edge);
    float weight=night;
    if(spread<1.){
        vec2 v=(p-origin)*vec2(aspect,1.);
        float radius=mix(-.12,length(vec2(aspect,1.))+.16,spread);
        float delta=length(v)-radius+.023*sin(18.*v.x+6.*spread)*cos(22.*v.y);
        weight=mix(night,1.-night,smoothstep(-.07,.07,delta));
    }
    vec3 c;
    vec3 base=mix(porcelain.rgb,lapis.rgb,weight);
    if(effect<.5){
        if(weight<=0.)c=glaze(q,t,edge,touch);
        else if(weight>=1.)c=silk(q,t,edge,touch);
        else c=mix(glaze(q,t,edge,touch),silk(q,t,edge,touch),weight);
    }else{
        float frameTime=phase/.00034*.001;
        float border=1.-smoothstep(.02,.32,min(d.x,d.y));
        vec3 paint;
        if(border==0. && effect>4.5)paint=(effect==8. || effect==12.)?porcelain.rgb:lapis.rgb;
        else if(effect<2.5)paint=glaze(q,t,edge,touch);
        else if(effect<4.5)paint=silk(q,t,edge,touch);
        else if(effect<5.5)paint=metal(q,frameTime);
        else if(effect<6.5)paint=rain(q,frameTime,border);
        else if(effect<7.5)paint=stars(q,frameTime);
        else if(effect<8.5)paint=dunes(q,frameTime,touch);
        else if(effect<9.5)paint=lava(q,frameTime);
        else if(effect<10.5)paint=iridescent(q,frameTime,touch);
        else if(effect<11.5)paint=abyss(q,frameTime);
        else paint=amber(q,frameTime);
        bool paper=effect<2.5 || effect==8. || effect==12.;
        float adapt=paper?weight:1.-weight;
        vec3 tint=paper?lapis.rgb+.41*(1.-paint.bgr):porcelain.rgb-.42*max(vec3(0.),paint.bgr-.065);
        if(effect==1. || effect==2.)tint=lapis.rgb+.72*(1.-paint);
        if(effect==3. || effect==4.)tint=porcelain.rgb-.65*max(vec3(0.),paint-lapis.rgb);
        float coverage=effect<4.5?1.:.86*border;
        c=mix(base,mix(paint,tint,adapt),coverage);
    }
    float grain=hash21(floor(gl_FragCoord.xy))-.5;
    c+=grain*(effect==8.?.023:mix(.006,.014,weight))-.032*edge*edge*length(p-.5);
    fragColor=vec4(clamp(c,0.,1.),1.)*qt_Opacity;
}
