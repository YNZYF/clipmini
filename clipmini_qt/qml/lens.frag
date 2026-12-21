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
    float bevel=1.-smoothstep(0.,min(r,22.),d);
    vec2 toLight=pointer*size-p;
    float glint=exp(-dot(toLight,toLight)/15000.);
    // The rim bends more under the moving highlight, without moving the text layer.
    vec2 tangent=vec2(-n.y,n.x);
    float sweep=dot(tangent,normalize(toLight+vec2(.001)));
    vec2 bend=(n*(1.+.12*glint)+tangent*.09*sweep*glint)*power*bevel*(.32+.68*sin(bevel*2.2))/size;
    // A second, tighter curve along the rim follows the incident light.
    float ridge=bevel*bevel*(1.-bevel)*6.;
    float facing=clamp(dot(n,normalize(toLight+vec2(.001))),0.,1.);
    bend+=ridge*power*(n*.13+tangent*sweep*.14)*(.36+.64*glint)/size;
    vec2 uv=clamp(qt_TexCoord0-bend,vec2(0.),vec2(1.));
    vec3 c=texture(source,uv).rgb;
    c.r=texture(source,uv-bend*.055).r;
    c.b=texture(source,uv+bend*.055).b;
    // Five taps soften the interior. Leave the curved rim sharper for parallax.
    vec2 tap = vec2(4.5)/size;
    if (desktopMix > .5) {
        vec3 soft = (texture(source,uv+tap).rgb+texture(source,uv-tap).rgb+
                     texture(source,uv+vec2(tap.x,-tap.y)).rgb+
                     texture(source,uv+vec2(-tap.x,tap.y)).rgb)*.25;
        c=mix(c,soft,.76*(1.-bevel));
        float frost=mix(.59,.80,dark);
        c=mix(c,tint,frost-(.37+.12*dark)*bevel);
    }
    float light=pow(facing,5.);
    float sky=.5+.5*dot(n,vec2(-.60,-.80));
    // Narrow reflective lip, softer inner caustic and a faint opposing shadow.
    float lip=exp(-abs(d-1.2)*1.4);
    float caustic=exp(-abs(d-5.)*.56);
    c*=1.-.14*bevel*(1.-sky);
    c=mix(c,vec3(.95,.985,1.),(.48*lip+.19*caustic+.14*bevel)*
          (.23+.42*sky+.35*light+.24*glint)*(1.-.28*dark));
    float streak=exp(-abs(d-2.4-1.8*glint)*1.1)*glint;
    c+=vec3(.033,.045,.06)*glint*(.14+.86*bevel);
    c=mix(c,vec3(.91,.97,1.),streak*(.34-.12*dark));
    c*=1.-.065*glint*exp(-abs(d-8.)*.45);
    float reflection=exp(-abs(d-3.-2.*sweep)*1.65)*pow(facing,12.);
    c=mix(c,vec3(.84,.953,1.),reflection*(.12+.38*glint)*(1.-.35*dark));
    float a=(1.-smoothstep(-.8,.4,sd))*qt_Opacity;
    fragColor=vec4(c*a,a);
}
