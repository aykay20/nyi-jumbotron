// Finds the player in a photo, so words never go on top of him. Runs beside the page, never in its way.
importScripts('tf-core.min.js','tf-converter.min.js','tf-backend-wasm.min.js');
let M=null;
async function model(){if(M)return M;tf.wasm.setWasmPaths(self.location.href.replace(/[^/]*$/,''));tf.env().set('WASM_HAS_MULTITHREAD_SUPPORT',false);await tf.setBackend('wasm');await tf.ready();const j=await (await fetch('centernet.json')).json(),wd=await (await fetch('centernet.bin')).arrayBuffer();return M=await tf.loadGraphModel(tf.io.fromMemory({modelTopology:j.modelTopology,weightSpecs:j.weightsManifest[0].weights,weightData:wd,signature:j.signature}));}
onmessage=async e=>{const {id,url,src}=e.data,t0=performance.now();try{const m=await model(),r=await fetch(src||url);if(!r.ok)throw new Error('picture '+r.status);const bm=await createImageBitmap(await r.blob()),S=512,c=new OffscreenCanvas(S,S),g=c.getContext('2d',{willReadFrequently:true});const V=Math.min(S,Math.round(S*bm.height/bm.width));g.fillStyle='#808080';g.fillRect(0,0,S,S);g.drawImage(bm,0,0,S,V);const d=g.getImageData(0,0,S,S).data;
 const f=new Float32Array(S*S*3);for(let i=0,j=0;i<d.length;i+=4){f[j++]=d[i];f[j++]=d[i+1];f[j++]=d[i+2];}
 const T=tf.tensor(f,[1,S,S,3]),o=await m.executeAsync(T,['tower_0/detections']),a=await o.data();T.dispose();o.dispose();
 // how sharp each spot is: the photographer focuses on the player the photo is about
 const L=new Float32Array(S*S);for(let y=1;y<S-1;y++)for(let x=1;x<S-1;x++){const p=(y*S+x)*4+1;L[y*S+x]=Math.abs(4*d[p]-d[p-4]-d[p+4]-d[p-S*4]-d[p+S*4]);}
 const out=[];for(let i=0;i<100;i++){const [x1,y1,x2,y2,s,k]=a.subarray(i*6,i*6+6);if(k!==0||s<.2)continue;const b=[x1/S,y1/V,x2/S,y2/V].map(v=>Math.max(0,Math.min(1,v)));let q=0,n=0;for(let y=b[1]*V|0;y<b[3]*V;y+=2)for(let x=b[0]*S|0;x<b[2]*S;x+=2){q+=L[y*S+x]||0;n++;}out.push({b,s,q:n?q/n:0});}
 postMessage({id,url,people:out,w:bm.width,h:bm.height,ms:Math.round(performance.now()-t0)});}catch(err){postMessage({id,url,err:String(err&&err.message||err)});}};
