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
};
layout(binding=1) uniform sampler2D source;
void main(){
    vec2 size=max(extent,vec2(1.));
    vec2 p=(qt_TexCoord0-.5)*size;
    float r=min(corner,min(size.x,size.y)*.49);
    vec2 q=abs(p)-size*.5+r;
    float sd=length(max(q,0.))+min(max(q.x,q.y),0.)-r;
    float d=max(0.,-sd);
    vec2 n=normalize(vec2(dFdx(sd),dFdy(sd))+vec2(.0001));
    float bevel=1.-smoothstep(0.,min(r,22.),d);
    vec2 bend=n*power*bevel*(.32+.68*sin(bevel*2.2))/size;
    vec2 uv=qt_TexCoord0-bend;
    vec3 c=texture(source,uv).rgb;
    c.r=texture(source,uv-bend*.055).r;
    c.b=texture(source,uv+bend*.055).b;
    float light=pow(max(dot(n,normalize(pointer*size-p+vec2(.001))),0.),4.);
    c=mix(c,vec3(1.),bevel*(.08+.26*light));
    c+=vec3(.25)*exp(-d*1.35)*(.4+light);
    float a=(1.-smoothstep(-.8,.4,sd))*qt_Opacity;
    fragColor=vec4(c*a,a);
}
