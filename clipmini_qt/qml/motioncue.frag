#version 440
layout(location=0) in vec2 qt_TexCoord0;
layout(location=0) out vec4 fragColor;
layout(std140,binding=0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float phasePos;
    float kind;
    float cornerSize;
    float bleedSize;
    vec2 span;
    vec2 clickOrigin;
    vec4 accentColor;
    vec4 shineColor;
};
const float pi=3.14159265358979323846;
vec4 layer(vec3 rgb,float alpha){return vec4(rgb*alpha,alpha);}
float coverage(float d,float w){return 1.-smoothstep(max(0.,w*.5-.55),w*.5+.55,d);}
// Analytic stroke distance. Two concentric rounded strokes reproduce the
// earlier ten sparkle rays, with no JS or texture upload on animation ticks.
vec4 radial(vec2 p){
    vec2 v=p-clamp(clickOrigin,vec2(0.),span);
    float a=atan(v.y,v.x);
    float stepA=2.*pi/10.;
    a=floor((a+.08)/stepA+.5)*stepA-.08;
    vec2 dir=vec2(cos(a),sin(a));
    float start=5.+sqrt(phasePos)*32.;
    float end=start+3.+9.*(1.-phasePos);
    float d=length(v-dir*clamp(dot(v,dir),start,end));
    float fade=pow(max(0.,1.-phasePos),.9);
    float aa=coverage(d,4.2-1.5*phasePos)*fade*.92;
    float bb=coverage(d,1.6)*fade*.82;
    return layer(vec3(1.),bb)+layer(accentColor.rgb,aa)*(1.-bb);
}
// Rounded-perimeter arc distance. Track a gradient beam along identical
// straight segments and all four quarter-circle corners, including cap.
vec4 perimeter(vec2 p){
    vec2 size=max(vec2(1.),span-vec2(1.));
    float r=max(.1,min(cornerSize,min(size.x,size.y)*.5));
    float sx=size.x-2.*r,sy=size.y-2.*r,q=pi*r*.5;
    float L=2.*(sx+sy)+4.*q;
    vec2 uv=p-vec2(.5);
    vec2 c=clamp(uv,vec2(r),size-vec2(r));
    vec2 v=uv-c;
    float l,d;
    if(abs(v.x)>.0001&&abs(v.y)>.0001){
        float a=atan(v.y,v.x);
        d=abs(length(v)-r);
        if(v.x>0.&&v.y<0.)l=sx+(a+pi*.5)*r;
        else if(v.x>0.&&v.y>0.)l=sx+q+sy+a*r;
        else if(v.x<0.&&v.y>0.)l=2.*sx+2.*q+sy+(a-pi*.5)*r;
        else l=2.*sx+3.*q+2.*sy+(a+pi)*r;
    }else{
        vec4 dis=abs(vec4(uv.y,size.x-uv.x,size.y-uv.y,uv.x));
        d=min(min(dis.x,dis.y),min(dis.z,dis.w));
        if(d==dis.x)l=clamp(uv.x-r,0.,sx);
        else if(d==dis.y)l=sx+q+clamp(uv.y-r,0.,sy);
        else if(d==dis.z)l=sx+2.*q+sy+clamp(size.x-r-uv.x,0.,sx);
        else l=2.*sx+3.*q+sy+clamp(size.y-r-uv.y,0.,sy);
    }
    float behind=mod(phasePos*L-l+L,L);
    // A rounded nose extends a few pixels in front of the emitting path.
    if(behind>L-4.)behind-=L;
    float tail=L*.18;
    float nearest=clamp(behind,0.,tail);
    d=length(vec2(d,behind-nearest));
    float a=pow(max(0.,1.-nearest/max(.001,tail)),1.65);
    float aa=coverage(d,3.2+a*4.)*a*.30;
    float bb=coverage(d,1.5+a*2.7)*a*.98;
    vec3 light=shineColor.rgb/max(.001,shineColor.a);
    return layer(light,bb)+layer(accentColor.rgb,aa)*(1.-bb);
}
void main(){
    vec2 p=qt_TexCoord0*(span+vec2(2.*bleedSize))-vec2(bleedSize);
    fragColor=(kind<.5?radial(p):perimeter(p))*qt_Opacity;
}
