/* Plane shapes seen from above, one for each kind. Our own drawings, made from simple measurements. Nose up, in a box of 100 by 100. */
(function(){
const f=n=>+n.toFixed(1);
// every piece runs clockwise, so pieces that overlap melt together
const body=(w,a,b,nose=1.5,tail=2.6)=>{const n=w*nose*2,t=w*tail*2;return`M50 ${a}C${f(50+w*.62)} ${a} ${f(50+w)} ${f(a+n*.55)} ${f(50+w)} ${f(a+n)}V${f(b-t)}C${f(50+w)} ${f(b-t*.45)} ${f(50+w*.35)} ${b} 50 ${b}C${f(50-w*.35)} ${b} ${f(50-w)} ${f(b-t*.45)} ${f(50-w)} ${f(b-t)}V${f(a+n)}C${f(50-w)} ${f(a+n*.55)} ${f(50-w*.62)} ${a} 50 ${a}Z`};
// a wing (or tail wing) from its right half: points from the front at the middle, out to the tip, and back
const wing=P=>'M'+P.map(p=>`${f(50+p[0])} ${f(p[1])}`).join('L')+'L'+P.slice().reverse().map(p=>`${f(50-p[0])} ${f(p[1])}`).join('L')+'Z';
const pod=(x,y,w,h)=>[x,-x].map(q=>{const l=50+q-w/2,r=50+q+w/2,k=w*.45;return`M${f(l+k)} ${f(y)}H${f(r-k)}Q${f(r)} ${f(y)} ${f(r)} ${f(y+k)}V${f(y+h-k)}Q${f(r)} ${f(y+h)} ${f(r-k)} ${f(y+h)}H${f(l+k)}Q${f(l)} ${f(y+h)} ${f(l)} ${f(y+h-k)}V${f(y+k)}Q${f(l)} ${f(y)} ${f(l+k)} ${f(y)}Z`}).join('');
const bar=(x,y,w,h)=>`M${f(50+x-w/2)} ${f(y)}h${f(w)}v${f(h)}h${f(-w)}Z`;
const blade=(a,r,w)=>{const c=Math.cos(a*Math.PI/180),s=Math.sin(a*Math.PI/180),q=(x,y)=>`${f(50+x*c-y*s)} ${f(40+x*s+y*c)}`;return`M${q(-w,-r)}L${q(w,-r)}L${q(w,r)}L${q(-w,r)}Z`};
const D={
 // 4 engines: A380, 747, A340
 jumbo:body(5.4,2,98,1.1,2.1)+wing([[0,30],[5,31],[47,62],[48.5,68],[46,68],[22,58.5],[5,60],[0,60]])+pod(17,34.5,5.6,11)+pod(31,45,5.2,10)+wing([[0,80],[4,81],[18,92],[18.5,96],[4,93.5],[0,94]]),
 // 2 big engines: 777, 787, A330, A350
 wide:body(4.7,3,97,1.15,2.3)+wing([[0,33],[4.6,34],[45,62],[47,67.5],[44.5,67],[19,57.5],[4.6,59],[0,59]])+pod(15.5,34.5,6.6,12)+wing([[0,79],[3.8,80],[16.5,90.5],[17,94.5],[4,92],[0,92.5]]),
 // the regular size: A320, A321, 737, A220, Embraer 175 to 195
 narrow:body(4.9,9,91,1.15,2.1)+wing([[0,36],[4.8,37],[39,59.5],[40.5,64],[38,64],[17,57],[4.8,58.5],[0,58.5]])+pod(14,36.5,6,11)+wing([[0,75],[4,76],[15.5,84.5],[16,88.5],[4,86.5],[0,87]]),
 // engines at the back: CRJ, ERJ-145, 717, MD-80
 rear:body(4.1,8,90,1.3,2.2)+wing([[0,41],[4,42],[34,60],[35.5,64],[33,64],[13,58.5],[4,60],[0,60]])+pod(7.6,65,5,12)+wing([[0,83],[3,83.5],[13.5,89.5],[14,93.5],[3,92.5],[0,93]]),
 // private jets
 private:body(4.6,14,86,1.7,1.9)+wing([[0,46],[4.4,47],[32,62],[34,60.5],[34.5,65.5],[32,66],[12,63],[4.4,64.5],[0,64.5]])+pod(8.4,61.5,5.6,11.5)+wing([[0,78],[3,78.5],[14,84.5],[14.5,88.5],[3,87.5],[0,88]]),
 // 2 propellers: Dash 8, ATR, King Air
 twinprop:body(4.5,12,88,1.4,2.3)+wing([[0,37],[4,37],[41,40.5],[42,43],[41,46.5],[15,49],[0,49]])+pod(15,28,5.4,19)+bar(15,26,15,2.6)+bar(-15,26,15,2.6)+wing([[0,78],[3,78],[16,80.5],[16.5,85.5],[3,86.5],[0,86.5]]),
 // small planes with 1 propeller: Cessna, Piper, Cirrus
 prop:body(4.6,17,85,1,3.6)+wing([[0,34],[4.5,34],[37,35.5],[39,38],[38,45.5],[14,48],[0,48]])+bar(0,14.5,23,3)+wing([[0,74],[3,74],[14.5,76],[15,82],[3,83],[0,83]]),
 heli:`M50 20C57 20 60.5 28 60.5 39C60.5 50 56 57 53 61L52 88H48L47 61C44 57 39.5 50 39.5 39C39.5 28 43 20 50 20Z`+bar(0,85,18,3.4)+blade(45,43,1.9)+blade(135,43,1.9)+`M50 34a6 6 0 0 1 0 12a6 6 0 0 1 0 -12Z`,
 // military jets
 fighter:`M50 4C51.6 9 53.5 18 54 27L58.5 33L59.5 44L88 68L88 75L62 76L62 81L73 90L73 95.5L57 93L55.5 96H44.5L43 93L27 95.5L27 90L38 81L38 76L12 75L12 68L40.5 44L41.5 33L46 27C46.5 18 48.4 9 50 4Z`,
 // big military planes: C-17, C-130, A400M
 cargo:body(6.6,5,93,.95,1.9)+wing([[0,32],[6,32],[47,45],[48,49.5],[46,50.5],[18,50.5],[6,52],[0,52]])+pod(18,29,5.2,12.5)+pod(32,33.5,5,12)+wing([[0,79],[4,79],[21,86],[21.5,91],[4,91],[0,91]]),
 dot:`M50 36a14 14 0 0 1 0 28a14 14 0 0 1 0 -28Z`};
const SIZE={jumbo:48,wide:44,narrow:36,rear:31,private:32,twinprop:33,prop:30,heli:33,fighter:30,cargo:42,dot:22};
const NAME={jumbo:'Jumbo jet, 4 engines',wide:'Big jet',narrow:'Regular jet',rear:'Small airline jet',private:'Private jet',twinprop:'Propeller airliner',prop:'Small propeller plane',heli:'Helicopter',fighter:'Military jet',cargo:'Big military plane',dot:'Airport car'};
const T=[
 ['heli',/^(R22|R44|R66|EC\d\w|H1[2-6]\d|H160|H47|H53S?|H60|H64|UH1|UH1Y|S61|S64|S65|S76|S92|B06|B06T|B212|B222|B230|B407|B412|B427|B429|B430|B47G|B505|A109|A119|A129|A139|A149|A169|A189|AS\d\w|GAZL|H500|MD52|MD60|EXPL|EN28|EN48|G2CA|CABR|BK17|B105|LYNX|PUMA|TIGR|NH90|V22|EH10|MI\d+)$/],
 ['fighter',/^(F1|F4|F5|F14|F15|F16|F18\w?|F22|F35|F104|F117|A4|A10|AV8B|HAR|T38|T45|HAWK|EUFI|RFAL|GRIF|TOR|MG\d\d|SU\d\d|B1|B2|U2|M339|M346|L39|L159|ALPH|VF35)$/],
 ['cargo',/^(C17|C130|C30J|A400|C5|C5M|AN12|AN22|A124|A225|IL76|C160|C27J|C295|CN35|C2|KC39)$/],
 ['jumbo',/^(A38\d|A34\d|B74\w|BLCF|IL96|IL86|VC25|E4|K35\w|E3TF|E3CF|E6|B70\d|DC8\d?|B52)$/],
 ['wide',/^(A30B|A306|A3ST|A310|A33\d|A35\w|BELF|B76\d|B77\w|B78\w|KC46|MD11|DC10|L101|KC10)$/],
 ['rear',/^(CRJ\w|E135|E145|E45X|B712|MD8\d|MD90|DC9\d?|F70|F100|B72\d|T154|T134|YK42|AJ27)$/],
 ['private',/^(GL\w\w|GLEX|GA[4-8]C|G150|G200|G280|GALX|ASTR|WW24|CL30|CL35|CL60|C500|C501|C510|C525|C526|C25\w|C55\w|C550|C551|C560|C56X|C650|C680|C68A|C700|C750|E35L|E50P|E55P|E545|E550|FA\w\w|F2TH|F900|LJ\d\d|H25\w|HA4T|HDJT|PC24|BE40|PRM1|SF50|EA50|J328|SBR\d|MU30)$/],
 ['twinprop',/^(AT[4-7]\d|DH8\w|DHC[67]|SF34|SB20|B190|BE20|BE30|B350|BE9L|BE9T|BE99|BE10|SW\d|D328|D228|JS\d\d|E110|E120|F27|F50|L410|AN2[46]|AC90|MU2|C441|C425|PAY\d|P180|C212|SH36|C2\d\w?T|DC3|P3)$/],
 ['prop',/^(C1[2-9]\d|C20\d|C208|C210|C3[0-9]\d|C40\d|C41\d|C42\d|P28\w|PA\d\d|P32\w|P46T|P6\dT?|PC\d\d?|PC12|SR2\d|S22T|DA\d\d|DV20|BE\d\d|M20\w|TBM\d|KODI|AA5|TEX2|T6|T34\w|G115|RV\d\w?|P51|SPIT|EPIC|COL\d|LEG2|DR40|GLID|ULAC)$/],
 ['narrow',/^(A31\d|A32\d|A19N|A2[01]N|BCS\d|B73\d|B3[789]M|B3XM|B75\d|E170|E75\w|E19\d|E29\d|P8|C919|SU95|MC23|A148|E390|B46\d|RJ\d\w)$/]];
function kind(type,cat,mil,small){type=String(type||'').toUpperCase();cat=String(cat||'');for(const [k,r] of T)if(type&&r.test(type))return k;
 if(cat==='A7')return'heli';if(cat==='A5')return'wide';if(cat==='A6')return mil?'fighter':'private';if(cat==='A3'||cat==='A4')return mil&&cat==='A4'?'cargo':'narrow';if(cat==='A2')return'private';if(cat==='A1'||/^B[1-4]/.test(cat))return'prop';if(/^C/.test(cat))return'dot';
 return mil?'cargo':small?'prop':'narrow'}
const P2={};
window.ICONS={D,SIZE,NAME,kind,YEL:'#ffd21f',path2:k=>P2[k]||(P2[k]=new Path2D(D[k])),
 svg:(k,h,c,s)=>`<svg class="ik" width="${s}" height="${s}" viewBox="0 0 100 100" aria-hidden="true" style="width:${s}px;height:${s}px;color:${c};transform:rotate(${Math.round(h||0)}deg)"><path d="${D[k]}" fill="currentColor"/></svg>`};
})();
