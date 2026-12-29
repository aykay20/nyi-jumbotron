// The weather engine. One page, one WebGL canvas. Clouds are real 3D volumes drawn small and enlarged; everything else is full size.
// QL = how finely the clouds are drawn: [width, height, steps, redraw them every n-th picture]
const QL=window.QUAL||[384,225,34,1],W=1024,H=600,CW=QL[0],CH=QL[1],RW=512,RH=300;
const cv=document.getElementById('gl'),gl=cv.getContext('webgl2',{antialias:false,alpha:false,preserveDrawingBuffer:!!window.FILM});
const VS=`#version 300 es
in vec2 p;out vec2 uv;void main(){uv=p*.5+.5;gl_Position=vec4(p,0,1);}`;
const COM=`#version 300 es
precision highp float;precision highp sampler3D;in vec2 uv;out vec4 o;
uniform float dim,T,cov,dens,rain,snow,night,flash,glass,fog,wind,sunI,storm,starI,moonI,warm;uniform vec2 sunP,boltP;
uniform vec3 top_,mid_,hor_,sunC,ambT,ambB;
const float AS=1024./600.;const float PI_=.50;
vec3 dirOf(vec2 u){vec2 q=(u-.5)*vec2(AS,1.)*2.;vec3 d=normalize(vec3(q.x,q.y,1.95));float c=cos(PI_),s=sin(PI_);return vec3(d.x,d.y*c+d.z*s,d.z*c-d.y*s);}
float ss(float a,float b,float x){float d=b-a;if(abs(d)<1e-5)return step(a,x);float t=clamp((x-a)/d,0.,1.);return t*t*(3.-2.*t);}
float h1(float n){return fract(sin(n*127.1)*43758.5453);}
float h2(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
vec2 h22(vec2 p){vec3 q=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));q+=dot(q,q.yzx+33.33);return fract((q.xx+q.yz)*q.zy);}
vec3 sky(vec3 d){float e=clamp(d.y,0.,1.);vec3 c=mix(hor_,mid_,ss(0.,.34,e));c=mix(c,top_,ss(.22,.85,e));vec3 s=dirOf(sunP);float m=max(dot(d,s),0.);c+=sunC*sunI*(.10*pow(m,5.)+.22*pow(m,36.))*(1.-.55*night);return c;}
`;
const F={};
F.cloud=COM+`uniform sampler3D N;
float den(vec3 p,bool fine){float h=(p.y-1.)/1.25;if(h<0.||h>1.)return 0.;vec3 q=p+vec3(T*.035*wind,0.,T*.012);
 float b=texture(N,q*vec3(.115,.17,.115)).r*.72+texture(N,q*vec3(.29,.36,.29)+.37).r*.28;
 float big=texture(N,vec3(q.x*.031,.5,q.z*.031)).r;float g=ss(0.,.14,h)*ss(1.,mix(.35,.75,cov),h);
 float d=b*mix(.72,1.,g)*g+.16*(big-.5);d=(d-(1.-cov))/max(cov,.08);if(d<=0.)return 0.;
 if(fine){vec3 k=q+vec3(0.,-T*.006,0.);float e=texture(N,k*.62).g*.65+texture(N,k*1.45).g*.35;d-=(1.-e)*.42*(1.-clamp(d,0.,1.))*mix(1.,.6,storm);}
 return clamp(d*1.6,0.,1.);}
void main(){vec3 d=dirOf(uv),S=normalize(mix(dirOf(sunP),vec3(.25,.9,.2),1.-ss(0.,.35,sunI)));vec3 col=vec3(0.);float tr=1.;
 if(d.y>.012){float t0=1./d.y,t1=min(2.25/d.y,t0+7.5);const int ST=${QL[2]};float dt=(t1-t0)/float(ST),t=t0+dt*fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
  float m=dot(d,S),ph=.42+.42*pow(max(m,0.),5.)+.55*pow(max(m,0.),30.);vec3 hz=hor_;vec3 bd=dirOf(boltP);float bl=pow(max(dot(d,bd),0.),40.)*.85+pow(max(dot(d,bd),0.),7.)*.13;
  for(int i=0;i<ST;i++){if(tr<.025)break;vec3 p=d*t;float a=den(p,true);if(a>.004){float l=0.,s=.09;for(int j=0;j<4;j++){l+=den(p+S*s,false)*s;s*=1.9;}
    float h=(p.y-1.)/1.25,be=exp(-l*dens*5.2)*.82+exp(-l*dens*1.2)*.18,pw=1.-exp(-a*5.);
    vec3 c=sunC*sunI*be*ph*mix(.55,1.35,pw)+mix(ambB,ambT,ss(.05,.8,h)*mix(1.,.55+.9*exp(-l*dens*2.2),max(storm,rain*.6)))*mix(1.18,.66,a);
    c+=flash*vec3(.62,.70,1.25)*bl*(1.1-.5*a);
    float f=1.-exp(-max(t-1.6,0.)*.16);c=mix(c,hz,f*.82);float al=1.-exp(-a*dens*dt*9.);col+=tr*al*c;tr*=1.-al;}t+=dt;}
  float hf=ss(.03,.17,d.y);col*=hf;tr=mix(1.,tr,hf);}
 o=vec4(sqrt(clamp(col*.5,0.,1.)),tr);}`;
F.light=COM+`uniform sampler2D C,M;void main(){vec4 c=texture(C,uv);float t=texture(M,uv).r;vec2 q=(uv-sunP)*vec2(AS,1.);float r=length(q);float s=(1.-ss(.030,.06,r))*3.+exp(-r*r*34.)*1.2+exp(-r*4.5)*.22;
 float v=s*mix(.03,1.,pow(c.a,1.5))*(1.-t*.96);o=vec4(vec3(sqrt(clamp(v*.3,0.,1.))),1.);}`;
F.rays=COM+`uniform sampler2D L;void main(){vec2 st=(sunP-uv)/34.*.94;vec2 p=uv+st*h2(gl_FragCoord.xy);float a=0.,w=1.,k=0.;for(int i=0;i<34;i++){float v=texture(L,p).r;a+=v*v*w;k+=w;w*=.965;p+=st;}o=vec4(vec3(sqrt(clamp(a/k*3.,0.,1.))),1.);}`;
F.scene=COM+`uniform sampler2D C,L,R,M,B;uniform sampler3D N;uniform float cap;
vec4 cub(sampler2D s,vec2 u,vec2 r){vec2 e=.75/r;return (texture(s,u+e*vec2(.5,.87))+texture(s,u+e*vec2(-.87,.5))+texture(s,u+e*vec2(-.5,-.87))+texture(s,u+e*vec2(.87,-.5)))*.25;}
float flakes(vec2 u,float sc,float sp,float sz,float soft,float sd){u.x+=sin(T*.35+sd)*.03+T*.016*wind*(1.+sp);u.y+=T*sp;vec2 g=u*sc,i=floor(g),f=fract(g)-.5;vec2 r=h22(i+sd);float ph=r.x*6.28;vec2 q=f-(r-.5)*.62-vec2(sin(T*(.6+r.y)+ph)*.13,cos(T*.5+ph)*.05);float a=step(r.y*.999,.35+.5*snow);return a*ss(sz,sz*soft,length(q))*(.45+.55*r.x);}
float strk(vec2 u,float cx,float cy,float sp,float sd,float th){u.x+=u.y*(.045+.05*wind);float c=floor(u.x*cx);float o1=h1(c+sd);u.y+=T*sp*(.85+.3*o1)+o1*7.;vec2 g=vec2(u.x*cx,u.y*cy),i=floor(g),f=fract(g);float r=h2(i+sd);float x=abs(f.x-.2-.6*r);return step(1.-th,r)*ss(.10,.0,x)*ss(0.,.75,f.y)*ss(1.,.86,f.y);}
void main(){vec3 d=dirOf(uv);vec2 A=vec2(AS,1.);vec3 c=sky(d);
 // stars and moon
 if(starI>.01){vec2 q=uv*A*62.;vec2 i=floor(q),r=h22(i+3.);vec2 f=fract(q)-.5-(r-.5)*.8;float s=step(.86,h2(i+9.));float m=pow(h2(i+21.),3.);float tw=.75+.25*sin(T*(1.+2.*r.x)+r.y*30.);c+=starI*s*(.12+1.3*m)*tw*ss(.075+.05*m,.0,length(f))*ss(.02,.3,d.y)*mix(vec3(.75,.85,1.2),vec3(1.2,1.,.8),r.y);
  vec2 w=uv*A;float mw=texture(N,vec3(w*.55+.2,.3)).r*texture(N,vec3(w*1.3,.7)).r;float bnd=exp(-pow((w.y-.55-(w.x-.8)*.42)*3.4,2.));c+=starI*bnd*mw*vec3(.055,.065,.12);}
 vec2 q=(uv-sunP)*A;float r=length(q);
 if(moonI>.01){float md=ss(.0735,.0715,r);if(md>0.){vec2 z=q/.0725;float zz=sqrt(max(0.,1.-dot(z,z)));vec3 n=vec3(z,zz);float mt=texture(N,n*.36+.13).r*.6+texture(N,n*.9+.4).g*.4;float lt=ss(-.12,.75,dot(n,normalize(vec3(-.62,.30,.62))));vec3 mc=mix(vec3(.50,.53,.60),vec3(1.12,1.10,1.04),ss(.3,.72,mt))*lt*1.25+vec3(.012,.018,.035);c=mix(c,mc,md*moonI);}
  c+=moonI*vec3(.32,.42,.70)*(exp(-r*7.)*.30+exp(-r*2.2)*.09);}
 float dn=sunI*(1.-night);c+=dn*(mix(sunC,vec3(1.,.93,.75),.7)*(1.-ss(.028,.062,r))*2.4+sunC*(exp(-r*11.)*.75+exp(-r*4.)*.16));
 vec4 k=cub(C,uv,vec2(${CW}.,${CH}.));vec3 cl=k.rgb*k.rgb*2.;c=c*k.a+cl;
 float hzf=fog;if(hzf>.01){float n1=texture(N,vec3(uv*vec2(1.1,.8)+vec2(T*.010,0.),T*.006)).r,n2=texture(N,vec3(uv*vec2(.6,1.3)+vec2(-T*.007,.3),.5+T*.004)).r;float f=clamp(hzf*(.35+.8*n1*n2*1.6)*mix(1.15,.55,uv.y),0.,.96);c=mix(c,hor_*1.06,f);}
 // far snow and rain fall behind the number
 vec2 u=uv*A;
 if(rain>.01){float a=strk(u,95.,2.6,2.6,1.,.35+.5*rain)*.35+strk(u,64.,2.0,3.1,7.,.3+.5*rain)*.45;c+=(hor_*.75+.07+flash*.25)*a*rain*.55;c=mix(c,hor_*.92,rain*.22*(1.-uv.y));}
 if(snow>.01){float a=flakes(u,30.,.075,.085,.2,1.)*.55+flakes(u,22.,.10,.10,.25,5.)*.7+flakes(u,15.,.135,.10,.3,9.)*.85;c+=a*snow*vec3(.72,.80,.95)*.8;}
 // light shafts: the number stands in front of the sun and cuts them
 float ry=texture(R,uv).r;ry*=ry;c+=sunC*ry*sunI*.62*(1.-.35*night);
 // the number itself
 vec2 px=1./vec2(1024.,600.);float m=texture(M,uv).r;vec3 b=texture(B,uv).rgb;vec2 e=px*2.2;vec2 gr=vec2(texture(B,uv+vec2(e.x,0.)).r-texture(B,uv-vec2(e.x,0.)).r,texture(B,uv+vec2(0.,e.y)).r-texture(B,uv-vec2(0.,e.y)).r);
 vec2 toS=normalize((sunP-uv)*A+1e-4);float ds=length((sunP-uv)*A);
 float hal=b.g,wide=b.b;float lum=dot(c,vec3(.3,.55,.15));c*=1.-hal*(1.-m)*.16;float lim=.135;float kk=min(1.,(lim+.07*max(lum-lim,0.))/max(lum,.001));c*=mix(1.,kk,ss(.02,.42,wide)*.94);
 if(m>.001){float ed=clamp(length(gr)*3.2,0.,1.);float rim=clamp(dot(-gr*3.4,toS),0.,1.);vec3 li=mix(vec3(1.),normalize(sunC+.001)*1.6,.45);
  float yy=clamp((uv.y-.38)/.42,0.,1.);vec3 face=mix(vec3(.86,.90,.97),vec3(1.),yy);face=mix(face,mix(hor_,ambT,.5)*1.2+.28,.20);
  face*=mix(.94,1.05,yy)*(1.-.10*night-.04*storm);
  float near=exp(-ds*3.2)*sunI;face+=sunC*near*.30*(1.-night*.6);
  face+=li*rim*sunI*(.9*exp(-ds*1.6)+.12);
  float br=max(dot(-gr*3.4,normalize((boltP-uv)*A+1e-4)),0.);face+=flash*vec3(.7,.8,1.25)*(br*1.6+.10);
  face-=ed*.10*(1.-rim);face=mix(face,face*vec3(.74,.86,1.02),cap*.8);
  c=mix(c,face,m*(.95));}
 // snow settles on top of the number
 if(cap>.01){float n=texture(N,vec3(uv.x*5.,.2,.4)).r*.7+texture(N,vec3(uv.x*17.,.6,.1)).g*.3;float dp=cap*(3.+11.*n);float up=0.;for(int i=1;i<=7;i++){float q1=float(i)/7.;up=max(up,texture(M,uv-vec2(0.,px.y*dp*q1)).r*(1.-.12*q1));}float un=texture(M,uv+vec2(0.,px.y*(4.+3.*n))).r;float s=clamp(max(up-m,0.)+m*(1.-un),0.,1.)*ss(.2,.6,max(up,m));
  float sh=texture(M,uv-vec2(0.,px.y*dp*.25)).r;c=mix(c,mix(vec3(.98,1.,1.04),vec3(.66,.76,.92),clamp(sh*.75,0.,1.)),s*.97);}
 // near weather, in front of the number
 if(rain>.01){float a=strk(u,30.,1.15,3.9,13.,.10+.30*rain)*.5;c+=(hor_*.7+.09+flash*.3)*a*rain*.34;}
 if(snow>.01){float a=flakes(u,8.5,.19,.105,.35,13.)*.8+flakes(u,4.6,.27,.12,.12,17.)*.42+flakes(u,2.7,.36,.13,0.,23.)*.20;c=mix(c,vec3(.97,.99,1.05)*(1.-.35*night),clamp(a*snow*.8,0.,1.));}
 c+=flash*vec3(.030,.036,.075);
 o=vec4(sqrt(clamp(c*.5,0.,1.)),1.);}`;
F.bolt=COM+`uniform sampler2D S,Z,C,M;void main(){vec3 c=texture(S,uv).rgb;float no=1.-texture(M,uv).r;float b=texture(Z,uv).r*no,g=texture(Z,uv).g*(.35+.65*no);float k=mix(.25,1.,texture(C,uv).a);c=c*c*2.+flash*(b*vec3(1.7,1.8,2.2)+g*vec3(.22,.27,.75))*mix(k,1.,.55);o=vec4(sqrt(clamp(c*.5,0.,1.)),1.);}`;
F.fin=COM+`uniform sampler2D S,O;
// drops on the glass: still beads that come and go, and heavier ones that run down and leave a trail
vec3 bead(vec2 u,float sc,float sd){vec2 g=u*sc,i=floor(g),f=fract(g)-.5;vec2 r=h22(i+sd);float k=h2(i+sd+7.);float lf=fract(T*.045*(.5+k)+r.x*9.);float on=step(k,.10+.30*glass)*ss(0.,.04,lf)*ss(1.,.7,lf);if(on<.02)return vec3(0.);vec2 q=f-(r-.5)*.55;q.y*=.92;float z=(.10+.20*r.y*r.y)*on;float l=length(q+vec2(0.,.12*z)*q.y*4.);float m=ss(z,z*.72,l);return vec3(-q/max(z,.001)*m,m);}
vec3 run(vec2 u,float cx,float sd){float c=floor(u.x*cx);float r=h1(c+sd),r2=h1(c+sd+31.);if(r2>.14+.5*glass)return vec3(0.);float per=5.+7.*r;float t=T/per+r*5.;float n=floor(t),f=t-n;float jx=h1(c+n*17.+sd);float y=1.12-1.35*(f+.045*sin(f*31.+r*9.)*(1.-f));vec2 p=vec2((c+.3+.4*jx+.10*sin(u.y*17.+jx*20.)*.6)/cx,y);vec2 q=(u-p);float z=.0135+.008*r;vec2 e=q/z;e.y*=.80;float l=length(e);float m=ss(1.,.75,l);vec3 a=vec3(-e*m,m);
 float tr=step(0.,q.y)*ss(.36,0.,q.y)*ss(z*.55,z*.25,abs(q.x));vec2 b=vec2(q.x,fract(u.y*46.+jx*5.)/46.-.0108)/(z*.42*(.5+.5*h1(floor(u.y*46.+jx*5.)+c)));float bm=ss(1.,.6,length(b))*step(0.,q.y)*ss(.42,.02,q.y);a+=vec3(-b*bm,bm)*(1.-m);a.xy+=vec2(-q.x/z*.35*tr,0.)*(1.-m);return a;}
void main(){vec2 u=uv*vec2(AS,1.);vec3 c;if(glass>.02){vec3 a=bead(u,30.,1.)*.7+bead(u,14.,4.)+run(u,11.,2.)+run(u+.37,7.,8.);a.z=clamp(a.z,0.,1.);
  vec2 n=clamp(a.xy,-1.,1.);vec2 off=n*vec2(1./AS,1.)*.017;float mist=glass*1.6*(1.-a.z);c=textureLod(S,uv+off,mist*(.55+.45*ss(.9,.2,abs(uv.x-.5)*2.))*.55).rgb;c=c*c*2.;
  float hi=ss(.45,.95,dot(n,normalize(vec2(.35,.9)))*-1.)*a.z;float dk=ss(.5,1.,dot(n,normalize(vec2(.2,.95))))*a.z;c*=1.-dk*.28;c+=hi*(.07+.10*flash+hor_*.35);}
 else{c=texture(S,uv).rgb;c=c*c*2.;}
 c*=1.-.24*ss(.36,.02,uv.y)*(1.-.5*night);c*=1.-dim*.42;float v=length((uv-.5)*vec2(1.05,1.));c*=1.-mix(.42,.16,clamp(sunI*(1.-night),0.,1.))*ss(.38,.86,v);
 c=(c*(2.51*c*.72+.03))/(c*.72*(2.43*c*.72+.59)+.14)*.98;c=pow(clamp(c,0.,1.),vec3(1./2.2));
 vec4 t=texture(O,uv);c=mix(c*(1.-t.a),c*(1.-t.a),1.)+t.rgb;c+=(h2(gl_FragCoord.xy+fract(T)*61.)-.5)*.013;o=vec4(c,1.);}`;
function sh(t,s){const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(o));return o;}
const P={};for(const n in F){const p=gl.createProgram();gl.attachShader(p,sh(gl.VERTEX_SHADER,VS));gl.attachShader(p,sh(gl.FRAGMENT_SHADER,F[n]));gl.bindAttribLocation(p,0,'p');gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw new Error(n+gl.getProgramInfoLog(p));const u={};for(let i=0;i<gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);i++){const a=gl.getActiveUniform(p,i);u[a.name]=[gl.getUniformLocation(p,a.name),a.type];}P[n]={p,u};}
const q=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,q);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
function tex(w,h,mip){const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,w,h,0,gl.RGBA,gl.UNSIGNED_BYTE,null);for(const [k,v]of[[gl.TEXTURE_MIN_FILTER,mip?gl.LINEAR_MIPMAP_LINEAR:gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]])gl.texParameteri(gl.TEXTURE_2D,k,v);return t;}
function rt(w,h,mip){const t=tex(w,h,mip),f=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,f);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,t,0);return{t,f,w,h};}
const R={C:rt(CW,CH),L:rt(RW,RH),R:rt(RW,RH),S:rt(W,H,1),S2:rt(W,H,1)},TX={M:tex(W,H),B:tex(W/2,H/2),O:tex(W,H),Z:tex(W,H)};let N3;
async function noise(){const b=new Uint8Array(await (await fetch('noise.bin')).arrayBuffer());N3=gl.createTexture();gl.bindTexture(gl.TEXTURE_3D,N3);gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);gl.texImage3D(gl.TEXTURE_3D,0,gl.RG8,96,96,96,0,gl.RG,gl.UNSIGNED_BYTE,b);gl.texParameteri(gl.TEXTURE_3D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_3D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);for(const k of[gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T,gl.TEXTURE_WRAP_R])gl.texParameteri(gl.TEXTURE_3D,k,gl.REPEAT);}
function up(t,c){gl.bindTexture(gl.TEXTURE_2D,t);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,gl.RGBA,gl.UNSIGNED_BYTE,c);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);}
function pass(n,to,V,S){const g=P[n];gl.useProgram(g.p);gl.bindFramebuffer(gl.FRAMEBUFFER,to?to.f:null);gl.viewport(0,0,to?to.w:W,to?to.h:H);let i=0;for(const k in g.u){const [l,t]=g.u[k];if(t===gl.SAMPLER_2D){gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,S[k]);gl.uniform1i(l,i++);}else if(t===gl.SAMPLER_3D){gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_3D,N3);gl.uniform1i(l,i++);}else if(t===gl.FLOAT)gl.uniform1f(l,V[k]||0);else if(t===gl.FLOAT_VEC2)gl.uniform2fv(l,V[k]);else gl.uniform3fv(l,V[k]);}gl.drawArrays(gl.TRIANGLES,0,3);}
let FN=0;function render(V){if(FN++%QL[3]===0||V.flash>.01)pass('cloud',R.C,V,{});pass('light',R.L,V,{C:R.C.t,M:TX.M});pass('rays',R.R,V,{L:R.L.t});pass('scene',R.S,V,{C:R.C.t,L:R.L.t,R:R.R.t,M:TX.M,B:TX.B});let s=R.S;if(V.flash>.01){pass('bolt',R.S2,V,{S:R.S.t,Z:TX.Z,C:R.C.t,M:TX.M});s=R.S2;}if(V.glass>.02){gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,s.t);gl.generateMipmap(gl.TEXTURE_2D);}else{gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,s.t);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);}pass('fin',null,V,{S:s.t,O:TX.O});gl.bindTexture(gl.TEXTURE_2D,s.t);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);}
