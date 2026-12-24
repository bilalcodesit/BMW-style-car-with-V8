// Reads a STEP file and saves every named body as triangles, for convert_engine.mjs.
const fs=require('fs'),v8=require('v8');const[,,f,out,lin]=process.argv;
require('occt-import-js')().then(o=>{const t=Date.now();const r=o.ReadStepFile(new Uint8Array(fs.readFileSync(f)),{linearUnit:'millimeter',linearDeflectionType:'absolute_value',linearDeflection:+lin,angularDeflection:.35});
const s=fs.readFileSync(f,'latin1');const names=new Map();for(const m of s.matchAll(/#(\d+)\s*=\s*MANIFOLD_SOLID_BREP\s*\(\s*'([^']*)'/g))names.set(m[1],m[2]);
const rep=[...s.matchAll(/ADVANCED_BREP_SHAPE_REPRESENTATION\s*\(\s*'[^']*'\s*,\s*\(([^)]*)\)/g)].map(m=>m[1].match(/#\d+/g).map(x=>x.slice(1)).filter(x=>names.has(x)).map(x=>names.get(x))).flat();
console.log(r.success,'meshes',r.meshes.length,'solids',rep.length,'names from lib',[...new Set(r.meshes.map(m=>m.name))].slice(0,4),(Date.now()-t)/1e3+'s');
const M=r.meshes.map((m,i)=>({name:/\d{3}$/.test(m.name)?m.name:rep[i],P:Float32Array.from(m.attributes.position.array),N:Float32Array.from(m.attributes.normal.array),I:Uint32Array.from(m.index.array)}));fs.writeFileSync(out,v8.serialize(M));
let T=0;M.sort((a,b)=>a.name.slice(-3)-b.name.slice(-3));for(const m of M){const a=[1e9,1e9,1e9],b=[-1e9,-1e9,-1e9];m.P.forEach((v,i)=>{a[i%3]=Math.min(a[i%3],v);b[i%3]=Math.max(b[i%3],v)});T+=m.I.length/3;m.t=`${m.name}|${m.I.length/3}|${a.map(x=>x.toFixed(1)).join(' ')}|${b.map(x=>x.toFixed(1)).join(' ')}`}
fs.writeFileSync(out+'.txt',M.map(m=>m.t).join('\n'));console.log('tris',T)});
