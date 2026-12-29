// Every kind of weather is one set of numbers, so any sky can melt into any other
const hx=s=>[1,3,5].map(i=>Math.pow(parseInt(s.slice(i,i+2),16)/255,2.2)),mul=(c,k)=>c.map(v=>v*k);
const BASE={cov:.4,dens:1,rain:0,snow:0,night:0,glass:0,fog:0,wind:1,sunI:1,storm:0,starI:0,moonI:0,warm:0,cap:0,dim:0,sunP:[.835,.815],boltP:[.3,.6]};
const mood=(o,c)=>({...BASE,...o,top_:hx(c[0]),mid_:hx(c[1]),hor_:hx(c[2]),sunC:mul(hx(c[3]),c[6]||1),ambT:hx(c[4]),ambB:hx(c[5])});
const MOODS={
 sunny:mood({cov:.29,dens:.8,sunI:1.1,warm:1},['#0a4a9c','#2f7fce','#e6bf8e','#ffc266','#c2d8f0','#8fa6c8',1.0]),
 partly:mood({cov:.50,dens:1.1,sunI:.95},['#0f55a8','#3c86cc','#a9c4da','#ffe2b8','#a3bedd','#62799a',1.0]),
 cloudy:mood({cov:.74,dens:1.25,sunI:.13,wind:.8},['#5f7288','#8596a8','#aab6c1','#dfe8f2','#b7c4d2','#5c6b7e']),
 rain:mood({cov:.72,dens:1.4,sunI:.06,rain:.75,glass:.8,wind:1.2,storm:.3},['#27333f','#3b4a59','#6d7f8e','#b8c9da','#6f8091','#2b3743']),
 storm:mood({cov:.70,dens:1.7,sunI:.03,rain:1,glass:1,wind:2.6,storm:1},['#0a0c1a','#15182e','#343a5c','#8f9ad0','#6a72a6','#0b0d1c']),
 snow:mood({cov:.72,dens:1.0,sunI:.12,snow:1,cap:1,wind:.7,fog:.12},['#3f5878','#5d7899','#8ba1ba','#eaf2ff','#93a9c6','#465e80']),
 night:mood({cov:.30,dens:.9,sunI:.32,night:1,starI:1,moonI:1,wind:.6,sunP:[.215,.745]},['#040817','#0a1734','#1d3560','#8fa8dc','#26385f','#0b1530']),
 sunset:mood({cov:.52,dens:1.1,sunI:1.0,warm:1,sunP:[.60,.345]},['#28407e','#a8628a','#ffa766','#ff9a4a','#8f7fae','#7a4c6c',1.25]),
 fog:mood({cov:.6,dens:.8,sunI:.16,fog:.95,wind:.4},['#8b98a3','#a6b0b7','#bfc6ca','#f2ead8','#c5ccd1','#8d979f']),
};
MOODS.haze=mood({cov:.30,dens:.8,sunI:.62,fog:.62,warm:1,wind:.4},['#6d5a44','#94744e','#bd8c55','#ff8a42','#b39a78','#7a6248']);
MOODS.drizzle=mood({cov:.74,dens:1.3,sunI:.08,rain:.45,glass:.14,wind:1,storm:.2},['#2c3b4c','#42566b','#6c8296','#c3d2e2','#7e93a8','#33425a']);
const mixM=(a,b,k)=>{const o={};for(const n in a)o[n]=Array.isArray(a[n])?a[n].map((v,i)=>v+(b[n][i]-v)*k):a[n]+(b[n]-a[n])*k;return o;};
