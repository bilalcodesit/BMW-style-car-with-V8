// Turns the downloaded CAD car into models/m2.glb. Not needed to run the page.
// 1. Unzip the download, then unzip Bimmer_M2_Coupe_2016.3dxml (it is a zip too) into its own folder.
// 2. In this folder: npm install meshoptimizer@0.22.0
// 3. node convert_m2.mjs <3dxml folder> ../models/m2.glb
import fs from 'fs';import {serialize,deserialize} from 'v8';import {parse} from './read3dxml.mjs';import {MeshoptSimplifier as S} from 'meshoptimizer';
await S.ready;S.useExperimentalFeatures=true;
const [,,src,out]=process.argv;
// ---------- which piece belongs to which part ----------
const SKIP=/^(blue_|white_|navy_0[3478]|red_0[5689]|m2_|chrome_(06|07|08|09|10|20|21|22|23|24|28)\.|black_m_(05|06|19)\.1|logo_)/; // makers' badges and lettering
const WHEEL=/^(tire_|brakes_|black_m_0[1678]\.002|silver_0[2345]\.002|silver_(01|02|12|15|10|13|16|19)\.1|gum_(22|23|24|25|26|39|40|41)\.)/;
const DOOR=/^(black_m_18|body_03|body_05|chrome_12|chrome_27|glass_03|silver_07|silver_20|gum_08)\./;
const sideOf=x=>x>0?'L':'R';
function partOf(n,lo,hi,tris){
  const cx=(lo[0]+hi[0])/2,cy=(lo[1]+hi[1])/2,oneSide=lo[0]*hi[0]>0,s=sideOf(cx);
  if(WHEEL.test(n))return'wheel_'+(cy<0?'F':'R')+s;
  if(/^(gum_34|silver_04)\.1/.test(n))return'steering_wheel';
  if(DOOR.test(n))return'door_'+s;
  if(/^body_01/.test(n)){
    if(!oneSide&&lo[1]<-1900&&hi[1]<-700&&lo[2]>650&&hi[2]>900)return'bonnet';
    if(oneSide&&lo[1]<-750&&lo[1]>-800&&hi[1]<520&&hi[2]>900)return'door_'+s;
    if(!oneSide&&lo[1]>1450&&hi[2]>1000)return'boot';
  }
  if(/^body_02|^gum_0[56]\.|^Number_Plate_EU_R/.test(n))return'boot';
  if(/^leather_03/.test(n)&&oneSide&&lo[1]<0)return'door_'+s;
  if(/^d_glass_01/.test(n)&&oneSide&&lo[1]<-600)return'door_'+s;
  if(/^black_m_08\.1/.test(n)&&lo[1]<-670)return'door_'+s;
  if(/^gum_18/.test(n)&&oneSide)return'door_'+s;
  return'body';
}
// ---------- materials: name -> [linear rgb, metal, rough, extras] ----------
const M={
 car_paint:[[.012,.012,.013],.1,.62],trim_gloss:[[.006,.006,.007],0,.25],trim_satin:[[.02,.02,.022],.2,.5],
 grille:[[.012,.012,.013],.3,.4],rim_dark:[[.05,.052,.058],.85,.38],rim_face:[[.32,.33,.35],.9,.28],tyre:[[.012,.012,.012],0,.85],
 disc:[[.42,.42,.43],1,.3],caliper:[[.01,.05,.28],.3,.35,{cc:.6}],hub:[[.2,.2,.21],.9,.4],chrome:[[.75,.76,.78],1,.12],mirror:[[.8,.82,.85],1,.03],
 car_glass:[[.02,.024,.028],0,.04,{a:.36}],lens_clear:[[.7,.75,.8],0,.05,{a:.16}],lens_red:[[.5,.004,.004],0,.12,{a:.7}],lens_amber:[[.8,.25,.01],0,.15,{a:.7}],
 taillight_housing:[[.10,.002,.002],.4,.3],taillight_tail:[[.55,.008,.006],0,.3,{e:[1,.02,.01]}],headlight_drl:[[.8,.82,.85],0,.3,{e:[.85,.93,1]}],headlight_main:[[.8,.82,.85],0,.3,{e:[1,.97,.9]}],
 taillight_indicator:[[.8,.25,.01],0,.3],
 rubber:[[.018,.018,.019],0,.75],interior:[[.022,.022,.024],0,.7],leather:[[.028,.027,.027],0,.5],metal:[[.45,.45,.46],1,.35],
 screen:[[.01,.012,.016],0,.1],plate:[[.75,.75,.73],0,.5],panel_inner:[[.02,.021,.024],.2,.6],panel_edge:[[.012,.012,.013],.1,.62],liner:[[.012,.012,.013],0,.9],
};
function matOf(n){
 if(/^body_0/.test(n))return'car_paint';if(/^gum_(05|54)/.test(n))return'trim_satin';
 if(/^black_m_0[1678]\.002/.test(n))return'rim_dark';if(/^silver_0[2345]\.002/.test(n))return'rim_face';
 if(/^tire/.test(n))return'tyre';if(/^brakes/.test(n))return'disc';if(/^navy_|^black_m_(09|10|11|15)/.test(n))return'caliper';
 if(/^silver_(01|02|12|15|10|13|16|19)\.1/.test(n))return'hub';
 if(/^black_m_(13|16|17)/.test(n)||/^gum_(02|43|47)\./.test(n))return'grille';
 if(/^black_m/.test(n))return'trim_satin';if(/^black_/.test(n))return'trim_gloss';
 if(/^chrome_12/.test(n)||/^chrome_17/.test(n))return'mirror';if(/^chrome/.test(n))return'chrome';
 if(/^d_glass_03|^glass_0[56]/.test(n))return'lens_clear';if(/^d_glass/.test(n))return'car_glass';
 if(/^glass_0[1-4]|^o_glass/.test(n))return'lens_amber';if(/^orange/.test(n))return'taillight_indicator';
 if(/^d_red/.test(n))return'taillight_housing';if(/^r_glass/.test(n))return'lens_red';if(/^r_lights|^red_0[1247]/.test(n))return'taillight_tail';
 if(/^lights_01/.test(n))return'headlight_drl';if(/^lights_02/.test(n))return'headlight_main';
 if(/^int/.test(n))return'screen';if(/^leather/.test(n))return'leather';if(/^silver/.test(n))return'metal';
 if(/^gum_(01|1\d|2[019]|3[0-8]|4[6789]|5[123])\./.test(n))return'interior';if(/^Number_Plate/.test(n))return'plate';
 return'rubber';
}
const ERR={car_paint:.0001,tyre:.0012,rim_dark:.0003,rim_face:.0002,disc:.0012,caliper:.0008,hub:.0012,interior:.0010,leather:.0012,taillight_housing:.0008,taillight_tail:.0006,grille:.0006,rubber:.0008};
// ---------- collect ----------
const buckets=new Map();const add=(part,mat,P,N,I)=>{const k=part+'|'+mat;let b=buckets.get(k);if(!b)buckets.set(k,b={part,mat,P:[],N:[],I:[]});
 const map=new Map();for(const v of I){let j=map.get(v);if(j===undefined){j=b.P.length/3;map.set(v,j);for(let c=0;c<3;c++){b.P.push(P[3*v+c]);b.N.push(N[3*v+c])}}b.I.push(j)}};
function comps(P,I){const map=new Map(),n=P.length/3,id=new Uint32Array(n);for(let i=0;i<n;i++){const k=P.slice(3*i,3*i+3).map(x=>Math.round(x*100)).join();let v=map.get(k);if(v===undefined)map.set(k,v=map.size);id[i]=v}
 const p=Uint32Array.from({length:map.size},(_,i)=>i),f=a=>{while(p[a]!=a)a=p[a]=p[p[a]];return a};for(let i=0;i<I.length;i+=3){const a=f(id[I[i]]);p[f(id[I[i+1]])]=a;p[f(id[I[i+2]])]=f(a)}
 const g=new Map();for(let i=0;i<I.length;i+=3){const r=f(id[I[i]]);let l=g.get(r);if(!l)g.set(r,l=[]);l.push(I[i],I[i+1],I[i+2])}return g.values()}
let t0=0;const CACHE=process.env.CACHE,hit=CACHE&&fs.existsSync(CACHE);
if(hit){const c=deserialize(fs.readFileSync(CACHE));t0=c.t0;for(const b of c.w)buckets.set(b.part+'|'+b.mat,b)}
else for(const m of parse(src)){const n=m.trail[2]||'';if(SKIP.test(n))continue;const mat=matOf(n);
 if(/^Number_Plate/.test(n)&&m.I.length/3>172)continue; // keep only the blank plate
 // CAD: mm, x=left y=back z=up  ->  metres, X=front Y=up Z=right
 const c=a=>{const o=new Float32Array(a.length);for(let i=0;i<a.length;i+=3){o[i]=-a[i+1];o[i+1]=a[i+2];o[i+2]=-a[i]}return o},P=c(m.P).map(x=>x/1000),N=c(m.N);
 for(const I of comps(m.P,m.I)){const lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];for(const v of I)for(let k=0;k<3;k++){lo[k]=Math.min(lo[k],m.P[3*v+k]);hi[k]=Math.max(hi[k],m.P[3*v+k])}
  t0+=I.length/3;const pt=partOf(n,lo,hi);add(pt,mat,P,N,I);if(/^body_01/.test(n)&&/door|bonnet|boot/.test(pt))add(pt,'skin',P,N,I)}}
// ---------- weld + simplify ----------
function weld(b){const map=new Map(),P=[],N=[],I=[];const r=b.I.map(v=>{const k=[0,1,2].map(c=>Math.round(b.P[3*v+c]*1e5)).join()+'|'+[0,1,2].map(c=>Math.round(b.N[3*v+c]*30)).join();let j=map.get(k);if(j===undefined){map.set(k,j=P.length/3);for(let c=0;c<3;c++){P.push(b.P[3*v+c]);N.push(b.N[3*v+c])}}return j});
 for(let i=0;i<r.length;i+=3)if(r[i]!=r[i+1]&&r[i+1]!=r[i+2]&&r[i]!=r[i+2])I.push(r[i],r[i+1],r[i+2]);return{...b,P:new Float32Array(P),N:new Float32Array(N),I:new Uint32Array(I)}}
const lamp=/^(taillight|lens|headlight)/;let slivers=0;
function clean(b){if(b.part!='body'||!lamp.test(b.mat))return b;const I=[];for(let i=0;i<b.I.length;i+=3){const z=[0,1,2].map(k=>b.P[3*b.I[i+k]+2]);if(Math.min(...z)<-.2&&Math.max(...z)>.2)slivers++;else I.push(b.I[i],b.I[i+1],b.I[i+2])}return{...b,I:new Uint32Array(I)}}
function simp(b){const e=ERR[b.mat]??.0005;const w=b.mat=='car_paint'?.012:.0015;
 const[I]=S.simplifyWithAttributes(b.I,b.P,3,b.N,3,[w,w,w],null,0,e,['ErrorAbsolute','Prune']);return{...b,I}}
function compact(b){const m=new Map(),P=[],N=[],I=[];for(const v of b.I){let j=m.get(v);if(j===undefined){m.set(v,j=P.length/3);P.push(b.P[3*v],b.P[3*v+1],b.P[3*v+2]);N.push(b.N[3*v],b.N[3*v+1],b.N[3*v+2])}I.push(j)}return{...b,P,N,I}}
const welded=hit?[...buckets.values()]:[...buckets.values()].map(weld);if(CACHE&&!hit)fs.writeFileSync(CACHE,serialize({t0,w:welded}));
let list=welded.filter(b=>b.mat!='skin').map(w=>{const b=clean(w),s=compact(simp(b));console.log(b.part.padEnd(15),b.mat.padEnd(20),b.I.length/3,'->',s.I.length/3);return s});
// ---------- give the opening panels an inner skin and closed edges ----------
for(const w of welded.filter(b=>b.mat=='skin')){
 const s=compact({...w,I:S.simplifyWithAttributes(w.I,w.P,3,w.N,3,[.004,.004,.004],null,0,.0006,['ErrorAbsolute','Prune'])[0]});
 const D={door_L:[0,0,.032],door_R:[0,0,-.032],bonnet:[0,-.016,0],boot:[.012,-.014,0]}[w.part],P=[],N=[],I=[];
 for(let i=0;i<s.P.length;i+=3)for(let c=0;c<3;c++){P.push(s.P[i+c]+D[c]);N.push(-s.N[i+c])}
 for(let i=0;i<s.I.length;i+=3)I.push(s.I[i],s.I[i+2],s.I[i+1]);
 list.push({part:w.part,mat:'panel_inner',P,N,I});
 const key=v=>[0,1,2].map(c=>Math.round(s.P[3*v+c]*1e4)).join(),E=new Map();
 for(let i=0;i<s.I.length;i+=3)for(let k=0;k<3;k++){const a=s.I[i+k],b=s.I[i+(k+1)%3],ka=key(a),kb=key(b),id=ka<kb?ka+'|'+kb:kb+'|'+ka;const e=E.get(id);if(e)e.n++;else E.set(id,{n:1,a,b})}
 const RP=[],RN=[],RI=[];for(const e of E.values())if(e.n==1){const A=s.P.slice(3*e.a,3*e.a+3),B=s.P.slice(3*e.b,3*e.b+3),u=B.map((v,i)=>v-A[i]),n=[u[1]*D[2]-u[2]*D[1],u[2]*D[0]-u[0]*D[2],u[0]*D[1]-u[1]*D[0]],l=Math.hypot(...n);if(l<1e-9)continue;const o=RP.length/3;
  for(const p of[A,B,B.map((v,i)=>v+D[i]),A.map((v,i)=>v+D[i])]){RP.push(...p);RN.push(...n.map(v=>-v/l))}RI.push(o,o+2,o+1,o,o+3,o+2)}
 list.push({part:w.part,mat:'panel_edge',P:RP,N:RN,I:RI})}
// ---------- simple engine bay and boot tub (the CAD has none) ----------
function tub(b,t){ // b,t = bottom and top rims: [x back, x front, y back, y front, half width back, half width front]
 const P=[],N=[],I=[],c=r=>[[r[0],r[2],-r[4]],[r[0],r[2],r[4]],[r[1],r[3],r[5]],[r[1],r[3],-r[5]]],B=c(b),T=c(t);
 const quad=(...q)=>{const u=q[1].map((v,i)=>v-q[0][i]),w=q[3].map((v,i)=>v-q[0][i]),n=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]],l=Math.hypot(...n),o=P.length/3;for(const p of q){P.push(...p);N.push(...n.map(v=>v/l))}I.push(o,o+1,o+2,o,o+2,o+3)};
 quad(...B);for(let i=0;i<4;i++){const j=(i+1)%4;quad(B[i],T[i],T[j],B[j])}list.push({part:'body',mat:'liner',P,N,I})}
tub([.93,1.86,.20,.20,.62,.56],[.93,1.80,.84,.50,.70,.56]);
tub([-1.86,-1.27,.42,.42,.44,.50],[-1.90,-1.27,.63,.92,.50,.58]);
// ---------- write GLB ----------
const PIV={door_L:[.765,.60,-.80],door_R:[.765,.60,.80],bonnet:[.76,.90,0],boot:[-1.52,.985,0],wheel_FL:[1.3515,.3129,-.7256],wheel_FR:[1.3515,.3129,.7256],wheel_RL:[-1.1943,.3129,-.7418],wheel_RR:[-1.1943,.3129,.7418],steering_wheel:[.309,.831,-.3237]};
const g={asset:{version:'2.0',generator:'rivet23 convert'},scene:0,scenes:[{nodes:[]}],nodes:[],meshes:[],materials:[],accessors:[],bufferViews:[],buffers:[],extensionsUsed:['KHR_mesh_quantization','KHR_materials_clearcoat'],extensionsRequired:['KHR_mesh_quantization']};
const chunks=[];let off=0;const view=(buf,target,stride)=>{const pad=(4-buf.length%4)%4;chunks.push(buf,Buffer.alloc(pad));g.bufferViews.push({buffer:0,byteOffset:off,byteLength:buf.length,target,...(stride&&{byteStride:stride})});off+=buf.length+pad;return g.bufferViews.length-1};
const mi={},matIdx=n=>mi[n]??=(()=>{const[c,m,r,x={}]=M[n];g.materials.push({name:n,doubleSided:!/^(tyre|rim_|disc|hub)/.test(n),pbrMetallicRoughness:{baseColorFactor:[...c,x.a??1],metallicFactor:m,roughnessFactor:r},...(x.a&&{alphaMode:'BLEND'}),...(x.e&&{emissiveFactor:x.e}),...(x.cc&&{extensions:{KHR_materials_clearcoat:{clearcoatFactor:x.cc,clearcoatRoughnessFactor:.04}}})});return g.materials.length-1})();
const parts={};for(const b of list)(parts[b.part]??=[]).push(b);let T=0;const stat={};
for(const[part,bs]of Object.entries(parts)){const pv=PIV[part]||[0,0,0],prims=[];for(const b of bs){if(!b.I.length)continue;const n=b.P.length/3;T+=b.I.length/3;stat[part]=(stat[part]||0)+b.I.length/3;
  const pb=Buffer.alloc(n*12),nb=Buffer.alloc(n*4),lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];for(let i=0;i<n;i++)for(let c=0;c<3;c++){const v=Math.fround(b.P[3*i+c]-pv[c]);pb.writeFloatLE(v,i*12+c*4);lo[c]=Math.min(lo[c],v);hi[c]=Math.max(hi[c],v);nb.writeInt8(Math.max(-127,Math.min(127,Math.round(b.N[3*i+c]*127)))||0,i*4+c)}
  const big=n>65535,ib=Buffer.from((big?Uint32Array:Uint16Array).from(b.I).buffer);const A=g.accessors.length;
  g.accessors.push({bufferView:view(pb,34962,12),componentType:5126,count:n,type:'VEC3',min:lo,max:hi},{bufferView:view(nb,34962,4),componentType:5120,normalized:true,count:n,type:'VEC3'},{bufferView:view(ib,34963),componentType:big?5125:5123,count:b.I.length,type:'SCALAR'});
  prims.push({attributes:{POSITION:A,NORMAL:A+1},indices:A+2,material:matIdx(b.mat)})}
 g.meshes.push({name:part,primitives:prims});g.scenes[0].nodes.push(g.nodes.length);g.nodes.push({name:part,mesh:g.meshes.length-1,...(PIV[part]&&{translation:pv})})}
g.buffers=[{byteLength:off}];let js=Buffer.from(JSON.stringify(g));js=Buffer.concat([js,Buffer.alloc((4-js.length%4)%4,32)]);
const h=Buffer.alloc(20);h.write('glTF');h.writeUInt32LE(2,4);h.writeUInt32LE(28+js.length+off,8);h.writeUInt32LE(js.length,12);h.write('JSON',16);const bh=Buffer.alloc(8);bh.writeUInt32LE(off,0);bh.write('BIN\0',4);
fs.writeFileSync(out,Buffer.concat([h,js,bh,...chunks]));console.log('tris',t0,'->',T,'MB',(28+js.length+off)/1e6,'draws',list.length,stat);
