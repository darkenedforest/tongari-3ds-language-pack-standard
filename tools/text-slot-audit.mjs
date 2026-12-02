import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {readTarc} from './tarc.mjs';
const sha=b=>createHash('sha256').update(b).digest('hex');
export function lz11(buf, expected){
 if(buf.length<4||buf[0]!==0x11)throw Error('Invalid LZ11 header');
 let size=buf.readUIntLE(1,3), p=4, q=0;
 if(size===0){if(buf.length<8)throw Error('Short LZ11 header');size=buf.readUInt32LE(4);p=8;}
 if(size!==expected||size>64*1024*1024)throw Error('Unexpected LZ11 size');
 const out=Buffer.allocUnsafe(size);
 function byte(){if(p>=buf.length)throw Error('Truncated LZ11');return buf[p++];}
 while(q<size){
  const flags=byte();
  for(let bit=128;bit&&q<size;bit>>=1){
   if(!(flags&bit)){out[q++]=byte();continue;}
   const a=byte(), b=byte(), mode=a>>4;let count, delta;
   if(mode===0){const c=byte();count=((a&15)<<4|b>>4)+0x11;delta=((b&15)<<8|c)+1;}
   else if(mode===1){const c=byte(),d=byte();count=((a&15)<<12|b<<4|c>>4)+0x111;delta=((c&15)<<8|d)+1;}
   else {count=mode+1;delta=((a&15)<<8|b)+1;}
   if(delta>q||q+count>size)throw Error('Invalid LZ11 copy');
   for(let k=0;k<count;k++){out[q]=out[q-delta];q++;}
  }
 }
 return out;
}
function member(archive,entries,name){
 const item=entries.find(e=>e.name===name);
 if(!item)throw Error('Missing member: '+name);
 const b=archive.subarray(item.start,item.start+item.size);
 if(item.encoding===1)return lz11(b,item.decodedSize);
 if(item.encoding!==0||item.size!==item.decodedSize)throw Error('Unsupported encoding: '+name);
 return b;
}
export function records(index,data,prefix){
 if(index.length%12)throw Error('RNDX alignment');
 const results=new Map(), groups=new Set();
 for(let i=0;i<index.length;i+=12){
  const id=index.readUInt32LE(i), pos=index.readUInt32LE(i+4), len=index.readUInt32LE(i+8);
  if(groups.has(id)||pos+len>data.length||len%2) throw Error('Invalid group '+id);
  groups.add(id);
  const g=data.subarray(pos,pos+len);
  const put=(slot,body)=>results.set(prefix+'.'+id+'.'+slot,{bytes:body.length,sha256:sha(body)});
  if(g.toString('ascii',0,4)!=='RESO'){if(len)put(0,g);continue;}
  const n=g.readUInt32LE(4), tableEnd=16+8*n;
  if(tableEnd>len)throw Error('Invalid RESO table '+id);
  for(let j=0;j<n;j++){
   const s=g.readUInt32LE(16+8*j),o=g.readUInt32LE(20+8*j);
   if(!s)continue;
   if(s%2||o<tableEnd||o+s>len)throw Error('Invalid slot '+id+'.'+j);
   put(j,g.subarray(o,o+s));
  }
 }
 return {groups:groups.size,entries:results};
}
function extract(root){
 const p=path.join(root,'romfs','message','message.tarc'), b=fs.readFileSync(p);
 const e=[...readTarc(b).values()];
 return Object.fromEntries([['message','msg'],['onemsg','onemsg']].map(([name,prefix])=>[prefix,records(member(b,e,name+'.rndx'),member(b,e,name+'.rdbt'),prefix)]));
}
export function compare(base,en,it){
 const ids=[...new Set([...base.entries.keys(),...en.entries.keys(),...it.entries.keys()])].sort();
 const counts={}, changes=[];
 for(const id of ids){
  const [a,b,c]=[base,en,it].map(x=>x.entries.get(id)??null);
  const [x,y,z]=[a,b,c].map(r=>r?.sha256??null);
  const k=x===y&&x===z?'unchanged':y===z?'sameChange':x===y?'itOnly':x===z?'enOnly':'divergent';
  counts[k]=(counts[k]??0)+1;
  if(k!=='unchanged')changes.push({id,status:k,base:a,en:b,it:c});
 }
 return {groups:[base.groups,en.groups,it.groups],records:[base.entries.size,en.entries.size,it.entries.size],counts,changes};
}
if(process.argv[1]&&pathToFileURL(path.resolve(process.argv[1])).href===import.meta.url){
 const [base,en,it,detail]=process.argv.slice(2);
 if(!base||!en||!it)throw Error('Usage: node tools/text-slot-audit.mjs <base> <en> <it> [write-once detail JSON]');
 const [a,b,c]=[base,en,it].map(extract);
 const report=Object.fromEntries(Object.keys(a).map(k=>[k,compare(a[k],b[k],c[k])]));
 const counts=Object.fromEntries(Object.entries(report).map(([k,{changes,...stats}])=>[k,stats]));
 if(detail)fs.writeFileSync(detail,JSON.stringify(report)+'\n',{flag:'wx'});
 console.log(JSON.stringify(counts,null,2));
}
