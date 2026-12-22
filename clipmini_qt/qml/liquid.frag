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
    if(strength>1.5){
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
    if(strength>1.5){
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
    if(weight<=0.)c=glaze(q,t,edge,touch);
    else if(weight>=1.)c=silk(q,t,edge,touch);
    else c=mix(glaze(q,t,edge,touch),silk(q,t,edge,touch),weight);
    float grain=hash21(floor(gl_FragCoord.xy))-.5;
    c+=grain*mix(.006,.014,weight)-.032*edge*edge*length(p-.5);
    fragColor=vec4(c,1.)*qt_Opacity;
}
