/* Does a followed flight come over the house? Used by the plane screen (the picture) and by the hockey screen (lights, sound, the thin line). */
(function(){
const R=Math.PI/180,FT=5280;
const ang=(m,alt)=>Math.atan2(Math.max(0,alt),Math.max(1,m*FT))/R, brg=(e,n)=>(Math.atan2(e,n)/R+360)%360;
// l = last position, age = how old it is in seconds, H = the house. Where it is now, and where it will be closest if it keeps flying like this
function passOf(l,age,H,keep){
  if(!l||l.ground||!H||!(l.gs>60)||age>30)return null;
  const k=69.1*Math.cos(H.lat*R),v=l.gs*1.15078/3600,ve=v*Math.sin(l.trk*R),vn=v*Math.cos(l.trk*R),e=(l.lon-H.lon)*k+ve*age,n=(l.lat-H.lat)*69.1+vn*age;
  if(Math.hypot(e,n)>90)return null;
  const h=s=>Math.max(0,Math.min(45000,l.alt+(l.vr||0)/60*Math.max(-240,Math.min(150,age+s)))),at=s=>{const x=e+ve*s,y=n+vn*s,m=Math.hypot(x,y),a=h(s);return{s,m,b:brg(x,y),alt:a,a:ang(m,a),e:x,n:y}};
  const tc=-(e*ve+n*vn)/(v*v),c=at(tc),see=keep||Math.min(20,c.a*.7);let up=null;
  for(let s=0;s<=Math.max(0,tc)+1;s+=2){const q=at(s);if(q.a>=see){up=q;break}}
  return{tc,c,now:at(0),up:up||c,see,trk:l.trk,dirTo:(l.trk+360)%360};
}
const good=p=>p&&p.c.alt>700&&(p.c.a>=30||p.c.m<=2.5)&&p.c.a>=6;
class Watch{
  constructor(){this.cur=null;this.hit={};this.done={}}
  // list = the followed flights, age(t) = age of its last position. Gives {stage,t,p}: far, go, look, past, gone. Or null
  tick(list,H,now,age){
    const C=this.cur;
    if(C){
      if(C.end){if(now<C.end)return C;this.cur=null;return null}
      const t=list.find(q=>q.id===C.t.id);
      if(!t||t.state==='landed'||(t.last&&t.last.ground)){this.done[C.t.id]=now;this.cur=null;return null}
      let p=passOf(t.last,age(t),H);C.t=t;if(p){if(good(p))C.see=p.see;else p=passOf(t.last,age(t),H,C.see)}   // after a turn the old aim still counts
      if(!p){if(!C.lost)C.lost=now;if(now-C.lost>20)this.finish(C.stage==='look'?'past':'gone',now);return this.cur}
      C.lost=0;C.p=p;if(!C.best||p.now.m<C.best.m)C.best=p.now;
      const seen=p.now.a>=p.see;
      if(t.last.t!==C.lt){C.lt=t.last.t;C.bad=!seen&&p.tc>0&&!(p.c.a>=20||p.c.m<=4)?C.bad+1:!seen&&p.tc<=0&&C.stage!=='look'?C.bad+1:0}
      if(C.bad>=2){this.finish('gone',now);return C}
      if(C.stage==='look'&&p.tc<-3&&(!seen||p.tc<-45)){this.finish('past',now);return C}
      const lead=p.up.s;C.stage=C.stage==='look'||seen?'look':C.stage==='go'||lead<=100?'go':'far';return C}
    let best=null;
    for(const t of list){if(t.state!=='air'||!t.last||now-(this.done[t.id]||0)<720)continue;const p=passOf(t.last,age(t),H),h=this.hit[t.id]=this.hit[t.id]||{n:0,t:0};
      if(!good(p)||p.tc<8||p.tc>300){if(t.last.t!==h.t){h.t=t.last.t;h.n=0}continue}
      if(t.last.t!==h.t){h.t=t.last.t;h.n++}
      if((h.n>=2||(p.tc<100&&h.n>=1))&&(!best||p.tc<best.p.tc))best={t,p}}
    if(best){this.cur={t:best.t,p:best.p,best:best.p.now,see:best.p.see,stage:best.p.up.s<=100?'go':'far',bad:0,lt:best.t.last.t,lost:0,from:now};if(best.p.now.a>=best.p.see)this.cur.stage='look'}
    return this.cur}
  finish(st,now){const C=this.cur;C.stage=st;C.end=now+(st==='past'?14:9);this.done[C.t.id]=now}
  skip(now){if(this.cur){this.done[this.cur.t.id]=now;this.cur=null}}
}
const near=(list,H)=>{for(const t of list)if(H&&t.last&&(t.state==='air'||t.last.gs>25)&&Math.hypot((t.last.lon-H.lon)*52,(t.last.lat-H.lat)*69)<70)return true;return false};
const DIR=['north','northeast','east','southeast','south','southwest','west','northwest'],dir=b=>DIR[Math.round(((b%360)+360)%360/45)%8];
const high=a=>a>=75?'Straight up':a>=57?'Very high up':a>=38?'Halfway up':a>=27?'A third of the way up':a>=14?'A quarter of the way up':'Low, near the rooftops';
const mi=m=>m<.95?'less than a mile':Math.round(m)===1?'1 mile':Math.round(m)+' miles';
const how=p=>p.c.a>=70?'Right over your house, going '+dir(p.dirTo):'Passes '+mi(p.c.m)+' '+dir(p.c.b)+' of your house, going '+dir(p.dirTo);
// a pretend flight for the showroom: comes from the southwest, a little south of the house
const demo=(H,ms0,spd=1)=>{const off=1.1,trk=62,v=250*1.15078/3600,s0=-175;return ms=>{const s=s0+(ms-ms0)/1000*spd,d=v*s,e=d*Math.sin(trk*R)+off*Math.cos(trk*R),n=d*Math.cos(trk*R)-off*Math.sin(trk*R);return{id:'demo',on:true,q:'B6 1601',name:'Sample flight',state:'air',set:1,cs:'JBU1601',route:{num:'B61601',airline:'JetBlue'},events:[],path:[],last:{lat:H.lat+n/69.1,lon:H.lon+e/(69.1*Math.cos(H.lat*R)),alt:6500+s*4,gs:250,trk,vr:240,ground:false,t:Math.floor(ms/5000)*5}}}};
window.FLYOVER={passOf,Watch,near,dir,high,how,mi,demo};
})();
