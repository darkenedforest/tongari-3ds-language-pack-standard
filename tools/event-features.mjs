import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {readTarc} from './tarc.mjs';
import {lz11} from './text-slot-audit.mjs';
import {rebuildTarc} from './message-pack.mjs';

const [local,out,mode]=process.argv.slice(2);
const file='romfs/script.tarc', inv=JSON.parse(fs.readFileSync(new URL('../docs/inventory.json',import.meta.url))).changes.find(x=>x.path===file);
const sha=b=>createHash('sha256').update(b).digest('hex');
function open(lang){
 const b=fs.readFileSync(path.join(local,lang,file));
 if(sha(b)!==inv[lang].sha256)throw Error('Event archive fingerprint mismatch');
 const members=[...readTarc(b).values()];
 function member(name){const m=members.find(x=>x.name===name),v=b.subarray(m.start,m.start+m.size);return m.encoding?lz11(v,m.decodedSize):v;}
 const index=member('evscript.rndx'),data=member('evscript.rdbt'),events=new Map();
 for(let at=0;at<index.length;at+=12){
  const id=index.readUInt32LE(at),start=index.readUInt32LE(at+4),size=index.readUInt32LE(at+8);
  events.set(id,{at,body:data.subarray(start,start+size)});
 }
 return {b,members,index,data,events};
}
const [base,en,it]=['base','en','it'].map(open),counts={},doorIds=[25534,25550,25552,25611,25612,25666,250005];
for(const id of new Set([...base.events.keys(),...en.events.keys(),...it.events.keys()])){
 const [a,b,c]=[base,en,it].map(s=>s.events.get(id)?.body).map(v=>v?sha(v):null);
 const status=a===b&&a===c?'stock':b===c?'shared':a===b?'itOnly':a===c?'enOnly':'different';
 (counts[status]??=[]).push(id);
}
if(out && mode==='standard'){
 // Preserve the independent gift/relationship changes and English story edit.
 // Everything else uses the stock event table: ordinary doors, original spells
 // and teacher schedules, without the added travel and Reginald helper events.
 const index=Buffer.from(base.index),parts=[base.data];let end=base.data.length;
 for(const id of [105003,128080,159010]){
  const target=base.events.get(id),body=en.events.get(id).body;
  index.writeUInt32LE(end,target.at+4);index.writeUInt32LE(body.length,target.at+8);end+=body.length;parts.push(body);
 }
 fs.writeFileSync(out,rebuildTarc(base.b,base.members,new Map([['evscript.rndx',index],['evscript.rdbt',Buffer.concat(parts)]])),{flag:'wx'});
}else if(out && mode==='expanded'){
 // The English helpers use the same three message IDs for two different jobs:
 // scheduling (1021/1026) and town options (1022–1024). Keep scheduling intact.
 const update=new Map();
 function teacher(body){
  const next=Buffer.from(body), redirects=new Map([[64,8261],[66,8265],[67,8277]]);
  const seen=new Set();
  for(let pos=24;pos+32<=body.length;pos+=8){
   const op=body.readUInt32LE(pos);
   if(![0x30061,0x40061].includes(op)||body.readFloatLE(pos+16)!==52)continue;
   const line=body.readFloatLE(pos+24);
   if(!redirects.has(line))continue;
   if(seen.has(line))throw Error('Duplicate town helper prompt or travel reply');
   seen.add(line);next.writeFloatLE(32,pos+16);next.writeFloatLE(redirects.get(line),pos+24);
  }
  if(seen.size!==3)throw Error('Unrecognized town helper');
  return next;
 }
 for(const id of [1022,1023,1024])update.set(id,teacher(en.events.get(id).body));
 if([base,en,it].some(s=>s.events.has(1027)))throw Error('Teacher helper ID already used');
 // The two existing teacher variants identify actor operands independently.
 // Professor Oak and actor 2003 both use facing angle zero in the Italian scripts.
 const from=en.events.get(1023).body, alternate=en.events.get(1022).body,oak=Buffer.from(update.get(1023));
 let actors=0;
 for(let pos=24;pos+8<=from.length;pos+=8){
  if(from.readFloatLE(pos)===2003 && alternate.readFloatLE(pos)===2001){
   oak.writeFloatLE(2002,pos);actors++;
  }
 }
 if(actors!==16 || en.events.get(1021).body.readFloatLE(0x28)!==2002)throw Error('Teacher actor preimage changed');
 update.set(1027,oak);
 const entries=[],parts=[en.data];let end=en.data.length;
 for(const id of [...new Set([...en.events.keys(),...update.keys()])].sort((a,b)=>a-b)){
  if(!update.has(id)){const at=en.events.get(id).at;entries.push(en.index.subarray(at,at+12));continue;}
  const body=update.get(id),row=Buffer.alloc(12);
  row.writeUInt32LE(id);row.writeUInt32LE(end,4);row.writeUInt32LE(body.length,8);
  entries.push(row);parts.push(body);end+=body.length;
 }
 fs.writeFileSync(out,rebuildTarc(en.b,en.members,new Map([['evscript.rndx',Buffer.concat(entries)],['evscript.rdbt',Buffer.concat(parts)]])),{flag:'wx'});
}else if(out){
 const index=Buffer.from(en.index),parts=[en.data];let end=en.data.length;
 for(const id of doorIds){
  if(!counts.different.includes(id))throw Error('Unrecognized shared door event');
  const target=en.events.get(id),body=it.events.get(id).body;
  index.writeUInt32LE(end,target.at+4);index.writeUInt32LE(body.length,target.at+8);end+=body.length;parts.push(body);
 }
 fs.writeFileSync(out,rebuildTarc(en.b,en.members,new Map([['evscript.rndx',index],['evscript.rdbt',Buffer.concat(parts)]])),{flag:'wx'});
}else console.log(JSON.stringify({...counts,stock:counts.stock.length},null,2));
