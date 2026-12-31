/* A map that zooms smoothly, also on a small computer. The new view is loaded out of sight first; then both pictures grow together
   while the new one fades in. Between two zooms the map stands still. The plane, the lines and the names are drawn on top. */
(function(){
const merc=(la,lo)=>[(lo+180)/360,(1-Math.log(Math.tan(la*Math.PI/180)+1/Math.cos(la*Math.PI/180))/Math.PI)/2];
class Cam{
  constructor(parent,w,h,tiles,z,top){this.w=w;this.h=h;this.el=document.createElement('div');this.el.style.cssText=`position:absolute;left:0;top:0;width:${w}px;height:${h}px;overflow:hidden;background:#06101f;z-index:${z||1}`;parent.appendChild(this.el);
    this.M=[0,1].map(i=>{const d=document.createElement('div');d.style.cssText=`position:absolute;left:0;top:0;width:${w}px;height:${h}px;background:none;will-change:transform,opacity;visibility:hidden`;this.el.appendChild(d);
      const m=L.map(d,{zoomControl:false,attributionControl:i===0,dragging:false,touchZoom:false,doubleClickZoom:false,scrollWheelZoom:false,keyboard:false,boxZoom:false,zoomSnap:0,fadeAnimation:false,zoomAnimation:false,markerZoomAnimation:false,minZoom:2,maxZoom:18});
      m.setView([40,-74],8,{animate:false});const ls=tiles(m);return{d,m,ls}});
    this.at=this.M[0].m.attributionControl;this.at.setPrefix(false).setPosition('bottomleft');const ac=this.at.getContainer();ac.style.cssText+=';position:absolute;'+(top?'right:0;top:0':'left:0;bottom:0')+';margin:0;z-index:5;font-size:9px;white-space:nowrap';this.el.appendChild(ac);
    this.cv=document.createElement('canvas');this.cv.width=w;this.cv.height=h;this.cv.style.cssText='position:absolute;left:0;top:0;z-index:4;pointer-events:none';this.el.appendChild(this.cv);this.x=this.cv.getContext('2d');
    this.cur=0;this.v=null;this.mv=null;this.wait=null;this.moves=0}
  remove(){for(const q of this.M)q.m.remove();this.el.remove();this.dead=true}
  // the view that shows all these points, with room around them
  fit(P,pad,maxZ){const q=P.map(p=>merc(p[0],p[1])),x0=Math.min(...q.map(a=>a[0])),x1=Math.max(...q.map(a=>a[0])),y0=Math.min(...q.map(a=>a[1])),y1=Math.max(...q.map(a=>a[1])),W=this.w-pad[3]-pad[1],H=this.h-pad[0]-pad[2],s=Math.min(W/Math.max(1e-9,x1-x0),H/Math.max(1e-9,y1-y0),256*2**(maxZ||15));
    return{x:(x0+x1)/2+(pad[1]-pad[3])/2/s,y:(y0+y1)/2+(pad[2]-pad[0])/2/s,s}}
  go(v,now){if(!this.v||now){this.v=v;this.set(this.M[this.cur],v);const q=this.M[this.cur],o=this.M[1-this.cur];q.d.style.visibility='visible';q.d.style.opacity=1;q.d.style.transform='none';o.d.style.visibility='hidden';this.mv=this.wait=null;return}
    if(this.mv||this.wait)return;this.moves++;const o=this.M[1-this.cur];o.d.style.visibility='visible';o.d.style.opacity=0;o.d.style.zIndex=2;this.M[this.cur].d.style.zIndex=1;o.d.style.transform='none';this.set(o,v);this.wait={v,t:performance.now()}}
  set(q,v){const la=Math.atan(Math.sinh(Math.PI*(1-2*v.y)))*180/Math.PI;q.m.setView([la,v.x*360-180],Math.log2(v.s/256),{animate:false})}
  loading(q){let n=false;q.m.eachLayer(l=>{if(l.isLoading&&l.isLoading())n=true});return n}
  get busy(){return !!(this.mv||this.wait)}
  // where the camera is right now, in between two views too
  tick(){const t=performance.now();if(this.wait&&((t-this.wait.t>400&&!this.loading(this.M[1-this.cur]))||t-this.wait.t>6000)){const a=this.v,b=this.wait.v,k=b.s/a.s,W=this.w/2,H=this.h/2,tx=(a.x-b.x)*b.s+W*(1-k),ty=(a.y-b.y)*b.s+H*(1-k),still=Math.abs(k-1)<.02;
      this.mv={a,b,k,t,dur:2200,still,fx:still?0:tx/(1-k),fy:still?0:ty/(1-k)};this.wait=null}
    const m=this.mv;if(!m)return this.v;let u=Math.min(1,(t-m.t)/m.dur);const e=u*u*(3-2*u),o=this.M[this.cur],n=this.M[1-this.cur];
    const dx=(m.b.x-m.a.x)*m.a.s,dy=(m.b.y-m.a.y)*m.a.s;if(m.still){o.d.style.transform=`translate(${-dx*e}px,${-dy*e}px)`;n.d.style.transform=`translate(${dx*(1-e)}px,${dy*(1-e)}px)`;n.d.style.opacity=Math.min(1,e*1.6)}else{const s=1+(m.k-1)*e;for(const [q,c] of [[o,s],[n,s/m.k]]){q.d.style.transformOrigin=m.fx+'px '+m.fy+'px';q.d.style.transform='scale('+c+')'}n.d.style.opacity=Math.min(1,e*1.6)}
    if(u>=1){n.d.style.opacity=1;n.d.style.transform='none';o.d.style.visibility='hidden';o.d.style.transform='none';this.cur=1-this.cur;this.v=m.b;this.mv=null;return this.v}
    if(m.still)return{s:m.a.s,x:m.a.x+(m.b.x-m.a.x)*e,y:m.a.y+(m.b.y-m.a.y)*e};const s=1+(m.k-1)*e,S=m.a.s*s;   // same fixed point as the pictures
    return{s:S,x:m.a.x+(this.w/2-(m.fx+(this.w/2-m.fx)*s))/S,y:m.a.y+(this.h/2-(m.fy+(this.h/2-m.fy)*s))/S}}
  px(v,la,lo){const q=merc(la,lo);return[this.w/2+(q[0]-v.x)*v.s,this.h/2+(q[1]-v.y)*v.s]}
}
/* Plays a flight a few seconds late, only along positions that really came in. It never guesses ahead: with no new position, the plane waits. */
class Play{constructor(){this.c={}}
  at(t,srvNow,lag,ms){const T=(t.trail||[]);if(T.length<2){const l=t.last;return l?{lat:l.lat,lon:l.lon,trk:l.trk||0,c:l.t,wait:0}:null}
    const end=T[T.length-1][2],want=Math.min(end,srvNow-lag);let q=this.c[t.id];if(!q||want-q.c>90||q.c>end+1||q.c<T[0][2]-60)q=this.c[t.id]={c:Math.max(T[0][2],want),ms};
    const dt=Math.max(0,Math.min(1,(ms-q.ms)/1000));q.ms=ms;const gap=want-q.c;q.c=Math.min(end,q.c+dt*Math.max(0,Math.min(3,1+gap*.12)));if(q.c<T[0][2])q.c=T[0][2];
    let i=T.length-1;while(i>1&&T[i-1][2]>q.c)i--;const a=T[i-1],b=T[i],f=Math.max(0,Math.min(1,(q.c-a[2])/Math.max(.1,b[2]-a[2])));
    // a soft curve through the real points
    const p0=T[Math.max(0,i-2)],p3=T[Math.min(T.length-1,i+1)],cr=k=>{const m1=(b[k]-p0[k])/Math.max(1,b[2]-p0[2])*(b[2]-a[2]),m2=(p3[k]-a[k])/Math.max(1,p3[2]-a[2])*(b[2]-a[2]),g=f*f,h=g*f;return(2*h-3*g+1)*a[k]+(h-2*g+f)*m1+(3*g-2*h)*b[k]+(h-g)*m2};
    const d=((b[3]-a[3]+540)%360)-180;return{lat:cr(0),lon:cr(1),trk:(a[3]+d*f+360)%360,c:q.c,wait:Math.max(0,srvNow-end)}}
  // the line behind it: the older path, then the real positions up to where it is on the screen
  line(t,p){const T=t.trail||[],o=[];if(!p)return o;const t0=T.length>1?T[0][2]:1e18;for(const q of t.path||[])if((q[2]||0)<t0&&(q[2]||0)<=p.c)o.push([q[0],q[1]]);if(T.length>1){let n=0;for(const q of T)if(q[2]<p.c-.01)o.push([q[0],q[1]])}o.push([p.lat,p.lon]);return o}
}
window.CAM={Cam,Play,merc};
})();
