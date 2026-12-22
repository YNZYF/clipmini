#version 440
layout(location=0) in vec2 qt_TexCoord0;
layout(location=0) out vec4 fragColor;
layout(std140,binding=0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float phase;
    float aspect;
    vec2 pointer;
    vec4 sky;
    vec4 pool;
    vec4 bloom;
    vec4 shine;
};
void main(){
    vec2 p=(qt_TexCoord0-.5)*vec2(aspect,1.);
    vec2 d=p-pointer*vec2(aspect,1.);
    p+=d*(.18*exp(-dot(d,d)*8.));
    float t=phase;
    p+=.10*vec2(cos(p.y*4.+t),sin(p.x*3.-t));
    float a=p.y+.26*sin(p.x*2.8+t)+.09*sin(5.*p.y-2.*t);
    float b=p.x*.59-p.y+.32*cos(p.y*3.1-t);
    vec3 c=mix(sky.rgb,pool.rgb,smoothstep(-.65,.35,a));
    c=mix(c,bloom.rgb,smoothstep(-.55,.43,b));
    for(int i=0;i<3;i++){
        float h=float(i);
        float f=a*.74+.26*b+.18*sin(p.x*3.+h*.8+t)+.19*h-.16;
        float edge=exp(-abs(f)*130.);
        float glow=exp(-abs(f-.04)*17.);
        c=mix(c,sky.rgb,.18*exp(-abs(f+.05)*14.));
        c=mix(c,shine.rgb,.39*edge+.24*glow);
    }
    fragColor=vec4(c,1.)*qt_Opacity;
}
