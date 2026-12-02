import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';

export function readTarc(buf) {
  if (buf.length<0x30 || buf.toString('ascii',0,4)!=='TBAF') throw Error('Expected TBAF');
  const u32=n=>buf.readUInt32LE(n);
  const count=u32(8), index=u32(0x14), tableBytes=u32(0x18), names=u32(0x1c), nameBytes=u32(0x20);
  if(u32(4)!==buf.length || count>100000 || index<0x24 || count*0x20!==tableBytes || index+tableBytes>buf.length || names+nameBytes>buf.length) throw Error('Unexpected TBAF header');
  const seen=new Map(), result=new Map();
  for(let slot=0;slot<count;slot++) {
    const off=index+slot*0x20;
    const id=u32(off).toString(16).padStart(8,'0'), stringOff=u32(off+4);
    const start=u32(off+8), decodedSize=u32(off+12), size=u32(off+16), encoding=u32(off+20);
    if(start+size>buf.length || (size && start<index+tableBytes)) throw Error('Member outside archive: '+id);
    let name;
    if(stringOff && stringOff!==0xffffffff) {
      const end=buf.indexOf(0,stringOff);
      if (stringOff<names || stringOff>=names+nameBytes || end<0 || end>=names+nameBytes) throw Error('Invalid member name: '+id);
      name=buf.toString('utf8',stringOff,end);
    }
    const key=(name?name+'#':'#')+id;
    const seq=seen.get(key)??0;
    seen.set(key,seq+1);
    const bytes=buf.subarray(start,start+size);
    result.set(key+'@'+seq,{name:name??null,id,slot,start,size,decodedSize,encoding,digest:createHash('sha256').update(bytes).digest('hex')});
  }
  return result;
}
if(process.argv[1] && import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href) {
 const [local,dest='tarc-inventory.json']=process.argv.slice(2);
 if (!local) throw Error('Usage: node tarc.mjs <local working dir>');
 const source=JSON.parse(fs.readFileSync(path.join(local,'inventory.json'),'utf8'));
 const report={archives:[],unsupported:[]};
 const sig=x=>x?x.digest+':'+x.decodedSize+':'+x.encoding:null;
 for(const row of source.changes.filter(row=>row.path.endsWith('.tarc')&&row.base&&row.en&&row.it)) {
   try {
    const maps=['base','en','it'].map(loc=>readTarc(fs.readFileSync(path.join(local,loc,row.path))));
    const rawKeys=[...new Set(maps.flatMap(m=>[...m.keys()]))].sort();
    const members=rawKeys.map(k=>{
      const [base,en,it]=maps.map(m=>m.get(k)??null), [a,b,c]=[base,en,it].map(sig);
      const status=a===b&&a===c?'unchanged':b===c?'same-change':a===b?'it-only':a===c?'en-only':'divergent';
      return {key:k,status,base,en,it};
    });
    const counts=Object.fromEntries(['unchanged','same-change','en-only','it-only','divergent'].map(k=>[k,members.filter(m=>m.status===k).length]));
    report.archives.push({path:row.path,counts,changes:members.filter(m=>m.status!=='unchanged')});
   } catch(e) {report.unsupported.push({path:row.path,reason:e.message});}
 }
 fs.writeFileSync(path.join(local,dest),JSON.stringify(report,null,2)+'\n',{flag:'wx'});
 console.log(JSON.stringify({parsed:report.archives.length,unsupported:report.unsupported.length,largest:report.archives.filter(x=>['romfs/message/message.tarc','romfs/script.tarc','romfs/common.tarc'].includes(x.path)).map(x=>[x.path,x.counts,x.path.startsWith('romfs/message')?x.changes.map(m=>[m.key,m.status]):undefined])}));
}
