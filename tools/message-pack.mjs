import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {readTarc} from './tarc.mjs';
import {lz11} from './text-slot-audit.mjs';

const game='00040000000B4A00';
const sha=b=>createHash('sha256').update(b).digest('hex');
const align=n=>Math.ceil(n/16)*16;
const stockPath='romfs/message/message.tarc';
const lock=JSON.parse(fs.readFileSync(new URL('../docs/inventory.json',import.meta.url))).changes.find(x=>x.path===stockPath);
const names={base:'Japanese',en:'English',it:'Italiano'};
const profiles={base:'ja-cartridge',en:'en-1.5',it:'it-1.9'};

// Commands have a UTF-16 dollar sign, native operands and a semicolon.
// Preserve their operand words and trailing NUL/form-feed sequence exactly.
export function tokenize(bytes){
 const text=bytes.toString('utf16le'),slots=[];
 function keep(s){slots.push(s);return '<X'+slots.length+'>';}
 const pattern=/\$[\u8000-\uffff][^;\x00\r\n]*;|[\x00-\x1f\x7f-\x9f\ud800-\uf8ff<$\[]/g;
 let value=text.replace(pattern,keep);
 if(value!==value.normalize('NFC')){
   // A legacy spelling may use decomposed glyphs. Keep each affected cluster.
   const map=new Map(slots.map((t,i)=>['<X'+(i+1)+'>',t]));
   slots.length=0;
   value=value.replace(/<X\d+>|[^\p{M}]\p{M}*|\p{M}+/gu,s=>map.has(s)?keep(map.get(s)):s===s.normalize('NFC')?s:keep(s));
 }
 if(!value.trim()&&value) value=keep(value);
 return {value,slots};
}
export function encode(value,slots){
 let next=0;
 const raw=value.replace(/<X(\d+)>|[\u0000-\u001f\u007f-\u009f\ud800-\uf8ff<$]/g,(m,n)=>{
   if(!n || n!==String(++next) || next>slots.length) throw Error('Unexpected native control '+m);
   return slots[next-1];
 });
 if(next!==slots.length)throw Error('Missing native control');
 return Buffer.from(raw,'utf16le');
}
export function loadArchive(source){
 const archive=fs.readFileSync(source), profile=Object.keys(profiles).find(k=>lock[k].sha256===sha(archive));
 if(!profile)throw Error('Unrecognized message archive');
 const members=[...readTarc(archive).values()],stores=[],entries=new Map();
 function member(name){
  const m=members.find(x=>x.name===name);
  const data=archive.subarray(m.start,m.start+m.size);
  return m.encoding===1?lz11(data,m.decodedSize):data;
 }
 for(const [name,prefix] of [['message','msg'],['onemsg','onemsg']]){
  const index=member(name+'.rndx'),data=member(name+'.rdbt'),groups=[];
  for(let i=0;i<index.length;i+=12){
   const id=index.readUInt32LE(i),pos=index.readUInt32LE(i+4),len=index.readUInt32LE(i+8),body=data.subarray(pos,pos+len);
   const isReso=body.toString('ascii',0,4)==='RESO', count=isReso?body.readUInt32LE(4):1;
   if(body.length!==len || (isReso&&(body.readUInt32LE(12)!==1||16+8*count>len)))throw Error('Invalid group '+id);
   const slots=[];
   for(let j=0;j<count;j++){
    const offset=isReso?body.readUInt32LE(20+8*j):0,size=isReso?body.readUInt32LE(16+8*j):len;
    if(size%2||offset+size>len)throw Error('Invalid native message');
    const key=prefix+'.'+id+'.'+j;
    if(!size){slots.push(null);continue;}
    const bytes=body.subarray(offset,offset+size),entry={key,bytes,offset,...tokenize(bytes)};
    if(entries.has(key))throw Error('Duplicate '+key);
    entries.set(key,entry);slots.push(entry);
   }
   groups.push({id,pos,body,isReso,slots});
  }
  stores.push({name,index,data,groups});
 }
 return {archive,profile,members,entries,stores};
}
function catalogOf(model){
 return JSON.stringify({schema:1,game,profile:'messages-'+profiles[model.profile],entries:[...model.entries.values()].map(e=>({
  id:e.key,kind:'text',surface:'native.'+e.key.split('.')[0],required:true,controls:e.slots.map((_,i)=>'<X'+(i+1)+'>'),orderedControls:true
 }))})+'\n';
}
const escapeTsv=s=>s.replaceAll('\\','\\\\').replaceAll('\n','\\n');
function writePack(model,out){
 const text=catalogOf(model), folder=path.join(out,'pack');
 fs.mkdirSync(folder,{recursive:true});
 const cat=path.join(out,'catalog.json');
 fs.writeFileSync(cat,text,{flag:'wx'});
 fs.writeFileSync(path.join(folder,'manifest.json'),JSON.stringify({schema:1,game,locale:model.profile==='base'?'ja':model.profile,displayName:names[model.profile],catalogSha256:sha(text),credits:[profiles[model.profile]+' reference release'],rightsNotes:'Private reconstruction from supplied reference. Review provenance before distributing.'},null,2)+'\n',{flag:'wx'});
 fs.writeFileSync(path.join(folder,'strings.tsv'),'id\ttext\n'+[...model.entries.values()].map(e=>e.key+'\t'+escapeTsv(e.value)+'\n').join(''),{flag:'wx'});
 return [folder,cat];
}
function readValues(folder){
 const rows=fs.readFileSync(path.join(folder,'strings.tsv'),'utf8').split(/\r?\n/).slice(1,-1);
 return new Map(rows.map(line=>{const split=line.indexOf('\t');return [line.slice(0,split),line.slice(split+1).replace(/\\([n\\])/g,(_,x)=>x==='n'?'\n':'\\')];}));
}
export function packGroup(g,bodies){
 if(!g.isReso)return bodies[0]||Buffer.alloc(0);
 const head=Buffer.alloc(align(16+8*bodies.length));g.body.copy(head,0,0,16);
 const parts=[head],seen=new Map();let end=head.length;
 for(const [i,b] of bodies.entries()){
  if(!b)continue;
  const key=b.toString('base64');
  if(!seen.has(key)){seen.set(key,end);parts.push(b,Buffer.alloc(align(b.length)-b.length));end+=align(b.length);}
  head.writeUInt32LE(b.length,16+i*8);head.writeUInt32LE(seen.get(key),20+i*8);
 }
 return Buffer.concat(parts);
}
export function rebuildTarc(archive,members,updates){
 const sorted=[...members].sort((a,b)=>a.start-b.start),head=Buffer.from(archive.subarray(0,sorted[0].start)),parts=[head];
 let end=head.length;
 for(const m of sorted){
  const replacement=updates.get(m.slot)??updates.get(m.name);
  const b=replacement??archive.subarray(m.start,m.start+m.size);
  const pad=align(end)-end;parts.push(Buffer.alloc(pad),b);end+=pad;
  const at=head.readUInt32LE(20)+32*m.slot;
  head.writeUInt32LE(end,at+8);
  if(replacement!==undefined){head.writeUInt32LE(b.length,at+12);head.writeUInt32LE(b.length,at+16);head.writeUInt32LE(0,at+20);}
  end+=b.length;
 }
 head.writeUInt32LE(end,4);return Buffer.concat(parts);
}
function compile(model,values){
 const updates=new Map(),replay=Buffer.from(model.archive);
 for(const store of model.stores){
  const member=model.members.find(m=>m.name===store.name+'.rdbt');
  if(member.encoding!==0)throw Error('Unexpected compressed record store');
  // Scrub every mapped payload before writing. This also exercises aliased slots.
  const target=replay.subarray(member.start,member.start+member.size);
  for(const g of store.groups)for(const e of g.slots)if(e)target.fill(0,g.pos+e.offset,g.pos+e.offset+e.bytes.length);
  const index=Buffer.from(store.index),chunks=[];let end=0,changed=false;
  for(const [i,g] of store.groups.entries()){
   let groupChanged=false;
   const bodies=g.slots.map(e=>{
    if(!e)return null;
    const b=encode(values.get(e.key).replaceAll('\n','▼'),e.slots);
    if(!b.equals(e.bytes))groupChanged=true;
    else b.copy(target,g.pos+e.offset);
    return b;
   });
   changed ||= groupChanged;
   const group=groupChanged?packGroup(g,bodies):target.subarray(g.pos,g.pos+g.body.length);
   index.writeUInt32LE(end,12*i+4);index.writeUInt32LE(group.length,12*i+8);
   chunks.push(group);end+=group.length;
  }
  if(changed){updates.set(store.name+'.rdbt',Buffer.concat(chunks));updates.set(store.name+'.rndx',index);}
 }
 return updates.size?rebuildTarc(replay,model.members,updates):replay;
}
async function validatePack(folder,cat,standard){
 const {validate}=await import(pathToFileURL(path.resolve(standard,'validate.mjs')));
 const r=validate(folder,cat);
 if(r.errors.length)throw Error(r.errors.slice(0,8).join('; '));
}
const isCli=process.argv[1] && import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href;
const [mode,source,out,pack,catalog,standard=path.resolve('../tongari-3ds-language-pack-standard')]=isCli?process.argv.slice(2):[];
if(mode==='export') writePack(loadArchive(source),out);
else if(mode==='explain'){
 const model=loadArchive(source),e=model.entries.get(out);
 if(!e)throw Error('Unknown message ID '+out);
 console.log(JSON.stringify({id:e.key,profile:profiles[model.profile],text:e.value,controls:e.slots.map((s,i)=>{
  const units=Array.from({length:s.length},(_,j)=>s.charCodeAt(j));
  let meaning='Opaque native token. Keep in its original position.';
  let operands;
  if(s==='\0')meaning='NUL page or field separator';
  else if(s==='\f')meaning='End-of-message control tail';
  else if(s[0]==='$'&&s.endsWith(';')){
   operands=s.slice(1,-1).split("'").map(arg=>Array.from(arg,v=>v.charCodeAt(0)>=0x8000?v.charCodeAt(0)-0x8000:'u'+v.charCodeAt(0).toString(16)));
   const op=operands[0][0];
   meaning=({18:'Choice control',19:'Choice destination',55:'Choice-list marker',500:'Runtime name substitution',598:'Italian plural gender ending',599:'Italian singular gender ending'})[op]??'Native message command';
  }
  return {placeholder:'<X'+(i+1)+'>',meaning,operands,utf16Hex:units.map(n=>n.toString(16).padStart(4,'0'))};
 })},null,2));
}
else if(mode==='compile'){
 const model=loadArchive(source);
 const sourceCatalog=JSON.parse(fs.readFileSync(catalog,'utf8'));
 const termTargets=new Set(sourceCatalog.entries.filter(e=>e.id.startsWith('term.') && e.required && !e.controls.length).map(e=>e.id));
 const evidence=JSON.parse(fs.readFileSync(new URL('../docs/reference-term-links.json',import.meta.url))),links=evidence.links,candidates=new Map();
 for(const [record,term] of evidence.suggestions)if(termTargets.has(term)){
  if(!candidates.has(record))candidates.set(record,[]);
  candidates.get(record).push(term);
 }
 const native=sourceCatalog.entries.filter(e=>e.kind==='text'&&e.surface.startsWith('native.')).map(e=>{
  const {termIds,reviewTermIds,...entry}=e,expected=(links[e.id]??[]).filter(id=>termTargets.has(id));
  if(JSON.stringify(termIds??[])!==JSON.stringify(expected))throw Error('Unrecognized terminology links: '+e.id);
  if(JSON.stringify(reviewTermIds??[])!==JSON.stringify((candidates.get(e.id)??[]).sort()))throw Error('Unrecognized terminology review targets: '+e.id);
  return entry;
 });
 const textCatalog={...sourceCatalog,entries:native};
 if(JSON.stringify(textCatalog)!==catalogOf(model).trimEnd())throw Error('Text catalog differs from source');
 await validatePack(pack,catalog,standard);
 fs.writeFileSync(out,compile(model,readValues(pack)),{flag:'wx'});
}else if(mode==='qualify'){
 const models=['base','en','it'].map(k=>loadArchive(path.join(source,k,stockPath))), report={};
 for(const model of models){
  const [folder,cat]=writePack(model,path.join(out,model.profile));
  await validatePack(folder,cat,standard);
  const bytes=compile(model,readValues(folder));
  if(!bytes.equals(model.archive))throw Error('Byte replay failed: '+model.profile);
  let added=0,missing=0,changedControls=0;
  for(const [id,e] of model.entries){const base=models[0].entries.get(id);if(!base)added++;else if(JSON.stringify(e.slots)!==JSON.stringify(base.slots))changedControls++;}
  for(const id of models[0].entries.keys())if(!model.entries.has(id))missing++;
  report[model.profile]={records:model.entries.size,catalogSha256:sha(fs.readFileSync(cat)),archiveSha256:sha(bytes),added,missing,changedControlSequences:changedControls};
 }
 console.log(JSON.stringify(report,null,2));
}else if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href)throw Error('Use export <message.tarc> <out-dir>, compile <message.tarc> <new-file> <pack> <catalog> [standard], or qualify <extracts> <private-dir>');
