#version 440
layout(location=0) in vec2 qt_TexCoord0;
layout(location=0) out vec4 fragColor;
layout(std140,binding=0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 extent;
    vec2 pointer;
    float corner;
    float power;
    float desktopMix;
    float tone;
};
layout(binding=1) uniform sampler2D source;
void main(){
    vec2 size=max(extent,vec2(1.));
    vec2 p=(qt_TexCoord0-.5)*size;
    float r=min(corner,min(size.x,size.y)*.49);
    vec2 q=abs(p)-size*.5+r;
    float sd=length(max(q,0.))+min(max(q.x,q.y),0.)-r;
    float d=max(0.,-sd);
    // Analytic rounded-rectangle normal stays consistent across D3D and GL.
    vec2 axis=q.x>q.y?vec2(1.,0.):vec2(0.,1.);
    vec2 n=sign(p)*(max(q.x,q.y)>0.?normalize(max(q,0.)+vec2(.0001)):axis);
    float dark=step(tone,-.5);
    vec3 tint=mix(vec3(.91,.96,1.),vec3(1.,.94,.87),max(0.,tone));
    tint=mix(tint,vec3(.055,.097,.16),dark);
    float band=min(min(size.x,size.y)*.31,max(18.,r*1.35));
    float bevel=1.-smoothstep(0.,band,d);
    vec2 toLight=pointer*size-p;
    float glint=exp(-dot(toLight,toLight)/22000.);
    vec2 aim=normalize(toLight+vec2(.001));
    vec2 tangent=vec2(-n.y,n.x);
    float sweep=dot(tangent,aim);
    // A thick curved outer rim, a tighter opposing inner lip and low-power
    // center magnification move the *backdrop* pixels, never the glyph layer.
    float rim=sin(pow(bevel,.70)*1.5708);
    float lipCurve=exp(-pow((d-band*.26)/max(3.,band*.14),2.));
    float strength=power*(1.20+.40*glint);
    vec2 bend=n*(strength*(rim-.30*lipCurve))+tangent*(strength*.23*glint*sweep*bevel);
    bend+=-p*.019*(1.-bevel);
    vec2 uv=clamp(qt_TexCoord0-bend/size,vec2(.002),vec2(.998));
    vec2 chroma=(n*(.65+power*.18)+tangent*sweep*.9)*bevel/size;
    vec3 c=texture(source,uv).rgb;
    c.r=texture(source,clamp(uv-chroma,vec2(.002),vec2(.998))).r;
    c.b=texture(source,clamp(uv+chroma,vec2(.002),vec2(.998))).b;
    if (desktopMix>.5) {
        vec2 tap=vec2(3.2)/size;
        vec3 soft=(texture(source,uv+tap).rgb+texture(source,uv-tap).rgb+
            texture(source,uv+vec2(tap.x,-tap.y)).rgb+texture(source,uv+vec2(-tap.x,tap.y)).rgb)*.25;
        c=mix(c,soft,.53*(1.-bevel));
        float saturation=1.17;
        c=mix(vec3(dot(c,vec3(.2126,.7152,.0722))),c,saturation);
        float frost=desktopMix>1.5?mix(.40,.62,dark):mix(.34,.70,dark);
        c=mix(c,tint,clamp(frost-.27*bevel,.10,.78));
    }
    float facing=clamp(dot(n,aim),0.,1.);
    float sky=.5+.5*dot(n,vec2(-.60,-.80));
    float upper=exp(-abs(d-1.7)*1.18);
    float inner=exp(-abs(d-5.8)*.44);
    float lower=exp(-abs(d-11.0)*.34);
    c*=1.-.19*bevel*(1.-sky);
    c=mix(c,vec3(.98,.99,1.),(.68*upper+.26*inner+.07*bevel)*
          (.26+.38*sky+.52*pow(facing,4.)+.42*glint)*(1.-.20*dark));
    c*=1.-.11*lower*(1.-sky)*(.45+.55*glint);
    float streak=exp(-abs(d-3.2-2.3*sweep)*1.11)*pow(facing,8.);
    c=mix(c,vec3(.90,.97,1.),streak*(.28+.46*glint));
    c=clamp(c,0.,1.);
    float a=(1.-smoothstep(-.8,.4,sd))*qt_Opacity;
    fragColor=vec4(c*a,a);
}
