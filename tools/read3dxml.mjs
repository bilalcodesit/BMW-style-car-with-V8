import fs from 'fs'; import path from 'path';
export function parse(dir){
 const s=fs.readFileSync(path.join(dir,'BMW_M2_Coupe_2016.3dxml'),'utf8');
 const refs={},inst=[],reps={},instRep=[];
 for(const m of s.matchAll(/<Reference3D [^>]*id="(\d+)" name="([^"]*)"/g)) refs[m[1]]={name:m[2],kids:[],reps:[]};
 for(const m of s.matchAll(/<Instance3D ([^>]*)>([\s\S]*?)<\/Instance3D>/g)){
  const a=m[2].match(/<IsAggregatedBy>(?:[^<]*#)?(\d+)/)[1],r=m[2].match(/<IsInstanceOf>(?:[^<]*[#:])?(\d+)/)[1],M=m[2].match(/<RelativeMatrix>([^<]*)/)[1].trim().split(/\s+/).map(Number);
  refs[a].kids.push({r,M,name:(m[1].match(/name="([^"]*)"/)||[])[1]});}
 for(const m of s.matchAll(/<ReferenceRep ([^>]*)>/g)) reps[m[1].match(/ id="(\d+)"/)[1]]=m[1].match(/associatedFile="([^"]*)"/)[1].replace(/^.*?:.*?:/,'').replace(/%28/g,'(').replace(/%29/g,')');
 for(const m of s.matchAll(/<InstanceRep [^>]*>([\s\S]*?)<\/InstanceRep>/g)){
  const a=m[1].match(/<IsAggregatedBy>(?:[^<]*#)?(\d+)/)[1],r=m[1].match(/<IsInstanceOf>(?:[^<]*[#:])?(\d+)/)[1];refs[a].reps.push(r);}
 const mul=(A,B)=>{const o=[];for(let c=0;c<4;c++)for(let r=0;r<3;r++){let v=c==3?A[9+r]:0;for(let k=0;k<3;k++)v+=A[k*3+r]*B[c*3+k];o.push(v)}return o};
 const cache={};
 const geo=f=>cache[f]??=(()=>{const t=fs.readFileSync(path.join(dir,f),'utf8');
  const nums=x=>x?x.trim().split(/[\s,]+/).map(Number):[];
  const P=nums((t.match(/<Positions>([^<]*)/)||[])[1]),N=nums((t.match(/<Normals>([^<]*)/)||[])[1]),I=[];
  const faces=t.slice(t.indexOf('<Faces'),t.indexOf('</Faces>'));
  for(const f of faces.matchAll(/<Face ([^>]*)>/g))for(const a of f[1].matchAll(/(strips|fans|triangles)="([^"]*)"/g)){
   if(a[1]=='triangles')I.push(...nums(a[2]));
   else for(const g of a[2].split(',')){const v=nums(g);for(let i=2;i<v.length;i++)a[1]=='fans'?I.push(v[0],v[i-1],v[i]):i%2?I.push(v[i-1],v[i-2],v[i]):I.push(v[i-2],v[i-1],v[i]);}}
  const c=t.match(/<Color [^>]*>/);const col=c?['red','green','blue','alpha'].map(k=>+((c[0].match(new RegExp(k+'="([^"]*)"'))||[])[1]??1)):null;
  return{P,N,I,col}})();
 const out=[];
 (function walk(id,M,trail){const r=refs[id];for(const q of r.reps){const g=geo(reps[q]);
   const P=new Float32Array(g.P.length),N=new Float32Array(g.N.length);
   for(let i=0;i<g.P.length;i+=3)for(let k=0;k<3;k++){P[i+k]=M[k]*g.P[i]+M[3+k]*g.P[i+1]+M[6+k]*g.P[i+2]+M[9+k];N[i+k]=M[k]*g.N[i]+M[3+k]*g.N[i+1]+M[6+k]*g.N[i+2];}
   for(let i=0;i<N.length;i+=3){const l=Math.hypot(N[i],N[i+1],N[i+2])||1;N[i]/=l;N[i+1]/=l;N[i+2]/=l}
   out.push({file:reps[q],trail:[...trail,r.name],P,N,I:Uint32Array.from(g.I),col:g.col,det:M[0]*(M[4]*M[8]-M[5]*M[7])-M[3]*(M[1]*M[8]-M[2]*M[7])+M[6]*(M[1]*M[5]-M[2]*M[4])});}
  for(const k of r.kids)walk(k.r,mul(M,k.M),[...trail,r.name])})('1',[1,0,0,0,1,0,0,0,1,0,0,0],[]);
 return out;}
export const bb=P=>{const a=[1e9,1e9,1e9],b=[-1e9,-1e9,-1e9];for(let i=0;i<P.length;i++){const k=i%3;a[k]=Math.min(a[k],P[i]);b[k]=Math.max(b[k],P[i])}return[a,b]};
