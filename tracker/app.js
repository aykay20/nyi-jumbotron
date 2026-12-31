// Kanner Kreations flight tracker. Shown by the jumbotron whenever there is no Islanders game.
// Live planes: adsb.fi (personal, non-commercial use). Plane and route facts and photos: adsbdb.com and airport-data.com.
// Airline logos: Soaring Symbols (logos belong to the airlines). Satellite map: EOxCloudless 2025 by EOX IT Services GmbH.
// The house location is never stored in this program: it is saved on the Pi itself when you set it in Settings.
(function(){
'use strict';
const $=id=>document.getElementById(id);
const scr=$('scr'),view=$('view'),rc=$('rc');
const QS=new URLSearchParams(location.search);
const TESTING=QS.has('test');               // used by the automatic checks only
const KIOSK=window.parent!==window;          // inside the jumbotron
const nowMs=()=>TESTING&&window.__now?window.__now:Date.now();

/* ---------- settings, saved on this Pi ---------- */
const DEF={mode:'table',style:'broadcast',skin:'broadcast',dur:7000,units:'everyday',icao:false,clock24:false,
 rings:true,rwy:true,trails:true,vec:false,altcol:false,blocks:false,airports:true,tags:true,
 filter:'all',heavy:false,hidePvt:false,ground:false,sweep:4.8,glow:'normal',
 alRare:true,alEmerg:true,iss:true,alLook:true,chime:true,led:'red',radius:15,dim:true,
 cam:true,camMi:0.5,camAlt:5000,team:true,teamAl:true,watch:window.FT_DEMO_WATCH||[],watchAl:true};
function load(k,d){try{const v=JSON.parse(localStorage.getItem(k));return v==null?d:v}catch(e){return d}}
function save(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}
const S=Object.assign({},DEF,load('ft.cfg',{}));
const saveCfg=()=>save('ft.cfg',Object.assign({},S,alertBack?{mode:alertBack}:{}));
let HOME=load('ft.home',null);                // {lat,lon} once set on the Pi
const JFK={lat:40.6413,lon:-73.7781};
const home=()=>HOME||JFK;

/* ---------- reference data ---------- */
let AIRLINES=[],AL_ICAO={},AIRPORTS=[],AIRPORTS2=[];
const RWY=[ // JFK runway ends (OurAirports, public domain): name, lat, lon, landing heading (true)
 ['04L',40.622002,-73.785599,31],['22R',40.650509,-73.763322,211],['04R',40.6254,-73.7703,30.6],['22L',40.6452,-73.7549,210.6],
 ['13L',40.657799,-73.790199,121],['31R',40.6437,-73.7593,301],['13R',40.648399,-73.816704,121],['31L',40.627899,-73.771599,301]];
const RWY_PAIRS=[['04L','22R'],['04R','22L'],['13L','31R'],['13R','31L']];
const TYPES={A318:'Airbus A318',A319:'Airbus A319',A320:'Airbus A320',A321:'Airbus A321',A19N:'Airbus A319neo',A20N:'Airbus A320neo',A21N:'Airbus A321neo',
 A332:'Airbus A330-200',A333:'Airbus A330-300',A338:'Airbus A330-800neo',A339:'Airbus A330-900neo',A343:'Airbus A340-300',A346:'Airbus A340-600',A359:'Airbus A350-900',A35K:'Airbus A350-1000',A388:'Airbus A380',
 BCS1:'Airbus A220-100',BCS3:'Airbus A220-300',B712:'Boeing 717',B737:'Boeing 737-700',B738:'Boeing 737-800',B739:'Boeing 737-900',B37M:'Boeing 737 MAX 7',B38M:'Boeing 737 MAX 8',B39M:'Boeing 737 MAX 9',B3XM:'Boeing 737 MAX 10',
 B744:'Boeing 747-400',B748:'Boeing 747-8',B752:'Boeing 757-200',B753:'Boeing 757-300',B762:'Boeing 767-200',B763:'Boeing 767-300',B764:'Boeing 767-400',B772:'Boeing 777-200',B77L:'Boeing 777-200LR',B77W:'Boeing 777-300ER',B778:'Boeing 777-8',B779:'Boeing 777-9',
 B788:'Boeing 787-8',B789:'Boeing 787-9',B78X:'Boeing 787-10',MD11:'McDonnell Douglas MD-11',E170:'Embraer 170',E75L:'Embraer 175',E75S:'Embraer 175',E190:'Embraer 190',E195:'Embraer 195',E290:'Embraer E190-E2',E295:'Embraer E195-E2',
 CRJ2:'Bombardier CRJ200',CRJ7:'Bombardier CRJ700',CRJ9:'Bombardier CRJ900',DH8D:'De Havilland Dash 8-400',AT76:'ATR 72-600',C17:'Boeing C-17 Globemaster III',C5M:'Lockheed C-5M Super Galaxy',C130:'Lockheed C-130 Hercules',C30J:'Lockheed C-130J Super Hercules',
 A124:'Antonov An-124',A225:'Antonov An-225',K35R:'Boeing KC-135 Stratotanker',KC46:'Boeing KC-46 Pegasus',B52:'Boeing B-52',E3TF:'Boeing E-3 Sentry',P8:'Boeing P-8 Poseidon',H60:'Sikorsky Black Hawk',GLF5:'Gulfstream G550',GLF6:'Gulfstream G650',GLEX:'Bombardier Global Express',
 CL35:'Bombardier Challenger 350',C68A:'Cessna Citation Latitude',C56X:'Cessna Citation Excel',E55P:'Embraer Phenom 300',PC12:'Pilatus PC-12',C172:'Cessna 172',SR22:'Cirrus SR22',PA28:'Piper Cherokee',R44:'Robinson R44 helicopter',EC35:'Airbus H135 helicopter',S76:'Sikorsky S-76 helicopter',BLCF:'Boeing 747 Dreamlifter',BELF:'Airbus BelugaXL',A3ST:'Airbus Beluga',CONC:'Concorde',DC3:'Douglas DC-3'};
const HEAVY=/^(A3[3-5].|A34.|A388|B74.|B76.|B77.|B78.|MD11|C17|C5M?|A124|A225|IL76|BLCF|BELF|A3ST|K35R|KC46|B52|E3TF|E3CF|E6|E4)$/;
const RARE=/^(A388|B74[1-8SR]|BLCF|A124|A225|C5M?|C17|B52|B1|B2|CONC|BELF|A3ST|A400|AN22|E3TF|E3CF|E6|E4|U2|DC3|DC6|B17|B29|P51|SPIT|C130|C30J|VC25|F35|F16|F18|F15|A10)$/;

/* ---------- helpers ---------- */
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const R=Math.PI/180;
function miles(a,b){const dl=(b.lat-a.lat)*R,dn=(b.lon-a.lon)*R,x=Math.sin(dl/2)**2+Math.cos(a.lat*R)*Math.cos(b.lat*R)*Math.sin(dn/2)**2;return 3958.8*2*Math.asin(Math.min(1,Math.sqrt(x)))}
function bearing(a,b){const y=Math.sin((b.lon-a.lon)*R)*Math.cos(b.lat*R),x=Math.cos(a.lat*R)*Math.sin(b.lat*R)-Math.sin(a.lat*R)*Math.cos(b.lat*R)*Math.cos((b.lon-a.lon)*R);return(Math.atan2(y,x)/R+360)%360}
function travel(p,deg,mi){const d=mi/3958.8,b=deg*R,l1=p.lat*R,n1=p.lon*R,l2=Math.asin(Math.sin(l1)*Math.cos(d)+Math.cos(l1)*Math.sin(d)*Math.cos(b));return{lat:l2/R,lon:((n1+Math.atan2(Math.sin(b)*Math.sin(d)*Math.cos(l1),Math.cos(d)-Math.sin(l1)*Math.sin(l2)))/R+540)%360-180}}
const DIRS=['North','Northeast','East','Southeast','South','Southwest','West','Northwest'];
const dir=h=>DIRS[Math.round(((h%360)+360)%360/45)%8];
const n=x=>Math.round(x).toLocaleString('en-US');
const vtxt=v=>v>250?'Climbing':v<-250?'Descending':'Level';
const U={
 alt:a=>S.units==='metric'?n(a*.3048)+' m':n(a)+' ft',
 spd:k=>S.units==='pilot'?n(k)+' kts':S.units==='metric'?n(k*1.852)+' km/h':n(k*1.15078)+' mph',
 dist:d=>S.units==='pilot'?(d*.869).toFixed(1)+' nm':S.units==='metric'?(d*1.609).toFixed(1)+' km':d.toFixed(1)+' mi',
 vr:v=>S.units==='metric'?(Math.abs(v)*.00508).toFixed(1)+' m/s':n(Math.abs(v))+' ft/min'};
const altColor=a=>a<3000?'#ff5a3d':a<10000?'#ffc53d':a<20000?'#5be37d':'#5ec8ff';
const PLANE='<path d="M12 2c.8 0 1.2.8 1.2 1.6V9l8.3 4.6v2l-8.3-2.4v4.6l2.6 1.9V21L12 20.1 8.2 21v-1.3l2.6-1.9v-4.6l-8.3 2.4v-2L10.8 9V3.6C10.8 2.8 11.2 2 12 2z" fill="currentColor"/>';
const arrowSvg=(h,c,s=34)=>`<svg width="${s}" height="${s}" viewBox="0 0 24 24" aria-hidden="true" style="transform:rotate(${Math.round(h)}deg);color:${c}">${PLANE}</svg>`;
function clock(){const d=new Date(nowMs());return S.clock24?d.toTimeString().slice(0,5):d.toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'})}
function hhmm(ms){const d=new Date(ms);return S.clock24?d.toTimeString().slice(0,5):d.toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'})}
const isNight=()=>{const h=new Date(nowMs()).getHours();return h>=23||h<7};
const ap=a=>a?(S.icao?(a.icao_code||a.iata_code):(a.iata_code||a.icao_code))||'':'';

/* ---------- live planes ---------- */
const PL=new Map();          // hex -> plane
const INFO=load('ft.info',{}); // hex -> {t, cs, aircraft}  (aircraft facts only; routes stay in memory)
const ROUTE={};              // callsign -> {t, flightroute}
let lastOK=0,fails=0,lastArea=null;
function pos(p){ // where the plane is now, moved forward from its last report
  if(p.ground||!p.gs)return{lat:p.lat,lon:p.lon};
  const dt=Math.min(p.test?600:30,Math.max(0,(nowMs()-p.at)/1000));
  return travel(p,p.trk,p.gs*1.15078*dt/3600);
}
// planes report height as if the air pressure were always 1013 hPa. Below 18,000 ft that can be hundreds of feet off, so use the pressure the pilots nearby have dialed in
let QNH=0,qnhAt=0,qnhNow=0;
function pressNow(L){const h=home(),q=(L||[]).filter(a=>+a.nav_qnh>950&&+a.nav_qnh<1055&&Math.abs(a.nav_qnh-1013.2)>.45),v=q.map(a=>+a.nav_qnh).sort((x,y)=>x-y);qnhNow=v.length>=3?v[v.length>>1]:0;
  const near=q.filter(a=>Math.abs(a.lat-h.lat)<1&&Math.abs(a.lon-h.lon)<1.3).map(a=>+a.nav_qnh).sort((x,y)=>x-y);if(near.length>=3){QNH=near[near.length>>1];qnhAt=nowMs()}else if(nowMs()-qnhAt>18e5)QNH=0}
function realAlt(f,a){const h=home(),q=(QNH&&Math.abs(a.lat-h.lat)<1&&Math.abs(a.lon-h.lon)<1.3)?QNH:qnhNow;return q&&f<18000?Math.max(0,Math.round(f+(q-1013.25)*27.3*Math.min(1,(18000-f)/2000))):f}
function ingest(j,area,only){
  const list=(j&&(j.ac||j.aircraft))||[],t=nowMs(),seenNow=new Set();pressNow(list);
  for(const a of list){
    if(a.lat==null||a.lon==null)continue;
    if(typeof a.seen_pos==='number'&&a.seen_pos>60)continue;
    const hex=String(a.hex||'').toLowerCase().replace(/^~/,'');if(!hex)continue;
    let p=PL.get(hex);if(!p){p={hex,trail:[],first:t};PL.set(hex,p)}
    seenNow.add(hex);
    p.tisb=String(a.hex||'').startsWith('~');
    p.cs=String(a.flight||'').trim().toUpperCase();
    p.ground=a.alt_baro==='ground';
    p.alt=p.ground?0:(typeof a.alt_baro==='number'?realAlt(a.alt_baro,a):(typeof a.alt_geom==='number'?a.alt_geom:0));
    p.gs=+a.gs||0;
    p.trk=+(a.track!=null?a.track:a.true_heading!=null?a.true_heading:a.mag_heading!=null?a.mag_heading:p.trk||0);
    p.vr=+(a.baro_rate!=null?a.baro_rate:a.geom_rate!=null?a.geom_rate:0);
    p.sq=String(a.squawk||'');p.t=String(a.t||'').toUpperCase();p.r=String(a.r||'');p.desc=a.desc||'';
    p.mil=!!((+a.dbFlags||0)&1);p.interesting=!!((+a.dbFlags||0)&2);p.cat=a.category||'';
    p.emerg=(a.emergency&&a.emergency!=='none')?a.emergency:'';
    const at=t-((+a.seen_pos||0)*1000);
    if(p.lat!=null&&(Math.abs(p.lat-a.lat)>1e-4||Math.abs(p.lon-a.lon)>1e-4)){p.trail.push([p.lat,p.lon]);if(p.trail.length>12)p.trail.shift()}
    p.lat=+a.lat;p.lon=+a.lon;p.at=at;p.seen=t;
  }
  if(only)return;
  for(const [hex,p] of PL){
    if(p.test||(p.pin&&t-p.seen<180000))continue; // team plane and watch list planes stay even when far away
    const inArea=area&&miles(area,p)<=area.mi;
    if(t-p.seen>(inArea?45000:20000)&&!seenNow.has(hex))PL.delete(hex);
  }
}
async function poll(){
  let area;
  if(S.mode==='map'&&MAP&&!picking){const cc=MAP.getCenter(),c={lat:cc.lat,lon:((cc.lng+540)%360)-180},b=MAP.getBounds();const r=Math.max(miles(c,{lat:b.getNorth(),lon:b.getEast()}),5);area={lat:c.lat,lon:c.lon,mi:Math.min(r||400,250*1.15078)}}
  else if(CARDH&&PL.get(CARDH.hex)){const p=PL.get(CARDH.hex);area={lat:p.lat,lon:p.lon,mi:30}}
  else area={lat:home().lat,lon:home().lon,mi:46};
  lastArea=area;
  const nm=Math.max(5,Math.min(250,Math.ceil(area.mi/1.15078)));
  try{
    const r=await fetch(`/air/near?lat=${area.lat.toFixed(2)}&lon=${area.lon.toFixed(2)}&dist=${nm}`,{cache:'no-store'});
    if(!r.ok)throw new Error(r.status);
    ingest(await r.json(),area);lastOK=nowMs();fails=0;
  }catch(e){fails++}
  afterData();
  clearTimeout(poll.t);poll.t=setTimeout(poll,FOL&&FOL.on?20000:nm>120?10000:5000);
}

/* ---------- plane facts lookups (adsbdb), one at a time ---------- */
const queue=[],queued=new Set(),FAIL={};let busy=false;
function want(p,urgent){
  if(!p||p.test||p.tisb)return;
  const i=INFO[p.hex],r=p.cs&&ROUTE[p.cs];
  const fresh=i&&nowMs()-i.t<7*864e5&&(!p.cs||(r&&nowMs()-r.t<6*36e5));
  if(fresh||queued.has(p.hex)||nowMs()-(FAIL[p.hex]||0)<10*60e3)return; // a lookup that failed waits 10 minutes
  queued.add(p.hex);urgent?queue.unshift(p.hex):queue.push(p.hex);pump();
}
async function pump(){
  if(busy||!queue.length)return;busy=true;
  const hex=queue.shift();queued.delete(hex);const p=PL.get(hex);
  try{
    if(p){const r=await fetch(`/air/info?hex=${hex}&cs=${encodeURIComponent(p.cs||'')}`);
      if(r.ok){const j=await r.json();INFO[hex]={t:nowMs(),aircraft:j.aircraft||null,ps:j.ps||null};if(p.cs)ROUTE[p.cs]={t:nowMs(),flightroute:j.flightroute||null};trimInfo();save('ft.info',INFO);afterInfo(p)}else FAIL[hex]=nowMs()}
  }catch(e){FAIL[hex]=nowMs()}
  setTimeout(()=>{busy=false;pump()},1100);
}
function trimInfo(){const k=Object.keys(INFO);if(k.length>1500)k.sort((a,b)=>INFO[a].t-INFO[b].t).slice(0,300).forEach(x=>delete INFO[x])}

/* ---------- facts for one plane, in plain words ---------- */
const REGIONAL={ENY:['AAL','American Eagle'],JIA:['AAL','American Eagle'],PDT:['AAL','American Eagle'],EDV:['DAL','Delta Connection'],GJS:['UAL','United Express'],JZA:['ACA','Air Canada Express']};
// time left: right after takeoff a jet is still slow, so the current speed would say 11 hours for JFK to London.
// Long trips use a normal jet cruising speed until the plane is up high; the last 100 miles are slower (approach).
const FA={},FAASK={};
function faEta(cs){if(!cs)return null;const h=FA[cs];if(h&&nowMs()-h.t<30*60e3)return h.v;if(FAASK[cs]&&nowMs()-FAASK[cs]<60e3)return h?h.v:null;FAASK[cs]=nowMs();
 fetch('/air/eta?cs='+encodeURIComponent(cs)).then(r=>r.json()).then(j=>{FA[cs]={t:nowMs(),v:j&&j.on?j:null};if(j&&j.on&&S.mode==='table'&&!showSet)render(true)}).catch(()=>{});return h?h.v:null}
function hoursLeft(b,mph,alt){if(!(mph>60))return null;const cruise=(alt||0)>=20000?mph:(b>300?Math.max(mph,500):mph);
 return Math.max(0,b-100)/cruise+Math.min(b,100)/Math.min(Math.max(mph,180),300)}
function airlineByIcao(c){if(c&&REGIONAL[c])c=REGIONAL[c][0];return c&&AL_ICAO[c]||null}
function facts(p){
  const ac=(p.test?p.info.aircraft:(INFO[p.hex]||{}).aircraft)||null;
  const ar=p.test?p.info.flightroute:(p.cs&&ROUTE[p.cs]||{}).flightroute||null;
  const pre=/^[A-Z]{3}\d/.test(p.cs)?p.cs.slice(0,3):'';
  const cat=airlineByIcao((ar&&ar.airline&&ar.airline.icao)||pre);
  const pvt=!ar&&!cat&&!p.mil&&(/^N\d/.test(p.cs)||!p.cs||p.cs===p.r.replace('-',''));
  const regC=(ar&&ar.airline&&ar.airline.icao&&REGIONAL[ar.airline.icao])?ar.airline.icao:(REGIONAL[pre]?pre:'');
  let al=(regC&&REGIONAL[regC][1])||(ar&&ar.airline&&ar.airline.name)||(cat&&cat.name)||(p.mil?'Military':pvt?'Private plane':(ac&&ac.registered_owner)||'Unknown airline');
  // Dec 20: airlines the free logo set doesn't have get their own badge (Republic flies for Delta, United and American; Amazon's planes fly under other airlines' call signs)
  const opIcao=(ar&&ar.airline&&ar.airline.icao)||pre;let custom=pvt?'PVT':'';
  if(opIcao==='RPA'){al='Republic Airways';custom='RPA';}
  else if(/amazon/i.test((ac&&ac.registered_owner)||'')||/^Prime Air$/i.test((ar&&ar.airline&&ar.airline.name)||'')){al='Amazon Air';custom='AMZ';}
  const iata=(ar&&ar.airline&&ar.airline.iata)||(cat&&cat.iata)||'';
  let fn='';
  if(ar&&ar.callsign_iata&&iata&&ar.callsign_iata.startsWith(iata))fn=ar.callsign_iata.slice(iata.length);
  else if(pre&&!p.mil)fn=p.cs.slice(3);
  const code=iata||(cat&&cat.icao)||(p.mil?'MIL':pvt?'PVT':pre||'?');
  let o=ar&&ar.origin,d=ar&&ar.destination;if(!p.test&&FIX[p.cs]){o=FIX[p.cs].o;d=FIX[p.cs].d}
  if(!o&&!d&&!p.test){const tf=TEAM.flights.find(x=>x.hex===p.hex&&x.status==='airborne'),A=tf&&aptInfo(tf.from),B=tf&&aptInfo(tf.to); // the team plane's route comes from its team flight
    if(A&&B){o={iata_code:A[0],icao_code:A[1],latitude:A[2],longitude:A[3],municipality:A[4]};d={iata_code:B[0],icao_code:B[1],latitude:B[2],longitude:B[3],municipality:B[4]}}}
  if(o&&d&&o.latitude!=null&&d.latitude!=null&&!p.test){ // routes come from schedules: drop one that doesn't fit where the plane really is
    const O={lat:o.latitude,lon:o.longitude},D={lat:d.latitude,lon:d.longitude},Q={lat:p.lat,lon:p.lon};
    if(miles(O,Q)+miles(Q,D)>miles(O,D)*1.3+150){o=null;d=null}}
  const type=TYPES[(ac&&ac.icao_type)||p.t]||(ac&&ac.type?((ac.manufacturer&&!ac.type.toLowerCase().includes(ac.manufacturer.split(' ')[0].toLowerCase())?ac.manufacturer.split(' ')[0]+' ':'')+ac.type):'')||TYPES[p.t]||p.desc||p.t||'Unknown type';
  const icaoType=(ac&&ac.icao_type)||p.t||'';
  const P=pos(p),dist=miles(home(),P);
  let prog=null,status='',tripTxt='';
  if(o&&d&&o.latitude!=null&&d.latitude!=null){const a=miles({lat:o.latitude,lon:o.longitude},P),b=miles(P,{lat:d.latitude,lon:d.longitude});prog=Math.round(100*a/Math.max(1,a+b));const mph=p.gs*1.15078;let hl=p.ground||mph<60?null:hoursLeft(b,mph,p.alt);const fa=!p.ground&&b>300?faEta(p.cs):null;const faOn=fa&&Date.parse(fa.on);if(faOn>Date.now())hl=(faOn-Date.now())/3600e3;
   const ht=hl==null||hl<1/60?'':' · about '+(hl>=1?Math.floor(hl)+' h '+String(Math.round(hl%1*60)).padStart(2,'0')+' min':Math.round(hl*60)+' min')+' to go';
   tripTxt=prog+'% of the way · '+U.dist(a).replace(/\.\d /,' ')+' flown of '+U.dist(a+b).replace(/\.\d /,' ')+ht+(faOn>Date.now()?' · lands '+hhmm(faOn)+' (FlightAware)':'');}
  const dDest=d&&d.latitude!=null?miles(P,{lat:d.latitude,lon:d.longitude}):1e9,dOrig=o&&o.latitude!=null?miles(P,{lat:o.latitude,lon:o.longitude}):1e9;
  const city=x=>x&&(x.municipality||x.name)||'';
  if(p.emerg||/^7[567]00$/.test(p.sq))status=({'7700':'Emergency squawk 7700','7600':'Radio problem: squawk 7600','7500':'Hijack code 7500'})[p.sq]||'Emergency: '+p.emerg;
  else if(p.ground)status='On the ground'+(dOrig<5?' at '+ap(o):dDest<5?' at '+ap(d):'');
  else if(dDest<35&&p.vr<-250)status=(p.alt<3000?'On final into ':'Coming in to land at ')+ap(d);
  else if(dOrig<35&&p.vr>250)status='Just took off from '+ap(o);
  else if(d)status=(p.vr>250?'Climbing, on its way to ':p.vr<-250?'Heading down toward ':'Cruising, on its way to ')+city(d);
  else status=(p.vr>250?'Climbing':p.vr<-250?'Heading down':'Cruising')+', flying '+dir(p.trk).toLowerCase();
  const heavy=HEAVY.test(icaoType)||p.cat==='A5';
  const rare=p.mil||p.interesting||RARE.test(icaoType);
  const color=(cat&&cat.branding&&cat.branding.primary_color)||(p.mil?'#2d3b2a':'#3c4656');
  return{p,hex:p.hex,al,custom,code,fn,cs:p.cs||p.r||p.hex.toUpperCase(),cat,pvt,mil:p.mil,heavy,rare,o,d,from:ap(o),to:ap(d),fc:city(o),tc:city(d),
   type,icaoType,tail:(ac&&ac.registration)||p.r||'',photo:ac&&(ac.url_photo||ac.url_photo_thumbnail)||'',ps:(()=>{const I=INFO[p.hex];return I&&I.ps&&nowMs()-I.t<24*3600e3?I.ps:null})(),
   alt:p.alt,gs:p.gs,hdg:p.trk,vr:p.vr,sq:p.sq,dist,pos:P,prog,tripTxt,status,ground:p.ground,color,emerg:status.startsWith('Emergency')||/^7[567]00$/.test(p.sq),
   team:isTeam(p.hex),watch:watchOf(p),
   name:pvt?'Private plane':p.mil&&!fn?(al==='Military'?'Military ':al+' ')+(p.cs||''):al+(fn?' '+fn:'')};
}

/* ---------- which planes ---------- */
function passes(p){
  if(p.test)return true;
  if(p.ground&&!S.ground)return false;
  if(S.filter==='low'&&p.alt>=10000)return false;
  if(S.filter==='high'&&p.alt<10000)return false;
  if(S.heavy&&!(HEAVY.test(p.t)||p.cat==='A5'))return false;
  if(S.hidePvt&&!p.mil&&/^N\d/.test(p.cs||''))return false;
  return true;
}
function nearHome(){return[...PL.values()].filter(p=>passes(p)&&miles(home(),pos(p))<=S.radius).sort((a,b)=>miles(home(),pos(a))-miles(home(),pos(b)))}
let CARDH=null; // the full card of one plane he picked. It stays until he goes back
let pinned=null; // a plane the alert asked to show first
function cyc(){if(CARDH){const p=PL.get(CARDH.hex);if(p)return[p]}let L=nearHome();if(pinned){const pp=PL.get(pinned);if(pp&&!L.includes(pp))L=[pp,...L];}return L}

/* ---------- logos and photos ---------- */
// Badges drawn here for airlines the free logo set doesn't cover: plain name badges in the airline's colors (not their real logos), and a private-jet picture
const CUSTOM_BADGE={
 RPA:s=>`<svg width="${s}" height="${s}" viewBox="0 0 100 100" role="img" aria-label="Republic Airways"><rect width="100" height="100" rx="12" fill="#0b2a5b"/><text x="50" y="46" text-anchor="middle" textLength="80" lengthAdjust="spacingAndGlyphs" font-family="Barlow Condensed,sans-serif" font-weight="800" font-size="21" fill="#fff">REPUBLIC</text><path d="M16 58 L84 54" stroke="#c8102e" stroke-width="5" stroke-linecap="round"/><text x="50" y="80" text-anchor="middle" font-family="Barlow Condensed,sans-serif" font-weight="700" font-size="13" fill="#c9d3e6" textLength="60" lengthAdjust="spacingAndGlyphs">AIRWAYS</text></svg>`,
 AMZ:s=>`<svg width="${s}" height="${s}" viewBox="0 0 100 100" role="img" aria-label="Amazon Air"><rect width="100" height="100" rx="12" fill="#232f3e"/><text x="50" y="50" text-anchor="middle" font-family="Barlow Condensed,sans-serif" font-weight="800" font-size="23" fill="#fff" textLength="78" lengthAdjust="spacingAndGlyphs">AMAZON</text><text x="50" y="74" text-anchor="middle" font-family="Barlow Condensed,sans-serif" font-weight="800" font-size="18" fill="#ff9900" letter-spacing="3">AIR</text></svg>`,
 PVT:s=>`<svg width="${s}" height="${s}" viewBox="0 0 100 100" role="img" aria-label="Private jet"><rect width="100" height="100" rx="12" fill="#1c2433"/><g transform="translate(50 46) rotate(-20)" fill="#e8edf5"><path d="M-36 2 C-36 -3 -30 -5 -22 -5 L26 -4 C34 -4 40 -1 40 2 C40 5 34 7 26 7 L-22 7 C-30 7 -36 6 -36 2Z"/><path d="M-4 -4 L-16 -24 L-8 -24 L10 -4Z"/><path d="M-4 6 L-16 24 L-8 24 L10 6Z"/><path d="M-30 -3 L-38 -15 L-32 -15 L-22 -4Z"/><rect x="-26" y="-9" width="12" height="5" rx="2.5" fill="#9aa5b4"/></g><text x="50" y="88" text-anchor="middle" font-family="Barlow Condensed,sans-serif" font-weight="800" font-size="13" fill="#f47a2a" textLength="58" lengthAdjust="spacingAndGlyphs">PRIVATE</text></svg>`};
function logoHTML(f,s){
  if(f.custom&&CUSTOM_BADGE[f.custom])return `<div class="logo" style="width:${s}px;height:${s}px;border-radius:${s*.12}px">${CUSTOM_BADGE[f.custom](s)}</div>`;
  const c=f.cat,a=c&&c.assets||{};
  const kind=a.icon&&a.icon.color?'icon':a.logo&&a.logo.color?'logo':'';
  const fb=badge(f,s);
  if(!kind)return fb;
  return `<div class="logo" style="width:${s}px;height:${s}px;border-radius:${s*.12}px"><img src="${window.FT_LOGO?window.FT_LOGO(c.slug,kind):`/air/logo?slug=${esc(c.slug)}&v=${kind}`}" alt="${esc(c.name)} logo" data-fb="${esc(encodeURIComponent(fb))}"></div>`;
}
function badge(f,s){const t=f.code.length>2?.25:.36;
 return `<div class="logo" style="width:${s}px;height:${s}px;border-radius:${s*.12}px"><div style="width:${s*.78}px;height:${s*.78}px;border-radius:50%;background:${esc(f.color)};border:${Math.max(3,s*.05)}px solid #c9d3e6;display:flex;align-items:center;justify-content:center;color:#fff;font-family:'Barlow Condensed',sans-serif;font-weight:800;font-size:${s*t}px;letter-spacing:1px">${esc(f.code)}</div></div>`}
function drawnPlane(f,w,h){return `<svg width="${w}" height="${h}" viewBox="0 0 330 186" preserveAspectRatio="xMidYMid slice" role="img" aria-label="Drawing of a plane" style="display:block;border-radius:8px;border:3px solid #fff">
 <rect width="330" height="186" fill="#6f9fd8"/><rect y="110" width="330" height="76" fill="#a9c8ec"/>
 <g transform="translate(18 52)"><path d="M20 52 C10 52 4 58 4 62 C4 68 14 72 30 72 L262 72 C282 72 294 66 294 60 C294 52 280 48 262 48 L40 48 Z" fill="${f.mil?'#8a9488':'#f4f6f9'}"/>
 <path d="M30 50 L8 6 L34 6 L66 48 Z" fill="${esc(f.color)}"/><path d="M120 66 L150 100 L176 100 L162 66Z" fill="#d9dee5"/><rect x="134" y="78" width="40" height="16" rx="8" fill="#9aa5b4"/>
 <path d="M40 66 L270 66" stroke="${esc(f.color)}" stroke-width="3"/>${f.pvt?'<rect x="44" y="40" width="46" height="14" rx="7" fill="#c9d0db"/><path d="M262 56 L294 52" stroke="#c9d0db" stroke-width="5"/>':''}</g>${f.pvt?'<text x="165" y="170" text-anchor="middle" font-family="Barlow Condensed,sans-serif" font-weight="800" font-size="20" fill="#1c2433" letter-spacing="3">PRIVATE JET</text>':''}</svg>`}
function photoHTML(f,w,h,cap){
  if(f.ps&&!f.watch){const by=f.ps.by?esc(f.ps.by):'unknown';  // Planespotters: photographer named next to the photo, photo is a plain link to its page
   return `<div class="photo" style="width:${w}px;flex:none"><a href="${esc(f.ps.link)}" class="pslink"><img src="${esc(f.ps.src)}" width="${w}" height="${h}" style="object-fit:cover" alt="Photo of ${esc(f.tail||'the plane')} by ${by}" data-fb="${esc(encodeURIComponent(drawnPlane(f,w,h)))}"></a>${cap?`<div style="font-size:12px;color:#b9c6e4;margin-top:5px;line-height:1.3">Photo: ${by} · Planespotters.net</div>`:''}</div>`;}
  const credit=f.photo?`Photo: airport-data.com${f.tail?' · '+esc(f.tail):''}`:'No photo of this plane yet';
  let img=f.photo?`<img src="/air/photo?u=${encodeURIComponent(f.photo)}&t=${encodeURIComponent(f.tail||f.hex)}" width="${w}" height="${h}" alt="Photo of ${esc(f.tail||'the plane')}" data-fb="${esc(encodeURIComponent(drawnPlane(f,w,h)))}">`:drawnPlane(f,w,h);
  // a watch-list plane can have the owner's own photo, kept only on this Pi (~/jumbotron-private/TAIL.jpg)
  if(f.watch)img=`<img src="${window.FT_MINE?window.FT_MINE(f.watch.reg):'/air/mine?reg='+encodeURIComponent(f.watch.reg)}" width="${w}" height="${h}" style="object-fit:cover" alt="Photo of ${esc(f.watch.name||f.watch.reg)}" data-fb="${esc(encodeURIComponent(img))}">`;
  return `<div class="photo" style="width:${w}px;flex:none">${img}${cap?`<div style="font-size:12px;color:#b9c6e4;margin-top:5px;line-height:1.3">${credit}</div>`:''}</div>`;
}
document.addEventListener('error',e=>{const t=e.target;if(t&&t.tagName==='IMG'&&t.dataset.fb){const fb=decodeURIComponent(t.dataset.fb);const box=t.closest('.logo,.photo');if(box&&box.classList.contains('logo'))box.outerHTML=fb;else t.outerHTML=fb}},true);

/* ---------- table mode cards ---------- */
let idx=0,timer=null;
function dots(col){const L=cyc();if(L.length>14)return `<div class="pdots" style="color:${col}"><i class="on" style="width:120px"><b></b></i></div>`;return `<div class="pdots" style="color:${col}">${L.map((_,i)=>`<span class="pd" data-dot="${i}"><i class="${i===idx?'on':i<idx?'done':''}"><b></b></i></span>`).join('')}</div>`}
function stats4(f){return[['HEIGHT',f.ground?'ON THE GROUND':U.alt(f.alt)],['SPEED',U.spd(f.gs)],['FROM THE HOUSE',U.dist(f.dist)],['HEADING',dir(f.hdg)]]}
const credit=`<div class="credit">Live planes: <a href="https://adsb.fi">adsb.fi</a> · plane facts: adsbdb.com</div>`;
const routeBig=(code,city,al)=>`<div style="text-align:${al}"><div style="font-family:'Barlow Condensed';font-weight:800;font-size:${code.length>4?84:S.icao?100:116}px;line-height:.9">${esc(code)}</div><div style="font-size:18px;color:#b9c6e4;font-weight:600">${esc(city)}</div></div>`;
const routeL=f=>f.from?routeBig(f.from,f.fc,'left'):routeBig(f.icaoType||'?',f.type.length>24?'Plane type':f.type,'left');
const routeR=f=>f.to?routeBig(f.to,f.tc,'right'):routeBig(f.cs,'Callsign · route not listed','right');
const CARD={
broadcast:(f,L)=>`<div class="card" style="background:#071634;color:#fff;padding:26px 36px">
 <svg width="1024" height="600" viewBox="0 0 1024 600" aria-hidden="true" style="position:absolute;inset:0"><g stroke="#0e2552"><path d="M0 150H1024M0 300H1024M0 450H1024M256 0V600M512 0V600M768 0V600"/></g></svg>
 <div style="position:relative;display:flex;gap:24px;align-items:flex-start">
  ${logoHTML(f,180)}
  <div style="flex:1;min-width:0">
   <div style="display:flex;font-family:'Barlow Condensed';font-weight:700;font-size:19px;letter-spacing:1px"><span style="background:${f.emerg?'#e0201b':'#f47a2a'};padding:5px 12px">${f.p.test?'TEST':'LIVE'}</span><span style="background:#fff;color:#071634;padding:5px 12px">${f.emerg?'EMERGENCY':f.rare?'RARE ONE':'NEAR THE HOUSE'}</span><span style="margin-left:14px;padding:5px 0;color:#b9c6e4">${idx+1} OF ${L.length} · ${clock()}</span></div>
   <div style="font-family:'Barlow Condensed';font-weight:800;font-size:${f.al.length>22?40:f.al.length>12?50:60}px;line-height:1;text-transform:uppercase;margin-top:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(f.al)}</div>
   <div style="font-family:'Barlow Condensed';font-weight:700;font-size:32px;line-height:1.1;color:#f47a2a">${f.fn?'FLIGHT '+esc(f.fn):esc(f.cs)}</div>
   <div style="font-size:18px;font-weight:600;color:#b9c6e4;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(f.type)}${f.tail?' · '+esc(f.tail):''}</div>
  </div>
  ${photoHTML(f,300,170,true)}
 </div>
 <div style="position:relative;display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:24px;margin-top:26px">
  ${routeL(f)}
  <div>${f.prog!=null?`<div style="position:relative;height:6px;background:#1d3a75;border-radius:3px"><div style="width:${f.prog}%;height:6px;background:#f47a2a;border-radius:3px"></div><div style="position:absolute;top:-14px;left:calc(${f.prog}% - 17px)">${ICONS.svg(ICONS.kind(f.icaoType||f.p.t,f.p.cat,f.mil,f.pvt),90,ICONS.YEL,36)}</div></div><div style="text-align:center;font-size:17px;color:#fff;margin-top:12px;font-weight:700">${esc(f.tripTxt)}</div>`:''}<div style="text-align:center;font-size:16px;color:${f.emerg?'#ff6b6b':'#b9c6e4'};margin-top:${f.prog!=null?6:14}px;font-weight:600">${esc(f.status)}</div></div>
  ${routeR(f)}
 </div>
 <div style="position:relative;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:28px;font-family:'Barlow Condensed'">${stats4(f).map(([k,v])=>`<div style="background:rgba(255,255,255,.07);border-top:4px solid #f47a2a;padding:8px 14px"><div style="font-size:15px;letter-spacing:2px;color:#b9c6e4;font-weight:600">${k}</div><div style="font-size:${v.length>12?30:40}px;font-weight:800;line-height:1.1;white-space:nowrap">${esc(v.toUpperCase())}</div></div>`).join('')}</div>
 ${dots('#f47a2a')}${credit}</div>`,
clean:(f,L)=>`<div class="card" style="background:#0e1116;color:#f3f5f8;padding:40px 48px">
 <svg width="400" height="400" viewBox="0 0 400 400" aria-hidden="true" style="position:absolute;right:40px;top:40px"><g fill="none" stroke="#1c2330" stroke-width="1.5"><circle cx="200" cy="200" r="190"/><circle cx="200" cy="200" r="130"/></g><g fill="#5b6576" font-size="14" font-weight="600" text-anchor="middle"><text x="200" y="28">N</text><text x="384" y="205">E</text><text x="200" y="388">S</text><text x="16" y="205">W</text></g></svg>
 <div style="position:absolute;right:155px;top:155px">${arrowSvg(f.hdg,'#6cb8ff',170)}</div>
 <div style="font-size:15px;font-weight:600;letter-spacing:3px;color:#6cb8ff">● NEAR THE HOUSE · ${idx+1} OF ${L.length} · ${clock()}</div>
 <div style="font-family:'Barlow Condensed';font-weight:800;font-size:80px;line-height:.95;margin-top:16px;max-width:520px;overflow:hidden">${esc(f.al)}${f.fn?'<br>'+esc(f.fn):''}</div>
 <div style="font-family:'Barlow Condensed';font-weight:800;font-size:56px;margin-top:16px;line-height:1">${esc(f.from||'---')} <span style="color:#6cb8ff">→</span> ${esc(f.to||'---')}</div>
 <div style="font-size:18px;color:#c6ccd6;margin-top:6px">${f.fc?esc(f.fc)+' to '+esc(f.tc)+' · ':''}${esc(f.type)}</div>
 <div style="position:absolute;left:48px;right:48px;bottom:44px;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:1px solid #263042;padding-top:18px">${[['HEIGHT',U.alt(f.alt)],['SPEED',U.spd(f.gs)],['DISTANCE',U.dist(f.dist)],[vtxt(f.vr).toUpperCase(),U.vr(f.vr)]].map(([k,v])=>`<div><div style="font-size:13px;letter-spacing:2px;color:#8b94a3;font-weight:600">${k}</div><div style="font-family:'Barlow Condensed';font-size:40px;font-weight:800">${esc(v)}</div></div>`).join('')}</div>
 ${dots('#6cb8ff')}${credit}</div>`,
board:(f,L)=>{const tile=(c,w,fs)=>`<span style="display:inline-flex;align-items:center;justify-content:center;width:${w}px;height:${w*1.3|0}px;background:linear-gradient(#1d1d1d 0 49%,#000 49% 51%,#151515 51%);border-radius:6px;font-family:'JetBrains Mono';font-weight:800;font-size:${fs}px;color:#ffcc00">${esc(c)}</span>`;
 const codeTiles=c=>{const s=(c||'---');const w=s.length>3?86:104;return [...s].map(ch=>tile(ch,w,w*.92|0)).join('')};
 return `<div class="card" style="background:#0a0a0a;color:#ffcc00;padding:30px 40px">
 <div style="display:flex;justify-content:space-between;align-items:center;font-size:20px;font-weight:700;color:#fff;padding-right:20px"><span>${esc(f.name)}<span style="color:#8f8f8f;font-weight:500"> · ${esc(f.type)}</span></span><span style="font-family:'JetBrains Mono';color:#8f8f8f;font-size:18px">${idx+1}/${L.length} ${clock()}</span></div>
 <div style="display:flex;align-items:center;justify-content:center;gap:26px;margin-top:44px">
  <div style="text-align:center"><div style="display:flex;gap:8px">${codeTiles(f.from)}</div><div style="font-size:20px;color:#c9c9c9;margin-top:10px">${esc(f.fc||'Route not listed')}</div></div>
  <svg width="70" height="40" viewBox="0 0 70 40" aria-hidden="true"><path d="M2 20H60M48 8l14 12-14 12" stroke="#ffcc00" stroke-width="5" fill="none"/></svg>
  <div style="text-align:center"><div style="display:flex;gap:8px">${codeTiles(f.to)}</div><div style="font-size:20px;color:#c9c9c9;margin-top:10px">${esc(f.tc||'')}</div></div>
 </div>
 <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:36px">${stats4(f).map(([k,v])=>`<div><div style="font-size:12px;letter-spacing:2px;color:#8f8f8f;margin-bottom:6px">${k}</div><div style="background:linear-gradient(#1b1b1b 0 49%,#000 49% 51%,#141414 51%);border-radius:4px;padding:8px 12px;font-family:'JetBrains Mono';font-weight:700;font-size:22px;white-space:nowrap;overflow:hidden">${esc(v.toUpperCase())}</div></div>`).join('')}</div>
 <div style="text-align:center;margin-top:18px;font-size:17px;color:#3ddc84;font-weight:600">${esc(f.status.toUpperCase())}</div>
 ${dots('#ffcc00')}${credit}</div>`},
radar:(f,L)=>{const r=Math.min(1,f.dist/Math.max(5,S.radius))*230,a=bearing(home(),f.pos)*R,bx=250+r*Math.sin(a),by=250-r*Math.cos(a),q=S.radius/3;
 return `<div class="card" style="background:#030d08;color:#3dff8a;font-family:'JetBrains Mono',monospace;padding:30px;display:flex;gap:34px;align-items:center">
 <svg width="500" height="500" viewBox="0 0 500 500" aria-hidden="true" style="flex:none"><circle cx="250" cy="250" r="246" fill="#06221a" stroke="#1d6b43" stroke-width="2"/><g fill="none" stroke="#1d6b43"><circle cx="250" cy="250" r="77"/><circle cx="250" cy="250" r="153"/><circle cx="250" cy="250" r="230"/><path d="M250 4V496M4 250H496"/></g><g fill="#2a8a58" font-size="12"><text x="256" y="168">${U.dist(q)}</text><text x="256" y="92">${U.dist(q*2)}</text><text x="256" y="16">${U.dist(q*3)}</text></g><polygon points="250,240 260,258 240,258" fill="#e9fff1"/><circle cx="${bx}" cy="${by}" r="9" fill="#3dff8a" style="filter:drop-shadow(0 0 8px #3dff8a)"/><circle cx="${bx}" cy="${by}" r="20" fill="none" stroke="#3dff8a" opacity=".5"/></svg>
 <div style="flex:1;display:flex;flex-direction:column;gap:12px;min-width:0">
  <div style="font-size:13px;letter-spacing:2px;color:#2a8a58">CONTACT ${idx+1} OF ${L.length} · ${clock()}</div>
  <div style="font-size:34px;font-weight:800;color:#e9fff1;line-height:1.05">${esc(f.name)}</div>
  <div style="font-size:54px;font-weight:800;line-height:1">${esc(f.from||'---')} → ${esc(f.to||'---')}</div>
  <div style="font-size:15px;color:#2a8a58">${f.fc?esc(f.fc)+' to '+esc(f.tc)+'<br>':''}${esc(f.type)}</div>
  <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;border-top:1px solid #1d6b43;padding-top:14px">${[['HEIGHT',U.alt(f.alt)],['SPEED',U.spd(f.gs)],['RANGE',U.dist(f.dist)],['HEADING',dir(f.hdg)],['TREND',vtxt(f.vr)],['TRIP',f.prog!=null?f.prog+'% done':'not known']].map(([k,v])=>`<div><div style="font-size:11px;color:#2a8a58;letter-spacing:1px">${k}</div><div style="font-size:21px">${esc(v)}</div></div>`).join('')}</div>
 </div>
 ${dots('#3dff8a')}${credit}</div>`}};
const gear=`<button class="sbtn" data-act="set" aria-label="Settings">⚙ Settings</button>`;
const btns=extra=>`<div class="sbtns">${folHid&&FOLS.length?`<button class="sbtn" data-act="folback" style="background:#f47a2a;color:#071634">✈ Back to ${esc(FOLS.length>1?'my flights':folNm(FOLS[0]))}</button>`:''}${extra}${gear}</div>`;
const regBtn='<button class="sbtn" data-act="folreg">Regular planes</button>';
function quietCard(){
  const all=[...PL.values()].filter(p=>!p.ground);
  return `<div class="card" data-quiet="1" style="background:#071634;padding:40px 48px">
   <div style="display:flex;font-family:'Barlow Condensed';font-weight:700;font-size:20px;letter-spacing:1px"><span style="background:#f47a2a;padding:6px 14px">LIVE</span><span style="background:#fff;color:#071634;padding:6px 14px">NEAR THE HOUSE</span><span style="background:#0d2a63;padding:6px 14px">${clock()}</span></div>
   <div style="font-family:'Barlow Condensed';font-weight:800;font-size:92px;line-height:1;margin-top:90px">${lastOK?'QUIET SKIES':'LOOKING FOR PLANES'}</div>
   <div style="font-size:26px;color:#b9c6e4;margin-top:10px">${lastOK?`No planes within ${U.dist(S.radius)} of the house right now. ${all.length} more in the wider area.`:'Getting the live plane data…'}</div>
   ${HOME?'':`<div style="font-size:20px;margin-top:30px;color:#ffd08a">Your house isn't set yet, so this is centered on JFK. Open Settings, then Home spot.</div>`}
   ${btns(`<button class="sbtn" data-act="map">${arrowSvg(45,'#fff',18)} Map</button>`)}${credit}</div>`;
}
function renderTable(){
  const L=cyc();if(idx>=L.length)idx=0;
  scr.style.setProperty('--dur',S.dur+'ms');
  if(!L.length){view.innerHTML=quietCard();return}
  const f=facts(L[idx]);want(f.p,true);
  if(CARDH&&CARDH.hex===f.hex){view.innerHTML=CARD[S.style](f,L).replace('NEAR THE HOUSE',U.dist(f.dist).toUpperCase()+' FROM THE HOUSE').replace('· 1 OF 1 ·','·').replace('1 of 1 · ','').replace('1 OF 1 · ','')+`<div class="sbtns"><button class="sbtn" data-act="cardback" style="background:#f47a2a;color:#071634">‹ Back to the map</button>${folHas(f)||f.ground?'':'<button class="sbtn" data-act="folthis">✈ Follow this flight</button>'}</div>`;return}
  view.innerHTML=CARD[forceBroadcast?'broadcast':S.style](f,L)+btns(`<button class="sbtn" data-act="map">${arrowSvg(45,'#fff',18)} Map</button><button class="sbtn" data-act="side">Side view</button>`)+homeNote();
}
const homeNote=()=>HOME?'':`<div style="position:absolute;left:36px;bottom:30px;font-size:12px;color:#ffd08a;z-index:6">House not set yet: centered on JFK (Settings, Home spot)</div>`;
function tick(){clearTimeout(timer);if(S.mode!=='table'||showSet||alertOn||(FOL&&FOL.on))return;timer=setTimeout(()=>{timer=null;const L=cyc();if(L.length<=1){idx=0;render(true);return;}idx=(idx+1)%L.length;if(idx===0)pinned=null;render()},S.dur)}

/* ---------- the map (broadcast and radar looks) ---------- */
let MAP=null,tiles=null,MK=new Map(),homeMk=null,rings=null,rwyLayer=null,aptLayer=null,trailLayer=null,sel=null,picking=false;
const TILE_URL='https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2025_3857/default/GoogleMapsCompatible/{z}/{y}/{x}.jpg';
const ATTR='Planes: <a href="https://adsb.fi">adsb.fi</a> · Map: <a href="https://cloudless.eox.at">EOxCloudless 2025</a> by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2025) · Close up in the US: USGS The National Map: Orthoimagery';
const US_BOUNDS=[[24.3,-125],[49.5,-66.8]];let usgs=null,ESRI_ON=load('ft.esri',false)===true,esriMade=null,esriLabels=null;   // the last answer counts until the new one is here
const ATTR_ESRI='Planes: <a href="https://adsb.fi">adsb.fi</a> · Map: Powered by Esri · Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community';
function usgsKind(k){if(ESRI_ON&&MAP){if(k==='roads'){if(!esriLabels)esriLabels=L.tileLayer('/air/esri?k=labels&z={z}&x={x}&y={y}',{maxNativeZoom:19,maxZoom:19});esriLabels.addTo(MAP)}else if(esriLabels)MAP.removeLayer(esriLabels);return}if(!usgs)return;usgs.setUrl('/air/tile?k='+k+'&z={z}&x={x}&y={y}')}
// fetch the sharp photos around the house once, so zooming in there is instant (they are kept on the Pi)
async function prefetchHome(){const h=home();for(let z=12;z<=16;z++){const n=2**z,cx=(h.lon+180)/360*n,la=h.lat*Math.PI/180,cy=(1-Math.log(Math.tan(la)+1/Math.cos(la))/Math.PI)/2*n,r=z>=15?2:1;
 for(let dx=-r;dx<=r;dx++)for(let dy=-r;dy<=r;dy++){try{await fetch(`/air/tile?k=photo&z=${z}&x=${Math.floor(cx)+dx}&y=${Math.floor(cy)+dy}`)}catch(e){}}}}
const blackOut=y=>y.on('tileload',e=>{const im=e.tile;if(im._clean)return;try{const c=document.createElement('canvas');c.width=im.naturalWidth||256;c.height=im.naturalHeight||256;const g=c.getContext('2d');g.drawImage(im,0,0);
    const d=g.getImageData(0,0,c.width,c.height),a=d.data;let n=0;for(let i=0;i<a.length;i+=4){if(a[i]+a[i+1]+a[i+2]<30){a[i+3]=0;n++}}
    if(!n)return;if(n>a.length/4*.97){im.style.visibility='hidden';return}g.putImageData(d,0,0);im._clean=true;im.src=c.toDataURL()}catch(er){}});
function initMap(){
  if(MAP||!window.L)return;esriMade=ESRI_ON;
  MAP=L.map('map',{zoomControl:true,attributionControl:true,worldCopyJump:true,minZoom:3,maxZoom:19,zoomSnap:0,inertia:true,touchZoom:true,dragging:true,doubleClickZoom:false,bounceAtZoomLimits:false,preferCanvas:true,wheelPxPerZoomLevel:90}).setView([home().lat,home().lon],11);
  MAP.zoomControl.setPosition('bottomleft');
  MAP.attributionControl.setPrefix(false);
  if(window.FT_MAPBASE)window.FT_MAPBASE(MAP,ATTR);   // the web preview brings its own picture
  else if(ESRI_ON){tiles=L.tileLayer('/air/esri?z={z}&x={x}&y={y}',{maxNativeZoom:19,maxZoom:19,attribution:ATTR_ESRI,keepBuffer:2,updateWhenZooming:false,updateWhenIdle:true}).addTo(MAP)}
  else{tiles=L.tileLayer(TESTING&&QS.get('tiles')||TILE_URL,{maxNativeZoom:15,maxZoom:19,attribution:ATTR,crossOrigin:false,keepBuffer:2,updateWhenZooming:false,updateWhenIdle:true}).addTo(MAP);
   usgs=L.tileLayer('/air/tile?k=photo&z={z}&x={x}&y={y}',{bounds:US_BOUNDS,minZoom:11,maxNativeZoom:16,maxZoom:19,keepBuffer:2,updateWhenZooming:false,updateWhenIdle:true}).addTo(MAP);
   setTimeout(prefetchHome,8000);
   // over the ocean the US photos are black: make black see-through so the satellite map underneath shows
   blackOut(usgs);
   }
  oneFingerZoom();
  MAP.on('movestart zoomstart',()=>{window.FT_MOVING=true});MAP.on('moveend zoomend',()=>{clearTimeout(window.FT_MT);window.FT_MT=setTimeout(()=>{window.FT_MOVING=false},400)});
  trailLayer=L.layerGroup().addTo(MAP);
  MAP.on('moveend zoomend',()=>{drawAirports();if(S.mode==='map'&&!alertOn&&!picking&&!window.FT_MOVING)refreshMarkers();if(S.mode==='map'){clearTimeout(poll.m);poll.m=setTimeout(poll,600)}});
  MAP.on('zoomend',()=>{$('map').classList.toggle('notags',!S.tags||MAP.getZoom()<8);$('map').classList.toggle('small',MAP.getZoom()<7)});MAP.on('zoom zoomend',ikSize);setTimeout(ikSize,0);
  MAP.on('click',()=>{if(sel&&!picking){sel=null;renderMapUI();refreshMarkers()}});
  buildStatic();
}
// zoom with one finger, like phone maps: tap twice and keep the finger down, then slide up to zoom in, down to zoom out. A quick double tap zooms in.
function oneFingerZoom(){const el=MAP.getContainer();let last={t:0,x:0,y:0},zm=null,fingers=0;
 el.addEventListener('pointerdown',e=>{if(e.pointerType==='pen')return;fingers++;if(fingers>1){if(zm){zm=null;MAP.dragging.enable()}return}
  const n=performance.now();if(n-last.t<320&&Math.hypot(e.clientX-last.x,e.clientY-last.y)<45){const r=el.getBoundingClientRect();
   zm={y:e.clientY,z:MAP.getZoom(),at:MAP.containerPointToLatLng([e.clientX-r.left,e.clientY-r.top]),moved:false};MAP.dragging.disable();last.t=0}
  else last={t:n,x:e.clientX,y:e.clientY}},true);
 el.addEventListener('pointermove',e=>{if(!zm)return;const dz=(zm.y-e.clientY)/110;if(Math.abs(dz)>.05)zm.moved=true;
  MAP.setZoomAround(zm.at,Math.max(MAP.getMinZoom(),Math.min(MAP.getMaxZoom(),zm.z+dz)),{animate:false})},true);
 const up=e=>{fingers=Math.max(0,fingers-1);if(!zm)return;if(!zm.moved)MAP.setZoomAround(zm.at,Math.min(MAP.getMaxZoom(),zm.z+1));zm=null;MAP.dragging.enable()};
 el.addEventListener('pointerup',up,true);el.addEventListener('pointercancel',up,true);}
// touchscreen test: shows how many fingers the screen reports at once
function touchTest(){const o=document.createElement('div');o.className='ttest';o.innerHTML='<div class="tt-msg">Put one, then two fingers on the screen</div><div class="tt-n">0</div><div class="tt-sub">fingers right now · most at once: <b>0</b></div><button>Done</button>';
 document.body.appendChild(o);const act=new Map();let most=0;const show=()=>{const n=act.size;most=Math.max(most,n);o.querySelector('.tt-n').textContent=n;o.querySelector('b').textContent=most;
  o.querySelectorAll('.tt-dot').forEach(d=>d.remove());for(const [,p] of act){const d=document.createElement('div');d.className='tt-dot';d.style.left=p.x+'px';d.style.top=p.y+'px';o.appendChild(d)}};
 o.addEventListener('pointerdown',e=>{if(e.target.tagName==='BUTTON')return;act.set(e.pointerId,{x:e.clientX,y:e.clientY});o.querySelector('.tt-msg').textContent='The screen reports touches as: '+(e.pointerType==='touch'?'a touchscreen':e.pointerType==='mouse'?'a mouse':e.pointerType);show()});
 o.addEventListener('pointermove',e=>{if(act.has(e.pointerId)){act.set(e.pointerId,{x:e.clientX,y:e.clientY});show()}});
 const end=e=>{act.delete(e.pointerId);show()};o.addEventListener('pointerup',end);o.addEventListener('pointercancel',end);
 o.querySelector('button').onclick=()=>o.remove();}
function fitHome(){if(!MAP)return;const h=home(),r=S.radius*1609.34;MAP.fitBounds(L.latLng(h.lat,h.lon).toBounds(r*2.1),{animate:false})}
function buildStatic(){
  if(!MAP)return;
  [homeMk,rings,rwyLayer].forEach(x=>x&&MAP.removeLayer(x));
  const h=home();
  homeMk=L.marker([h.lat,h.lon],{icon:L.divIcon({className:'pm',html:`<div class="homepin"><b>${HOME?'HOME':'JFK (SET HOME IN SETTINGS)'}</b></div>`,iconSize:[0,0]}),interactive:false,keyboard:false,zIndexOffset:-100}).addTo(MAP);
  rings=L.layerGroup();
  if(S.rings)for(let r=5;r<=Math.max(S.radius,5);r+=5){L.circle([h.lat,h.lon],{radius:r*1609.34,color:'#fff',weight:1.5,opacity:.6,dashArray:'6 6',fill:false,interactive:false}).addTo(rings);
    const lp=travel(h,0,r);L.marker([lp.lat,lp.lon],{icon:L.divIcon({className:'pm',html:`<div class="rwylbl" style="color:#fff">${U.dist(r).toUpperCase()}</div>`,iconSize:[0,0]}),interactive:false}).addTo(rings)}
  rings.addTo(MAP);
  rwyLayer=L.layerGroup();
  if(S.rwy)for(const [a,b] of RWY_PAIRS){const A=RWY.find(x=>x[0]===a),B=RWY.find(x=>x[0]===b);
    L.polyline([[A[1],A[2]],[B[1],B[2]]],{color:'#ffd08a',weight:4,opacity:.9,interactive:false}).addTo(rwyLayer);
    for(const E of [A,B]){const out=travel({lat:E[1],lon:E[2]},(E[3]+180)%360,8),lab=travel({lat:E[1],lon:E[2]},(E[3]+180)%360,8.6);
      L.polyline([[E[1],E[2]],[out.lat,out.lon]],{color:'#ffd08a',weight:1.5,opacity:.55,dashArray:'8 6',interactive:false}).addTo(rwyLayer);
      L.marker([lab.lat,lab.lon],{icon:L.divIcon({className:'pm',html:`<div class="rwylbl">${E[0]}</div>`,iconSize:[0,0]}),interactive:false}).addTo(rwyLayer)}}
  rwyLayer.addTo(MAP);
  drawAirports();
}
function drawAirports(){
  if(!MAP)return;if(aptLayer)MAP.removeLayer(aptLayer);aptLayer=L.layerGroup();
  if(S.airports&&AIRPORTS.length){const b=MAP.getBounds().pad(.05),z=MAP.getZoom();let k=0;
    for(const a of AIRPORTS){if(k>70)break;if(!b.contains([a[2],a[3]]))continue;if(z<6&&!/^(JFK|LGA|EWR|LHR|CDG|LAX|ORD|ATL|DFW|DXB|HND|FRA|AMS|SFO|MIA|BOS|IAD|DEN|SEA|YYZ|MEX|GRU|SIN|HKG|SYD|TLV|IST|MAD|FCO|ICN|PEK|DEL|DOH|JNB|NRT|PVG|BKK|CAN|MUC|ZRH|EZE|BOG|LIM|SCL|YVR|YUL|PHX|LAS|MCO|CLT|IAH|MSP|DTW|PHL)$/.test(a[0]))continue;
      const lab=S.icao?a[1]:a[0];L.marker([a[2],a[3]],{icon:L.divIcon({className:'pm',html:`<div class="apt">${esc(lab)}</div>`,iconSize:[0,0]}),interactive:false,keyboard:false,zIndexOffset:-200}).addTo(aptLayer);k++}}
  aptLayer.addTo(MAP);
}
// where a plane really flew: green. Where it still has to go: orange dots
const GRN='#35f06d';
const HDG=new Map();   // the heading only turns the picture; the label stays as it is
function planeIcon(f,isSel){
  if(S.skin==='radar')return{key:'r'+(isSel?1:0),html:`<button class="rpb" aria-label="${esc(f.name)}"></button>`};
  const c=isSel?'#f47a2a':f.emerg?'#ff3b3b':S.altcol?altColor(f.alt):ICONS.YEL,kd=ICONS.kind(f.icaoType||f.p.t,f.p.cat,f.mil,f.pvt);
  const top=(f.team?'🏒 ISLANDERS · ':f.watch?'★ '+esc(f.watch.name||f.watch.reg)+' · ':'')+(f.fn?esc(f.code+' '+f.fn):esc(f.cs));
  const sub=f.from?`${esc(f.from)} → ${esc(f.to)}`:esc(f.p.t||f.type);
  const atc=S.blocks?`<span class="atc">${String(Math.round(f.alt/100)).padStart(3,'0')} ${String(Math.round(f.gs)).padStart(3,'0')} ${f.vr>250?'↑':f.vr<-250?'↓':'='} ${esc(f.sq)}</span>`:'';
  const more=isSel||f.team||f.watch||S.blocks;
  const html=`<button class="pbtn${isSel?' sel':''}${f.team?' team':''}${f.watch?' watch':''}" aria-label="${esc(f.name)}${f.from?', '+esc(f.from)+' to '+esc(f.to):''}"><span class="ikb">${ICONS.svg(kd,0,c,ICONS.SIZE[kd])}</span><span class="tag"><b>${top}</b>${more?`<span>${sub}</span>`:''}${atc}</span></button>`;
  return{key:html,html};
}
const MAXMK=150;
function mapPlanes(){
  let list=[...PL.values()].filter(passes);
  if(MAP){ // only planes on screen get a marker: hundreds of off-screen markers made dragging slow
    const bb=MAP.getBounds().pad(.15),selP=sel&&PL.get(sel);
    list=list.filter(p=>p===selP||bb.contains([p.lat,p.lon]));
    if(list.length>MAXMK){const c=MAP.getCenter(),cc={lat:c.lat,lon:c.lng};list=list.sort((a,b)=>(b===selP)-(a===selP)||miles(cc,a)-miles(cc,b)).slice(0,MAXMK)}}
  return list;
}
function refreshMarkers(){
  if(!MAP||S.mode!=='map')return;
  const list=mapPlanes(),keep=new Set();
  for(const p of list){
    const f=facts(p),P=f.pos;keep.add(p.hex);
    const ic=planeIcon(f,sel===p.hex);
    let m=MK.get(p.hex);
    if(!m){m=L.marker([P.lat,P.lon],{icon:L.divIcon({className:'pm',html:ic.html,iconSize:[0,0]}),keyboard:false});m._k=ic.key;m.on('click',e=>{L.DomEvent.stopPropagation(e);sel=p.hex;want(p,true);if(S.skin==='broadcast'){tripGet(p);const q=MAP.latLngToContainerPoint(m.getLatLng());if(q.x>600)MAP.panBy([q.x-420,0],{duration:.5})}   // not behind the panel
      renderMapUI();refreshMarkers()});m.addTo(MAP);MK.set(p.hex,m)}
    else{if(!GL.on)m.setLatLng([P.lat,P.lon]);if(m._k!==ic.key){m.setIcon(L.divIcon({className:'pm',html:ic.html,iconSize:[0,0]}));m._k=ic.key}}
    const sv=m.getElement()&&m.getElement().querySelector('.ikb svg');if(sv){let h=HDG.get(p.hex);h=h==null?p.trk:h+((((p.trk-h)%360)+540)%360-180);HDG.set(p.hex,h);sv.style.transform=`rotate(${h.toFixed(1)}deg)`}
    m.setZIndexOffset(sel===p.hex?1000:0);
  }
  for(const [hex,m] of MK)if(!keep.has(hex)){MAP.removeLayer(m);MK.delete(hex);HDG.delete(hex)}
  if(S.skin==='broadcast'){ // keep labels from piling on top of each other: closest to the house wins
    const boxes=[],h=home(),order=list.slice().sort((a,b)=>(sel===b.hex)-(sel===a.hex)||miles(h,a)-miles(h,b));
    for(const p of order){const m=MK.get(p.hex),el=m&&m.getElement();if(!el)continue;const q=MAP.latLngToContainerPoint(m.getLatLng());
      const bx=[q.x-20,q.y-(sel===p.hex||S.blocks?24:14),q.x+(sel===p.hex||S.blocks?150:116),q.y+(S.blocks?44:sel===p.hex?26:14)],hit=boxes.some(o=>bx[0]<o[2]&&bx[2]>o[0]&&bx[1]<o[3]&&bx[3]>o[1]);
      el.classList.toggle('hidetag',hit&&sel!==p.hex);if(!hit||sel===p.hex)boxes.push(bx)}}
  trailLayer.clearLayers();if(S.skin==='broadcast')tripDraw();
  if(S.skin==='broadcast'){
    if(S.trails)for(const p of list){if(p.trail.length<2||(TRIP&&TRIP.hex===p.hex&&sel===p.hex))continue;L.polyline([...p.trail,[p.lat,p.lon]],{color:S.altcol?altColor(p.alt):'#fff',weight:2,opacity:.55,interactive:false}).addTo(trailLayer)}
    if(S.vec)for(const p of list){if(p.ground||!p.gs)continue;const a=pos(p),b=travel(a,p.trk,p.gs*1.15078/60);L.polyline([[a.lat,a.lon],[b.lat,b.lon]],{color:S.altcol?altColor(p.alt):'#fff',weight:2,dashArray:'4 4',interactive:false}).addTo(trailLayer)}
  }
}
/* the planes glide: every plane moves a tiny bit many times a second, and a new position is blended in softly. If the computer can't keep up, it does it less often */
const GL={on:false,at:0,gap:66,slow:0,ok:0,vis:new Map()};
function glide(n){
  const want=S.mode==='map'&&S.skin==='broadcast'&&MAP&&!showSet&&!alertOn&&!picking&&!document.hidden&&!(FOL&&FOL.on)&&!window.FT_PAUSED;GL.on=want;
  if(!want||window.FT_MOVING||n-GL.at<GL.gap){if(!want){GL.at=0;GL.vis.clear()}return}
  const late=GL.at?n-GL.at:0,dt=Math.min(1,late/1000);GL.at=n;
  if(late>GL.gap*1.7+20){GL.ok=0;if(++GL.slow>12){GL.slow=0;GL.gap=Math.min(400,GL.gap*1.6)}}else if(++GL.ok>900){GL.ok=GL.slow=0;GL.gap=Math.max(66,GL.gap/1.6)}
  const o=MAP.getPixelOrigin();
  for(const [hex,m] of MK){const p=PL.get(hex);if(!p||!m._icon)continue;const T=pos(p);let v=GL.vis.get(hex);
    if(!v||miles(v,T)>2.5)GL.vis.set(hex,v={lat:T.lat,lon:T.lon});
    else if(!p.ground&&p.gs){const s=travel(v,p.trk,p.gs*1.15078*dt/3600),a=1-Math.exp(-dt/2.2);v.lat=s.lat+(T.lat-s.lat)*a;v.lon=s.lon+(T.lon-s.lon)*a}else{v.lat=T.lat;v.lon=T.lon}
    m._latlng.lat=v.lat;m._latlng.lng=v.lon;const q=MAP.project(m._latlng).subtract(o);L.DomUtil.setPosition(m._icon,q)}
  if(GL.vis.size>MK.size+40)for(const h of GL.vis.keys())if(!MK.has(h))GL.vis.delete(h);
}
/* the whole trip of the plane he tapped */
let TRIP=null;const FIX={};
async function tripGet(p){const hex=p.hex;if(TRIP&&TRIP.hex===hex&&nowMs()-TRIP.at<300e3)return;TRIP={hex,at:nowMs(),wait:true,path:[]};
  try{const r=await fetch(`/air/path?hex=${hex}&cs=${encodeURIComponent(p.cs||'')}&lat=${p.lat.toFixed(4)}&lon=${p.lon.toFixed(4)}&g=${p.ground?1:0}`),j=await r.json();if(!TRIP||TRIP.hex!==hex)return;
    TRIP={hex,at:nowMs(),path:j.path||[],from:j.from,to:j.to};
    const A=a=>a&&{iata_code:a.code,icao_code:a.code,municipality:a.city,name:a.city,latitude:a.lat,longitude:a.lon};if(p.cs&&j.checked)FIX[p.cs]={o:A(j.from),d:A(j.to)}}
  catch(e){if(TRIP&&TRIP.hex===hex)TRIP.wait=false}
  if(sel===hex&&S.mode==='map'){renderMapUI();refreshMarkers();if(TRIP&&TRIP.zoom)tripFit()}}
function tripPts(){const p=PL.get(TRIP.hex),v=GL.vis.get(TRIP.hex)||pos(p),t0=TRIP.path.length?TRIP.path[TRIP.path.length-1]:null,own=p.trail.filter(q=>!t0||miles({lat:t0[0],lon:t0[1]},{lat:q[0],lon:q[1]})<miles({lat:t0[0],lon:t0[1]},v));return{p,v,A:[...TRIP.path.map(q=>[q[0],q[1]]),...own,[v.lat,v.lon]]}}
function tripRun(A,l0){let c=l0,o=[];for(let i=A.length-1;i>=0;i--){const q=fmNear(A[i],c);c=q[1];o.unshift(q)}return o}
function tripDraw(){if(!sel||!TRIP||TRIP.hex!==sel||!PL.get(sel))return;const {p,v,A}=tripPts(),a={interactive:false},ok=x=>x&&x.lat!=null,F=ok(TRIP.from)?[+TRIP.from.lat,+TRIP.from.lon]:null,T=ok(TRIP.to)?[+TRIP.to.lat,+TRIP.to.lon]:null,run=tripRun(A,v.lon);
  const line=B=>{if(B.length<2)return;L.polyline(B,{...a,color:'#04102a',weight:9,opacity:.55}).addTo(trailLayer);L.polyline(B,{...a,color:GRN,weight:5}).addTo(trailLayer)},dots=B=>L.polyline(B,{...a,color:'#ff9a4d',weight:4,dashArray:'1 11',lineCap:'round'}).addTo(trailLayer);
  if(F&&!p.ground){const g=miles({lat:F[0],lon:F[1]},{lat:A[0][0],lon:A[0][1]});if(g>12)dots(tripRun(fmArc(F,A[0]),run[0][1]));else run.unshift(fmNear(F,run[0][1]))}
  if(!p.ground)line(run);if(T&&!p.ground)dots(fmRun(fmArc([v.lat,v.lon],T),v.lon));
  for(const [q,c] of [[F,TRIP.from],[T,TRIP.to]])if(q)L.marker(fmNear(q,v.lon),{...a,keyboard:false,icon:L.divIcon({className:'pm',iconSize:[0,0],html:`<div style="position:absolute;left:-8px;top:-8px;width:16px;height:16px;box-sizing:border-box;border:4px solid #fff;background:#0b2350;border-radius:50%"></div><div style="position:absolute;top:13px;left:0;transform:translateX(-50%);background:#071634;color:#fff;padding:3px 10px;white-space:nowrap;font:800 18px 'Barlow Condensed'">${esc(c.city||c.code)}</div>`})}).addTo(trailLayer)}
function tripFit(){if(!TRIP||!PL.get(TRIP.hex))return;TRIP.zoom=0;const {v,A}=tripPts(),B=tripRun(A,v.lon);for(const x of [TRIP.from,TRIP.to])if(x&&x.lat!=null)B.push(fmNear([+x.lat,+x.lon],v.lon));if(B.length>1)MAP.fitBounds(L.latLngBounds(B),{paddingTopLeft:[120,70],paddingBottomRight:[430,80],maxZoom:12,animate:false})}
const IKZ=[[5,.5],[7,.62],[9,.8],[11,1],[12.5,1.2],[14,1.6],[16,2.3],[18,3]];
function ikSize(){if(!MAP)return;const z=MAP.getZoom();let k=z<=5?.5:3;for(let i=1;i<IKZ.length;i++)if(z>IKZ[i-1][0]&&z<=IKZ[i][0]){const [a,b]=[IKZ[i-1],IKZ[i]];k=a[1]+(b[1]-a[1])*(z-a[0])/(b[0]-a[0])}$('map').style.setProperty('--ik',k.toFixed(3))}
function clearMarkers(){GL.vis.clear();HDG.clear();for(const m of MK.values())MAP.removeLayer(m);MK.clear()}
/* "Cool planes": our own leaderboard. Tap a line and the map goes there */
let COOLON=false,COOLL=null,coolT=null,coolFrom=false;
const COOLJET={A388:['Airbus A380','The biggest passenger plane'],B748:['Boeing 747-8','The last kind of 747'],B744:['Boeing 747','The Queen of the Skies']};
async function coolLoad(){clearTimeout(coolT);if(!COOLON||S.mode!=='map')return;try{const j=await (await fetch('/air/cool',{cache:'no-store'})).json();COOLL=j;if(COOLON&&!sel&&S.mode==='map'&&!showSet)renderMapUI()}catch(e){if(!COOLL)COOLL={list:[],fail:true}}
  coolT=setTimeout(coolLoad,!COOLL||COOLL.loading?2000:COOLL.list.length<8?8000:20000)}
function coolList(){const h=home(),L=((COOLL&&COOLL.list)||[]).map(c=>({...c,mi:miles(h,{lat:c.ac.lat,lon:c.ac.lon}),t:c.ac.t}));
  for(const p of nearHome().length||lastOK?[...PL.values()]:[]){const m=miles(h,p);if(COOLJET[p.t]&&!p.ground&&m<60&&!L.some(c=>c.hex===p.hex))L.push({hex:p.hex,score:62,flag:'',name:COOLJET[p.t][0],why:COOLJET[p.t][1],where:'Near you right now',mi:m,t:p.t})}
  return L.map(c=>({...c,s:c.score+(c.mi<60?14:c.mi<250?8:c.mi<900?4:0)})).sort((a,b)=>b.s-a.s).slice(0,8)}
const coolCs=a=>{const cs=String(a&&a.flight||'').trim(),al=/^[A-Z]{3}\d/.test(cs)&&airlineByIcao(cs.slice(0,3));return al?(al.iata||al.icao)+' '+cs.slice(3):cs||(a&&a.r)||(a&&a.t)||'Plane'};
function coolPanel(){const L=coolList();return `<div class="panel b cool"><button class="close" data-act="coolx" aria-label="Close">✕</button><div style="font:800 34px/1 'Barlow Condensed'">COOL PLANES</div><div style="font-size:13px;color:#b9c6e4;margin:2px 0 4px">In the air right now. Tap one to go there.</div>
  ${L.length?L.map((c,i)=>`<button class="crow${c.flag?' em':''}" data-act="coolgo" data-i="${esc(c.hex)}"><b class="cn">${i+1}</b><span class="ci">${ICONS.svg(ICONS.kind(c.t,(c.ac||{}).category,true),45,c.flag?'#ff5a4a':ICONS.YEL,36)}</span><span class="cx"><b>${c.flag?esc(c.flag)+' · '+esc(c.name||coolCs(c.ac)):esc(c.name)}</b><small>${esc(c.why)}</small><small class="cw">${esc(c.where)}${c.mi>=60?' · '+Math.round(S.units==='metric'?c.mi*1.609:c.mi).toLocaleString('en-US')+(S.units==='metric'?' km':' mi'):''}</small></span></button>`).join('')
   :`<div style="font-size:18px;margin-top:20px">${COOLL&&COOLL.fail?'No answer right now. Trying again.':!COOLL||COOLL.loading?'Looking all over the world…':'Nothing special in the air right now.'}</div>`}</div>`}
function coolGo(hex){const c=coolList().find(c=>c.hex===hex);if(!c)return;if(c.ac)ingest({ac:[c.ac]},null,true);const p=PL.get(hex);if(!p){toast('THAT PLANE JUST WENT AWAY');return}p.pin=nowMs();sel=hex;coolFrom=true;want(p,true);MAP.setView([p.lat,p.lon],9,{animate:false});MAP.panBy([170,0],{animate:false});GL.vis.delete(hex);tripGet(p);renderMapUI();refreshMarkers();
  fetch('/air/hex?hex='+hex,{cache:'no-store'}).then(r=>r.json()).then(j=>{ingest(j,null,true);const q=PL.get(hex);if(q){q.pin=nowMs();if(sel===hex)refreshMarkers()}}).catch(()=>{})}
function cardOpen(hex){const p=PL.get(hex);if(!p||!MAP)return;const c=MAP.getCenter();p.pin=nowMs();CARDH={hex,c:[c.lat,c.lng],z:MAP.getZoom(),at:nowMs()};S.mode='table';render();poll()}
function cardClose(back=true){const h=CARDH;CARDH=null;if(!h||!back)return;S.mode='map';sel=PL.get(h.hex)?h.hex:null;render();MAP.setView(h.c,h.z,{animate:false});refreshMarkers();poll()}
setInterval(()=>{const p=CARDH&&PL.get(CARDH.hex);if(CARDH&&(!p||nowMs()-Math.max(CARDH.at,lastTouch)>300000))cardClose();else if(p)p.pin=nowMs();const q=sel&&PL.get(sel);if(q&&S.mode==='map')q.pin=nowMs()},5000);
const folHas=f=>FOLS.some(t=>t.hex===f.hex||(t.cs&&t.cs===f.p.cs));
function panel(f){
  const r=S.skin==='radar';
  return `<div class="panel ${r?'r':'b'}"><button class="close" data-act="close" aria-label="Close facts">✕</button>
   <div style="display:flex;gap:12px;align-items:center;padding-right:48px">${r?'':logoHTML(f,56)}<div style="min-width:0">${f.team?'<div class="tbadge">🏒 ISLANDERS TEAM PLANE</div>':''}${f.watch?'<div class="wbadge">★ WATCH LIST · '+esc(f.watch.name||f.watch.reg)+'</div>':''}<div style="font-size:12px;letter-spacing:2px;font-weight:700;color:${f.emerg?'#ff5a5a':r?'#2a9a60':'#f47a2a'}">${esc(f.status.toUpperCase())}</div><div style="font-family:${r?"'JetBrains Mono'":"'Barlow Condensed'"};font-weight:800;font-size:${r?21:28}px;line-height:1.05;text-transform:uppercase">${esc(f.name)}</div></div></div>
   ${r?'':`<div data-act="fullcard">${photoHTML(f,316,104,false)}</div>`}
   <div><div style="font-family:${r?"'JetBrains Mono'":"'Barlow Condensed'"};font-weight:800;font-size:${r?32:42}px;line-height:1">${f.from?esc(f.from)+' → '+esc(f.to):'Route not listed'}</div><div style="font-size:14px;opacity:.8">${f.fc?esc(f.fc)+' to '+esc(f.tc)+' · ':''}${esc(f.type)}</div></div>
   ${f.prog!=null?`<div><div style="height:6px;background:${r?'#11402a':'#1d3a75'};border-radius:3px"><div style="width:${f.prog}%;height:6px;background:${r?'#3dff8a':'#f47a2a'};border-radius:3px"></div></div><div style="font-size:12px;opacity:.7;margin-top:3px">${esc(f.tripTxt)}</div></div>`:''}
   <div class="stat${r?'':' s3'}">${[['HEIGHT',f.ground?'On the ground':U.alt(f.alt)],['SPEED',U.spd(f.gs)],['FROM HOUSE',U.dist(f.dist)],['HEADING',dir(f.hdg)+(r?' '+String(Math.round(f.hdg)).padStart(3,'0')+'°':'')],[vtxt(f.vr).toUpperCase(),U.vr(f.vr)],['CALLSIGN',f.cs||'none'],['SQUAWK',f.sq||'none'],['TAIL / HEX',(f.tail||'?')+' · '+f.hex.toUpperCase()]].map(([k,v])=>`<div><small>${k}</small><b>${esc(v)}</b></div>`).join('')}</div>
   ${r?'':`<div class="pacts">${folHas(f)?'<button class="sbtn" data-act="folback">✈ You follow it. Open</button>':'<button class="sbtn fol" data-act="folthis">✈ Follow this flight</button>'}</div><div class="pacts"><button class="sbtn" data-act="fullcard">Full card</button><button class="sbtn" data-act="trip">Whole trip</button><button class="sbtn" data-act="log">Past flights</button></div>`}
   ${r?'<button class="sbtn logbtn" data-act="log">📖 Logbook · last 5 flights</button>':''}
   ${r?'':`<div style="font-size:11px;opacity:.6">${f.photo?'Photo: airport-data.com · ':''}Facts: adsbdb.com · live: adsb.fi</div>`}
  </div>`;
}
function renderMapUI(){
  const r=S.skin==='radar',p=sel&&PL.get(sel),f=p?facts(p):null;
  if(sel&&!p)sel=null;if(logFor&&logFor!==sel)logFor=null;
  const count=mapPlanes().length;
  const far=lastArea&&HOME&&miles(lastArea,home())>S.radius*3;
  view.innerHTML=`<div class="mapui">
    ${r?`<div style="position:absolute;left:16px;top:14px;font-family:'JetBrains Mono';color:#3dff8a;font-size:13px;letter-spacing:2px;line-height:1.6;text-shadow:0 0 6px #000">APPROACH RADAR · ${HOME?'HOME':'JFK'}<br><span style="color:#2a9a60">${count} CONTACTS · SWEEP ${S.sweep}s · ${clock()}</span></div>`
      :`<div class="bug"><span style="background:#f47a2a">LIVE</span><span style="background:#fff;color:#071634">AIRSPACE · ${count} PLANES</span><span style="background:#071634">${clock()}</span></div>`}
    ${S.altcol&&!r?`<div class="legend"><span><i style="background:#ff5a3d"></i>Under ${U.alt(3000)}</span><span><i style="background:#ffc53d"></i>${U.alt(3000)}–${U.alt(10000)}</span><span><i style="background:#5be37d"></i>${U.alt(10000)}–${U.alt(20000)}</span><span><i style="background:#5ec8ff"></i>Over ${U.alt(20000)}</span></div>`:''}
    ${COOLON&&!f?coolPanel():''}${f?(logFor===f.hex?logPanel(f):panel(f)):COOLON?'':btns(`${r?'':'<button class="sbtn" data-act="cool" style="background:#ffd21f;color:#071634">★ Cool planes</button>'}<button class="sbtn" data-act="home">⌂ House</button><button class="sbtn" data-act="table">▣ Cards</button><button class="sbtn" data-act="side">Side view</button>`)+(MAP&&MAP.getZoom()<5.5?`<div class="hint" style="left:70px">Showing planes within 250 nm of the middle of the map. Zoom in for more.</div>`:`<div class="hint" style="left:70px;${r?"background:#020a06;border-color:#3dff8a;color:#3dff8a;font-family:'JetBrains Mono';font-size:13px":''}">${r?'TAP A CONTACT FOR DETAILS':'Tap a plane for its facts · drag to explore the world'}</div>`)}
  </div>`;
  view.classList.add('passthru');wire();
}
function renderMap(){
  initMap();
  $('map').classList.add('on');$('map').classList.toggle('radar',S.skin==='radar');$('map').classList.toggle('sat',S.skin!=='radar');
  if(MAP){MAP.invalidateSize();$('map').classList.toggle('notags',!S.tags||MAP.getZoom()<8)}
  rc.style.display=S.skin==='radar'?'block':'none';
  renderMapUI();refreshMarkers();
  if(S.skin==='radar')radarLoop();
}

/* ---------- side view: every plane at its real height above the house, with the real air around it ---------- */
// the house is on the left and farther right is farther away, whatever the direction. Low heights are stretched so 600 ft and 2,000 ft look different. The air comes from geek.py on the Pi, once an hour
let AIR=null,airAsk=0,svRaf=0,svBg=null,svT0=0,svHits=[];const SVM=20,SV0=128,SVP=37,SVG=536,sv=$('sv'),svX=m=>SV0+m*SVP,svY=f=>SVG-Math.sqrt(Math.max(0,f)/45000)*440;
function jet(g,x,y,s,d,al){g.save();g.globalAlpha=al;g.translate(x,y);g.scale(s*d,s);const f=g.createLinearGradient(0,-7,0,8);f.addColorStop(0,'#ffffff');f.addColorStop(.6,'#dfe7f3');f.addColorStop(1,'#8d9cb5');g.fillStyle='#b4c0d3';g.beginPath();g.moveTo(-34,-3);g.lineTo(-47,-23);g.lineTo(-38,-23);g.lineTo(-20,-5);g.fill();g.fillStyle=f;g.beginPath();g.moveTo(-48,-4);g.quadraticCurveTo(-30,-7.5,0,-7.5);g.lineTo(30,-7.5);g.quadraticCurveTo(46,-6,51,1);g.quadraticCurveTo(46,6,30,6.5);g.lineTo(-10,6.5);g.quadraticCurveTo(-32,5,-48,-4);g.fill();g.fillStyle='#6c7c98';g.beginPath();g.moveTo(10,2);g.lineTo(-12,15);g.lineTo(-20,15);g.lineTo(-8,2);g.fill();g.fillStyle='#93a2bb';g.beginPath();g.roundRect(-2,7,17,7,3.5);g.fill();g.fillStyle='rgba(40,60,95,.75)';for(let i=0;i<13;i++)g.fillRect(-22+i*4.4,-3.6,2,2.6);g.beginPath();g.moveTo(41,-4);g.lineTo(46.5,-.8);g.lineTo(39,-.8);g.fill();g.restore();}
function airAt(f,k){const L=AIR&&AIR.d&&AIR.d.L;if(!L)return null;if(f<=L[0][0])return k===1&&AIR.d.ground!=null?AIR.d.ground+(L[0][1]-AIR.d.ground)*Math.max(0,f)/L[0][0]:L[0][k];for(let i=1;i<L.length;i++)if(f<=L[i][0]){const q=(f-L[i-1][0])/(L[i][0]-L[i-1][0]);let a=L[i-1][k],b=L[i][k];if(k===3){const D=((b-a+540)%360)-180;return (a+D*q+360)%360}return a+(b-a)*q}return L[L.length-1][k]}
function airPoll(){const n=nowMs();if(n<airAsk&&airAsk-n<9e5)return;airAsk=n+(AIR&&AIR.d?6e5:45e3);const h=home();fetch(`/weather/aloft?lat=${h.lat.toFixed(3)}&lon=${h.lon.toFixed(3)}`,{cache:'no-store'}).then(r=>r.json()).then(j=>{if(j.d){AIR=j;svBg=null}}).catch(()=>{})}
Promise.all([500,600,700].map(w=>document.fonts.load(w+' 40px Fig','8'))).then(()=>{svBg=null}).catch(()=>{});
const svDeg=v=>v==null?'':(Math.round(v)+'°').replace('-','\u2212');
function svText(g,s,x,y,z,w,al,a,col){if(a<=0||!s)return;g.globalAlpha=a==null?1:a;g.font=`${w||600} ${z}px Fig,Barlow,sans-serif`;g.textAlign=al||'left';g.fillStyle=col||'#fff';g.shadowColor='rgba(0,6,24,.75)';g.shadowBlur=z*.4;g.shadowOffsetY=1;g.fillText(s,x,y);g.shadowColor='transparent';g.shadowBlur=0;g.shadowOffsetY=0;g.globalAlpha=1}
function svBack(){const c=document.createElement('canvas');c.width=1024;c.height=600;const g=c.getContext('2d'),W=1024,H=600,s=g.createLinearGradient(0,60,0,560),A=AIR&&AIR.d,nt=isNight()||new Date(nowMs()).getHours()>=18||new Date(nowMs()).getHours()<6;
 (nt?[[0,'#02040f'],[.3,'#07132f'],[.62,'#12305f'],[.88,'#2a5486'],[1,'#466f98']]:[[0,'#050b22'],[.3,'#10296a'],[.62,'#2f6fc0'],[.88,'#86b9e2'],[1,'#cfe0ea']]).forEach(([k,q])=>s.addColorStop(k,q));g.fillStyle=s;g.fillRect(0,0,W,H);
 for(let i=0;i<(nt?150:70);i++){g.globalAlpha=(nt?.75:.5)*(1-i/(nt?170:70));g.fillStyle='#fff';g.fillRect((i*197)%W,(i*61)%(nt?330:170),1.5,1.5)}g.globalAlpha=1;
 const gr=g.createLinearGradient(0,SVG,0,600);gr.addColorStop(0,nt?'#101d31':'#20344e');gr.addColorStop(1,'#0a1422');g.fillStyle=gr;g.fillRect(0,SVG,W,H-SVG);g.fillStyle='rgba(255,255,255,.4)';g.fillRect(0,SVG,W,1.5);
 for(let m=1;m<=SVM;m++){const x=svX(m),b=m%5===0;g.fillStyle=`rgba(255,255,255,${b?.95:.45})`;g.fillRect(x-(b?1.5:.75),SVG,b?3:1.5,b?13:7);if(b){g.globalAlpha=.1;g.fillRect(x-.5,96,1,SVG-96);g.globalAlpha=1;svText(g,m+' miles',Math.min(x,W-42),SVG+34,19,600,'center',.95)}}
 g.fillStyle='#0a1422';g.strokeStyle='rgba(255,255,255,.55)';g.lineWidth=1.2;g.beginPath();for(const [x,y]of[[-10,0],[-10,-11],[-14,-11],[0,-23],[14,-11],[10,-11],[10,0]])g.lineTo(SV0+x,SVG+y);g.fill();g.stroke();g.fillStyle='#ffd27a';g.fillRect(SV0-6,SVG-9,4,4);g.fillRect(SV0+2,SVG-9,4,4);
 for(const f of[1000,2500,5000,10000,20000,30000,40000]){const y=svY(f);g.globalAlpha=.2;g.fillStyle='#fff';g.fillRect(SV0-12,y,W-SV0-(f>=5000?76:0),1);g.globalAlpha=1;svText(g,f.toLocaleString()+' ft',SV0-22,y+6,18,600,'right',.95);if(f>=5000)svText(g,svDeg(airAt(f,1)),W-18,y+8,23,700,'right')}
 if(A){if(A.freeze>700&&A.freeze<44000){const y=svY(A.freeze);g.strokeStyle='#d8f3ff';g.lineWidth=2;g.setLineDash([12,9]);g.beginPath();for(let x=SV0-12;x<=W;x+=8)g.lineTo(x,y+Math.sin(x*.012)*3);g.stroke();g.setLineDash([]);svText(g,'Freezing line, 32°',W-84,y-7,17,600,'right',.95,'#d8f3ff')}
  const J=A.L.filter(l=>l[0]>20000).sort((a,b)=>b[2]-a[2])[0];if(J&&J[2]>=60)svText(g,(J[2]>=90?'Jet stream, ':'Fastest wind, ')+J[2]+' mph',560,svY(J[0])-10,19,600,'center',.85,'#d6e9ff')}
 svText(g,'Your house',SV0,SVG+34,19,700,'center');if(A&&A.ground!=null)svText(g,svDeg(A.ground),SV0,SVG+55,17,600,'center',.9);svText(g,'How far away the plane is, in any direction',svX(10),SVG+57,16,500,'center',.8);
 const sd=g.createLinearGradient(0,0,0,92);sd.addColorStop(0,'rgba(3,9,24,.8)');sd.addColorStop(1,'rgba(3,9,24,0)');g.fillStyle=sd;g.fillRect(0,0,W,92);svText(g,'Side view',28,50,34,700);return svBg=c}
const svCloud=(()=>{let c;return()=>{if(c)return c;c=document.createElement('canvas');c.width=420;c.height=120;const q=c.getContext('2d');q.filter='blur(9px)';let s=5;const r=()=>(s=(s*16807)%2147483647)/2147483647;for(let i=0;i<34;i++){const x=50+r()*320,y=74-r()*34*Math.sin((x-50)/320*3.14);q.fillStyle=`rgba(${225+r()*30|0},${232+r()*20|0},250,.34)`;q.beginPath();q.arc(x,y,16+r()*20,0,7);q.fill()}return c}})();
function svList(){const h=home(),k=69.1*Math.cos(h.lat*Math.PI/180);return[...PL.values()].filter(p=>!p.ground&&p.alt>250&&passes(p)).map(p=>{const q=pos(p),e=(q.lon-h.lon)*k,n=(q.lat-h.lat)*69.1;const m=Math.hypot(e,n),c=(Math.sin(p.trk*Math.PI/180)*e+Math.cos(p.trk*Math.PI/180)*n)/Math.max(.01,m);return{p,e,n,m,c}}).filter(q=>q.m<=SVM).sort((a,b)=>a.m-b.m).slice(0,14)}
const svWay=q=>['north','northeast','east','southeast','south','southwest','west','northwest'][Math.round(((Math.atan2(q.e,q.n)*180/Math.PI)+360)%360/45)%8],svFar=q=>q.m<.6?'right over your house':(q.m<9.95?q.m.toFixed(1).replace('.0',''):Math.round(q.m))+(q.m>=.95&&q.m<1.05?' mile ':' miles ')+svWay(q),svFt=f=>(f>=1000?Math.round(f/100)*100:Math.round(f/50)*50).toLocaleString()+' ft';
function sideDraw(now){svRaf=0;if(S.mode!=='side'||(FOL&&FOL.on)){return}svRaf=setTimeout(()=>requestAnimationFrame(sideDraw),62);if(alertOn||showSet||document.hidden)return;const g=sv.getContext('2d'),W=1024,t=(now-svT0)/1000,A=AIR&&AIR.d;g.drawImage(svBg||svBack(),0,0);
 const cc=A?A.cloud:[0,0,0];[[0,4200,3],[1,13500,3],[2,27500,3]].forEach(([i,f,n])=>{const v=(cc[i]||0)/100;if(v<.12)return;const N=Math.round(1+v*5);for(let j=0;j<N;j++){const z=(i===2?300:260)+((j*83)%5)*34,x=((j*1024/N*1.25+i*170+t*(4+i*5))%(W+400))-400;g.globalAlpha=(i===2?.34:.72)*(.55+.45*v);g.drawImage(svCloud(),x,svY(f+((j*37)%7-3)*(i?420:300))-z*.17,z,z*(i===2?.17:.27))}});g.globalAlpha=1;
 const Q=svList();svHits=[];if(sel&&!Q.some(q=>q.p.hex===sel))sel=null;const used=[];
 const pts=Q.map(q=>{const x=svX(q.m),y=svY(q.p.alt);return{...q,x,y,d:q.c>=0?1:-1,sq:Math.max(.5,Math.abs(q.c)),z:({A1:.36,A2:.44,A3:.6,A4:.66,A5:.78}[q.p.cat]||.58)}});pts.forEach(q=>{q.f=facts(q.p);const on=q.p.hex===sel,name=(q.f.pvt?q.p.r||'Private plane':(q.f.al+' '+q.f.fn).trim()).replace(/ (Airlines|Air Lines|Airways)\b/,''),sub=svFt(q.p.alt)+', '+svFar(q),w=Math.max(name.length*9.6,sub.length*7.9),lx=Math.max(SV0+26+w/2,Math.min(1014-w/2,q.x)),free=by=>by>112&&by<SVG-24&&!used.some(u=>Math.abs(u.x-lx)<(u.w+w)/2+10&&Math.abs(u.y-by)<46)&&!pts.some(u=>u!==q&&Math.abs(u.x-lx)<w/2+30&&u.y>by-28&&u.y<by+34);
  // keep a label on the side it was last time, so it doesn't jump back and forth
  const B=[q.y+30,q.y-40],o=q.p.svl===1?[1,0]:[0,1],k=o.find(i=>free(B[i]));q.lab=on||k!=null;if(k!=null)q.p.svl=k;q.by=B[k??0];q.name=name;q.sub=sub;q.lx=lx;if(q.lab)used.push({x:lx,y:q.by,w});q.w=w;svHits.push(q)});
 for(const q of[...svHits].sort((a,b)=>(a.p.hex===sel)-(b.p.hex===sel)||b.m-a.m)){const on=q.p.hex===sel,a=(sel&&!on?.4:1)*Math.min(1,t*2);if(q.p.alt>26000&&(airAt(q.p.alt,1)??0)<-38){const L=250*q.sq,x1=q.x-q.d*44*q.z*q.sq,x0=x1-q.d*L,c=g.createLinearGradient(x0,0,x1,0);c.addColorStop(0,'rgba(255,255,255,0)');c.addColorStop(1,'rgba(255,255,255,.5)');g.fillStyle=c;g.globalAlpha=a;for(const o of[-2,3])g.fillRect(Math.min(x0,x1),q.y+o,L,2);g.globalAlpha=1}
  g.globalAlpha=a*(on?1:.42);g.strokeStyle=on?'#ff8a3c':'#fff';g.lineWidth=on?2.5:1.3;g.setLineDash(on?[]:[3,5]);g.beginPath();g.moveTo(q.x,q.y+7);g.lineTo(q.x,SVG);g.stroke();g.setLineDash([]);g.globalAlpha=a;g.fillStyle=on?'#ff8a3c':'#fff';g.beginPath();g.arc(q.x,SVG,on?5:3,0,7);g.fill();g.globalAlpha=1;
  if(on){g.strokeStyle='#ff8a3c';g.lineWidth=3;g.beginPath();g.ellipse(q.x,q.y-2,46,24,0,0,7);g.stroke()}
  g.save();g.translate(q.x,q.y);const up=Math.max(-9,Math.min(9,q.p.vr/170));g.rotate(-up*Math.PI/180*q.d);g.scale(q.sq,1);jet(g,0,0,q.z,q.d,a);g.restore();
  if(q.lab&&!on){g.globalAlpha=a*.5;g.fillStyle='#06122c';g.beginPath();g.roundRect(q.lx-q.w/2-7,q.by-18,q.w+14,44,9);g.fill();g.globalAlpha=1;svText(g,q.name,q.lx,q.by,17,700,'center',a);svText(g,q.sub,q.lx,q.by+19,15.5,600,'center',a,'#ffe2a8')}
  if(on){const f=q.f,o=airAt(q.p.alt,1),ws=airAt(q.p.alt,2),wd=airAt(q.p.alt,3),tail=ws==null?null:-ws*Math.cos((wd-q.p.trk)*Math.PI/180),cty=x=>x&&(x.municipality||x.name)||'',L=[[q.name,23,700],[f.o&&f.d?cty(f.o)+' to '+cty(f.d):f.type,19,600],[Math.round(q.p.alt/100)*100>=1000?svFt(q.p.alt).replace('ft','feet')+' up, '+(q.p.vr>300?'climbing':q.p.vr<-300?'coming down':'level'):svFt(q.p.alt).replace('ft','feet')+' up',19,500],[svFar(q)==='right over your house'?'Right over your house':svFar(q)+' of your house',19,500],...(o!=null?[[svDeg(o)+' outside the window',19,600,'#ffe2a8']]:[]),...(tail==null||Math.abs(tail)<8?[]:[[Math.round(Math.abs(tail))+' mph wind '+(tail>0?'pushing it along':'slowing it down'),19,500]]),[Math.round(q.p.gs*1.15078)+' mph over the ground',19,500]];
   g.font='700 23px Fig';let w=0;for(const l of L){g.font=`${l[2]} ${l[1]}px Fig`;w=Math.max(w,g.measureText(l[0]).width)}w=Math.min(420,w+38);const h=26+L.length*28,X=q.x+62+w>W-10?q.x-62-w:q.x+62,Y=Math.max(84,Math.min(520-h,q.y-h/2));g.fillStyle='rgba(8,21,47,.95)';g.beginPath();g.roundRect(Math.max(8,X),Y,w,h,14);g.fill();L.forEach((l,i)=>svText(g,l[0],Math.max(8,X)+18,Y+34+i*28,l[1],l[2],'left',1,l[3]))}}
 if(!Q.length)svText(g,'No planes within '+SVM+' miles right now',512,300,27,600,'center',.95);else if(t<9&&!sel)svText(g,'Tap a plane to see where it is going',512,82,17,500,'center',.8*Math.min(1,9-t));if(!A&&t>6)svText(g,'No temperatures right now',W-28,92,16,500,'right',.7)}
function renderSide(){airPoll();sv.style.display='block';view.innerHTML=`<div class="svui"><button class="sbtn" data-act="table">Cards</button><button class="sbtn" data-act="map">Map</button><button class="sbtn on">Side view</button></div>`+btns('');if(!svRaf){svT0=performance.now();svBg=null;svRaf=requestAnimationFrame(sideDraw)}}
sv.onclick=e=>{const b=sv.getBoundingClientRect(),x=(e.clientX-b.left)/b.width*1024,y=(e.clientY-b.top)/b.height*600;let m=null,n=66;for(const q of svHits){const d=Math.min(Math.hypot(q.x-x,q.y-y),q.lab?Math.hypot((q.lx-x)*.6,q.by+8-y):1e9);if(d<n){n=d;m=q}}sel=m&&m.p.hex!==sel?m.p.hex:null};
setInterval(()=>{if(S.mode==='side'){airPoll();svBg=null;if(!svRaf)renderSide()}},6e4);

/* ---------- radar scope ---------- */
let sweep=0,lastT=0,raf=0;
const reduce=matchMedia('(prefers-reduced-motion: reduce)');
function radarLoop(t){
  cancelAnimationFrame(raf);
  if(!MAP||S.mode!=='map'||S.skin!=='radar'||showSet){return}
  if(window.FT_PAUSED){raf=requestAnimationFrame(radarLoop);return} // web preview scrolled out of sight
  t=t||performance.now();
  const x=rc.getContext('2d'),dt=lastT?Math.min(.1,(t-lastT)/1000):0;lastT=t;
  if(!reduce.matches)sweep=(sweep+dt*360/S.sweep)%360;
  x.clearRect(0,0,1024,600);
  const h=home(),hp=MAP.latLngToContainerPoint([h.lat,h.lon]),HX=hp.x,HY=hp.y;
  const e=MAP.latLngToContainerPoint([travel(h,90,1).lat,travel(h,90,1).lon]),PXMI=Math.max(.01,Math.hypot(e.x-HX,e.y-HY));
  x.strokeStyle='rgba(61,255,138,.35)';x.lineWidth=1;x.fillStyle='rgba(61,255,138,.7)';x.font='12px "JetBrains Mono"';
  if(S.rings){const step=PXMI*5<40?(PXMI*50<40?250:50):5;for(let r=step,k=0;r*PXMI<1300&&k<12;r+=step,k++){x.beginPath();x.arc(HX,HY,r*PXMI,0,7);x.stroke();x.fillText(U.dist(r).toUpperCase(),HX+4,HY-r*PXMI-4)}}
  const Rr=Math.min(S.radius*PXMI+12,Math.max(1024,600));
  for(let d=0;d<360;d+=10){const a=(d-90)*R,r0=d%30?Rr-8:Rr-18;x.beginPath();x.moveTo(HX+Math.cos(a)*r0,HY+Math.sin(a)*r0);x.lineTo(HX+Math.cos(a)*Rr,HY+Math.sin(a)*Rr);x.stroke();if(d%30===0)x.fillText(String(d).padStart(3,'0'),HX+Math.cos(a)*(Rr+16)-12,HY+Math.sin(a)*(Rr+16)+4)}
  if(S.rwy){x.save();x.setLineDash([8,6]);x.strokeStyle='rgba(61,255,138,.5)';for(const E of RWY){const a=MAP.latLngToContainerPoint([E[1],E[2]]),o=travel({lat:E[1],lon:E[2]},(E[3]+180)%360,8),b=MAP.latLngToContainerPoint([o.lat,o.lon]);x.beginPath();x.moveTo(a.x,a.y);x.lineTo(b.x,b.y);x.stroke()}x.restore()}
  const jp=MAP.latLngToContainerPoint([JFK.lat,JFK.lon]);x.strokeStyle='rgba(61,255,138,.85)';x.lineWidth=3;x.beginPath();x.moveTo(jp.x-16,jp.y+12);x.lineTo(jp.x+16,jp.y-10);x.moveTo(jp.x-12,jp.y-10);x.lineTo(jp.x+14,jp.y+12);x.stroke();x.lineWidth=1;
  x.fillStyle='#3dff8a';x.font='600 13px "JetBrains Mono"';x.fillText(S.icao?'KJFK':'JFK',jp.x-14,jp.y+30);
  if(!reduce.matches){const a=(sweep-90)*R,tail=S.glow==='long'?80:40;
    for(let k=0;k<tail;k+=2){const a0=a-k*R;x.beginPath();x.moveTo(HX,HY);x.arc(HX,HY,1400,a0-2*R,a0);x.closePath();x.fillStyle=`rgba(61,255,138,${.2*(1-k/tail)})`;x.fill()}
    x.strokeStyle='rgba(160,255,200,.9)';x.lineWidth=2;x.beginPath();x.moveTo(HX,HY);x.lineTo(HX+Math.cos(a)*1400,HY+Math.sin(a)*1400);x.stroke();x.lineWidth=1}
  x.fillStyle='#e9fff1';x.beginPath();x.moveTo(HX,HY-9);x.lineTo(HX+8,HY+6);x.lineTo(HX-8,HY+6);x.closePath();x.fill();
  const showTags=MAP.getZoom()>=8&&S.tags;
  for(const p of mapPlanes()){
    const P=pos(p),q=MAP.latLngToContainerPoint([P.lat,P.lon]);if(q.x<-40||q.y<-40||q.x>1064||q.y>640)continue;
    const ang=((Math.atan2(q.y-HY,q.x-HX)/R+90)+360)%360,since=reduce.matches?0:((sweep-ang)+360)%360;
    const glow=Math.max(S.glow==='long'?.4:.22,1-since/360*1.2),col=S.altcol?altColor(p.alt):(p.emerg||/^7[567]00$/.test(p.sq))?'#ff4040':'#3dff8a',isSel=sel===p.hex;
    if(S.trails&&showTags){x.globalAlpha=.3;x.fillStyle=col;for(const tq of p.trail){const z=MAP.latLngToContainerPoint(tq);x.fillRect(z.x-2,z.y-2,4,4)}x.globalAlpha=1}
    x.save();x.globalAlpha=glow;x.shadowColor=col;x.shadowBlur=showTags?14:4;x.fillStyle=isSel?'#fff':col;x.beginPath();x.arc(q.x,q.y,showTags?6:3,0,7);x.fill();x.restore();
    if(!showTags)continue;
    x.save();x.globalAlpha=glow;x.strokeStyle=col;const hx=Math.sin(p.trk*R),hy=-Math.cos(p.trk*R),vl=S.vec?p.gs*1.15078/60*PXMI:22;
    x.beginPath();x.moveTo(q.x,q.y);x.lineTo(q.x+hx*vl,q.y+hy*vl);x.stroke();x.beginPath();x.moveTo(q.x+8,q.y-8);x.lineTo(q.x+20,q.y-20);x.stroke();
    x.globalAlpha=Math.max(.6,glow);x.fillStyle=isSel?'#fff':col;x.font='700 13px "JetBrains Mono"';x.fillText(p.cs||p.hex.toUpperCase(),q.x+22,q.y-26);x.font='12px "JetBrains Mono"';
    x.fillText(String(Math.round(p.alt/100)).padStart(3,'0')+' '+String(Math.round(p.gs)).padStart(3,'0')+(p.vr>250?' ↑':p.vr<-250?' ↓':'')+(S.blocks?' '+p.sq:''),q.x+22,q.y-12);x.restore();
  }
  raf=requestAnimationFrame(radarLoop);
}

/* ---------- extra modes ---------- */
const navy='background:#071634;color:#fff';
const H1=(t,sub)=>`<div style="display:flex;font-family:'Barlow Condensed';font-weight:700;font-size:20px;letter-spacing:1px"><span style="background:#f47a2a;padding:6px 14px">${t}</span><span style="background:#fff;color:#071634;padding:6px 14px">${sub}</span><span style="background:#0d2a63;padding:6px 14px">${clock()}</span></div>`;
const backBtns=()=>btns(`<button class="sbtn" data-act="table">▣ Cards</button>`);
function renderSpotter(){
  const h=home();let best=null,bd=1e9;
  for(const p of PL.values()){if(p.ground||!passes(p))continue;const P=pos(p),d=miles(h,P),slant=Math.hypot(d,p.alt/5280);if(slant<bd){bd=slant;best=p}}
  if(!best){view.innerHTML=`<div class="card" style="${navy};padding:28px 36px">${H1('SPOTTER','LOOK UP')}<div style="font-family:'Barlow Condensed';font-weight:800;font-size:80px;margin-top:120px">NO PLANES IN SIGHT</div><div style="font-size:24px;color:#b9c6e4">${lastOK?'Nothing flying close to the house right now.':'Getting the live plane data…'}</div>${backBtns()}${credit}</div>`;return}
  const f=facts(best);want(best,true);
  const brg=bearing(h,f.pos),elev=Math.atan2(best.alt,Math.max(1,f.dist*5280))/R,fists=Math.max(1,Math.round(elev/10));
  view.innerHTML=`<div class="card" style="${navy};padding:28px 36px">${H1('SPOTTER','LOOK UP NOW')}
   <div style="display:flex;gap:40px;align-items:center;margin-top:18px">
    <svg width="400" height="400" viewBox="0 0 400 400" role="img" aria-label="Compass pointing ${dir(brg)}" style="flex:none">
     <circle cx="200" cy="200" r="190" fill="#0d2a63" stroke="#f47a2a" stroke-width="4"/><circle cx="200" cy="200" r="150" fill="none" stroke="#1d3a75" stroke-width="2"/>
     <g font-family="Barlow Condensed" font-weight="800" font-size="34" fill="#fff" text-anchor="middle"><text x="200" y="44">N</text><text x="372" y="212">E</text><text x="200" y="384">S</text><text x="28" y="212">W</text></g>
     <g transform="rotate(${Math.round(brg)} 200 200)"><path d="M200 62 L228 200 L200 184 L172 200 Z" fill="#f47a2a"/><path d="M200 338 L218 200 L200 214 L182 200 Z" fill="#1d3a75"/></g>
     <circle cx="200" cy="200" r="12" fill="#fff"/></svg>
    <div style="flex:1;min-width:0">
     <div style="font-family:'Barlow Condensed';font-weight:800;font-size:${dir(brg).length>6?80:96}px;line-height:.9">LOOK ${dir(brg).toUpperCase()}</div>
     <div style="font-family:'Barlow Condensed';font-weight:800;font-size:54px;color:#f47a2a;line-height:1.1">${Math.round(elev)}° UP</div>
     <div style="font-size:20px;color:#b9c6e4;margin-top:4px">${elev>75?'Almost straight overhead':elev<5?'Low, just above the horizon':`About ${fists} fist${fists>1?'s':''} above the horizon, held at arm's length`}</div>
     <div style="display:flex;gap:14px;align-items:center;margin-top:22px">${logoHTML(f,64)}<div style="min-width:0"><div style="font-family:'Barlow Condensed';font-weight:800;font-size:32px;line-height:1">${esc(f.name.toUpperCase())}</div><div style="font-size:18px;color:#b9c6e4">${esc(f.type)} · ${U.dist(f.dist)} away · ${U.alt(f.alt)}</div></div></div>
    </div></div>${backBtns()}${credit}</div>`;
}
/* today's numbers, kept on the Pi */
const today=()=>{const d=new Date(nowMs());return d.getFullYear()+'-'+(d.getMonth()+1)+'-'+d.getDate()};
let ST=load('ft.stats',null);
function stNew(){return{day:today(),seen:{},airlines:{},hours:Array(24).fill(0),hi:null,fast:null,catchOf:null,big:null}}
if(!ST||ST.day!==today())ST=stNew();
function countStats(){
  if(ST.day!==today())ST=stNew();
  let changed=false;
  for(const p of PL.values()){
    if(p.test||p.ground)continue;const d=miles(home(),pos(p));if(d>S.radius)continue;
    const f=facts(p);
    if(!ST.seen[p.hex]){ST.seen[p.hex]=1;ST.hours[new Date(nowMs()).getHours()]++;const al=f.pvt?'Private':f.mil?'Military':f.al;if(al!=='Unknown airline')ST.airlines[al]=(ST.airlines[al]||0)+1;changed=true}
    if(!ST.hi||p.alt>ST.hi.v){ST.hi={v:p.alt,l:f.name};changed=true}
    if(!ST.fast||p.gs>ST.fast.v){ST.fast={v:p.gs,l:f.name};changed=true}
    if(f.rare&&!ST.catchOf){ST.catchOf={l:(f.mil&&f.al!=='Military'?f.al+' ':'')+f.type,t:nowMs()};changed=true}
    if(f.heavy&&(!ST.big||RARE.test(f.icaoType))){if(!ST.big||ST.big.l!==f.al+' '+f.type){ST.big={l:f.al+' '+f.type};changed=true}}
  }
  if(changed)save('ft.stats',ST);
}
function bars(rows,max,col){return rows.map(([k,v])=>`<div style="display:grid;grid-template-columns:150px 1fr 44px;gap:10px;align-items:center;font-size:17px;font-weight:600"><span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(k)}</span><span style="height:14px;background:#0d2a63"><span style="display:block;height:14px;width:${v/max*100}%;background:${col}"></span></span><span style="text-align:right">${v}</span></div>`).join('')}
function renderStats(){
  const seen=Object.keys(ST.seen).length,top=Object.entries(ST.airlines).sort((a,b)=>b[1]-a[1]).slice(0,5);
  const h0=6,hn=Math.max(h0+1,new Date(nowMs()).getHours()+1),hrs=ST.hours.slice(h0,hn),mx=Math.max(1,...hrs);
  view.innerHTML=`<div class="card" style="${navy};padding:28px 36px">${H1('TODAY','NEAR THE HOUSE')}
   <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:20px;font-family:'Barlow Condensed'">${[['PLANES SEEN',n(seen)],['AIRLINES',n(Object.keys(ST.airlines).length)],['HIGHEST',ST.hi?U.alt(ST.hi.v):'—'],['FASTEST',ST.fast?U.spd(ST.fast.v):'—']].map(([k,v])=>`<div style="background:rgba(255,255,255,.07);border-top:4px solid #f47a2a;padding:8px 14px"><div style="font-size:15px;letter-spacing:2px;color:#b9c6e4;font-weight:600">${k}</div><div style="font-size:44px;font-weight:800;line-height:1.05">${esc(v.toUpperCase())}</div></div>`).join('')}</div>
   <div style="display:grid;grid-template-columns:1fr 1fr;gap:32px;margin-top:22px">
    <div><div style="font-family:'Barlow Condensed';font-weight:700;font-size:20px;letter-spacing:2px;color:#f47a2a;margin-bottom:8px">TOP AIRLINES</div><div style="display:grid;gap:8px">${top.length?bars(top,top[0][1],'#f47a2a'):'<div style="color:#b9c6e4">Counting…</div>'}</div></div>
    <div><div style="font-family:'Barlow Condensed';font-weight:700;font-size:20px;letter-spacing:2px;color:#f47a2a;margin-bottom:8px">PLANES PER HOUR, 6 AM TO NOW</div>
     <div style="display:flex;align-items:flex-end;gap:5px;height:150px">${hrs.map(v=>`<span style="flex:1;height:${Math.max(2,v/mx*100)}%;background:#fff;opacity:.85"></span>`).join('')}</div>
     <div style="display:flex;justify-content:space-between;font-size:14px;color:#b9c6e4;margin-top:4px"><span>6 AM</span><span>NOW</span></div></div>
   </div>
   <div style="margin-top:16px;font-size:18px;color:#b9c6e4">Catch of the day: <b style="color:#fff">${ST.catchOf?esc(ST.catchOf.l)+' at '+hhmm(ST.catchOf.t):'nothing rare yet'}</b>${ST.big?' · Biggest: <b style="color:#fff">'+esc(ST.big.l)+'</b>':''}</div>
   <div style="font-size:13px;color:#8ea0c6;margin-top:6px">Counted on this screen since midnight, within ${U.dist(S.radius)} of the house, while the tracker was showing.</div>
   ${backBtns()}</div>`;
}
function renderBoard(){
  const J=JFK,arr=[],dep=[];
  for(const p of PL.values()){if(p.test)continue;const f=facts(p);
    if(f.to==='JFK'||f.to==='KJFK'){if(!p.ground){const d=miles(f.pos,J);arr.push([d,f])}}
    else if(f.from==='JFK'||f.from==='KJFK'){const d=miles(f.pos,J);if(d<200)dep.push([d,f])}}
  arr.sort((a,b)=>a[0]-b[0]);dep.sort((a,b)=>a[0]-b[0]);
  const aRows=arr.slice(0,6).map(([d,f])=>[hhmm(nowMs()+d/Math.max(150,f.gs*1.15078)*3600e3),f.code+' '+(f.fn||''),f.from,f.fc,f.icaoType,d<10&&f.alt<3000?'On final':d<40?'Approach':'On the way']);
  const dRows=dep.slice(0,6).map(([d,f])=>['',f.code+' '+(f.fn||''),f.to,f.tc,f.icaoType,f.ground?'Taxiing':d<15?'Took off':'Climbing out']);
  const col=(t,rows,first)=>`<div><div style="font-family:'Barlow Condensed';font-weight:800;font-size:26px;letter-spacing:2px;color:#f47a2a;margin-bottom:8px">${t}</div>${rows.length?rows.map(r=>`<div style="display:grid;grid-template-columns:70px 96px 1fr 56px 96px;gap:8px;align-items:center;padding:9px 0;border-bottom:1px solid #1d3a75;font-size:17px"><b>${esc(r[0])}</b><b style="font-family:'Barlow Condensed';font-size:22px;white-space:nowrap">${esc(r[1])}</b><span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis"><b style="font-family:'Barlow Condensed';font-size:24px">${esc(r[2]||'---')}</b> <span style="color:#b9c6e4;font-size:14px">${esc(r[3]||'')}</span></span><span style="color:#b9c6e4">${esc(r[4])}</span><span style="color:${/Took|final/.test(r[5])?'#5be37d':'#fff'};font-weight:700">${esc(r[5])}</span></div>`).join(''):`<div style="color:#b9c6e4;font-size:18px;padding:10px 0">${lastOK?'None in the air nearby right now.':'Getting the live data…'}</div>`}</div>`;
  view.innerHTML=`<div class="card" style="${navy};padding:28px 36px">${H1(S.icao?'KJFK':'JFK','ARRIVALS AND DEPARTURES')}<div style="display:grid;grid-template-columns:1fr 1fr;gap:28px;margin-top:20px">${col('ARRIVING',aRows)}${col('LEAVING',dRows)}</div>
   <div style="position:absolute;left:36px;bottom:16px;font-size:13px;color:#8ea0c6">Planes in the air within about 50 miles. Arrival times are estimates from speed and distance. Routes from adsbdb.com.</div>${backBtns()}</div>`;
  PL.forEach(p=>{if(!p.ground&&miles(p,JFK)<45)want(p)});
}
function activeRunways(){ // worked out from planes landing and taking off right now
  const land={},off={},lined=[];
  for(const p of PL.values()){if(p.test||p.ground||p.alt>4000)continue;const P=pos(p);
    for(const E of RWY){const th={lat:E[1],lon:E[2]},d=miles(P,th);if(d>12)continue;
      const diff=Math.abs(((p.trk-E[3]+540)%360)-180);if(diff>20)continue;
      const off2=Math.abs(((bearing(th,P)-(E[3]+180)%360+540)%360)-180);
      if(p.vr<-200&&off2<12){land[E[0]]=(land[E[0]]||0)+1;lined.push([p,E[0],d])}
      else if(p.vr>200&&d<8&&Math.abs(((bearing(th,P)-E[3]+540)%360)-180)<25)off[E[0]]=(off[E[0]]||0)+1;}}
  const pick=o=>Object.entries(o).sort((a,b)=>b[1]-a[1]).map(x=>x[0]);
  return{land:pick(land),off:pick(off),lined:lined.sort((a,b)=>a[2]-b[2])};
}
function renderRunway(){
  const A=activeRunways(),on=new Set([...A.land.slice(0,2),...A.off.slice(0,2)]);
  // runway drawing from real coordinates
  const pts=RWY.map(E=>[E[1],E[2]]),la=pts.map(p=>p[0]),lo=pts.map(p=>p[1]);
  const minLa=Math.min(...la),maxLa=Math.max(...la),minLo=Math.min(...lo),maxLo=Math.max(...lo),k=Math.cos(40.64*R);
  const sc=Math.min(400/((maxLo-minLo)*k),330/(maxLa-minLa));
  const X=lon=>50+(lon-minLo)*k*sc,Y=lat=>380-(lat-minLa)*sc;
  const rw=RWY_PAIRS.map(([a,b])=>{const P=RWY.find(x=>x[0]===a),Q=RWY.find(x=>x[0]===b),lit=on.has(a)||on.has(b);
    return `<line x1="${X(P[2])}" y1="${Y(P[1])}" x2="${X(Q[2])}" y2="${Y(Q[1])}" stroke="${lit?'#f47a2a':'#5b6f99'}" stroke-width="${lit?16:12}"/>`+
     [P,Q].map(E=>{const o=travel({lat:E[1],lon:E[2]},(E[3]+180)%360,.35);return `<text x="${X(o.lon)}" y="${Y(o.lat)+7}" fill="${on.has(E[0])?'#ffd08a':'#fff'}" font-family="Barlow Condensed" font-weight="800" font-size="20" text-anchor="middle">${E[0]}</text>`}).join('')}).join('');
  const big=(t,v,st)=>`<div style="${st};padding:10px 16px"><div style="font-family:'Barlow Condensed';font-weight:700;font-size:16px;letter-spacing:2px">${t}</div><div style="font-family:'Barlow Condensed';font-weight:800;font-size:${v.length>8?40:60}px;line-height:1">${esc(v)}</div></div>`;
  view.innerHTML=`<div class="card" style="${navy};padding:28px 36px">${H1(S.icao?'KJFK':'JFK','RUNWAYS IN USE')}
   <div style="display:flex;gap:30px;margin-top:16px">
    <svg width="500" height="430" viewBox="0 0 500 430" role="img" aria-label="Drawing of JFK's four runways" style="flex:none"><rect width="500" height="430" fill="#0d2a63"/>${rw}
     <text x="16" y="22" fill="#b9c6e4" font-family="Barlow" font-size="13">Drawn from the real runway positions · north is up</text></svg>
    <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:14px">
     ${big('LANDING ON',A.land.slice(0,2).join(' & ')||'NOT SURE YET','background:#f47a2a')}
     ${big('TAKING OFF FROM',A.off.slice(0,2).join(' & ')||'NOT SURE YET','background:#fff;color:#071634')}
     <div style="font-family:'Barlow Condensed';font-weight:700;font-size:18px;letter-spacing:2px;color:#f47a2a">LINED UP TO LAND</div>
     ${A.lined.slice(0,4).map(([p,r,d])=>{const f=facts(p);return `<div style="display:flex;justify-content:space-between;gap:10px;font-size:18px;font-weight:600;border-bottom:1px solid #1d3a75;padding-bottom:6px"><span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(f.name)} · ${esc(r)}</span><span style="white-space:nowrap">${U.dist(d)} out</span></div>`}).join('')||'<div style="color:#b9c6e4">No one on final right now.</div>'}
     <div style="font-size:14px;color:#b9c6e4">Worked out from the planes landing and taking off right now, so it's a good guess, not the official airport announcement.</div>
    </div></div>${backBtns()}</div>`;
}

/* ---------- alerts ---------- */
let lastTouch=0;document.addEventListener('pointerdown',()=>{lastTouch=nowMs()},true);
let alertOn=false,alertQ=[],alertBack=null,forceBroadcast=false,alertTimer=0;
const ALERTED=load('ft.alerted',{});
function alertKind(f){
  if(S.alEmerg&&f.emerg)return'EMERGENCY SQUAWK NEAR THE HOUSE';
  if(S.alRare&&f.mil)return'MILITARY PLANE NEAR THE HOUSE';
  if(S.alRare&&f.rare)return'RARE PLANE NEAR THE HOUSE';
  return'';
}
function checkAlerts(){
  const d=today();for(const k in ALERTED)if(ALERTED[k]!==d)delete ALERTED[k];
  for(const p of PL.values()){
    if(p.test||p.ground)continue;const f=facts(p);if(f.dist>S.radius)continue;
    const kind=alertKind(f);
    if(kind&&!ALERTED[p.hex]){ALERTED[p.hex]=d;save('ft.alerted',ALERTED);want(p,true);alertQ.push([p.hex,kind])}
  }
  if(!alertOn&&!showSet&&!picking&&alertQ.length&&(nowMs()-lastTouch>45000||(alertQ[0][2]&&alertQ[0][2].now))){ /* never interrupt someone using the screen, except for the watch list */const [hex,kind,opt]=alertQ.shift();const p=PL.get(hex);if(p)showAlert(p,kind,opt)}
}
function toast(t){scr.querySelectorAll('.toast').forEach(x=>x.remove());const el=document.createElement('div');el.className='toast';el.textContent=t;scr.appendChild(el);setTimeout(()=>el.remove(),6000)}
let AC=null;
function chime(){if(!S.chime||isNight())return;try{AC=AC||new (window.AudioContext||window.webkitAudioContext)();const t=AC.currentTime;
  [[880,0],[660,.28],[880,.56],[660,.84]].forEach(([fq,s])=>{const o=AC.createOscillator(),g=AC.createGain();o.type='square';o.frequency.value=fq;g.gain.setValueAtTime(0,t+s);g.gain.linearRampToValueAtTime(.12,t+s+.02);g.gain.exponentialRampToValueAtTime(.001,t+s+.25);o.connect(g).connect(AC.destination);o.start(t+s);o.stop(t+s+.3)})}catch(e){}}
const LEDC={red:'ff0000',gold:'ffc93c',blue:'3da5ff',rainbow:'000000'};
function showAlert(p,kind,opt){
  opt=opt||{};const f=facts(p);
  const led={gold:'#ffc93c',red:'#ff1f1f',blue:'#3da5ff',rainbow:'linear-gradient(90deg,#ff3d3d,#ffc93c,#5be37d,#3da5ff,#b06bff)'}[S.led]||'#ff1f1f';
  const glowc=S.led==='rainbow'?'#ff1f1f':led;
  alertOn=true;clearTimeout(timer);
  if(KIOSK||!TESTING)fetch('/led?fx=alert&c='+(opt.led||LEDC[S.led]||'ff0000')).catch(()=>{});
  chime();
  const ov=document.createElement('div');ov.className='alertov'+(opt.cls?' '+opt.cls:'');
  const big=opt.big||(f.mil||f.rare?f.type:f.name);
  ov.innerHTML=`<div class="led" style="top:0;background:${led};box-shadow:0 0 40px 12px ${glowc}aa"></div><div class="led" style="bottom:0;background:${led};box-shadow:0 0 40px 12px ${glowc}aa"></div>
   ${f.watch?`<img src="${window.FT_MINE?window.FT_MINE(f.watch.reg):'/air/mine?reg='+encodeURIComponent(f.watch.reg)}" alt="" style="max-height:190px;max-width:340px;border-radius:10px;border:3px solid #fff;box-shadow:0 0 30px rgba(0,0,0,.6)" onerror="this.remove()">`:''}
   <div style="background:${opt.pill||'#ff2a2a'};color:#fff;padding:8px 18px;border-radius:999px;font-weight:800;letter-spacing:2px">${esc(kind)}</div>
   <div style="font-family:'Barlow Condensed';font-weight:800;font-size:${big.length>22?64:88}px;line-height:1;text-transform:uppercase">${esc(big)}</div>
   <div style="font-size:24px;font-weight:600;color:#ff8a8a">${esc(f.al)}${f.cs?' · callsign '+esc(f.cs):''}${f.emerg?' · squawk '+esc(f.sq):''}</div>
   <div style="font-size:20px;color:#f1d6d6">${f.ground?'On the ground':U.alt(f.alt)} · ${U.spd(f.gs)} · ${f.dist>30?'near '+esc(nearCity(f.pos))+(f.to?' · going to '+esc(f.tc||f.to):''):'look '+dir(bearing(home(),f.pos)).toLowerCase()}</div>
   <div style="font-size:15px;color:#f1d6d6;margin-top:10px">Full facts card coming up…</div><button style="margin-top:6px;background:#fff;color:#3a0508;border-color:#fff">Show me now</button>`;
  scr.appendChild(ov);
  const close=()=>{if(!ov.isConnected)return;ov.remove();alertOn=false;showSet=false;pinCard(p)};
  ov.querySelector('button').onclick=close;setTimeout(close,opt.ms||6000);
}
function pinCard(p){ // after an alert: the plane's full card first, then back to what was on the screen
  if(S.mode!=='table'&&!alertBack)alertBack=S.mode;S.mode='table';sel=null;pinned=p.hex;forceBroadcast=true;const L=cyc();idx=Math.max(0,L.indexOf(p));render();
  clearTimeout(alertTimer);alertTimer=setTimeout(()=>{forceBroadcast=false;if(alertOn)return;if(alertBack&&S.mode==='table'){S.mode=alertBack;alertBack=null;pinned=null;render();if(S.mode==='map')fitHome()}if(alertQ.length)checkAlerts()},S.dur*2);
}
function testAlert(){
  const h=home(),P=travel(h,200,3);
  const p={hex:'test01',test:true,cs:'RCH451',lat:P.lat,lon:P.lon,at:nowMs(),seen:nowMs(),first:nowMs(),alt:4200,gs:250,trk:40,vr:-600,sq:'4402',t:'C17',r:'05-5145',mil:true,interesting:false,cat:'A5',emerg:'',ground:false,trail:[],
   info:{aircraft:{type:'C-17A Globemaster III',icao_type:'C17',manufacturer:'Boeing',registration:'05-5145',url_photo:null},
    flightroute:{airline:{name:'U.S. Air Force',icao:'RCH',iata:''},origin:{iata_code:'DOV',icao_code:'KDOV',municipality:'Dover AFB',latitude:39.1295,longitude:-75.466},destination:{iata_code:'RMS',icao_code:'ETAR',municipality:'Ramstein, Germany',latitude:49.4369,longitude:7.6003}}}};
  PL.set(p.hex,p);setTimeout(()=>{PL.delete('test01');if(pinned==='test01')pinned=null},90000);
  showSet=false;render();showAlert(p,'TEST: RARE PLANE NEAR THE HOUSE');
}


/* ---------- ISS (Dec 20): the space station on the map, and an alert before every pass you can SEE from the house ---------- */
// Orbit from CelesTrak through the helper (/air/iss_tle). Visible pass = the sky is dark at the house (sun at least 6° below the horizon),
// the station is in sunlight, and it gets at least 10° above the horizon. Only those passes count.
const ISS={sat:null,at:0,passes:[],calcAt:0,marker:null,line:null,alerted:load('ft.issal',{})};
const R2D=180/Math.PI,D2R=Math.PI/180;
async function issLoad(){if(!window.satellite)return;if(ISS.sat&&nowMs()-ISS.at<6*3600e3)return;
 try{const r=await fetch(window.FT_ISS_TLE||'/air/iss_tle',{cache:'no-store'});if(!r.ok)return;const L=(await r.text()).split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
  const i=L.findIndex(s=>s.startsWith('1 25544'));if(i<0||!L[i+1])return;ISS.sat=satellite.twoline2satrec(L[i],L[i+1]);ISS.at=nowMs();ISS.calcAt=0;}catch(e){}}
function issAt(d){const pv=satellite.propagate(ISS.sat,d);if(!pv||!pv.position)return null;const g=satellite.gstime(d),geo=satellite.eciToGeodetic(pv.position,g);
 return {eci:pv.position,gmst:g,lat:satellite.degreesLat(geo.latitude),lon:satellite.degreesLong(geo.longitude),km:geo.height};}
function issObs(){const h=home();return {latitude:h.lat*D2R,longitude:h.lon*D2R,height:0.01};}
function issLook(d){const s=issAt(d);if(!s)return null;const la=satellite.ecfToLookAngles(issObs(),satellite.eciToEcf(s.eci,s.gmst));
 const jd=satellite.jday(d),sun=satellite.sunPos(jd).rsun,AU=149597870.7;
 const sunEcf=satellite.eciToEcf({x:sun.x*AU,y:sun.y*AU,z:sun.z*AU},s.gmst),sl=satellite.ecfToLookAngles(issObs(),sunEcf);
 const lit=satellite.shadowFraction(sun,s.eci)<0.5;
 return {az:(la.azimuth*R2D+360)%360,el:la.elevation*R2D,sunEl:sl.elevation*R2D,lit,s};}
function issPasses(){ // the next 3 days, step 20 s; keep only the part of each pass you can see
 if(!ISS.sat)return;if(nowMs()-ISS.calcAt<20*60e3)return;ISS.calcAt=nowMs();const out=[];let cur=null;
 for(let t=nowMs()-15*60e3;t<nowMs()+72*3600e3;t+=20000){const L=issLook(new Date(t));if(!L)continue;const vis=L.el>=10&&L.lit&&L.sunEl<=-6;
  if(vis){if(!cur)cur={start:t,end:t,maxEl:L.el,maxAt:t,azStart:L.az,azEnd:L.az,azMax:L.az,track:[]};cur.end=t;cur.azEnd=L.az;if(L.el>cur.maxEl){cur.maxEl=L.el;cur.maxAt=t;cur.azMax=L.az;}cur.track.push([L.az,L.el]);}
  else if(cur){if(cur.end-cur.start>=40000)out.push(cur);cur=null;}}
 if(cur&&cur.end-cur.start>=40000)out.push(cur);ISS.passes=out;}
function issNext(){return ISS.passes.find(p=>p.end>nowMs())||null;}
const compass=a=>['north','north-northeast','northeast','east-northeast','east','east-southeast','southeast','south-southeast','south','south-southwest','southwest','west-southwest','west','west-northwest','northwest','north-northwest'][Math.round(a/22.5)%16];
const howHigh=e=>e>=75?'almost straight up':e>=50?'high in the sky':e>=30?'about halfway up the sky':'low in the sky';
function issPassText(p){const t=new Date(p.start);return t.toLocaleDateString('en-US',{weekday:'short'})+' '+t.toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'})+' · appears in the '+compass(p.azStart)+' · '+howHigh(p.maxEl)+' · '+dur(p.start,p.end+20000).replace(/^0 min$/,'1 min');}
// map marker: the station silhouette, where it is right now (only drawn when it is inside the map's view)
function issMap(){if(!MAP||!ISS.sat||!S.iss)return;const s=issAt(new Date());if(!s)return;const ll=[s.lat,s.lon];
 if(!ISS.marker){ISS.marker=L.marker(ll,{icon:L.divIcon({className:'issmk',html:'<img src="data/iss.png" alt="ISS">',iconSize:[64,63],iconAnchor:[32,31]}),interactive:false,zIndexOffset:2000}).addTo(MAP);}
 else ISS.marker.setLatLng(ll);
 const p=issNext(),on=p&&nowMs()>=p.start-5*60e3&&nowMs()<=p.end;
 if(on){const pts=[];for(let t=p.start-60000;t<=p.end+60000;t+=15000){const q=issAt(new Date(t));if(q)pts.push([q.lat,q.lon]);}
  if(!ISS.line)ISS.line=L.polyline(pts,{color:'#ffffff',weight:3,dashArray:'8 8',opacity:.85,interactive:false}).addTo(MAP);else ISS.line.setLatLngs(pts);}
 else if(ISS.line){ISS.line.remove();ISS.line=null;}}
// the alert: 3 minutes before a visible pass, full screen sky dome with the path, the station moving along it, and a countdown
function issCheck(){if(!S.iss||!ISS.sat||window.FT_DEMO)return;issPasses();const p=issNext();if(!p)return;const k=String(Math.round(p.start/60000));
 if(!ISS.alerted[k]&&nowMs()>=p.start-3*60e3&&nowMs()<p.end&&!alertOn){ISS.alerted[k]=1;for(const x in ISS.alerted)if(+x*60000<nowMs()-86400e3)delete ISS.alerted[x];save('ft.issal',ISS.alerted);showIss(p);}}
function skyXY(az,el,R){const r=R*(90-el)/90,a=az*D2R;return [Math.sin(a)*r,-Math.cos(a)*r];}
function showIss(p,test){alertOn=true;clearTimeout(timer);if(KIOSK||!TESTING)fetch('/led?fx=orbit').catch(()=>{});chime();
 const ov=document.createElement('div');ov.className='alertov issov';const R=170;
 const path=p.track.map(([a,e])=>skyXY(a,e,R).map(v=>v.toFixed(1)).join(',')).join(' ');
 ov.innerHTML=`<div class="isswrap"><svg width="${R*2+60}" height="${R*2+60}" viewBox="${-R-30} ${-R-30} ${R*2+60} ${R*2+60}">
   <circle r="${R}" fill="#061631" stroke="#9fb4d8" stroke-width="2"/><circle r="${R*2/3}" fill="none" stroke="#2b4a7a"/><circle r="${R/3}" fill="none" stroke="#2b4a7a"/>
   <text y="${-R-8}" text-anchor="middle" fill="#fff" font-size="18" font-weight="800">N</text><text x="${R+16}" y="6" text-anchor="middle" fill="#9fb4d8" font-size="16" font-weight="800">E</text>
   <text y="${R+22}" text-anchor="middle" fill="#9fb4d8" font-size="16" font-weight="800">S</text><text x="${-R-16}" y="6" text-anchor="middle" fill="#9fb4d8" font-size="16" font-weight="800">W</text>
   <polyline points="${path}" fill="none" stroke="#f47a2a" stroke-width="4" stroke-dasharray="10 7" stroke-linecap="round"/>
   <image id="issdot" href="data/iss.png" width="56" height="55" x="-28" y="-27" style="filter:drop-shadow(0 0 6px #fff)"/></svg>
  <div class="issinfo"><div class="isspill">${test?'TEST: ':''}SPACE STATION OVERHEAD</div><div class="isscd" id="isscd"></div>
   <div class="issl">Look <b>${compass(p.azStart)}</b>, then follow it across the sky</div><div class="issl">Goes ${howHigh(p.maxEl)} (${Math.round(p.maxEl)}°) · visible about ${dur(p.start,p.end+20000)}</div>
   <div class="issl small">A bright, steady dot moving fast with no blinking lights. 250 miles up, going 17,500 mph.</div><button>Close</button></div></div>`;
 scr.appendChild(ov);const dot=ov.querySelector('#issdot'),cd=ov.querySelector('#isscd');
 const tick=()=>{if(!ov.isConnected)return;const n=test?p._t0+(nowMs()-p._real0)*p._speed:nowMs();
  if(n<p.start){const s=Math.ceil((p.start-n)/1000);cd.textContent='Starts in '+Math.floor(s/60)+':'+String(s%60).padStart(2,'0');dot.style.opacity=.35;const [x0,y0]=skyXY(p.azStart,10,R);dot.setAttribute('x',x0-28);dot.setAttribute('y',y0-27);}
  else if(n<=p.end){const L2=test?null:issLook(new Date(n));let a,e;if(L2){a=L2.az;e=Math.max(0,L2.el);}else{const i=Math.min(p.track.length-1,Math.floor((n-p.start)/20000));[a,e]=p.track[i];}
   const [x,y]=skyXY(a,e,R);dot.setAttribute('x',x-28);dot.setAttribute('y',y-27);dot.style.opacity=1;cd.textContent='UP NOW · '+compass(a)+', '+Math.round(e)+'° high';}
  else{close();return;}requestAnimationFrame(tick);};
 const close=()=>{if(!ov.isConnected)return;ov.remove();alertOn=false;render();};ov.querySelector('button').onclick=close;tick();}
function testIss(){issPasses();let p=issNext();
 if(!p){p={start:0,end:0,maxEl:58,azStart:300,track:[]};for(let i=0;i<=24;i++){const f=i/24;p.track.push([(300+f*130)%360,10+48*Math.sin(f*Math.PI)]);}}
 const q=Object.assign({},p);q._t0=q.start-12000;q._real0=nowMs();q._speed=(q.end-q.start+1)/24000;if(!p.end){q.start=nowMs()+8000;q.end=q.start+24000;q._t0=nowMs();q._speed=1;}
 else{q._speed=(p.end-p.start)/24000;q._t0=p.start-8000*q._speed;}showSet=false;showIss(q,true);}
window.__iss={info:()=>{ISS.calcAt=0;issPasses();const n=issAt(new Date());return {n:ISS.passes.length,list:ISS.passes.slice(0,6).map(p=>issPassText(p)+' | max '+p.maxEl.toFixed(0)+'°'),now:n&&[n.lat.toFixed(1),n.lon.toFixed(1),n.km.toFixed(0)]}},test:()=>testIss(),load:()=>{ISS.at=0;return issLoad();}};
issLoad().then(()=>{issPasses();issMap();});setInterval(()=>{issLoad();issCheck();issMap();},5000);

/* ---------- airports by code, and the nearest town ---------- */
let APT_BY=null;
function aptInfo(code){ // 'KDEN' or 'DEN' -> [iata, icao, lat, lon, city]
  if(!APT_BY&&AIRPORTS.length){APT_BY={};for(const a of [...AIRPORTS2,...AIRPORTS]){if(a[0])APT_BY[a[0]]=a;if(a[1])APT_BY[a[1]]=a}}
  if(!APT_BY)return null;
  return code?APT_BY[String(code).toUpperCase()]||null:null;
}
function showCode(code){const a=aptInfo(code);if(!a)return(!S.icao&&/^K[A-Z]{3}$/.test(code||'')?code.slice(1):code)||'?';return S.icao?(a[1]||a[0]):(a[0]||a[1])}
const cityOf=code=>{const a=aptInfo(code);return a?a[4]:''};
function nearCity(P){let b=null,bd=1e9;for(const a of [...AIRPORTS,...AIRPORTS2]){const d=miles(P,{lat:a[2],lon:a[3]});if(d<bd){bd=d;b=a}}return b?(bd<15?b[4]:b[4]+' ('+U.dist(bd)+' away)'):'the middle of nowhere'}
const when=iso=>{const t=Date.parse(iso);return isNaN(t)?null:t};
const day=t=>new Date(t).toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'});
const dur=(a,b)=>{const m=Math.round((b-a)/60000);return m>0?(m>=60?Math.floor(m/60)+' h '+(m%60)+' min':m+' min'):''};

/* ---------- arrival cam: a plane lined up to fly right over the house ---------- */
let camOn=false,camLast=0;const CAMMED={};
function lineUp(p){ // how the plane's path passes the house: miles along the path to the house, miles off to the side, seconds to go
  const H=home(),P=pos(p),d=miles(P,H),a=(bearing(P,H)-p.trk)*R,along=d*Math.cos(a);
  return{along,cross:Math.abs(d*Math.sin(a)),sec:along/(Math.max(p.gs,60)*1.15078/3600),d,P};
}
function checkCam(){
  if(!S.cam||camOn||alertOn||showSet||picking||nowMs()-camLast<20000||nowMs()-lastTouch<15000)return;
  let best=null;
  for(const p of PL.values()){
    if(p.ground||p.gs<70||p.alt>S.camAlt||CAMMED[p.hex]||p.test||!HOME)continue;
    const l=lineUp(p);
    if(l.d>6||l.along<=0||l.cross>S.camMi||l.sec>150||l.sec<12)continue;
    if(!best||l.sec<best.sec)best={p,sec:l.sec};
  }
  if(best)showCam(best.p);
}
function showCam(p){
  CAMMED[p.hex]=1;camOn=true;alertOn=true;clearTimeout(timer);
  const f0=facts(p),dep=f0.vr>250&&!(f0.d&&f0.dist<3);
  const ov=document.createElement('div');ov.className='camov';
  ov.innerHTML=`<div class="camtop"><span class="camrec">● ${dep?'DEPARTURE':'ARRIVAL'} CAM</span><span class="camsub">LINED UP OVER YOUR HOUSE</span><span class="camclk">${clock()}</span><button class="camx" aria-label="Close the arrival cam">✕</button></div>
   <div class="camleft">
     <div style="display:flex;gap:14px;align-items:center">${logoHTML(f0,64)}<div><div class="camal">${esc(f0.name)}</div><div class="camty">${esc(f0.type)}${f0.tail?' · '+esc(f0.tail):''}</div></div></div>
     ${f0.from?`<div style="display:flex;gap:22px;align-items:flex-end;margin-top:10px"><div><div class="camcode">${esc(f0.from)}</div><div class="camcity">${esc(f0.fc||'')}</div></div><div class="camcode" style="font-size:44px;padding-bottom:16px">→</div><div><div class="camcode">${esc(f0.to)}</div><div class="camcity">${esc(f0.tc||'')}</div></div></div>`
       :`<div style="margin-top:10px"><div class="camcode">${esc(f0.cs)}</div><div class="camcity">Callsign · route not listed</div></div>`}
     <div class="camcount"><small>OVER YOUR HOUSE IN</small><b>0:00</b></div>
     <div class="camstats"><div><small>HEIGHT</small><b data-k="alt"></b></div><div><small>SPEED</small><b data-k="spd"></b></div><div><small>DISTANCE</small><b data-k="dist"></b></div><div><small>LOOK</small><b data-k="look"></b></div></div>
   </div>
   <canvas class="camscope" width="400" height="400" aria-label="Map of the plane coming toward the house"></canvas>`;
  scr.appendChild(ov);
  const cv=ov.querySelector('canvas'),x=cv.getContext('2d'),cd=ov.querySelector('.camcount b'),lbl=ov.querySelector('.camcount small'),H=home(),k=n=>ov.querySelector(`[data-k="${n}"]`);
  let looked=false,overAt=0,lastTxt=0,rq=0;
  const end=show=>{cancelAnimationFrame(rq);if(!ov.isConnected)return;ov.remove();camOn=false;alertOn=false;camLast=nowMs();const q=PL.get(p.hex);if(show&&q)pinCard(q);else render()};
  ov.querySelector('.camx').onclick=()=>end(false);
  if(KIOSK||!TESTING)fetch('/led?fx=alert&c='+(LEDC[S.led]||'ff0000')).catch(()=>{});
  const SC=400/8; // 8 miles across
  const xy=P=>{const d=miles(H,P),b=bearing(H,P)*R;return[200+Math.sin(b)*d*SC,200-Math.cos(b)*d*SC]};
  function frame(){
    if(!ov.isConnected)return;
    const q=PL.get(p.hex);if(!q){end(false);return}
    const l=lineUp(q),t=nowMs();
    if(l.cross>Math.max(1.2,S.camMi*3)&&l.along>0.3){end(false);return} // it turned away
    if(l.along<0.04&&!overAt)overAt=t;
    if(overAt&&t-overAt>4000){end(true);return}
    if(t-lastTxt>250){lastTxt=t;
      if(overAt){lbl.textContent='RIGHT NOW';cd.textContent='OVERHEAD!';ov.classList.add('look')}
      else if(l.sec<=10){lbl.textContent='GET READY';cd.textContent='LOOK UP ↑';if(!looked){looked=true;ov.classList.add('look');chime()}}
      else{const s=Math.ceil(l.sec);cd.textContent=Math.floor(s/60)+':'+String(s%60).padStart(2,'0')}
      k('alt').textContent=U.alt(q.alt);k('spd').textContent=U.spd(q.gs);k('dist').textContent=U.dist(l.d);k('look').textContent=dir(bearing(H,l.P));
    }
    // the scope: the house in the middle, rings every mile, the plane's path through the house
    x.clearRect(0,0,400,400);x.fillStyle='#04122c';x.beginPath();x.arc(200,200,198,0,7);x.fill();
    x.strokeStyle='rgba(255,255,255,.18)';x.lineWidth=1;for(let r=1;r<=4;r++){x.beginPath();x.arc(200,200,r*SC,0,7);x.stroke()}
    x.fillStyle='rgba(255,255,255,.55)';x.font='12px Barlow';for(let r=1;r<=3;r++)x.fillText(U.dist(r),204+r*SC*.71,200-r*SC*.71);
    const [px,py]=xy(l.P),hx=Math.sin(q.trk*R),hy=-Math.cos(q.trk*R);
    x.setLineDash([10,8]);x.strokeStyle='#f47a2a';x.lineWidth=3;x.beginPath();x.moveTo(px,py);x.lineTo(px+hx*600,py+hy*600);x.stroke();x.setLineDash([]);
    x.strokeStyle='rgba(255,255,255,.5)';x.lineWidth=2;x.beginPath();x.moveTo(px,py);x.lineTo(px-hx*90,py-hy*90);x.stroke();
    x.fillStyle='#f47a2a';x.beginPath();x.moveTo(200,186);x.lineTo(214,198);x.lineTo(210,198);x.lineTo(210,212);x.lineTo(190,212);x.lineTo(190,198);x.lineTo(186,198);x.closePath();x.fill();
    x.fillStyle='#fff';x.font='700 12px Barlow';x.fillText('HOUSE',183,228);
    x.save();x.translate(px,py);x.rotate(q.trk*R);x.scale(1.8,1.8);x.translate(-12,-12);x.fillStyle='#fff';x.strokeStyle='#000';x.lineWidth=1;const pp=new Path2D(PLANE.match(/d="([^"]+)"/)[1]);x.stroke(pp);x.fill(pp);x.restore();
    rq=requestAnimationFrame(frame);
  }
  frame();
}
function testCam(){
  const h=home(),P=travel(h,40,2.4); // 2.4 miles out, flying straight at the house
  const p={hex:'test02',test:true,cs:'JBU1027',lat:P.lat,lon:P.lon,at:nowMs(),seen:nowMs(),first:nowMs(),alt:1900,gs:150,trk:220,vr:-700,sq:'3315',t:'A320',r:'N621JB',mil:false,interesting:false,cat:'A3',emerg:'',ground:false,trail:[],
   info:{aircraft:{type:'A320 232',icao_type:'A320',manufacturer:'Airbus',registration:'N621JB',url_photo:null},
    flightroute:{airline:{name:'JetBlue Airways',icao:'JBU',iata:'B6'},callsign_iata:'B61027',origin:{iata_code:'BOS',icao_code:'KBOS',municipality:'Boston',latitude:42.3643,longitude:-71.0052},destination:{iata_code:'JFK',icao_code:'KJFK',municipality:'New York',latitude:40.6413,longitude:-73.7781}}}};
  PL.set(p.hex,p);setTimeout(()=>{PL.delete('test02');if(pinned==='test02')pinned=null},120000);
  delete CAMMED.test02;showSet=false;alertOn=false;camOn=false;render();showCam(p);
}

/* ---------- the Islanders' team plane (from NHL Flights) ---------- */
const TEAM={tri:'NYI',flights:[],at:0,err:''};
const NY_APTS=/^(K?(FRG|JFK|LGA|ISP|EWR|HPN|TEB))$/;
const isTeam=hex=>!!hex&&TEAM.flights.slice(0,3).some(f=>f.hex===hex);
async function teamPoll(){
  clearTimeout(teamPoll.t);if(!S.team)return;
  try{const r=await fetch('/air/team?t='+TEAM.tri,{cache:'no-store'});if(!r.ok)throw 0;const j=await r.json();TEAM.flights=(j.flights||[]).filter(f=>f&&f.hex);TEAM.at=nowMs();TEAM.err=''}
  catch(e){TEAM.err="Can't reach the team flight list right now. Trying again soon."}
  teamPoll.t=setTimeout(teamPoll,10*60e3);teamLive();
  if(S.mode==='team'&&!alertOn&&!showSet)render(true);
}
async function teamLive(){
  clearTimeout(teamLive.t);const f=TEAM.flights[0];if(!f||!S.team)return;
  if(f.status==='airborne'){const q=PL.get(f.hex);
    if(!q||nowMs()-q.seen>25000){try{const r=await fetch('/air/hex?hex='+f.hex,{cache:'no-store'});if(r.ok){ingest(await r.json(),null,true);const p=PL.get(f.hex);if(p)p.pin=nowMs()}}catch(e){}}
    const p=PL.get(f.hex);
    if(p&&S.teamAl&&!window.FT_DEMO&&NY_APTS.test(f.to)&&!p.ground&&miles(home(),pos(p))<60){const k='team'+f.dep;if(!ALERTED[k]){ALERTED[k]=today();save('ft.alerted',ALERTED);alertQ.push([p.hex,'THE ISLANDERS ARE ALMOST HOME',{pill:'#00539b',led:'f47d30',big:'Islanders team plane'}]);checkAlerts()}}}
  if(S.mode==='team'&&!alertOn&&!showSet)render(true);
  teamLive.t=setTimeout(teamLive,f.status==='airborne'?30000:180000);
}
function teamRows(list){
  return list.slice(0,5).map(f=>{const a=when(f.dep),b=when(f.arr);
    return `<div class="lrow"><div class="ldate">${a?esc(day(a)):''}</div><div class="lroute"><b>${esc(showCode(f.from))} → ${esc(showCode(f.to))}</b><span>${esc(f.fromCity||cityOf(f.from))} to ${esc(f.toCity||cityOf(f.to))}</span></div>
     <div class="ltime">${a?'Took off '+hhmm(a):''}${b&&f.status!=='airborne'?'<br>'+(f.status==='lost'?'Last seen ':'Landed ')+hhmm(b):f.status==='airborne'?'<br><b style="color:#5be37d">In the air now</b>':''}${a&&b&&f.status==='landed'?'<br><span style="opacity:.7">'+dur(a,b)+'</span>':''}</div></div>`}).join('');
}
function renderTeam(){
  const f=TEAM.flights[0],p=f&&PL.get(f.hex);
  const op=f&&(airlineByIcao(f.op)||{}).name||(f&&f.op)||'';
  const st=!f?'':f.status==='airborne'?'IN THE AIR NOW':f.status==='landed'?'LANDED':f.status==='lost'?'OFF THE RADAR (PROBABLY LANDED)':String(f.status).toUpperCase();
  let prog='';
  if(f&&p&&f.status==='airborne'){const A=aptInfo(f.from),B=aptInfo(f.to);if(A&&B){const P=pos(p),a=miles({lat:A[2],lon:A[3]},P),b=miles(P,{lat:B[2],lon:B[3]}),pc=Math.round(100*a/Math.max(1,a+b));
    prog=`<div style="margin-top:14px"><div style="height:8px;background:#0b2e63;border-radius:4px"><div style="width:${pc}%;height:8px;background:#f47d30;border-radius:4px"></div></div><div class="tstats"><div><small>HEIGHT</small><b>${esc(U.alt(p.alt))}</b></div><div><small>SPEED</small><b>${esc(U.spd(p.gs))}</b></div><div><small>LEFT TO GO</small><b>${esc(U.dist(b))}</b></div><div><small>FROM HOUSE</small><b>${esc(U.dist(miles(home(),P)))}</b></div></div></div>`}}
  view.innerHTML=`<div class="tscreen">
   <div class="ttop"><span class="tpill">🏒 ISLANDERS TEAM PLANE</span><span style="flex:1"></span><span class="tclk">${clock()}</span></div>
   ${!f?`<div class="tempty">${esc(TEAM.err||(TEAM.at?'No team flights listed yet.':'Looking up the team\'s flights…'))}</div>`:`
   <div class="tmain"><div class="tleft">
     <div class="tstatus${f.status==='airborne'?' air':''}">${esc(st)}</div>
     <div style="display:flex;gap:20px;align-items:flex-end"><div><div class="tcode">${esc(showCode(f.from))}</div><div class="tcity">${esc(f.fromCity||cityOf(f.from))}</div></div><div class="tcode" style="font-size:48px;padding-bottom:20px">→</div><div><div class="tcode">${esc(showCode(f.to))}</div><div class="tcity">${esc(f.toCity||cityOf(f.to))}</div></div></div>
     <div class="tplane">${esc(op)}${op?' · ':''}${esc(TYPES[f.type]||f.type)} · ${esc(f.reg)} · flight ${esc(f.cs)}</div>
     ${prog}
     ${f.status==='airborne'?`<button class="sbtn" data-act="teammap" style="margin-top:16px;background:#f47d30;border-color:#f47d30;color:#071634">Show it on the map</button>`:''}
   </div>
   <div class="tright"><div class="tlh">TEAM LOGBOOK · LAST ${Math.min(5,TEAM.flights.length)} FLIGHTS</div>${teamRows(TEAM.flights)}</div></div>`}
   <div class="tfoot">Team flights: <a href="https://nhlflights.ca">NHL Flights</a>, from airplanes.live and adsb.lol data (ODbL). It matches planes to the NHL schedule by software, so now and then it's wrong. Not from the team or the NHL.</div>
   ${backBtns()}</div>`;
}
function testTeam(){const f=TEAM.flights[0],p=f&&PL.get(f.hex);if(!p){toast('THE TEAM PLANE ISN\'T IN THE AIR RIGHT NOW');return}
  showSet=false;alertOn=false;render();showAlert(p,(window.FT_DEMO?'':'TEST · ')+'THE ISLANDERS ARE ALMOST HOME',{pill:'#00539b',led:'f47d30',big:'Islanders team plane'})}
function teamMap(){const f=TEAM.flights[0],p=f&&PL.get(f.hex);if(!p)return;alertBack=null;S.mode='map';sel=p.hex;saveCfg();render();if(MAP)MAP.setView([p.lat,p.lon],8,{animate:false});poll()}

/* ---------- watch list: tail numbers to follow anywhere in the world ---------- */
const WS=load('ft.watchst',{}); // tail -> {air, seen, hex, lat, lon}
const watchOf=p=>(S.watch||[]).find(w=>(p.r&&p.r.toUpperCase()===w.reg)||(WS[w.reg]&&WS[w.reg].hex===p.hex))||null;
async function watchPoll(){
  clearTimeout(watchPoll.t);const first=!watchPoll.ran;watchPoll.ran=true;
  for(const w of S.watch||[]){
    try{
      const r=await fetch('/air/reg?r='+encodeURIComponent(w.reg),{cache:'no-store'});if(!r.ok)continue;
      const a=((await r.json()).ac||[])[0],st=WS[w.reg]||(WS[w.reg]={air:false,seen:0});
      if(a&&a.lat!=null&&a.alt_baro!=='ground'){
        ingest({ac:[a]},null,true);const hex=String(a.hex||'').toLowerCase().replace(/^~/,''),p=PL.get(hex);if(p)p.pin=nowMs();
        const wasOff=!st.air&&nowMs()-st.seen>30*60e3;
        Object.assign(st,{hex,air:true,seen:nowMs(),lat:+a.lat,lon:+a.lon});
        if(wasOff&&S.watchAl&&p&&!(first&&window.FT_DEMO)){want(p,true);alertQ.unshift([hex,'WATCH LIST · '+w.reg+' IS FLYING',{now:true,big:w.name||w.reg,ms:9000}])}
      }else if(st.air&&(a||nowMs()-st.seen>10*60e3)){
        st.air=false;const where=a&&a.lat!=null?{lat:+a.lat,lon:+a.lon}:st.lat!=null?{lat:st.lat,lon:st.lon}:null;
        toast((w.name||w.reg).toUpperCase()+(a?' LANDED':' LEFT THE MAP, PROBABLY LANDED')+(where?' NEAR '+nearCity(where).toUpperCase():''));
      }
    }catch(e){}
    await new Promise(r=>setTimeout(r,1200));
  }
  save('ft.watchst',WS);checkAlerts();
  watchPoll.t=setTimeout(watchPoll,60000);
}
function testWatch(){
  const w=(S.watch||[])[0]||{reg:'N12345',name:''},h=home(),P=travel(h,250,18);
  const p={hex:'test03',test:true,cs:w.reg.replace('-',''),lat:P.lat,lon:P.lon,at:nowMs(),seen:nowMs(),first:nowMs(),alt:11500,gs:310,trk:70,vr:1800,sq:'4512',t:'GLF4',r:w.reg,mil:false,interesting:false,cat:'A2',emerg:'',ground:false,trail:[],
   info:{aircraft:{type:'Gulfstream IV',icao_type:'GLF4',manufacturer:'Gulfstream Aerospace',registration:w.reg,url_photo:null},flightroute:null}};
  PL.set(p.hex,p);setTimeout(()=>{PL.delete('test03');if(pinned==='test03')pinned=null},90000);
  showSet=false;alertOn=false;render();showAlert(p,'TEST · WATCH LIST · '+w.reg+' IS FLYING',{big:w.name||w.reg});
}

/* ---------- logbook: a plane's last 5 flights (map mode, tap a plane) ---------- */
const SEEN=load('ft.seen',{});let seenSaved=0;
function noteSeen(){ // flights this screen saw, kept on the Pi: the logbook when there's no FlightAware key
  for(const p of PL.values()){
    if(p.test||!p.cs||!ROUTE[p.cs]||!ROUTE[p.cs].flightroute)continue;const f=facts(p);if(!f.o||!f.d)continue;
    const L=SEEN[p.hex]||(SEEN[p.hex]=[]);if(L[0]&&L[0].cs===p.cs&&nowMs()-L[0].t<12*36e5)continue;
    L.unshift({t:nowMs(),cs:p.cs,from:f.o.icao_code||f.o.iata_code,to:f.d.icao_code||f.d.iata_code});if(L.length>5)L.pop();seenSaved=-1;
  }
  if(seenSaved===-1||nowMs()-seenSaved>60000){const k=Object.keys(SEEN);if(k.length>3000)k.sort((a,b)=>SEEN[a][0].t-SEEN[b][0].t).slice(0,600).forEach(x=>delete SEEN[x]);
    if(seenSaved===-1||k.length)save('ft.seen',SEEN);seenSaved=nowMs()}
}
let logFor=null;const LOGS={};
async function openLog(hex){
  logFor=hex;const p=PL.get(hex);if(!p)return;const f=facts(p);renderMapUI();
  const tf=TEAM.flights.filter(x=>x.hex===hex);
  if(tf.length){LOGS[hex]={rows:tf.slice(0,5),src:'team'};renderMapUI();return}
  if(LOGS[hex]&&nowMs()-LOGS[hex].at<30*60e3)return;
  LOGS[hex]={loading:true};renderMapUI();
  let j=null;try{const r=await fetch(`/air/log?reg=${encodeURIComponent(f.tail||'')}&cs=${encodeURIComponent(p.cs||'')}`);if(r.ok)j=await r.json()}catch(e){}
  const seen=(SEEN[hex]||[]).map(e=>({from:e.from,to:e.to,dep:new Date(e.t).toISOString(),cs:e.cs,seenOnly:true}));
  if(j&&j.flights&&j.flights.length)LOGS[hex]={at:nowMs(),rows:j.flights,src:'fa',sample:!!j.sample};
  else LOGS[hex]={at:nowMs(),rows:seen,src:'seen',why:!j?'cant':j.nokey?'nokey':j.badkey?'badkey':j.limit?'limit':'none'};
  if(logFor===hex)renderMapUI();
}
function logPanel(f){
  const L=LOGS[f.hex]||{loading:true},r=S.skin==='radar';
  const note={nokey:'These are only the flights this screen saw near you. For its full logbook from anywhere, add a free FlightAware key in Settings → Logbook.',
    badkey:'FlightAware didn\'t accept the key. Check it in Settings → Logbook. Showing flights this screen saw.',limit:'This month\'s free FlightAware lookups are used up. Showing flights this screen saw.',
    cant:'Can\'t reach the logbook right now. Showing flights this screen saw.',none:'FlightAware has no recent flights for this plane.'}[L.why]||'';
  const rows=(L.rows||[]).slice(0,5).map(x=>{const a=when(x.dep),b=when(x.arr);
    return `<div class="lrow"><div class="ldate">${a?esc(day(a)):''}</div><div class="lroute"><b>${esc(showCode(x.from))} → ${esc(showCode(x.to))}</b><span>${esc(x.fromCity||cityOf(x.from))} to ${esc(x.toCity||cityOf(x.to))}</span></div>
     <div class="ltime">${x.seenOnly?'Seen here '+(a?hhmm(a):''):(a?'Took off '+hhmm(a):'')+(x.status==='airborne'||/en route/i.test(x.status||'')?'<br><b style="color:#5be37d">In the air now</b>':b?'<br>Landed '+hhmm(b):'')}${a&&b&&x.status!=='airborne'?'<br><span style="opacity:.7">'+dur(a,b)+'</span>':''}</div></div>`}).join('');
  return `<div class="panel ${r?'r':'b'} logp"><button class="close" data-act="close" aria-label="Close">✕</button>
   <div style="display:flex;gap:12px;align-items:center;padding-right:48px">${r?'':logoHTML(f,48)}<div><div style="font-size:12px;letter-spacing:2px;font-weight:700;color:${r?'#2a9a60':'#f47a2a'}">LOGBOOK · LAST 5 FLIGHTS</div><div style="font-family:${r?"'JetBrains Mono'":"'Barlow Condensed'"};font-weight:800;font-size:${r?19:24}px;line-height:1.05;text-transform:uppercase">${esc(f.tail||f.cs)} · ${esc(f.type)}</div></div></div>
   <div class="lrows">${L.loading?'<div style="opacity:.7;padding:10px 0">Looking up its last flights…</div>':rows||'<div style="opacity:.7;padding:10px 0">No flights found yet.</div>'}</div>
   ${note?`<div style="font-size:12px;color:#ffd08a">${esc(note)}</div>`:''}
   <div style="display:flex;gap:8px;align-items:center;margin-top:auto"><button class="sbtn" data-act="logback">← Facts</button><span style="font-size:11px;opacity:.6">${L.src==='team'?'Team flights: NHL Flights (ODbL)':L.src==='fa'?(L.sample?'Sample flights (preview only)':'Flights: FlightAware'):'Seen by this screen'}</span></div>
  </div>`;
}
let KEY={set:false,used:0,limit_at:900},keyMsg='';
async function keyStatus(){try{const r=await fetch('/air/key',{cache:'no-store'});if(r.ok)KEY=await r.json()}catch(e){}}
async function keySave(k){try{const r=await fetch('/air/key',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:k})});if(r.ok){KEY=await r.json();keyMsg=k?'Saved on this Pi.':'Key removed.';for(const h in LOGS)delete LOGS[h]}else keyMsg='That didn\'t save.'}catch(e){keyMsg='That didn\'t save.'}render()}

/* ---------- settings ---------- */
let showSet=false,tab='modes',homeMsg='';
const TABS={follow:'Follow a flight',modes:'Modes',display:'Display',layers:'Map layers',filters:'Filters',radar:'Radar',alerts:'Alerts',cam:'Arrival cam',team:'Islanders plane',watch:'Watch list',logbook:'Logbook',home:'Home spot',about:'About'};
// the settings side menu: 5 groups; a group with more than one part shows small buttons across the top to pick the part
const GROUPS=[['follow','Follow a flight',['follow']],['planes','My planes',['watch','team','logbook']],['map','Map & screen',['modes','layers','display','filters','radar']],
 ['alerts','Alerts',['alerts','cam']],['place','Home spot',['home']],['about','About',['about']]];
const groupOf=t=>(GROUPS.find(g=>g[2].includes(t))||GROUPS[0]);
const ch=(key,val,label)=>`<button data-s="${key}" data-v="${val}" aria-pressed="${String(S[key])===String(val)}">${label}</button>`;
const tg=(key,label)=>`<button data-t="${key}" aria-pressed="${!!S[key]}">${S[key]?'✓ ':''}${label}</button>`;
const row=(l,inner,help)=>`<div class="row"><span class="lbl">${l}</span>${inner}</div>${help?`<p class="help">${help}</p>`:''}`;
function setBody(){
  switch(tab){
  case 'follow':{const K=['1234567890','QWERTYUIOP','ASDFGHJKL','ZXCVBNM'];
   const kb=K.map(r=>`<div style="display:flex;gap:6px;margin-top:6px">${[...r].map(c=>`<button data-k="${c}" style="min-width:44px;font-size:20px;padding:8px 0">${c}</button>`).join('')}</div>`).join('');
   return row('Flight',`<div style="font-family:'Barlow Condensed';font-weight:800;font-size:40px;min-width:260px;border-bottom:3px solid #f47a2a;padding:0 6px">${esc(folTyped)||'<span style="color:#5b6576">B6 123</span>'}</div><button data-k="DEL">⌫ Delete</button>`)
    +`<div style="margin:4px 0 10px">${kb}</div>`
    +row('',`<button data-act="follow" style="background:#f47a2a;border-color:#f47a2a;color:#120800">Follow this flight</button>${FOLS.map(t=>`<button data-act="unfollow" data-i="${esc(t.id)}">Stop ${esc(t.name||t.q)}</button>`).join('')}`,
      esc(folMsg)||'Type the flight number like B6 123 or JBU123. On the control website, under Planes, you can also add a name, or set up a flight for later. During an Islanders game the flight is a thin line under it.');}
  case 'modes':return row('Main modes',`<button data-m="table" aria-pressed="${S.mode==='table'}">Table mode ★</button><button data-m="map" aria-pressed="${S.mode==='map'}">Map mode ★</button><button data-m="side" aria-pressed="${S.mode==='side'}">Side view</button>`)
   +row('Extra modes',`<button data-m="spotter" aria-pressed="${S.mode==='spotter'}">Spotter</button><button data-m="stats" aria-pressed="${S.mode==='stats'}">Today's stats</button><button data-m="board" aria-pressed="${S.mode==='board'}">JFK board</button><button data-m="runway" aria-pressed="${S.mode==='runway'}">Runway mode</button><button data-m="team" aria-pressed="${S.mode==='team'}">🏒 Islanders plane</button>`,'Spotter points you to the nearest plane in the sky. Stats counts the day. JFK board lists planes coming and going. Runway shows which JFK runways are in use.')
   +row('Table look',`<button data-st="broadcast" aria-pressed="${S.style==='broadcast'}">TV broadcast ★</button><button data-st="clean" aria-pressed="${S.style==='clean'}">Clean</button><button data-st="board" aria-pressed="${S.style==='board'}">Flip board</button><button data-st="radar" aria-pressed="${S.style==='radar'}">Green radar</button>`)
   +row('Map look',`<button data-sk="broadcast" aria-pressed="${S.skin==='broadcast'}">TV broadcast ★</button><button data-sk="radar" aria-pressed="${S.skin==='radar'}">Radar</button>`)
   +row('Next plane every',ch('dur',5000,'5 sec')+ch('dur',7000,'7 sec')+ch('dur',10000,'10 sec')+ch('dur',15000,'15 sec'))
   +(KIOSK?row('Hockey',`<button data-act="hockey">🏒 Show the hockey screen</button> <button data-act="weather">Show the weather</button><button data-act="kosel">Show the Kosel</button><button data-act="lock">🔒 Lock the screen</button>`,'The tracker comes back by itself after 10 minutes, or tap the hockey screen once. During a game the hockey screen always wins.'):'');
  case 'display':return row('Units',ch('units','everyday','Everyday (ft, mph, mi)')+ch('units','pilot','Pilot (ft, knots, nm)')+ch('units','metric','Metric (m, km/h, km)'))
   +row('Airport codes',ch('icao',false,'3-letter (JFK)')+ch('icao',true,'4-letter ICAO (KJFK)'),'ICAO codes are what pilots and controllers use.')
   +row('Clock',ch('clock24',false,'12-hour')+ch('clock24',true,'24-hour'))
   +row('Touchscreen',`<button data-act="ttest">Test how many fingers it sees</button>`,'Pinch needs the screen to report two fingers at once. You can also zoom with one finger: tap twice, keep the finger down, and slide up or down.')
   +row('Night mode',`<button data-act="night" aria-pressed="${NIGHT}">${NIGHT?'✓ On: screen dimmed':'Off'}</button>`,'Dims the whole screen until you turn it off. Also in the hockey screen\'s menu (tap once).');
  case 'layers':return row('On the map',tg('rings','Range rings')+tg('rwy','JFK runway lines')+tg('trails','Flight trails')+tg('airports','Airport codes'))
   +row('',tg('tags','Plane labels')+tg('vec','Speed vectors (1 min ahead)')+tg('altcol','Color by height')+tg('blocks','ATC data tags'),'Speed vectors show where each plane will be in one minute. ATC data tags add height in hundreds of feet, speed in knots, climb arrow and squawk code.')
   +row('Range',ch('radius',5,'5 mi')+ch('radius',10,'10 mi')+ch('radius',15,'15 mi')+ch('radius',25,'25 mi'),'How far from the house counts as near: for the cards, stats, alerts and the rings.');
  case 'filters':return row('Height',ch('filter','all','All planes')+ch('filter','low','Below 10,000 ft')+ch('filter','high','Above 10,000 ft'))
   +row('Types',tg('heavy','Heavies only (big jets)')+tg('hidePvt','Hide private planes')+tg('ground','Show planes on the ground'),'Filters apply to table mode and both map looks.');
  case 'radar':return row('Sweep speed',ch('sweep',2.4,'Fast 2.4 s')+ch('sweep',4.8,'Airport radar 4.8 s')+ch('sweep',12,'Long-range 12 s'),'Airport approach radars turn about once every 4 to 5 seconds. Long-range radars are slower.')
   +row('Afterglow',ch('glow','normal','Normal')+ch('glow','long','Long, old-school phosphor'));
  case 'alerts':return row('Alert me for',tg('alRare','Rare and military planes')+tg('alEmerg','Emergency squawks (7500, 7600, 7700)'))
   +row('Space station',tg('iss','Alert me before the ISS passes over the house (only passes you can see)'),(()=>{const p=issNext();return p?'Next one you can see: '+issPassText(p):(ISS.sat?'No visible passes in the next 3 days.':'Loading the station\'s orbit…');})())
   +row('',tg('chime','Chime (never at night)'))
   +row('LED color',ch('led','red','Red ★')+ch('led','gold','Gold')+ch('led','blue','Blue')+ch('led','rainbow','Rainbow'))
   +row('Try it',`<button data-act="test" style="background:#e0201b;border-color:#e0201b">Show a test alert</button> <button data-act="testiss" style="background:#1d5fd0;border-color:#1d5fd0">Test the ISS alert</button>`,'Each plane alerts once a day. 7700 means general emergency, 7600 radio failure, 7500 hijack.');
  case 'cam':return row('Arrival cam',tg('cam','Full screen when a plane is lined up to fly over the house'),HOME?'It counts down until the plane is right overhead, then shows its card.':'Set your house first (Home spot tab). The cam needs to know where the house is.')
   +row('Over the house means within',ch('camMi',0.25,'¼ mile')+ch('camMi',0.5,'½ mile')+ch('camMi',1,'1 mile'))
   +row('Only planes lower than',ch('camAlt',3000,U.alt(3000))+ch('camAlt',5000,U.alt(5000))+ch('camAlt',8000,U.alt(8000)))
   +row('Try it',`<button data-act="testcam" style="background:#f47a2a;border-color:#f47a2a;color:#120800">Show a test arrival cam</button>`,'Each plane gets the cam once. It waits if someone touched the screen in the last 15 seconds.');
  case 'team':{const f=TEAM.flights[0];return row('Islanders plane',tg('team','Follow the team plane')+tg('teamAl','Alert when it is almost home'),'The Islanders charter planes, so there is no single team plane. NHL Flights works out which flight is the team\'s by matching planes to the NHL schedule. It says now and then it\'s wrong.')
   +row('Latest',`<span style="font-size:16px">${f?esc(f.reg)+' · '+esc(f.cs)+' · '+esc(showCode(f.from))+' → '+esc(showCode(f.to))+' · '+esc(f.status):esc(TEAM.err||'Nothing yet')}</span>`)
   +row('See it',`<button data-m="team">🏒 Open the Islanders plane screen</button>`);}
  case 'watch':return row('Watch list',(S.watch||[]).map((w,i)=>`<span class="wchip">★ ${esc(w.reg)}${w.name?' · '+esc(w.name):''} <span style="opacity:.7">${WS[w.reg]&&WS[w.reg].air?'flying now':'not flying'}</span><button data-act="wdel" data-i="${i}" aria-label="Remove ${esc(w.reg)}">✕</button></span>`).join('')||'<span style="opacity:.7">Empty</span>',
     'Planes on this list alert like an emergency the moment they take off, anywhere in the world. They also show on the map with a star.')
   +row('Add a plane',`<input id="wReg" placeholder="Tail number, like N12345" aria-label="Tail number" style="width:200px"><input id="wName" placeholder="Nickname (optional)" aria-label="Nickname" style="width:200px"><button data-act="wadd">Add</button>`,homeMsg||'Some private jets ask for their flights to be hidden from tracking sites. Those can\'t be followed here.')
   +row('Alerts',tg('watchAl','Alert when a watched plane takes off'))
   +row('Try it',`<button data-act="testwatch" style="background:#e0201b;border-color:#e0201b">Show a test watch alert</button>`);
  case 'logbook':return row('Logbook','<span style="font-size:16px">On the map, tap a plane, then tap 📖 Logbook to see its last 5 flights.</span>')
   +row('FlightAware key',KEY.set?`<span style="font-size:16px;color:#5be37d">✓ Saved on this Pi · ${KEY.used} of ${KEY.limit_at} free lookups used this month</span><button data-act="kdel">Remove key</button>`:`<input id="kVal" type="password" placeholder="Paste or type the AeroAPI key" aria-label="FlightAware key" style="width:330px"><button data-act="ksave">Save</button>`,
     keyMsg||'Without a key, the logbook shows only the flights this screen saw near you. With a free FlightAware AeroAPI Personal key, it shows each plane\'s real last flights from anywhere. Personal keys get $5 of free lookups a month, about 1,000. This screen stops at 900 so it stays free. The Islanders plane logbook is free either way.');
  case 'home':return row('Home spot',HOME?`<span style="font-size:16px;font-weight:600;color:#5be37d">✓ Saved on this screen. It's the orange HOME dot.</span>`:`<span style="font-size:16px;font-weight:600;color:#ffd08a">Not set yet, so everything is centered on JFK.</span>`)
   +row('Set it',`<button data-act="pick" style="background:#f47a2a;border-color:#f47a2a;color:#120800">Pick my house on the map</button>`,'Move the map until the cross is on your house, then tap Save. It stays on this screen only.')
   +row('Or type it',`<input id="hLat" inputmode="decimal" placeholder="Latitude" aria-label="Latitude" value="${HOME?HOME.lat.toFixed(4):''}"><input id="hLon" inputmode="decimal" placeholder="Longitude" aria-label="Longitude" value="${HOME?HOME.lon.toFixed(4):''}"><button data-act="hsave">Save</button>`,homeMsg||'For AvGeeks who know their coordinates. Example: 40.6413 and -73.7781 is JFK.')
   +row('Near means within',ch('radius',5,'5 mi')+ch('radius',10,'10 mi')+ch('radius',15,'15 mi')+ch('radius',25,'25 mi'));
  case 'about':return `<div class="shout"><div class="s1">A KANNER KREATIONS PRODUCTION</div><div class="s2">Dreamed up, designed and built by AK</div><div class="s3">Islanders jumbotron · flight tracker · LED goal lights</div><button data-act="credits" style="margin-top:12px;background:#071634;border-color:#071634;color:#fff">▶ Roll the credits</button></div><div class="credits">
   <p><b>Live planes:</b> <a href="https://adsb.fi">adsb.fi</a> open data, for personal, non-commercial use.</p>
   <p><b>Plane and route facts:</b> adsbdb.com. Route data by David Taylor, Edinburgh and Jim Mason, Glasgow. Routes come from flight schedules, so now and then one is wrong.</p>
   <p><b>Plane photos:</b> Planespotters.net and airport-data.com, by their photographers (named under each photo).</p>
   <p><b>Airline logos:</b> Soaring Symbols. The logos belong to the airlines.</p>
   <p><b>Satellite map:</b> EOxCloudless 2025 by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2025).</p>
   <p><b>Close-up map photos (United States):</b> USGS The National Map: Orthoimagery (public domain).</p>
   <p><b>Address search:</b> © OpenStreetMap contributors (Nominatim).</p>
   <p><b>Runways and airports:</b> OurAirports (public domain).</p>
   <p><b>Team flights:</b> <a href="https://nhlflights.ca">NHL Flights</a>, from airplanes.live and adsb.lol data (Open Database License). Matched by software, sometimes wrong.</p>
   <p><b>Logbook:</b> FlightAware, only with your own key.</p>
   <p style="color:#8d98ab">Status: ${lastOK?'live data '+Math.round((nowMs()-lastOK)/1000)+' seconds ago':'no live data yet'} · ${PL.size} planes in memory.</p></div>`;
  }
}
function setHTML(){const G=groupOf(tab);return `<div class="set" role="dialog" aria-label="Settings"><nav>${GROUPS.map(([k,v,subs])=>`<button data-tab="${subs.includes(tab)?tab:subs[0]}" aria-current="${G[0]===k}">${v}</button>`).join('')}<div style="flex:1"></div><button data-act="done" style="background:#f47a2a;border-color:#f47a2a;color:#120800;text-align:center">Done</button></nav>
   <div class="body"><h3>${G[1]}</h3>${G[2].length>1?`<div class="subtabs">${G[2].map(k=>`<button data-tab="${k}" aria-current="${tab===k}">${TABS[k]}</button>`).join('')}</div>`:''}${setBody()}</div></div>`}

/* ---------- home picking ---------- */
let pickKb=false,pickAddr='',pickMsg='';
async function findAddr(){const a=($('addr')||{}).value||pickAddr;pickAddr=a;pickMsg='Looking…';pickKb=false;renderPick();wire();
 try{const j=await (await fetch('/air/geo?q='+encodeURIComponent(a))).json();if(j.found){MAP.setView([j.lat,j.lon],18,{animate:false});pickMsg='Found. Now move the cross onto your house.'}else pickMsg='Not found. Try adding the town and state.'}catch(e){pickMsg='The address search is not answering right now.'}renderPick();wire()}
function renderPick(){
  S.mode='map';renderMap();
  usgsKind('roads');
  const K=['1234567890','QWERTYUIOP','ASDFGHJKL','ZXCVBNM,'];
  const kb=pickKb?`<div class="pickkb">${K.map(r=>`<div>${[...r].map(c=>`<button data-pk="${c}">${c}</button>`).join('')}</div>`).join('')}<div><button data-pk="SP" style="min-width:260px">space</button><button data-pk="DEL">⌫</button></div></div>`:'';
  view.innerHTML=`<div class="mapui"><div class="pickbar"><span style="flex:1">Drag the map so the cross is right on your house. Pinch, or tap twice and slide one finger up or down to zoom. Or type the address.</span><button data-act="psave" style="background:#f47a2a;border-color:#f47a2a;color:#120800">Save here</button><button data-act="pcancel">Cancel</button></div>
   <div class="addrbar"><input id="addr" placeholder="Address, like 12 Main St, Albany NY" value="${esc(pickAddr)}" autocomplete="off"><button data-act="pkb">⌨</button><button data-act="pfind" style="background:#f47a2a;border-color:#f47a2a;color:#120800">Find</button><span class="addrmsg">${esc(pickMsg)}</span></div>${kb}
   <svg class="cross" viewBox="0 0 60 60" aria-hidden="true"><path d="M30 0V24M30 36V60M0 30H24M36 30H60" stroke="#fff" stroke-width="4"/><path d="M30 0V24M30 36V60M0 30H24M36 30H60" stroke="#f47a2a" stroke-width="2"/><circle cx="30" cy="30" r="4" fill="#f47a2a"/></svg></div>`;
  view.classList.add('passthru');
}
function setHome(lat,lon){HOME={lat:+lat,lon:+lon};save('ft.home',HOME);ST=stNew();save('ft.stats',ST);buildStatic();fitHome()}

/* ---------- drawing everything ---------- */
let cardAt=0;
function render(soft){
  const keepTimer=soft&&S.mode==='table'&&timer;
  if(!keepTimer)clearTimeout(timer);cancelAnimationFrame(raf);lastT=0;
  view.classList.remove('passthru');view.classList.toggle('soft',!!soft);
  if(!soft)cardAt=performance.now();
  const m=S.mode;
  if(picking||!(FOL&&FOL.on))fmap.style.display='none';
  if(picking){renderPick();wire();return}
  if(m!=='map'){$('map').classList.remove('on');rc.style.display='none'}
  if(m!=='side'||(FOL&&FOL.on))sv.style.display='none';
  if(FOL&&FOL.on){$('map').classList.remove('on');rc.style.display='none';if(FOLV==='all'&&FOLS.length<2)FOLV='map';if(FOLV!=='card'&&window.L&&(FOL.state!=='landed'||fmDown(FOL)||FOLV==='all'))renderFolMap();else{fmap.style.display='none';renderFollow()}}
  else ({table:renderTable,map:renderMap,side:renderSide,spotter:renderSpotter,stats:renderStats,board:renderBoard,runway:renderRunway,team:renderTeam}[m]||renderTable)();
  if(showSet)view.insertAdjacentHTML('beforeend',setHTML());
  if(fails>=3&&!(FOL&&FOL.on))view.insertAdjacentHTML('beforeend',`<div class="warnbar">CAN'T REACH THE PLANE DATA RIGHT NOW · TRYING AGAIN</div>`);
  wire();if(!keepTimer)tick();dimNow();
  const b=view.querySelector('.pdots i.on b');if(b)b.style.animationDelay=-(performance.now()-cardAt)+'ms';
}
function wire(){
  // Dec 20: tap a bar to jump to that plane; tapping the one that is showing starts its time over (the cards keep sliding after)
  view.querySelectorAll('.pdots .pd[data-dot]').forEach(el=>el.onclick=e=>{e.stopPropagation();const i=+el.dataset.dot;if(i>=0&&i<cyc().length){idx=i;render();}});
  view.querySelectorAll('[data-act]').forEach(b=>b.onclick=e=>{e.stopPropagation();const a=b.dataset.act;
    if(a==='folcard'||a==='folmap'||a==='folall'){FOLV=a.slice(3);fmKey='';fmUser=0;render();return}
    else if(a==='folreg'){folHide();render();if(S.mode==='map')fitHome();poll();return}
    else if(a==='folback'){const p=sel&&PL.get(sel),t=p&&FOLS.find(t=>t.hex===p.hex||(t.cs&&t.cs===p.cs));folShow();if(t){folId=t.id;folStay=nowMs()+120000;folPick()}render();return}
    else if(a==='folthis'){const p=PL.get(CARDH?CARDH.hex:sel||'');if(CARDH){CARDH=null;S.mode='map'}if(p){b.disabled=true;b.textContent='One moment…';folHid=null;folSet(p.cs||p.r||p.hex,p.hex)}return}
    else if(a==='trip'){if(TRIP&&TRIP.hex===sel&&!TRIP.wait)tripFit();else{const p=PL.get(sel);if(p){tripGet(p);TRIP.zoom=1}}return}
    else if(a==='foltrip'){fmUser=0;fmClose=!fmClose;fmFit();render(true);return}
    else if(a==='set'){showSet=true}else if(a==='done'){showSet=false}
    else if(a==='map'){alertBack=null;S.mode='map';sel=null;saveCfg();render();fitHome();poll();return}
    else if(a==='side'){alertBack=null;S.mode='side';sel=null;saveCfg();render();poll();return}
    else if(a==='table'){alertBack=null;S.mode='table';sel=null;saveCfg()}
    else if(a==='close'){sel=null;logFor=null;if(coolFrom&&COOLON){coolFrom=false;coolLoad()}refreshMarkers()}
    else if(a==='cool'){COOLON=true;coolFrom=false;sel=null;coolLoad();renderMapUI();return}
    else if(a==='coolx'){COOLON=false;clearTimeout(coolT);renderMapUI();return}
    else if(a==='coolgo'){coolGo(b.dataset.i);return}
    else if(a==='fullcard'){if(sel)cardOpen(sel);return}
    else if(a==='cardback'){cardClose();return}
    else if(a==='home'){COOLON=false;fitHome()}
    else if(a==='test'){showSet=false;testAlert();return}
    else if(a==='testcam'){showSet=false;testCam();return}
    else if(a==='testiss'){testIss();return}
    else if(a==='testwatch'){showSet=false;testWatch();return}
    else if(a==='log'){if(sel)openLog(sel);return}
    else if(a==='logback'){logFor=null}
    else if(a==='teammap'){teamMap();return}
    else if(a==='wdel'){S.watch=(S.watch||[]).filter((_,i)=>i!==+b.dataset.i);saveCfg()}
    else if(a==='wadd'){const reg=$('wReg').value.toUpperCase().replace(/\s/g,''),nm=$('wName').value.trim().slice(0,24);
      if(/^[A-Z0-9][A-Z0-9-]{1,9}$/.test(reg)){if(!(S.watch||[]).some(w=>w.reg===reg)){S.watch=[...(S.watch||[]),{reg,name:nm}];saveCfg();watchPoll()}homeMsg='Added '+reg+'.'}else homeMsg='That doesn\'t look like a tail number. Example: N12345.'}
    else if(a==='ksave'){keySave($('kVal').value.trim());return}
    else if(a==='kdel'){keySave('');return}
    else if(a==='hockey'){showSet=false;parent.postMessage('ft:hockey','*')}
    else if(a==='weather'){showSet=false;render();parent.postMessage('ft:weather','*');return}
    else if(a==='kosel'){showSet=false;render();parent.postMessage('ft:kosel','*');return}
    else if(a==='lock'){showSet=false;render();parent.postMessage('ft:lock','*');return}
    else if(a==='credits'){showSet=false;render();if(KIOSK)parent.postMessage('ft:credits','*');else location.href='credits.html';return}
    else if(a==='ttest'){showSet=false;render();touchTest();return}
    else if(a==='night'){NIGHT=!NIGHT;save('ft.night',NIGHT);if(KIOSK)parent.postMessage(NIGHT?'ft:night:on':'ft:night:off','*');dimNow()}
    else if(a==='follow'){folSet(folTyped);return}
    else if(a==='unfollow'){folClear(b.dataset.i);return}
    else if(a==='folsel'){folId=b.dataset.i;folTurn=nowMs();folStay=nowMs()+120000;FOLV='map';fmClose=false;fmUser=0;fmKey='';folPick();render(true);return}
    else if(a==='pick'){showSet=false;picking=true;render();if(HOME)MAP.setView([HOME.lat,HOME.lon],13,{animate:false});else fitHome();return}
    else if(a==='pkb'){pickAddr=($('addr')||{}).value||pickAddr;pickKb=!pickKb;renderPick();wire();return}
    else if(a==='pfind'){findAddr();return}
    else if(a==='psave'){usgsKind('photo');const c=MAP.getCenter();setHome(c.lat,((c.lng+540)%360)-180);picking=false;showSet=true;tab='home';homeMsg='Saved. The map, rings, cards and alerts now use your house.'}
    else if(a==='pcancel'){usgsKind('photo');picking=false;showSet=true;tab='home'}
    else if(a==='hsave'){const la=parseFloat($('hLat').value),lo=parseFloat($('hLon').value);
      if(isFinite(la)&&isFinite(lo)&&Math.abs(la)<=85&&Math.abs(lo)<=180){setHome(la,lo);homeMsg='Saved.'}else homeMsg='Those numbers don\'t look right. Latitude is between -85 and 85, longitude between -180 and 180.'}
    render();if(S.mode!=='map')poll()});
  view.querySelectorAll('[data-pk]').forEach(b=>b.onclick=e=>{e.stopPropagation();const k=b.dataset.pk,i=$('addr');let v=i?i.value:pickAddr;v=k==='DEL'?v.slice(0,-1):(v+(k==='SP'?' ':k)).slice(0,120);pickAddr=v;if(i)i.value=v});
  {const i=$('addr');if(i)i.onkeydown=e=>{e.stopPropagation();if(e.key==='Enter'){pickAddr=i.value;findAddr()}};}
  view.querySelectorAll('[data-k]').forEach(b=>b.onclick=e=>{e.stopPropagation();const k=b.dataset.k;folTyped=k==='DEL'?folTyped.slice(0,-1):(folTyped+k).slice(0,8);folMsg='';render()});
  view.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{tab=b.dataset.tab;homeMsg='';keyMsg='';if(tab==='logbook')keyStatus().then(()=>{if(showSet&&tab==='logbook')render()});render()});
  view.querySelectorAll('[data-m]').forEach(b=>b.onclick=()=>{folHide();alertBack=null;S.mode=b.dataset.m;sel=null;showSet=false;saveCfg();render();if(S.mode==='map')fitHome();poll()});
  view.querySelectorAll('[data-st]').forEach(b=>b.onclick=()=>{S.style=b.dataset.st;saveCfg();render()});
  view.querySelectorAll('[data-sk]').forEach(b=>b.onclick=()=>{S.skin=b.dataset.sk;saveCfg();if(MAP)clearMarkers();render()});
  view.querySelectorAll('[data-s]').forEach(b=>b.onclick=()=>{const k=b.dataset.s,v=b.dataset.v;S[k]=typeof DEF[k]==='number'?+v:typeof DEF[k]==='boolean'?v==='true':v;idx=0;saveCfg();if(MAP){buildStatic();clearMarkers()}render()});
  view.querySelectorAll('[data-t]').forEach(b=>b.onclick=()=>{S[b.dataset.t]=!S[b.dataset.t];idx=0;saveCfg();if(MAP){buildStatic();clearMarkers()}render()});
}
let NIGHT=load('ft.night',false);
window.addEventListener('message',e=>{if(e.data&&e.data.ftNight!==undefined){NIGHT=!!e.data.ftNight;if(showSet)render()}});
function dimNow(){$('dim').style.opacity=!KIOSK&&NIGHT?'.55':'0'}
function afterData(){
  countStats();noteSeen();if(FOL&&FOL.on)return;checkAlerts();checkCam();
  for(const p of nearHome())want(p);
  if(alertOn||picking)return;
  if(S.mode==='map'){if(!showSet){renderMapUI();refreshMarkers();if(fails>=3)view.insertAdjacentHTML('beforeend',`<div class="warnbar">CAN'T REACH THE PLANE DATA RIGHT NOW · TRYING AGAIN</div>`);wire()}
    if(MAP&&MAP.getZoom()>=9)mapPlanes().slice(0,40).forEach(p=>want(p))}
  else if(S.mode==='table'){if(!showSet){const L=cyc(),q=!!view.querySelector('[data-quiet]');if(q||!L.length||!view.querySelector('.card'))render(true)}}
  else if(S.mode==='side'){if(!showSet)for(const q of svHits)want(q.p,q.p.hex===sel)}
  else if(!showSet)render(true);
}
function afterInfo(p){
  if(alertOn||picking||(FOL&&FOL.on))return;
  if(S.mode==='map'){if(sel===p.hex&&!showSet){renderMapUI();wire()}refreshMarkers()}
  else if(S.mode==='table'){const L=cyc();if(L[idx]===p&&!showSet)render(true)}
}
setInterval(()=>{if(S.mode==='map'&&!alertOn&&!picking&&!window.FT_PAUSED&&!window.FT_MOVING)refreshMarkers();dimNow()},1500);
function fit(){const s=Math.min(innerWidth/1024,innerHeight/600);scr.style.transform=s===1?'':`scale(${s})`}
addEventListener('resize',fit);fit();

/* ---------- follow one flight (the Pi keeps watching it, this screen shows it) ---------- */
let FOL=null,folTyped='',folMsg='',MYIP='';
fetch('/info').then(r=>r.json()).then(j=>{MYIP=j.ip||''}).catch(()=>{});
// several flights: they take turns, 20 seconds each. One that is landing goes first. Tap a name to stay on it for 2 minutes
// "Regular planes": he can look at all the planes while a flight is being followed. It comes back when he taps its name, or when it starts to land
let folHid=null;function folHide(){if(!FOLS.length)return;folHid={land:FOLS.filter(t=>t.landing||t.state==='landed').map(t=>t.id),jump:folJump};FOL={on:false};showSet=false}
function folShow(){folHid=null;fmKey='';fmUser=0;FOLV='map';FOL=null;folPick()}
let FOLS=[],folId='',folTurn=0,folStay=0,folJump=0,folT=0;
const folPick=()=>{const L=FOLS;if(folHid&&(!L.length||L.some(t=>(t.landing||fmDown(t))&&!folHid.land.includes(t.id))||folJump!==folHid.jump))folHid=null;if(folHid){FOL={on:false};return}if(!L.length){FOL=FOL&&!FOL.on?FOL:{on:false};return}const n=nowMs(),land=L.find(t=>t.landing||fmDown(t));let t=L.find(q=>q.id===folId);if(n>folStay&&land&&(!t||!(t.landing||fmDown(t))))t=land;if(!t)t=L[0];
  if(t.id!==folId){folId=t.id;folTurn=n;fmClose=false;fmUser=0;fmKey=''}FOL=t};
const fmDown=t=>t.state==='landed'&&t.now-(t.landed_at||0)+(nowMs()-folAt)/1000<75;
async function folPoll(){clearTimeout(folT);try{const j=await (await fetch('/track/state'+(FLYOVER.near(FOLS,HOME)?'?near=1':''))).json(),was=!!(FOL&&FOL.on),old=FOL,sig=t=>t&&t.on?t.id+JSON.stringify(t.last)+t.state+t.name+JSON.stringify(t.route)+(t.events||[]).length+(t.path||[]).length+t.landing:'';const before=sig(old)+FOLS.length,ps=Object.fromEntries(FOLS.map(t=>[t.id,t.state]));
  FOLS=(j.all||(j.on?[j]:[])).filter(t=>t.state!=='landed'||j.now-(t.landed_at||0)<90);folAt=nowMs();for(const t of FOLS){t.now=j.now;if(ps[t.id]&&ps[t.id]!=='landed'&&t.state==='landed'&&(KIOSK||!TESTING))fetch('/led?fx=runway').catch(()=>{})}
  if(j.jump&&j.jump!==folJump){const t=FOLS.find(q=>q.jump===j.jump);if(folJump||FOLS.length===1){if(t){folId=t.id;folTurn=nowMs();folStay=nowMs()+60000}FOLV='map';fmClose=false;fmUser=0;fmKey=''}folJump=j.jump}
  FOL=null;folPick();if(!FOL)FOL={on:false};
  if(!picking&&!alertOn&&(was!==!!FOL.on||(FOL.on&&!showSet&&sig(FOL)+FOLS.length!==before)))render(true)}catch(e){}
  folT=setTimeout(folPoll,FOLS.some(t=>t.landing)||PW.cur?3000:FOLS.length?8000:10000)}
setInterval(()=>{if(FOLS.length<2||!FOL||!FOL.on||showSet||picking||alertOn||FOLV==='all')return;const n=nowMs();if(n<folStay||n-folTurn<20000||n-fmUser<30000||FOL.landing||fmDown(FOL))return;folId=FOLS[(FOLS.findIndex(t=>t.id===FOL.id)+1)%FOLS.length].id;folTurn=n;fmClose=false;fmUser=0;fmKey='';folPick();render(true)},1000);
async function folSet(q,hex=''){try{const r=await fetch('/track/set',{method:'POST',headers:{'Accept':'application/json','Content-Type':'application/x-www-form-urlencoded'},body:'q='+encodeURIComponent(q)+(hex?'&hex='+hex:'')});
  const j=await r.json();if(!r.ok){folMsg=j.error||'That did not work.';if(hex)toast(folMsg.toUpperCase());render();return}folTyped='';folMsg='';showSet=false;folJump=1;await folPoll();render()}catch(e){folMsg='Could not reach the jumbotron helper.';render()}}
async function folClear(id){try{await fetch('/track/clear',{method:'POST',headers:{'Accept':'application/json','Content-Type':'application/x-www-form-urlencoded'},body:'id='+encodeURIComponent(id||'')})}catch(e){}FOLS=FOLS.filter(t=>id&&t.id!==id);FOL=null;folPick();if(!FOL)FOL={on:false};if(!FOL.on)showSet=false;render();poll()}
// sold by Delta, flown by a partner airline: show the name and number on the ticket
const folBrand=t=>({DAL:'Delta Connection',AAL:'American Eagle',UAL:'United Express',ASA:'Alaska Airlines',ACA:'Air Canada'})[t.brand]||'',folNum=t=>{const n=t.brand?((airlineByIcao(t.brand)||{}).iata||t.brand)+(t.cs||'').slice(3):(t.route&&t.route.num)||'';return n?n.slice(0,2)+' '+n.slice(2):''};
function renderFollow(){
  const t=FOL,r=t.route||{},L=t.last,fr=r.from,to=r.to,st=t.state;
  const pfx=(t.cs||'').slice(0,3),cat=airlineByIcao(t.brand||pfx),own=folBrand(t);
  const f={code:(cat&&cat.iata)||pfx.slice(0,2)||'?',cat,al:own||r.airline||(cat&&cat.name)||''};
  const big={searching:'Looking for the plane',gate:'At the gate',air:t.where||'In the air',lost:'Out of tracker range',landed:'Landed'+(to?' in '+(to.city||to.code):'')}[st]||'';
  const small={searching:'It shows up once the plane turns on its tracker, usually at the gate or when it takes off. Checking every 15 seconds.',
   gate:fr?'Waiting to leave '+(fr.city||fr.code):'Waiting to leave',air:L&&L.vr>500?'Climbing':L&&L.vr<-500?'Heading down':'Cruising',
   lost:'No live position since '+(t.seen?hhmm(t.seen*1000):'a while')+'. This is normal over the ocean or far from land. It comes back when the plane does.',landed:'The regular planes come back in a minute.'}[st]||'';
  const left=t.eta?Math.max(0,t.eta-t.now)/3600:null,lt=left==null?'—':left>=1?Math.floor(left)+' H '+String(Math.round(left%1*60)).padStart(2,'0')+' M':Math.round(left*60)+' MIN';
  const tiles=[['HEIGHT',L?(L.ground?'ON THE GROUND':U.alt(L.alt)):'—'],['SPEED',L&&!L.ground?U.spd(L.gs):'—'],[t.eta_src?'LANDS (FLIGHTAWARE)':'LANDS ABOUT',t.eta?hhmm(t.eta*1000):'—'],['TIME LEFT',st==='air'?lt:'—']];
  const ev=(t.events||[]).slice(-4).reverse();
  view.innerHTML=`<div class="card" style="background:#071634;color:#fff;padding:26px 36px">
 <svg width="1024" height="600" viewBox="0 0 1024 600" aria-hidden="true" style="position:absolute;inset:0"><g stroke="#0e2552"><path d="M0 150H1024M0 300H1024M0 450H1024M256 0V600M512 0V600M768 0V600"/></g></svg>
 <div style="position:relative;display:flex;gap:22px;align-items:center">
  ${cat?logoHTML(f,110):''}
  <div style="flex:1;min-width:0">
   <div style="display:flex;font-family:'Barlow Condensed';font-weight:700;font-size:19px;letter-spacing:1px"><span style="background:#f47a2a;padding:5px 12px">FOLLOWING</span><span style="background:#fff;color:#071634;padding:5px 12px">${esc(t.name||t.q)}</span><span style="padding:5px 12px;color:#b9c6e4">${clock()}</span></div>
   <div style="font-family:'Barlow Condensed';font-weight:800;font-size:44px;line-height:1.05;text-transform:uppercase;margin-top:8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(f.al||t.cs||t.q)}${folNum(t)?' <span style="color:#f47a2a">'+esc(folNum(t))+'</span>':''}</div>
  </div>
 </div>
 <div style="position:relative;display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:24px;margin-top:22px">
  ${fr?routeBig(fr.code||'?',fr.city||'','left'):'<div></div>'}
  <div>${t.prog!=null?`<div style="position:relative;height:6px;background:#1d3a75;border-radius:3px"><div style="width:${t.prog}%;height:6px;background:#f47a2a;border-radius:3px"></div><div style="position:absolute;top:-14px;left:calc(${t.prog}% - 17px)">${ICONS.svg(folKind(t),90,ICONS.YEL,36)}</div></div>
   <div style="text-align:center;font-size:17px;font-weight:700;margin-top:12px">${t.prog}% of the way · ${U.dist(t.flown).replace(/\.\d /,' ')} flown of ${U.dist(t.flown+t.left).replace(/\.\d /,' ')}</div>`:''}</div>
  ${to?routeBig(to.code||'?',to.city||'','right'):'<div></div>'}
 </div>
 <div style="position:relative;margin-top:16px;display:flex;gap:28px;align-items:flex-end">
  <div style="flex:1;min-width:0"><div style="font-family:'Barlow Condensed';font-weight:800;font-size:46px;line-height:1;text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(big)}</div>
   <div style="font-size:16px;color:#b9c6e4;font-weight:600;margin-top:4px">${esc(small)}</div></div>
 </div>
 <div style="position:relative;display:grid;grid-template-columns:repeat(4,minmax(0,1fr)) 1.35fr;gap:12px;margin-top:16px;font-family:'Barlow Condensed'">
  ${tiles.map(([k,v])=>`<div style="background:rgba(255,255,255,.07);border-top:4px solid #f47a2a;padding:8px 14px"><div style="font-size:15px;letter-spacing:1.5px;color:#b9c6e4;font-weight:700">${k}</div><div style="font-size:${String(v).length>9?24:32}px;font-weight:800;line-height:1.15;white-space:nowrap">${esc(v)}</div></div>`).join('')}
  <div style="background:rgba(255,255,255,.07);border-top:4px solid #fff;padding:8px 12px;font-family:'Barlow';font-size:13px;line-height:1.45"><div style="font-family:'Barlow Condensed';font-size:15px;letter-spacing:1.5px;color:#b9c6e4;font-weight:700">UPDATES</div>
   ${ev.length?ev.map(e=>`<div style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis"><b style="color:#f47a2a">${hhmm(e.t*1000)}</b> ${esc(e.txt)}</div>`).join(''):'<div style="color:#8d98ab">None yet</div>'}</div>
 </div>
 <div class="credit">Live position: <a href="https://adsb.fi">adsb.fi</a> · route: adsbdb.com, VRS standing data</div>${st==='landed'&&t.landed_at&&t.now-t.landed_at<60?`<div class="landed-flash"><div>LANDED</div><span>${esc(to?(to.city||to.code):'')}</span></div>`:''}</div>`+(FOLS.length>1?`<div style="position:absolute;right:20px;top:18px;display:flex;gap:8px;z-index:6">${folChips()}</div>`:'')+btns(st==='landed'?'':'<button class="sbtn" data-act="folmap">Map</button>'+regBtn);
}

/* ---------- the followed flight on a map: solid orange = where it flew, orange dots = the direct way to where it lands ---------- */
let FOLV='map',FM=null,fmLay=null,fmPl=null,fmClose=false,fmUser=0,fmKey='',folAt=0,fmAuto=false;
const fmap=document.createElement('div');fmap.id='fmap';fmap.style.cssText='position:absolute;inset:0;background:#06101f;display:none;z-index:1';$('map').after(fmap);
function fmTiles(M){
  if(ESRI_ON)L.tileLayer('/air/esri?z={z}&x={x}&y={y}',{maxNativeZoom:19,maxZoom:19,attribution:ATTR_ESRI,keepBuffer:2,updateWhenIdle:true}).addTo(M);
  else L.tileLayer(TESTING&&QS.get('tiles')||TILE_URL,{maxNativeZoom:15,maxZoom:19,attribution:ATTR.split(' · Close')[0],keepBuffer:2,updateWhenIdle:true}).addTo(M);
  if(!ESRI_ON){const y=L.tileLayer('/air/tile?k=photo&z={z}&x={x}&y={y}',{bounds:US_BOUNDS,minZoom:12,maxNativeZoom:16,maxZoom:19,keepBuffer:2,updateWhenIdle:true});blackOut(y);y.addTo(M)}}
function fmInit(){if(FM)return;esriMade=ESRI_ON;FM=L.map(fmap,{zoomControl:false,attributionControl:true,minZoom:2,maxZoom:15,zoomSnap:0,doubleClickZoom:true,preferCanvas:true}).setView([home().lat,home().lon],7);FM.attributionControl.setPrefix(false).setPosition('topright');
  fmTiles(FM);
  fmLay=L.layerGroup().addTo(FM);FM.getContainer().addEventListener('pointerdown',()=>{fmUser=nowMs()},true);}
// the shortest way between two places, as points on the map
function fmArc(a,b){const R=Math.PI/180,v=p=>[Math.cos(p[0]*R)*Math.cos(p[1]*R),Math.cos(p[0]*R)*Math.sin(p[1]*R),Math.sin(p[0]*R)],A=v(a),B=v(b),w=Math.acos(Math.max(-1,Math.min(1,A[0]*B[0]+A[1]*B[1]+A[2]*B[2])));if(w<.002)return [a,b];
  const n=Math.max(8,Math.ceil(w*60)),o=[];for(let i=0;i<=n;i++){const f=i/n,x=Math.sin((1-f)*w)/Math.sin(w),y=Math.sin(f*w)/Math.sin(w),q=A.map((c,k)=>c*x+B[k]*y);o.push([Math.atan2(q[2],Math.hypot(q[0],q[1]))/R,Math.atan2(q[1],q[0])/R])}return o}
// crossing the date line: keep going instead of jumping to the other side of the map
const fmNear=(p,c)=>{let l=p[1];while(l-c>180)l-=360;while(l-c<-180)l+=360;return [p[0],l]},fmRun=(P,c)=>P.map(p=>{const q=fmNear(p,c);c=q[1];return q});
// where it is right now: the last position, moved ahead by its speed (up to a minute and a half)
const FMC=['#f47a2a','#4cc3ff','#7be36a','#ff7ac0','#ffd84a','#b79bff','#ffffff','#5fe0c8'],folNm=t=>t.name||folNum(t)||t.q,folCity=a=>a&&(a.city||a.code)||'';
const folChips=()=>FOLS.map((t,i)=>`<button data-act="folsel" data-i="${esc(t.id)}" style="border:0;border-radius:6px;padding:9px 14px;font:800 19px 'Barlow Condensed';white-space:nowrap;background:${FOLV!=='all'&&t.id===FOL.id?'#f47a2a':'rgba(7,22,52,.93)'};color:#fff">${FOLV==='all'?`<i style="display:inline-block;width:12px;height:12px;border-radius:50%;background:${FMC[i%8]};margin-right:8px"></i>`:''}${esc(folNm(t))}</button>`).join('');
// where it is on the screen: a few seconds late, but only along positions that really came in
const PLAY=new CAM.Play(),fmLag=t=>t.landing||t.state==='landed'||FLYOVER.near([t],HOME)?13:28,srvNow=t=>t.now+(nowMs()-folAt)/1000,fmAt=t=>PLAY.at(t,srvNow(t),fmLag(t),nowMs());
function fmPos(t){const q=t&&t.last?fmAt(t):null;return q?[q.lat,q.lon]:null}
function fmData(t){const r=t.route||{},ok=a=>a&&a.lat!=null&&a.lon!=null?[+a.lat,+a.lon]:null;let F=ok(r.from),T=ok(r.to),P=fmPos(t);const c=F?F[1]:P?P[1]:home().lon;if(F)F=fmNear(F,c);if(P)P=fmNear(P,c);if(T)T=fmNear(T,P?P[1]:c);return {F,T,P,c}}
// the landing: the plane and the airport fill the map, so it zooms in by itself as they get closer
const fmLand=()=>FOLV==='map'&&FOL&&(FOL.landing||fmDown(FOL));let fmLandAt=0;
// the landing: the map stands still while the plane glides over it, and zooms in a step each time the plane has come much closer
let LC=null,lcS=null,lcFlag='';
function cvLine(x,A,col,w,dots){if(A.length<2)return;x.lineJoin=x.lineCap='round';const go=()=>{x.beginPath();A.forEach((q,i)=>i?x.lineTo(q[0],q[1]):x.moveTo(q[0],q[1]));x.stroke()};if(dots)x.setLineDash([.1,11]);else{x.strokeStyle='rgba(4,16,42,.55)';x.lineWidth=w+4;go()}x.strokeStyle=col;x.lineWidth=w;go();x.setLineDash([])}
const folKind=t=>ICONS.kind(t.last&&t.last.type,'',false,false);
function cvPlane(x,q,trk,size,kd){kd=kd||'narrow';size=size*Math.max(.95,Math.min(1.25,ICONS.SIZE[kd]/36));x.save();x.translate(q[0],q[1]);x.rotate(trk*R);x.scale(size/100,size/100);x.translate(-50,-50);const pp=ICONS.path2(kd);x.lineJoin='round';x.lineWidth=5;x.strokeStyle='#10131a';x.stroke(pp);x.fillStyle=ICONS.YEL;x.fill(pp);x.restore()}
function cvSpot(x,q,name,home){x.beginPath();x.arc(q[0],q[1],home?13:8,0,7);x.fillStyle='#fff';x.fill();x.beginPath();x.arc(q[0],q[1],home?7:4,0,7);x.fillStyle=home?'#f47a2a':'#0b2350';x.fill();
  if(!name)return;x.font="800 20px 'Barlow Condensed'";const w=x.measureText(name).width+20;x.fillStyle='#071634';x.fillRect(q[0]-w/2,q[1]+(home?18:13),w,28);x.fillStyle='#fff';x.textAlign='center';x.textBaseline='middle';x.fillText(name,q[0],q[1]+(home?33:28))}
function lcStop(){if(LC){LC.remove();LC=null;lcS=null}}
function lcFrame(){
  const t=FOL,on=t&&t.on&&fmLand()&&!alertOn&&!showSet&&!picking&&fmap.style.display!=='none';if(!on){if(LC&&!alertOn&&!(t&&fmLand()))lcStop();return}
  const p=fmAt(t),r=t.route||{},T=r.to&&r.to.lat!=null?[+r.to.lat,+r.to.lon]:null;if(!p)return;
  if(!LC){LC=new CAM.Cam(scr,1024,600,fmTiles,1,true);fmap.after(LC.el);lcS={d:0,stage:'',at:0}}
  const S1=lcS,P=[p.lat,p.lon],d=T?miles({lat:P[0],lon:P[1]},{lat:T[0],lon:T[1]}):0,n=performance.now(),down=t.state==='landed'&&p.c>=(t.landed_at||0)-14&&d<4,v0=LC.tick(),pad=[190,190,160,110];
  if(!LC.busy){const q=v0&&LC.px(v0,P[0],P[1]),off=q&&(q[0]<60||q[0]>964||q[1]<100||q[1]>490),box=(c,m)=>[[c[0]-m/69.1,c[1]-m/52],[c[0]+m/69.1,c[1]+m/52]];let go=null;
    if(!v0)go=T?[P,T]:box(P,5);
    else if(down){if(S1.stage!=='down'||off){S1.stage='down';go=box(P,.55)}}
    else if(T&&d<1.8){if(S1.stage!=='end'){S1.stage='end';go=box(T,1.5)}}
    else if(T&&n-S1.at>6000&&(d<S1.d*.55||off||(S1.stage==='end'&&d>3))){S1.stage='';go=[P,T]}
    if(go){S1.d=d;S1.at=n;LC.go(LC.fit(go,S1.stage?[130,60,120,60]:pad,down?16:14),!v0)}}
  const v=LC.tick(),x=LC.x;if(!v)return;x.clearRect(0,0,1024,600);const X=a=>LC.px(v,a[0],a[1]);
  if(T&&!down&&d>.6)cvLine(x,[X(P),X(T)],'#ff9a4d',4,true);
  cvLine(x,PLAY.line(t,p).map(X),GRN,5);if(T)cvSpot(x,X(T),folCity(r.to));cvPlane(x,X(P),p.trk,62,folKind(t));
  if(p.wait>30&&!down){x.font="700 19px 'Barlow Condensed'";const m='Waiting for the plane’s next position',w=x.measureText(m).width+24;x.fillStyle='rgba(7,22,52,.93)';x.fillRect(16,122,w,32);x.fillStyle='#ffd84a';x.textAlign='left';x.textBaseline='middle';x.fillText(m,28,139)}
  const f=t.id+down;if(f!==lcFlag){lcFlag=f;render(true)}
}
(function loop(){requestAnimationFrame(loop);const n=performance.now();if(!loop.t||n-loop.t<30){loop.t=loop.t||n;return}loop.t=n;try{glide(n);lcFrame();paFrame()}catch(e){if(!loop.e){loop.e=1;console.error(e)}}})();
function fmFit(){if(!FM)return;const L0=FOLV==='all'?FOLS:[FOL],B=[];let P1=null;for(const t of L0){const {F,T,P}=fmData(t);B.push(...[F,T,P].filter(Boolean));if(F&&T)B.push(...fmRun(fmArc(F,T),F[1]));P1=P1||P}
  if(fmClose&&P1&&FOLV==='map')FM.setView(P1,Math.max(8,Math.min(10,FM.getZoom()<8?8:FM.getZoom())),{animate:false});
  else if(B.length>1)FM.fitBounds(L.latLngBounds(B),{paddingTopLeft:[70,120],paddingBottomRight:[70,150],maxZoom:10,animate:false});else if(P1)FM.setView(P1,8,{animate:false});else FM.setView([home().lat,home().lon],7,{animate:false})}
const fmMk={};
function fmDraw(){const was={};for(const k in fmMk){was[k]=fmMk[k].getLatLng();delete fmMk[k]}fmLay.clearLayers();const all=FOLV==='all',seen={},land=fmLand(),boxes=[],hit=b=>boxes.some(o=>b[0]<o[2]&&b[2]>o[0]&&b[1]<o[3]&&b[3]>o[1]),pt=p=>FM.latLngToContainerPoint(p);
  if(all)for(const t of FOLS){const {F,T,P}=fmData(t);if(P){const q=pt(P);boxes.push([q.x-24,q.y-24,q.x+24,q.y+24])}for(const [p,a] of [[F,(t.route||{}).from],[T,(t.route||{}).to]])if(p){const q=pt(p),w=folCity(a).length*5+12;boxes.push([q.x-w,q.y-8,q.x+w,q.y+42])}}
  (all?FOLS:[FOL]).forEach((t,n)=>{const col=all?FMC[FOLS.indexOf(t)%8]:GRN,{F,T,P}=fmData(t),far=t.state==='lost',w=all?4:5;
  const line=A=>{if(A.length<2)return;L.polyline(A,{color:'#04102a',weight:w+4,opacity:.55,interactive:false}).addTo(fmLay);L.polyline(A,{color:col,weight:w,opacity:1,interactive:false}).addTo(fmLay)},dots=A=>{if(A.length>1)L.polyline(A,{color:all?col:'#ff9a4d',weight:4,opacity:.95,dashArray:'1 11',lineCap:'round',interactive:false}).addTo(fmLay)};
  if(P){const pts=t.path||[];let cur=F?F[1]:P[1],run=[];
    if(F){const p0=pts.length?[pts[0][0],pts[0][1]]:P,gap=miles({lat:F[0],lon:F[1]},{lat:p0[0],lon:p0[1]});if(gap>12)dots(fmRun(fmArc(F,p0),cur));else if(!t.last.ground)run=[F]}   // the part before the Pi was watching: dots until the real path is known
    const pq=fmAt(t);for(const p of PLAY.line(t,pq).slice(0,-1)){const q=fmNear(p,cur);cur=q[1];run.push(q)}if(!t.last.ground||pts.length)run.push(fmNear(P,cur));line(run);if(T&&t.state!=='landed')dots(fmRun(fmArc(P,T),P[1]))}
  else if(F&&T)dots(fmRun(fmArc(F,T),F[1]));
  const r=t.route||{};for(const [p,a] of [[F,r.from],[T,r.to]])if(p&&!seen[a.code]){seen[a.code]=1;L.marker(p,{interactive:false,keyboard:false,icon:L.divIcon({className:'pm',iconSize:[0,0],html:`<div style="position:absolute;left:-8px;top:-8px;width:16px;height:16px;box-sizing:border-box;border:4px solid #fff;background:#0b2350;border-radius:50%"></div><div style="position:absolute;top:13px;left:0;transform:translateX(-50%);background:#071634;color:#fff;padding:3px 10px;white-space:nowrap;font:800 20px 'Barlow Condensed'">${esc(folCity(a))}</div>`})}).addTo(fmLay)}
  let at='left:30px;top:-15px';if(all&&P){const q=pt(P),w=folNm(t).length*10+22,O=[[30,-15],[-30-w,-15],[-w/2,-60],[-w/2,32],[30,-52],[30,24],[-30-w,-52],[-30-w,24]],o=O.find(o=>!hit([q.x+o[0],q.y+o[1],q.x+o[0]+w,q.y+o[1]+30]))||O[0];boxes.push([q.x+o[0],q.y+o[1],q.x+o[0]+w,q.y+o[1]+30]);at=`left:${o[0]}px;top:${o[1]}px`}
  const M=land&&was[t.id]&&P&&Math.abs(was[t.id].lat-P[0])+Math.abs(was[t.id].lng-P[1])<.03?was[t.id]:P;   // no jump when a new position comes in
  if(P)fmMk[t.id]=L.marker(M,{interactive:all,keyboard:false,zIndexOffset:900,icon:L.divIcon({className:'pm',iconSize:[0,0],html:`<div style="position:absolute;left:-31px;top:-31px;opacity:${far?.6:1}">${ICONS.svg(folKind(t),(fmAt(t)||t.last).trk||0,ICONS.YEL,62)}</div>${all?`<div style="position:absolute;${at};background:${col};color:#071634;padding:3px 10px;white-space:nowrap;font:800 20px 'Barlow Condensed'">${esc(folNm(t))}</div>`:''}`})}).on('click',()=>{folId=t.id;folStay=nowMs()+120000;FOLV='map';fmKey='';folPick();render(true)}).addTo(fmLay)})}
function renderFolMap(){const all=FOLV==='all',t=FOL,r=t.route||{},l=t.last,st=t.state,land=fmLand();fmap.style.display='block';fmInit();FM.invalidateSize(false);
  const key=(all?FOLS:[t]).map(t=>[t.id,!!t.last,t.route&&t.route.from&&t.route.from.code,t.route&&t.route.to&&t.route.to.code].join()).join(';')+FOLV+(land?'L':'');
  if(key!==fmKey){const _=0;fmKey=key;fmFit()}if(!land)fmDraw();
  const pfx=(t.cs||'').slice(0,3),cat=airlineByIcao(t.brand||pfx),nm=t.name||folBrand(t)||r.airline||(cat&&cat.name)||t.cs||t.q,num=folNum(t)||(t.name?t.q:'');
  const left=t.eta?Math.max(0,t.eta-t.now-(nowMs()-folAt)/1000):null,lt=left==null?'—':left>=3600?Math.floor(left/3600)+' H '+String(Math.floor(left%3600/60)).padStart(2,'0')+' M':Math.max(1,Math.round(left/60))+' MIN';
  const seenDown=st==='landed'&&(!land||lcFlag===t.id+true),big=seenDown?'Landed'+(r.to?' in '+folCity(r.to):''):t.landing||st==='landed'?'Landing in '+folCity(r.to)+(st==='landed'?', any moment':left!=null?left<60?', any moment':' in about '+Math.max(1,Math.round(left/60))+' minute'+(Math.round(left/60)>1?'s':''):''):({searching:'Looking for the plane',gate:'On the ground'+(r.from?' in '+folCity(r.from):''),air:t.where||'In the air',lost:'Last seen '+(t.seen?hhmm(t.seen*1000):'')}[st]||''),small={searching:t.now-t.set>150?'Already flying? Type the callsign from Flightradar24, like RPA5812.':'It shows up when its tracker turns on, at the gate or at takeoff.',lost:'No tracker can hear it right now. Normal over the ocean.'}[st]||'';
  const cell=(k,v)=>`<div style="min-width:0"><div style="font:700 15px 'Barlow Condensed';letter-spacing:1.5px;color:#b9c6e4">${k}</div><div style="font:800 30px 'Barlow Condensed';line-height:1.1;white-space:nowrap">${esc(v)}</div></div>`;
  const head=all?'':`<div style="position:absolute;left:16px;top:14px;background:${land?'#f47a2a':'rgba(7,22,52,.93)'};border-left:8px solid ${land?'#fff':'#f47a2a'};padding:8px 18px 10px;color:${land?'#0b1730':'#fff'};max-width:${FOLS.length>1?520:640}px;pointer-events:none"><div style="font:800 32px 'Barlow Condensed';line-height:1.1;text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(nm)}${num&&num!==nm?` <span style="color:${land?'#fff':'#f47a2a'}">${esc(num)}</span>`:''}</div><div style="font:${land?'800 27px':'700 21px'} 'Barlow Condensed';margin-top:2px">${esc(big)}</div>${small?`<div style="font-size:15px;color:#b9c6e4;margin-top:2px">${small}</div>`:''}</div>`;
  const foot=all?FOLS.slice(0,4).map(t=>cell(esc(folNm(t)).toUpperCase(),t.state==='air'&&t.eta?'Lands '+hhmm(t.eta*1000):{gate:'At the gate',lost:'Out of range',landed:'Landed',searching:'Looking'}[t.state]||'In the air')).join(''):cell('HEIGHT',l?(l.ground?'GROUND':U.alt(l.alt)):'—')+cell('SPEED',l&&!l.ground?U.spd(l.gs):'—')+cell('LANDS',t.eta?hhmm(t.eta*1000):'—')+cell('TIME LEFT',st==='air'?lt:'—');
  view.innerHTML=`<div class="mapui">${head}${FOLS.length>1?`<div style="position:absolute;right:16px;top:28px;display:flex;flex-direction:column;align-items:flex-end;gap:6px">${folChips()}</div>`:''}
   <div style="position:absolute;left:0;right:0;bottom:0;height:88px;background:rgba(7,22,52,.93);border-top:4px solid #f47a2a;color:#fff;display:flex;align-items:center;gap:${all?28:34}px;padding:0 16px 0 24px;box-sizing:border-box">${foot}</div>${btns((FOLS.length>1&&!all?'<button class="sbtn" data-act="folall">All flights</button>':'')+(!all&&l&&!land&&FOLS.length<2?`<button class="sbtn" data-act="foltrip">${fmClose?'Whole trip':'Close up'}</button>`:'')+(all?'<button class="sbtn" data-act="folmap">One flight</button>':'<button class="sbtn" data-act="folcard">▣ Card</button>')+regBtn)}</div>`;
  view.classList.add('passthru')}
// once a second, together with the line behind it. The landing has its own camera (lcFrame)
setInterval(()=>{if(!(FOL&&FOL.on)||FOLV==='card'||!FM||fmap.style.display==='none'||alertOn||document.hidden||fmLand())return;const n=nowMs();fmDraw();
  if(FOLV==='map'&&n-fmUser>30000){const {P}=fmData(FOL);if(fmClose&&P)FM.setView(P,FM.getZoom(),{animate:false});else if(fmUser){fmUser=0;fmFit()}}},1000);

/* ---------- start ---------- */
// which satellite map: the good one needs the owner's key. If the helper does not answer yet (it may still be starting), the last answer counts, and it is asked again until it answers
async function esriAsk(n){let v=null;for(let i=0;i<n&&v==null;i++){try{const r=await fetch('/air/key',{cache:'no-store',signal:AbortSignal.timeout(4000)});if(r.ok)v=!!(await r.json()).esri}catch(e){}if(v==null&&i<n-1)await new Promise(r=>setTimeout(r,1500))}
  if(v==null){ESRI_ON=load('ft.esri',false)===true;esriLater()}else{ESRI_ON=v;save('ft.esri',v);if(esriMade!=null&&esriMade!==v){location.reload();await new Promise(()=>{})}}}   // a map was already open with the other picture
function esriLater(){setTimeout(async()=>{try{const r=await fetch('/air/key',{cache:'no-store'});if(r.ok){const v=!!(await r.json()).esri;save('ft.esri',v);if(v!==ESRI_ON)location.reload();return}}catch(e){}esriLater()},10000)}
async function start(){
  await esriAsk(6);
  try{AIRLINES=await (await fetch('data/airlines.json')).json();for(const a of AIRLINES)if(a.icao)AL_ICAO[a.icao]=a}catch(e){}
  try{AIRPORTS=await (await fetch('data/airports.json')).json()}catch(e){}
  try{AIRPORTS2=await (await fetch('data/airports-medium.json')).json()}catch(e){}
  await folPoll();
  if(S.mode==='map'){render();fitHome()}else render();
  poll();setTimeout(teamPoll,1500);setTimeout(watchPoll,3000);keyStatus();
}
/* ---------- a followed flight comes over the house: where to stand, where to look, and when ---------- */
const PW=new FLYOVER.Watch();let paEl=null,paCam=null,paP=null,paC=null,paV=null,paMap2=null,paCor='',paKey='',paDemo=null,paFit=0;
const paAge=t=>paDemo?Math.max(0,nowMs()/1000-t.last.t):Math.max(0,t.now-t.last.t+(nowMs()-folAt)/1000);
const PAO={maxZoom:18,zoomSnap:0,dragging:false,touchZoom:false,doubleClickZoom:false,scrollWheelZoom:false,keyboard:false,preferCanvas:true,fadeAnimation:false};
function paStop(){if(paEl){paEl.remove();paEl=null;if(paCam){paCam.remove();paCam=null}paP=paV=paC=null;if(paMap2){paMap2.remove();paMap2=null}paCor='';paKey='';alertOn=false;render(true)}}
function paTick(){
  if(paDemo&&PW.cur&&PW.cur.end&&nowMs()/1000>PW.cur.end-1)paDemo=null;
  const C=HOME||paDemo?PW.tick(paDemo?[paDemo(nowMs())]:FOLS,home(),nowMs()/1000,paAge):null;
  if(!C||picking||(alertOn&&!paEl)){if(!C)paStop();return}
  if(!paEl){alertOn=true;clearTimeout(timer);paEl=document.createElement('div');paEl.className='passov';
    paEl.innerHTML=`<div class="pamap"></div><div class="pain"><div class="pamap2"></div><div class="paarrow"></div></div><div class="pan">N<br>↑</div><div class="paside"></div><button class="camx pax" aria-label="Close">✕</button>`;scr.appendChild(paEl);
    paEl.querySelector('.pax').onclick=()=>{PW.skip(nowMs()/1000);paDemo=null;if(KIOSK)parent.postMessage('ft:passoff','*');paStop()};
    paCam=new CAM.Cam(paEl.querySelector('.pamap'),560,600,fmTiles,1)}
  paC=C;  paDraw(C)}
// the big map: it stands still while the plane glides, zooms in a step when the plane has come much closer, and near the house keeps the house in the middle
function paFrame(){const C=paC;if(!C||!paEl||!paCam)return;const {t,stage:st}=C,h=home(),k=69.1*Math.cos(h.lat*R),n=performance.now(),q=FLYOVER.passOf(t.last,paAge(t),h);
  const b=q?q.now:C.p.now,v=t.last.gs*1.15078/3600,trk=t.last.trk;if(!paP)paP={e:b.e,n:b.n,trk,ms:n};const dt=Math.min(.5,(n-paP.ms)/1000);paP.ms=n;
  if(q||st==='past'){const a=1-Math.exp(-dt/1.4);paP.e+=v*Math.sin(paP.trk*R)*dt;paP.n+=v*Math.cos(paP.trk*R)*dt;if(q){paP.e+=(b.e-paP.e)*a;paP.n+=(b.n-paP.n)*a}paP.trk+=(((trk-paP.trk+540)%360)-180)*a}
  const H=[h.lat,h.lon],P=[h.lat+paP.n/69.1,h.lon+paP.e/k],m=Math.hypot(paP.e,paP.n),mid=st==='look'||st==='past',cam=paCam,box=r=>[[h.lat-r/69.1,h.lon-r/k],[h.lat+r/69.1,h.lon+r/k]];
  const v0=cam.tick();if(!cam.busy){let go=null,pad=[90,80,90,80],V=paV;
    if(mid){const r=Math.max(1.2,Math.min(5,m*1.35));if(!V||!V.r||m>V.r*.98&&V.r<5||r<V.r*.55){go=box(r);pad=[0,0,0,0];paV={r}}}
    else if(!V||V.r||m<V.d*.6||m>V.d*1.25){go=[P,H];paV={d:m}}
    if(go)cam.go(cam.fit(go,pad,15),!v0)}
  const V=cam.tick(),x=cam.x;if(!V)return;x.clearRect(0,0,560,600);const X=a=>cam.px(V,a[0],a[1]),far=travel({lat:P[0],lon:P[1]},paP.trk,Math.max(6,m*2.5));
  if(!C.p0)C.p0=P;if(st!=='past')cvLine(x,[X(P),X([far.lat,far.lon])],'#ff9a4d',4,true);
  const T=(t.trail||[]).filter(a=>a[2]>=t.last.t-600);cvLine(x,(T.length?T.map(a=>[a[0],a[1]]):[C.p0]).concat([P]).map(X),GRN,5);cvSpot(x,X(H),'Your house',true);cvPlane(x,X(P),paP.trk,76,folKind(t))}
function paDraw(C){
  const {t,p,stage:st}=C,h=home(),H=[h.lat,h.lon],close=st!=='far'&&st!=='gone',look=st==='look',now=p.now,face=look?now:p.up,k=69.1*Math.cos(h.lat*R),P=[h.lat+now.n/69.1,h.lon+now.e/k];
  const dot=q=>`<div style="position:absolute;left:-${q/2}px;top:-${q/2}px;width:${q}px;height:${q}px;box-sizing:border-box;border:${q*.23}px solid #fff;background:#f47a2a;border-radius:50%;box-shadow:0 1px 6px #000"></div>`;
  // the small picture: his own street, and the arrow. It sits in the corner on the other side of the house from the plane's line
  const box=paEl.querySelector('.pain'),inn=close&&st!=='past';box.style.display=inn?'block':'none';
  if(inn){if(!paCor){const u=[Math.sin(p.c.b*R),-Math.cos(p.c.b*R)],q=[['br',1,1],['bl',-1,1],['tr',1,-1],['tl',-1,-1]].map(([n,x,y])=>[n,-(x*u[0]+y*u[1])+(y>0?.02:0)]).sort((a,b)=>b[1]-a[1]);paCor=q[0][0]}box.className='pain '+paCor;
    if(!paMap2){paMap2=L.map(paEl.querySelector('.pamap2'),{zoomControl:false,attributionControl:false,...PAO}).setView(H,17,{animate:false});fmTiles(paMap2);L.marker(H,{interactive:false,keyboard:false,icon:L.divIcon({className:'pm',iconSize:[0,0],html:dot(20)})}).addTo(paMap2)}
    paEl.querySelector('.paarrow').innerHTML=face.a>=75?`<div class="paup">STRAIGHT UP</div>`:`<svg width="230" height="230" viewBox="-115 -115 230 230"><g transform="rotate(${face.b.toFixed(1)})"><path d="M-10 -20 L-10 -66 L-28 -66 L0 -104 L28 -66 L10 -66 L10 -20 Z" fill="#f47a2a" stroke="#fff" stroke-width="3.5" stroke-linejoin="round"/></g></svg>`}
  const up=face.a>=75;paEl.querySelector('.pan').style.left=inn&&paCor==='tl'?'498px':'14px';
  const sec=Math.max(0,Math.ceil(p.tc)),mm=Math.floor(sec/60)+':'+String(sec%60).padStart(2,'0'),nm=t.name||folBrand(t)||(t.route&&t.route.airline)||t.q,num=folNum(t)||(t.name?t.q:''),F=FLYOVER;
  const a=Math.min(90,face.a),r=132,ax=26,ay=150,px=ax+r*Math.cos(a*R),py=ay-r*Math.sin(a*R);
  const gauge=`<svg width="412" height="172" viewBox="0 0 412 172" aria-hidden="true"><path d="M${ax} ${ay-r} A${r} ${r} 0 0 1 ${ax+r} ${ay}" fill="none" stroke="#2b4a86" stroke-width="3"/><path d="M4 ${ay}H200" stroke="#b9c6e4" stroke-width="3"/><path d="M${ax} ${ay} L${px.toFixed(1)} ${py.toFixed(1)}" stroke="#f47a2a" stroke-width="5" stroke-dasharray="2 10" stroke-linecap="round"/><circle cx="${ax}" cy="${ay}" r="9" fill="#f47a2a" stroke="#fff" stroke-width="4"/><g transform="translate(${px.toFixed(1)} ${py.toFixed(1)}) scale(.4) translate(-50 -50)"><path d="${ICONS.D[folKind(t)]}" fill="${ICONS.YEL}"/></g>
   <text x="212" y="74" font-family="Barlow Condensed" font-weight="700" font-size="17" letter-spacing="1.5" fill="#b9c6e4">HOW HIGH TO LOOK</text>${(q=>{const i=q.length>14?q.lastIndexOf(' ',q.length>20?12:14):-1;return (i>0?[q.slice(0,i),q.slice(i+1)]:[q]).map((w,j)=>`<text x="212" y="${106+j*31}" font-family="Barlow Condensed" font-weight="800" font-size="31" fill="#fff">${w}</text>`).join('')})(F.high(face.a))}</svg>`;
  const head={far:'GET READY',go:'GO OUTSIDE NOW',look:'LOOK UP NOW',past:'THAT WAS IT',gone:'IT TURNED AWAY'}[st];
  const body=st==='past'?`<div class="pabig" style="font-size:52px;margin-top:40px">${C.best.a>=70?'It flew right over your house':'It passed '+F.mi(C.best.m)+' '+F.dir(C.best.b)+' of your house'}</div><div class="pasub">At ${esc(U.alt(Math.round(C.best.alt/100)*100))}</div>`
   :st==='gone'?`<div class="pabig" style="font-size:44px;margin-top:40px">It won't come over your house after all.</div><div class="pasub">Still following it on the map.</div>`
   :`<div class="palab" style="margin-top:14px">${look&&p.tc<=0?'CLOSEST':'CLOSEST TO YOUR HOUSE IN'}</div><div class="pacount">${look&&p.tc<=0?'NOW':mm}</div>
     <div class="palab">FACE</div><div class="pabig">${(up?'Any way':F.dir(face.b)).toUpperCase()}</div><div class="pasub">${esc(F.how(p))}</div>${gauge}`;
  paEl.className='passov '+st;
  paEl.querySelector('.paside').innerHTML=`<div class="pahead">${head}</div><div class="paname">${esc(nm)}${num&&num!==nm?` <span>${esc(num)}</span>`:''}</div>${body}`;
}
setInterval(paTick,500);
window.__ft={get LC(){return LC},mapTo(a,b,z){MAP.setView([a,b],z,{animate:false})},passDemo(m0){PW.skip(0);PW.done={};paStop();paDemo=FLYOVER.demo(home(),m0)},folHide(){folHide();render();if(S.mode==='map')fitHome();poll()},go(m,skin){CARDH=null;COOLON=false;folHide();paDemo=null;PW.skip(0);paStop();scr.querySelectorAll('.alertov,.camov').forEach(x=>x.remove());alertOn=false;camOn=false;logFor=null;clearTimeout(alertTimer);lastTouch=nowMs();forceBroadcast=false;pinned=null;alertBack=null;showSet=false;picking=false;sel=null;S.mode=m;if(skin){S.skin=skin;if(MAP)clearMarkers()}saveCfg();render();if(m==='map')fitHome();poll()},S,PL,ingest,facts,render,afterData,testAlert,testCam,testWatch,testTeam,openLog,teamPoll,TEAM,get sel(){return sel},set sel(v){sel=v},setHome,activeRunways,get MAP(){return MAP},get view(){return view}};
start();
})();

/* inside the jumbotron: pass the hockey keys up to the hockey screen */
if(window.parent!==window){document.addEventListener('keydown',e=>{if(e.target&&e.target.closest&&e.target.closest('input,textarea'))return;if(!e.ctrlKey&&!e.altKey&&/^(t|T|w|W|r|R|u|U|Escape)$/.test(e.key))parent.postMessage('ft:key:'+e.key,'*')});
 /* no triple-tap test any more: the test game starts only from the menu button */}
/* tapping a Planespotters photo opens its page; inside the jumbotron the page opens over the screen with a BACK button */
document.addEventListener('click',e=>{const a=e.target.closest&&e.target.closest('a.pslink');if(!a||window.parent===window)return;e.preventDefault();parent.postMessage('ft:open:'+a.href,'*')},true);

// ===== pop-up keyboard for every box you type in (watch list, keys, latitude…), so no real keyboard is needed =====
(function(){const kb=document.createElement('div');kb.id='osk';kb.className='osk';let id=null;
 const R=['1234567890','QWERTYUIOP','ASDFGHJKL-','ZXCVBNM._'];
 kb.innerHTML=R.map(r=>'<div>'+[...r].map(c=>`<button data-o="${c}">${c}</button>`).join('')+'</div>').join('')
  +'<div><button data-o="AB" class="w">abc</button><button data-o="SP" class="w2">space</button><button data-o="DEL" class="w">⌫</button><button data-o="OK" class="w ok">Done</button></div>';
 let lower=false;document.body.appendChild(kb);
 const box=()=>id&&document.getElementById(id);
 function show(el){if(!el.id)el.id='in'+Math.random().toString(36).slice(2,7);id=el.id;kb.classList.add('on');document.body.classList.add('oskopen');setTimeout(()=>{try{el.scrollIntoView({block:'center'})}catch(e){}},50);}
 function hide(){id=null;kb.classList.remove('on');document.body.classList.remove('oskopen');}
 document.addEventListener('focusin',e=>{const el=e.target;if(el&&el.tagName==='INPUT'&&el.id!=='addr'&&!/^(checkbox|radio|range|file|color)$/.test(el.type))show(el);});
 kb.addEventListener('pointerdown',e=>e.preventDefault());// keep the box focused
 kb.addEventListener('click',e=>{const b=e.target.closest('[data-o]');if(!b)return;e.stopPropagation();const k=b.dataset.o,el=box();
  if(k==='OK'||!el){hide();el&&el.blur();return}
  if(k==='AB'){lower=!lower;kb.querySelectorAll('[data-o]').forEach(x=>{if(/^[A-Z]$/i.test(x.dataset.o)&&x.dataset.o.length===1)x.textContent=lower?x.dataset.o.toLowerCase():x.dataset.o});b.textContent=lower?'ABC':'abc';return}
  let v=el.value;v=k==='DEL'?v.slice(0,-1):v+(k==='SP'?' ':/^[A-Z]$/.test(k)&&lower?k.toLowerCase():k);
  el.value=v.slice(0,el.maxLength>0?el.maxLength:200);el.dispatchEvent(new Event('input',{bubbles:true}));});
 document.addEventListener('pointerdown',e=>{if(!id)return;const t=e.target;if(t.closest&&(t.closest('#osk')||(t.tagName==='INPUT'&&t.id!=='addr')))return;setTimeout(()=>{const a=document.activeElement;if(!(a&&a.tagName==='INPUT'&&a.id!=='addr'))hide();},60);},true);
 setInterval(()=>{if(id&&!document.getElementById(id))hide();if(id&&!document.querySelector('.set'))hide();},400);
 window.__osk={show,hide};})();
