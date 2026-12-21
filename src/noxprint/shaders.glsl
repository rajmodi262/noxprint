// Shaders of the 3D view. Each part starts with four slashes, the program name and the stage.

//// back vertex
out vec2 uv;
void main(){
    uv=vec2(gl_VertexID&1,gl_VertexID>>1)*2.;
    gl_Position=vec4(uv*2.-1.,0,1);
}

//// back fragment
in vec2 uv;
out vec4 O;
uniform float asp,T,red,hor;
uniform vec2 pan;
void main(){
    vec2 p=(uv-.5)*vec2(asp,1.)+pan;
    float y=uv.y-hor;
    vec3 c=mix(vec3(.010,.085,.120),vec3(.008,.026,.055),smoothstep(0.,.75,abs(y)));
    c+=vec3(.03,.20,.23)*exp(-9.*y*y-2.2*(p.x-.3)*(p.x-.3));
    c+=vec3(.26,.085,.025)*exp(-11.*y*y-3.*(p.x+.8)*(p.x+.8));
    c+=vec3(.42,.05,.01)*red*exp(-3.*dot(p-vec2(.35,.05),p-vec2(.35,.05)));
    O=vec4(c,1);
}

//// solid vertex
uniform mat4 VP,Mo;
uniform vec3 eye;
uniform float T;
in vec3 P,N;
in vec2 M;
out vec3 p,n,q;
out vec2 m;
void main(){
    vec4 w=Mo*vec4(P,1);
    q=P;
    p=w.xyz;
    n=mat3(Mo)*N;
    m=M;
    gl_Position=VP*w;
}

//// solid fragment
uniform vec3 eye;
uniform float T;
out vec4 O;
vec3 env(vec3 r,float b){
    vec3 c=mix(vec3(.015,.05,.08),vec3(.07,.18,.24),smoothstep(-.5,.9,r.y));
    c+=vec3(.50,.20,.08)*exp(-abs(r.y)*7.)*smoothstep(.1,-1.,r.x)*.9+vec3(.06,.32,.42)*exp(-abs(r.y)*6.)*smoothstep(-.2,1.,r.x);
    if(r.y>.03){
        vec2 u=r.xz/r.y;
        for(int i=-1;i<=1;i++){
            float d=abs(u.y-float(i)*1.15);
            c+=vec3(2.6,2.5,2.35)*smoothstep(.20+b,.16-b*.3,d)*smoothstep(3.2+b,2.8,abs(u.x))/(1.+b*5.);
        }
    }
    return c;
}
float fres(vec3 N,vec3 v){
    return pow(1.-abs(dot(N,v)),5.);
}
in vec3 p,n,q;
in vec2 m;
uniform vec3 glow,paint;
uniform float ghost,lamp,sweep,side;  // side picks which part of a model is drawn: left or right of x = sweep
void main(){
    vec3 v=normalize(eye-p),N=normalize(n);
    if(dot(N,v)<0.)N=-N;
    vec3 r=reflect(-v,N);
    float f=fres(N,v),k=floor(m.x+.01),open=1.-fract(m.x+.01);
    if(side!=0.&&(q.x-sweep)*side<0.)discard;
    if(ghost>0.&&k!=7.){
        O=vec4((vec3(.10,.42,.52)*(pow(1.-abs(dot(N,v)),2.)*.9+.04)+env(r,.1)*.05)*ghost,1);
        return;
    }
    float dif=.22+.65*max(0.,dot(N,normalize(vec3(.35,.8,.5))))+.25*max(0.,dot(N,normalize(vec3(-.6,.2,.7))));
    vec3 c;
    if(k<.5)c=paint*dif+env(r,.02)*(.09+.9*f);
    else if(k<1.5)c=vec3(.86,.89,.92)*env(r,.07)*.8+.03;
    else if(k<2.5)c=vec3(.028,.034,.042)*dif+env(r,.4)*(.07+.4*f);
    else if(k<3.5)c=vec3(.020)*dif+env(r,.6)*.03;
    else if(k<4.5)c=vec3(.004,.010,.016)+env(r,.0)*(.16+.8*f);
    else if(k<5.5)c=vec3(1.7,1.75,1.6)*lamp+env(r,.1)*.3;
    else if(k<6.5)c=vec3(1.7,.10,.05)*(.25+.75*lamp);
    else if(k<7.5)c=vec3(1.,.42,.16)*env(r,.2)*.7+vec3(1.6,.42,.08)*m.y*(.5+.2*sin(q.x*9.-T*5.));
    else if(k<8.5)c=vec3(1.,.46,.20)*(env(r,.2)*.8+dif*.75);
    else c=vec3(.30,.33,.35)*dif+env(r,.3)*.30;
    c*=mix(1.,open*open,.85);
    if(side!=0.)c+=vec3(1.6,.9,.2)*exp(-abs(q.x-sweep)*22.);
    c+=glow*(k<7.?m.y:0.);
    O=vec4(c,1);
}

//// cell vertex
uniform mat4 VP,Mo;
uniform vec3 eye;
uniform float T;
in vec3 P,N,Ce;
in vec3 M;
uniform float dead;
out vec3 p,n,m;
out float br;
vec3 rot(vec3 v,vec3 a,float t){
    return v*cos(t)+cross(a,v)*sin(t)+a*dot(a,v)*(1.-cos(t));
}
void main(){
    float k=smoothstep(M.x,M.x+.07,dead);
    br=k;
    k=1.-pow(1.-k,3.);
    vec3 rr=vec3(fract(M.y*13.7),fract(M.y*71.3),fract(M.y*157.9))*2.-1.;
    vec3 ax=normalize(rr+.001);
    float far=step(.35,fract(M.y*37.1));
    vec3 q=rot(P-Ce,ax,k*(2.+M.y*5.+T*.25*rr.x)*far*.6)*(1.-.25*k)+Ce;
    vec3 out_=normalize(vec3(rr.x*.5,Ce.yz+rr.yz*.3));
    q+=far*k*(out_*(.25+1.25*fract(M.y*91.7))+vec3(.25,.10*sin(T*.7+M.y*40.),0.));
    p=q;
    n=rot(N,ax,k*(2.+M.y*5.+T*.25*rr.x)*far*.6);
    m=M;
    gl_Position=VP*Mo*vec4(q,1);
}

//// cell fragment
uniform vec3 eye;
uniform float T;
out vec4 O;
vec3 env(vec3 r,float b){
    vec3 c=mix(vec3(.015,.05,.08),vec3(.07,.18,.24),smoothstep(-.5,.9,r.y));
    c+=vec3(.50,.20,.08)*exp(-abs(r.y)*7.)*smoothstep(.1,-1.,r.x)*.9+vec3(.06,.32,.42)*exp(-abs(r.y)*6.)*smoothstep(-.2,1.,r.x);
    if(r.y>.03){
        vec2 u=r.xz/r.y;
        for(int i=-1;i<=1;i++){
            float d=abs(u.y-float(i)*1.15);
            c+=vec3(2.6,2.5,2.35)*smoothstep(.20+b,.16-b*.3,d)*smoothstep(3.2+b,2.8,abs(u.x))/(1.+b*5.);
        }
    }
    return c;
}
float fres(vec3 N,vec3 v){
    return pow(1.-abs(dot(N,v)),5.);
}
in vec3 p,n,m;
in float br;
void main(){
    vec3 v=normalize(eye-p),N=normalize(n);
    if(dot(N,v)<0.)N=-N;
    vec3 r=reflect(-v,N);
    float edge=smoothstep(.93,1.,abs(p.x)/1.25)*(1.-br)+m.z*br;
    vec3 base=mix(vec3(.98,.40,.15),vec3(.10,.06,.05),br);
    vec3 c=base*(min(env(r,.15),1.2)*.55+vec3(.13,.11,.12))+base*edge*.5;
    c+=vec3(.05,.22,.28)*smoothstep(-1.2,1.2,p.x)*.7*(1.-br);
    float q=sin(p.x*9.+m.x*60.)*sin(p.x*23.-T*1.4+m.x*90.);
    c+=br*vec3(1.9,.35,.05)*(smoothstep(.35,1.,q)*.9+edge*.6+.10);
    O=vec4(c,1);
}

//// glass vertex
uniform mat4 VP,Mo;
uniform vec3 eye;
uniform float T;
in vec3 P,N;
in vec2 M;
out vec3 p,n;
void main(){
    vec4 w=Mo*vec4(P,1);
    p=w.xyz;
    n=mat3(Mo)*N;
    gl_Position=VP*w;
}

//// glass fragment
uniform vec3 eye;
uniform float T;
out vec4 O;
vec3 env(vec3 r,float b){
    vec3 c=mix(vec3(.015,.05,.08),vec3(.07,.18,.24),smoothstep(-.5,.9,r.y));
    c+=vec3(.50,.20,.08)*exp(-abs(r.y)*7.)*smoothstep(.1,-1.,r.x)*.9+vec3(.06,.32,.42)*exp(-abs(r.y)*6.)*smoothstep(-.2,1.,r.x);
    if(r.y>.03){
        vec2 u=r.xz/r.y;
        for(int i=-1;i<=1;i++){
            float d=abs(u.y-float(i)*1.15);
            c+=vec3(2.6,2.5,2.35)*smoothstep(.20+b,.16-b*.3,d)*smoothstep(3.2+b,2.8,abs(u.x))/(1.+b*5.);
        }
    }
    return c;
}
float fres(vec3 N,vec3 v){
    return pow(1.-abs(dot(N,v)),5.);
}
in vec3 p,n;
uniform vec3 tint;
uniform float amt,left;
void main(){
    vec3 v=normalize(eye-p),N=normalize(n);
    float f=pow(1.-abs(dot(N,v)),3.);
    vec3 r=reflect(-v,N*sign(dot(N,v)));
    O=vec4((env(r,.03)*(.05+.5*f)+tint*(f*.6+.03))*amt*smoothstep(left,left+3.5,p.x),1);
}

//// gas vertex
uniform mat4 VP,Mo;
uniform vec3 eye;
uniform float T;
in vec4 S;
uniform float leak,px,gone;
out vec3 c;
out float two,a,rot;
float rad(float x){
    return mix(.44,1.12,smoothstep(-2.,-1.35,x)*(1.-smoothstep(1.35,2.,x)));
}
void main(){
    float l=fract(S.x+T*(.050+.018*S.y));
    float x=mix(-9.,9.,l);
    float o=smoothstep(3.4,9.,x);
    float an=S.z*6.2832+x*.35+sin(T*.6+S.w*40.)*.12;
    float r=sqrt(S.y)*rad(x)*(1.+o*5.);
    vec3 p=vec3(x,cos(an)*r+o*o*2.2+o*sin(x*1.3+S.z*9.+T*.5)*.5,sin(an)*r-o*2.6);
    bool live=S.w<leak;
    float turn=-1.25+2.2*fract(S.w*17.3);
    float k=live?0.:smoothstep(turn,turn+.18,x);
    vec3 hot=mix(vec3(1.5,.26,.05),vec3(1.6,.62,.10),S.z),cool=mix(vec3(.06,.85,1.15),vec3(.45,1.15,1.3),S.y)*.95;
    c=mix(hot,cool,k)+vec3(1.,.9,.7)*k*(1.-k)*5.;
    two=1.-k;
    rot=S.z*30.+T*(S.y-.5)*3.;
    a=smoothstep(0.,.06,l)*(1.-smoothstep(.62,.95,l))*mix(1.,.85,k);
    gl_Position=VP*Mo*vec4(p,1);
    gl_PointSize=clamp(px*mix(.115,.075,k)*(.7+.6*S.y)/gl_Position.w,1.5,90.);
}

//// gas fragment
uniform vec3 eye;
uniform float T;
out vec4 O;
vec3 env(vec3 r,float b){
    vec3 c=mix(vec3(.015,.05,.08),vec3(.07,.18,.24),smoothstep(-.5,.9,r.y));
    c+=vec3(.50,.20,.08)*exp(-abs(r.y)*7.)*smoothstep(.1,-1.,r.x)*.9+vec3(.06,.32,.42)*exp(-abs(r.y)*6.)*smoothstep(-.2,1.,r.x);
    if(r.y>.03){
        vec2 u=r.xz/r.y;
        for(int i=-1;i<=1;i++){
            float d=abs(u.y-float(i)*1.15);
            c+=vec3(2.6,2.5,2.35)*smoothstep(.20+b,.16-b*.3,d)*smoothstep(3.2+b,2.8,abs(u.x))/(1.+b*5.);
        }
    }
    return c;
}
float fres(vec3 N,vec3 v){
    return pow(1.-abs(dot(N,v)),5.);
}
in vec3 c;
in float two,a,rot;
void main(){
    vec2 q=gl_PointCoord*2.-1.;
    q=mat2(cos(rot),sin(rot),-sin(rot),cos(rot))*q;
    float d=min(length(q-vec2(.30*two,0))/mix(.62,.60,two),length(q+vec2(.36*two,0))/mix(.62,.46,two));
    if(d>1.)discard;
    float s=sqrt(1.-d*d);
    O=vec4(c*(.35+.85*s*s)+vec3(.6)*pow(s,14.)*.6,a*smoothstep(1.,.8,d));
}

//// print vertex
uniform mat4 VP,Mo;
uniform vec3 eye;
uniform float T;
in vec3 P;
in vec2 D;
in vec4 M;
in float Y;
uniform float now,un,end;
out vec4 m;
out vec3 p;
out float fresh;
void main(){
    m=M;
    float w=mix(.009,M.y,step(M.x,now));
    vec3 q=P+vec3(D*w*M.z,0);
    float k=smoothstep(0.,1.,clamp(un*1.8-.8*M.x/end,0.,1.));
    vec3 l=vec3(mix(-9.,9.,M.x/end),Y+.02,M.z*w*.8);
    vec4 a=Mo*vec4(q,1);
    p=mix(a.xyz,l,k);
    p.y+=sin(k*3.14159)*1.6;
    fresh=exp(-(now-M.x)*9.)*step(M.x,now);
    gl_Position=VP*vec4(p,1);
}

//// print fragment
uniform vec3 eye;
uniform float T;
out vec4 O;
vec3 env(vec3 r,float b){
    vec3 c=mix(vec3(.015,.05,.08),vec3(.07,.18,.24),smoothstep(-.5,.9,r.y));
    c+=vec3(.50,.20,.08)*exp(-abs(r.y)*7.)*smoothstep(.1,-1.,r.x)*.9+vec3(.06,.32,.42)*exp(-abs(r.y)*6.)*smoothstep(-.2,1.,r.x);
    if(r.y>.03){
        vec2 u=r.xz/r.y;
        for(int i=-1;i<=1;i++){
            float d=abs(u.y-float(i)*1.15);
            c+=vec3(2.6,2.5,2.35)*smoothstep(.20+b,.16-b*.3,d)*smoothstep(3.2+b,2.8,abs(u.x))/(1.+b*5.);
        }
    }
    return c;
}
float fres(vec3 N,vec3 v){
    return pow(1.-abs(dot(N,v)),5.);
}
in vec4 m;
in vec3 p;
in float fresh;
uniform float now,striped,show,lit0;
void main(){
    if(m.x>now){
        O=vec4(vec3(.035,.12,.145),1);
        return;
    }
    if(m.y<.011){
        O=vec4(vec3(.07,.22,.26),1);
        return;
    }
    float u=m.z,bad=m.w>.5&&show>.5?1.:0.;
    float h=sqrt(max(0.,1.-u*u));
    vec3 N=normalize(vec3(u*.75,u*.45,h+.15)),v=normalize(eye-p);
    float lit=.30+.75*max(0.,dot(N,normalize(vec3(-.35,.8,.6))))+.9*pow(max(0.,dot(reflect(-normalize(vec3(-.3,.75,.6)),N),v)),24.);
    vec3 c=mix(vec3(.70,1.20,1.30),vec3(1.35,.22,.06),bad)*lit*1.4*lit0;
    if(bad>.5){
        c+=vec3(.5,.09,.01);
        if(striped>.5&&fract((p.x+p.y)*5.5)<.42)c*=.16;
    }
    c+=mix(vec3(.5,1.3,1.5),vec3(2.2,.7,.2),bad)*fresh*.9;
    O=vec4(c,1);
}

//// wire vertex
uniform mat4 VP,Mo;
uniform vec3 eye;
uniform float T;
in vec4 P;
out float k;
void main(){
    k=P.w;
    gl_Position=VP*Mo*vec4(P.xyz,1);
}

//// wire fragment
uniform vec3 eye;
uniform float T;
out vec4 O;
vec3 env(vec3 r,float b){
    vec3 c=mix(vec3(.015,.05,.08),vec3(.07,.18,.24),smoothstep(-.5,.9,r.y));
    c+=vec3(.50,.20,.08)*exp(-abs(r.y)*7.)*smoothstep(.1,-1.,r.x)*.9+vec3(.06,.32,.42)*exp(-abs(r.y)*6.)*smoothstep(-.2,1.,r.x);
    if(r.y>.03){
        vec2 u=r.xz/r.y;
        for(int i=-1;i<=1;i++){
            float d=abs(u.y-float(i)*1.15);
            c+=vec3(2.6,2.5,2.35)*smoothstep(.20+b,.16-b*.3,d)*smoothstep(3.2+b,2.8,abs(u.x))/(1.+b*5.);
        }
    }
    return c;
}
float fres(vec3 N,vec3 v){
    return pow(1.-abs(dot(N,v)),5.);
}
in float k;
uniform vec3 col;
void main(){
    O=vec4(col*(.35+2.*pow(.5+.5*sin(k*26.-T*7.),8.)),1);
}

//// hill vertex
uniform mat4 VP,Mo;
uniform vec3 eye;
uniform float T;
in vec3 P;
in vec4 M;
uniform float now,rise;
out vec3 p;
out vec4 m;
void main(){
    m=M;
    p=P;
    float k=rise*smoothstep(now+.02,now-.10,M.x);
    p.y*=mix(.05,1.,k);
    gl_Position=VP*vec4(p,1);
}

//// hill fragment
uniform vec3 eye;
uniform float T;
out vec4 O;
vec3 env(vec3 r,float b){
    vec3 c=mix(vec3(.015,.05,.08),vec3(.07,.18,.24),smoothstep(-.5,.9,r.y));
    c+=vec3(.50,.20,.08)*exp(-abs(r.y)*7.)*smoothstep(.1,-1.,r.x)*.9+vec3(.06,.32,.42)*exp(-abs(r.y)*6.)*smoothstep(-.2,1.,r.x);
    if(r.y>.03){
        vec2 u=r.xz/r.y;
        for(int i=-1;i<=1;i++){
            float d=abs(u.y-float(i)*1.15);
            c+=vec3(2.6,2.5,2.35)*smoothstep(.20+b,.16-b*.3,d)*smoothstep(3.2+b,2.8,abs(u.x))/(1.+b*5.);
        }
    }
    return c;
}
float fres(vec3 N,vec3 v){
    return pow(1.-abs(dot(N,v)),5.);
}
in vec3 p;
in vec4 m;
uniform float now,show,striped;
void main(){
    vec3 N=normalize(cross(dFdx(p),dFdy(p)));
    vec3 v=normalize(eye-p);
    if(dot(N,v)<0.)N=-N;
    bool past=m.x<=now;
    float bad=m.y>.5&&show>.5&&past?1.:0.;
    float l=.12+.9*max(0.,dot(N,normalize(vec3(-.4,.7,.6))));
    vec3 low=mix(vec3(.015,.10,.14),vec3(.16,.02,.02),bad),hi=mix(vec3(.55,.95,1.05),vec3(1.5,.34,.06),bad);
    float h=clamp(p.y/2.2,0.,1.);
    vec3 c=mix(low,hi,pow(h,.8))*l*(past?1.5:.35);
    float w=fwidth(p.y*5.);
    float line=1.-smoothstep(w,w*2.2,abs(fract(p.y*5.-.5)-.5));
    c+=mix(vec3(.10,.42,.50),vec3(1.3,.26,.05),bad)*line*(past?.45:.12);
    if(bad>.5){
        c+=vec3(.7,.10,.01)*h*.6;
        if(striped>.5&&fract((p.x*.8+p.y)*4.)<.4)c*=.22;
    }
    c+=env(reflect(-v,N),.3)*.06;
    O=vec4(c,1);
}

//// flat vertex
uniform mat4 VP,Mo;
uniform vec3 eye;
uniform float T;
in vec3 P;
in vec2 Q;
out vec2 q;
out vec3 p;
void main(){
    q=Q;
    vec4 w=Mo*vec4(P,1);
    p=w.xyz;
    gl_Position=VP*w;
}

//// flat fragment
uniform vec3 eye;
uniform float T;
out vec4 O;
vec3 env(vec3 r,float b){
    vec3 c=mix(vec3(.015,.05,.08),vec3(.07,.18,.24),smoothstep(-.5,.9,r.y));
    c+=vec3(.50,.20,.08)*exp(-abs(r.y)*7.)*smoothstep(.1,-1.,r.x)*.9+vec3(.06,.32,.42)*exp(-abs(r.y)*6.)*smoothstep(-.2,1.,r.x);
    if(r.y>.03){
        vec2 u=r.xz/r.y;
        for(int i=-1;i<=1;i++){
            float d=abs(u.y-float(i)*1.15);
            c+=vec3(2.6,2.5,2.35)*smoothstep(.20+b,.16-b*.3,d)*smoothstep(3.2+b,2.8,abs(u.x))/(1.+b*5.);
        }
    }
    return c;
}
float fres(vec3 N,vec3 v){
    return pow(1.-abs(dot(N,v)),5.);
}
in vec2 q;
in vec3 p;
uniform sampler2D tx;
uniform float mode,a;
uniform vec3 col;
void main(){
    if(mode<.5){
        float r=length(p.xz-eye.xz*.35);
        vec2 f=abs(fract(p.xz*.5-.5)-.5)/fwidth(p.xz*.5);
        float gl=1.-min(min(f.x,f.y),1.);
        vec3 v=normalize(eye-p);
        O=vec4(vec3(.008,.030,.044)+vec3(.02,.10,.13)*gl*exp(-r*.09),mix(.93,.62,pow(1.-abs(v.y),3.))*exp(-max(0.,length(p.xz-eye.xz)-14.)*.05));
    }
    else if(mode<1.5){
        float e=max(abs(q.x-.5),abs(q.y-.5));
        vec3 v=normalize(eye-p);
        vec3 c=vec3(.016,.040,.055)+env(reflect(-v,normalize(cross(dFdx(p),dFdy(p)))),.2)*.12;
        vec4 t=texture(tx,q);
        c=mix(c,vec3(1.5,.82,.18)*(1.+.25*sin(T*3.)),t.a);
        c+=vec3(1.5,.75,.15)*smoothstep(.475,.49,e);
        O=vec4(c,1);
    }
    else if(mode<2.5){
        vec4 t=texture(tx,q);
        vec3 v=normalize(eye-p);
        vec3 N=normalize(cross(dFdx(p),dFdy(p)));
        float s=dot(reflect(-v,N),vec3(.6,.6,.5))*3.+q.x*2.+q.y*1.4;
        vec3 holo=.5+.5*cos(6.283*(s+vec3(0.,.33,.67)));
        O=vec4(t.rgb*1.35+holo*.035+env(reflect(-v,N),.05)*.05,1);
    }
    else{
        float e=min(min(q.x,1.-q.x)*22.,min(q.y,1.-q.y)*1.);
        O=vec4(col,a*(.35+.65*(1.-smoothstep(0.,.06,e))));
    }
}

//// tile vertex
uniform mat4 VP,Mo;
uniform vec3 eye;
uniform float T;
in vec3 P;
in vec4 S;
uniform float go,born;
out vec2 q;
out float k,id;
void main(){
    id=S.z;
    q=P.xy+.5;
    float d=clamp(go*1.7-S.z*.7,0.,1.);
    k=d*d*(3.-2.*d);
    vec3 a=vec3(1.3+S.x*2.5,3.0+S.y*3.4,3.2+sin(S.x*5.+T*2.)*.07),b=vec3(-5.0+S.w,5.0,2.2),c=vec3(-4.3,.1*S.w,.1);
    a.y+=(1.-born)*6.;
    float n=1.-k;
    vec3 ce=n*n*a+2.*n*k*b+k*k*c;
    float t=k*(6.+S.w*8.);
    vec3 l=vec3(P.xy*vec2(.235,.17)*(1.-.55*k),0);
    l=vec3(l.x*cos(t),l.y,l.x*sin(t));
    l=vec3(l.x,l.y*cos(t*.7)-l.z*sin(t*.7),l.y*sin(t*.7)+l.z*cos(t*.7));
    gl_Position=VP*Mo*vec4(ce+l,1);
    if(k>.995)gl_Position=vec4(2,2,2,1);
}

//// tile fragment
uniform vec3 eye;
uniform float T;
out vec4 O;
vec3 env(vec3 r,float b){
    vec3 c=mix(vec3(.015,.05,.08),vec3(.07,.18,.24),smoothstep(-.5,.9,r.y));
    c+=vec3(.50,.20,.08)*exp(-abs(r.y)*7.)*smoothstep(.1,-1.,r.x)*.9+vec3(.06,.32,.42)*exp(-abs(r.y)*6.)*smoothstep(-.2,1.,r.x);
    if(r.y>.03){
        vec2 u=r.xz/r.y;
        for(int i=-1;i<=1;i++){
            float d=abs(u.y-float(i)*1.15);
            c+=vec3(2.6,2.5,2.35)*smoothstep(.20+b,.16-b*.3,d)*smoothstep(3.2+b,2.8,abs(u.x))/(1.+b*5.);
        }
    }
    return c;
}
float fres(vec3 N,vec3 v){
    return pow(1.-abs(dot(N,v)),5.);
}
in vec2 q;
in float k,id;
void main(){
    float ink=step(.3,q.y)*step(q.y,.68)*step(.12,q.x)*step(q.x,.12+.7*fract(id*91.7+.2));
    vec3 c=mix(vec3(.85,.92,.94),vec3(.06,.20,.26),ink);
    O=vec4(mix(c,vec3(1.7,.50,.10),smoothstep(.15,.8,k)),1);
}

//// blur vertex
out vec2 uv;
void main(){
    uv=vec2(gl_VertexID&1,gl_VertexID>>1)*2.;
    gl_Position=vec4(uv*2.-1.,0,1);
}

//// blur fragment
in vec2 uv;
out vec4 O;
uniform sampler2D tx;
uniform vec2 d;
uniform float cut;
void main(){
    vec3 c=vec3(0);
    float w[5]=float[](.227,.195,.122,.054,.016);
    for(int i=-4;i<=4;i++){
        vec3 s=min(texture(tx,uv+d*float(i)).rgb,vec3(6));
        c+=max(s-cut,0.)*w[abs(i)];
    }
    O=vec4(c,1);
}

//// end vertex
out vec2 uv;
void main(){
    uv=vec2(gl_VertexID&1,gl_VertexID>>1)*2.;
    gl_Position=vec4(uv*2.-1.,0,1);
}

//// end fragment
in vec2 uv;
out vec4 O;
uniform sampler2D tx,b1,b2;
uniform float T,white,dark;
void main(){
    vec2 q=uv-.5;
    vec3 c;
    vec2 s=q*dot(q,q)*.004;
    c.r=texture(tx,uv+s).r;
    c.g=texture(tx,uv).g;
    c.b=texture(tx,uv-s).b;
    c+=texture(b1,uv).rgb*.7+texture(b2,uv).rgb*.8;
    c+=vec3(2.6,1.1,.3)*white;
    c=c*(1.+c*.12)/(1.+c*.75);
    c=pow(max(c,0.),vec3(.80));
    c*=(1.-dot(q,q)*.6)*(1.-dark);
    c+=(fract(sin(dot(gl_FragCoord.xy,vec2(12.9,78.2)))*43758.5)-.5)/160.;
    O=vec4(c,1);
}
