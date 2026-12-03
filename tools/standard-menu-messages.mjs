import fs from 'node:fs';
import {readTarc} from './tarc.mjs';
import {lz11} from './text-slot-audit.mjs';
import {loadArchive,tokenize,encode,packGroup,rebuildTarc} from './message-pack.mjs';
import path from 'node:path';

// Replace the extended choice destinations with the cartridge's own routes.
// Captions come from this installed language, including third-party packs.
const [extracts,file,output,locale,mode="standard"]=process.argv.slice(2);
if(!["standard","expanded"].includes(mode))throw Error("Unknown feature policy");
const english=loadArchive(path.join(extracts,"en/romfs/message/message.tarc"));
const reference=loadArchive(path.join(extracts,'base/romfs/message/message.tarc'));
const src=fs.readFileSync(file),members=[...readTarc(src).values()];
function member(name){const m=members.find(m=>m.name===name),b=src.subarray(m.start,m.start+m.size);return m.encoding?lz11(b,m.decodedSize):b;}
const index=Buffer.from(member('message.rndx')),data=member('message.rdbt');
const groups=new Map();
for(let i=0;i<index.length;i+=12){
 const id=index.readUInt32LE(i),pos=index.readUInt32LE(i+4),len=index.readUInt32LE(i+8);
 const body=data.subarray(pos,pos+len);
 if(body.toString('ascii',0,4)!=='RESO')continue;
 const slots=Array.from({length:body.readUInt32LE(4)},(_,s)=>{
  const n=body.readUInt32LE(16+8*s),o=body.readUInt32LE(20+8*s);return n?body.subarray(o,o+n):null;
 });
 groups.set(id,{body,slots,changed:false});
}
const get=(id,s)=>groups.get(id).slots[s];
function set(id,s,bytes){const g=groups.get(id);g.slots[s]=bytes;g.changed=true;}
function stock(id,s){return reference.entries.get('msg.'+id+'.'+s);}
function captions(bytes){return tokenize(bytes).value.split(/<X\d+>/g).filter(Boolean);}
function withCaptions(entry,words){
 let i=0;
 const text=entry.value.replace(/<X\d+>|[^<]+/g,t=>t.startsWith('<X')?t:words[i++]);
 if(i!==words.length)throw Error('Unexpected menu shape '+entry.key);
 return encode(text,entry.slots);
}
function usingStockRoutes(id,slot,words){set(id,slot,withCaptions(stock(id,slot),words));}
const helpers=[[32010,5,1073],[32010,72,1073],[32012,5,1399],[32012,70,1399],
               [32014,5,1475],[32014,74,1475],[32019,55,1937],[32019,36,1937]];
const townMagic=captions(get(32082,4)).at(-2);
for(const [id,slot,answer] of helpers){
 const entry=english.entries.get('msg.'+id+'.'+slot);
 const original=captions(get(id,slot));
 const expected=captions(entry.bytes).length;
 if(locale==='it'){
  if(original.length===expected+1)original.splice(-2,1);
  if(id===32010 && slot===5)original[3]='Orario';
  if(id===32012 && slot===5)original[1]='Orario';
 }
 const text=withCaptions(entry,original).toString('utf16le').split('\0');
 if(text[0]!=='$'+String.fromCharCode(0x8037)+';' || text.at(-1)!=='\f')throw Error('Unexpected teacher choice boundaries');
 if(mode==='expanded'){
  text.splice(-2,0,townMagic+'$'+String.fromCharCode(0x8013)+"'"+String.fromCharCode(0x8000+answer)+';');
 }
 const next=Buffer.from(text.join('\0'),'utf16le');
 if(!get(id,slot).equals(next))set(id,slot,next);
}
if(mode==='expanded'){
 const bridge=english.entries.get('msg.32010.74').bytes.toString('utf16le');
 const call=String.fromCharCode(0x8049)+"'"+String.fromCharCode(0x800a)+"'";
 if(get(32013,99) || !bridge.includes(call+String.fromCharCode(0x801a)))throw Error('Teacher reply slot unavailable');
 set(32013,99,Buffer.from(bridge.replace(call+String.fromCharCode(0x801a),call+String.fromCharCode(0x801b)),'utf16le'));
}
if(mode==='standard'){
for(const [id,slot] of [[32082,4],[32010,5]]){
 const words=captions(get(id,slot)),count=captions(stock(id,slot).bytes).length;
 if(words.length!==count+1)throw Error('Expected one additional menu entry: '+id);
 words.splice(words.length-2,1);usingStockRoutes(id,slot,words);
}
// The normal class schedule offers the same two shifts at .61 and .65.
// Reuse the translated captions while preserving .65's own reply targets.
usingStockRoutes(52000,65,captions(get(52000,61)));
if(locale==='ja'){
 for(const n of [60,62,63,64,66,67,68,70,71])set(52000,n,stock(52000,n).bytes);
}
if(locale==='it'){
 const q=tokenize(get(52000,64)); // master Italian asks for a schedule here
 if(!q.value.includes('orario'))throw Error('Italian master schedule prompt is missing');
}
}
const chunks=[];let end=0;
for(let i=0;i<index.length;i+=12){
 const id=index.readUInt32LE(i),pos=index.readUInt32LE(i+4),len=index.readUInt32LE(i+8),g=groups.get(id);
 const b=g?.changed?packGroup({body:g.body,isReso:true},g.slots):data.subarray(pos,pos+len);
 index.writeUInt32LE(end,i+4);index.writeUInt32LE(b.length,i+8);chunks.push(b);end+=b.length;
}
fs.writeFileSync(output,rebuildTarc(src,members,new Map([['message.rndx',index],['message.rdbt',Buffer.concat(chunks)]])),{flag:'wx'});
