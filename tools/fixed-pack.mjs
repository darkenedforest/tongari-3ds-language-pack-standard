import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {readTarc} from './tarc.mjs';
import {lz11} from './text-slot-audit.mjs';
import {tokenize,encode,rebuildTarc,packGroup} from './message-pack.mjs';

const [mode,root,out,folder]=process.argv.slice(2);
const values=mode==='compile'?new Map(fs.readFileSync(path.join(folder,'strings.tsv'),'utf8').split(/\r?\n/).slice(1,-1).map(line=>{
 const [id,s]=line.split('\t');return [id,s.replace(/\\([n\\])/g,(_,x)=>x==='n'?'\n':'\\')];
})):null;
const assigned = values ? JSON.parse(fs.readFileSync(path.join(folder,'../catalog.json'))).entries : null;
const entries=[],rows=[];
const inventory=JSON.parse(fs.readFileSync(new URL('../docs/inventory.json',import.meta.url)));
const sha=b=>createHash('sha256').update(b).digest('hex');
function field(id,surface,bytes,max,nullable=false,placeholder){
 if(!bytes.length && !nullable)return bytes;
 let {value,slots}=tokenize(bytes);
 if(placeholder){
  if(slots.length || value.split(placeholder).length!==2)throw Error('Unexpected native placeholder: '+id);
  slots=[placeholder];value=value.replace(placeholder,'<X1>');
 }
 entries.push({id,kind:'text',surface,required:true,controls:slots.map((_,i)=>'<X'+(i+1)+'>'),orderedControls:true,...(nullable && !slots.length?{allowEmpty:true}:{}),...(max?{maxCodePoints:max}:{})});
 rows.push(id+'\t'+value.replaceAll('\\','\\\\').replaceAll('\n','\\n')+'\n');
 if(!values)return bytes;
 const result=encode(values.get(id),slots);
 if(max && result.length>2*max) throw Error('Fixed-width field overflow: '+id);
 return result;
}
function stringEnd(b,start,limit){
 for(let i=start;i+2<=limit;i+=2)if(b.readUInt16LE(i)===0)return i;
 throw Error('Unterminated UTF-16 field');
}
function open(rel){
 const b=fs.readFileSync(path.join(root,rel)),row=inventory.changes.find(r=>r.path===rel);
 if(!row || !['base','en','it'].some(k=>row[k]?.sha256===sha(b)))throw Error('Wrong field archive: '+rel);
 const members=[...readTarc(b).values()],updates=new Map();
 return {names:members.map(m=>m.name),get(name){const m=typeof name==='number'?members.find(x=>x.slot===name):members.find(x=>x.name===name),raw=b.subarray(m.start,m.start+m.size);return m.encoding?lz11(raw,m.decodedSize):raw;},
  update(name,old,next){if(!old.equals(next))updates.set(name,next);},
  finish(){if(updates.size){const dest=path.join(out,rel);fs.mkdirSync(path.dirname(dest),{recursive:true});fs.writeFileSync(dest,rebuildTarc(b,members,updates),{flag:'wx'});}}
 };
}
const common=open('romfs/common.tarc');
for(const name of ['MenuString','ItemSlotWindowMessageData','GameCoinShop']){
 const file=name+'.bin',b=common.get(file),h=Array.from({length:14},(_,i)=>b.readUInt32LE(i*4));
 const [rowCount,stride,poolStart,,tableStart,tableSize,reloc,count]=h;
 const table=Buffer.from(b.subarray(tableStart,tableStart+tableSize)),relocs=Buffer.from(b.subarray(reloc));
 const parts=[],ptrs=new Map();let end=0,last=0,changed=false;
 for(let i=0;i<count;i++){
  const loc=b.readUInt32LE(reloc+4*i),r=loc-tableStart,p=b.readUInt32LE(loc);
  if(r<0||r+4>tableSize||!stride||Math.floor(r/stride)>=rowCount||p<poolStart||p>=tableStart)throw Error('Bad relocation: '+name);
  const raw=b.subarray(p,stringEnd(b,p,tableStart));
  const id='table.'+name.toLowerCase()+'.'+Math.floor(r/stride)+'.'+(r%stride);
  const next=field(id,'table.'+name,raw);
  if(!next.equals(raw))changed=true;
  const key=next.toString('base64');
  if(!ptrs.has(key)){last=end;ptrs.set(key,end);parts.push(next,Buffer.alloc(2));end+=next.length+2;}
  table.writeUInt32LE(poolStart+ptrs.get(key),r);
 }
 if(changed){
  const start=Math.ceil((poolStart+end)/4)*4,shift=start-tableStart;
  for(let i=0;i<count;i++)relocs.writeUInt32LE(relocs.readUInt32LE(i*4)+shift,i*4);
  const header=Buffer.from(b.subarray(0,poolStart));h[3]=end;h[4]=start;h[6]+=shift;h[9]=last;h[10]=end-1;
  h.forEach((v,i)=>header.writeUInt32LE(v,i*4));
  common.update(file,b,Buffer.concat([header,...parts,Buffer.alloc(start-poolStart-end),table,b.subarray(tableStart+tableSize,reloc),relocs]));
 }
}
common.finish();
const npc=open('romfs/npc.tarc'),index=npc.get('NpcDataOfs.rndx'),data=npc.get('NpcDataOfs.rdbt');
const main=npc.get('NpcData.npdt'),village=npc.get('NpcDataVlg.npvdt');
const revised=Buffer.from(data),mainAfter=Buffer.from(main),villageAfter=Buffer.from(village);
if(main.length!==36+284*176||village.length!==12+160*176||index.length!==284*12)throw Error('Unknown NPC table layout');
const npcHash=sha(fs.readFileSync(path.join(root,'romfs/npc.tarc')));
const npcProfile=['en','it','base'].find(k=>inventory.changes.find(r=>r.path==='romfs/npc.tarc')[k].sha256===npcHash);
const sync=values && JSON.parse(fs.readFileSync(path.join(folder,'manifest.json'))).locale!==(npcProfile==='base'?'ja':npcProfile);
for(let i=0;i<index.length;i+=12){
 const id=index.readUInt32LE(i),pos=index.readUInt32LE(i+4),size=index.readUInt32LE(i+8),row=i/12;
 if(size!==176||pos+size>data.length)throw Error('Unexpected NPC record '+id);
 const at=36+row*176,original=main.subarray(at,at+176);
 let nameUnits=10;
 if(!Array.from({length:10},(_,j)=>original.readUInt16LE(12+j*2)).includes(0))nameUnits=16;
 const fields=[['name',6,nameUnits],['catchphrase',22,18]];
 if(nameUnits===10)fields.push(['pronoun',16,6]);
 for(let j=0;j<6;j++)fields.push(['ending.'+j,40+6*j,6]);
 for(const [key,start,length] of fields){
  const lo=2*start,hi=2*(start+length);
  let stop=lo;while(stop<hi && original.readUInt16LE(stop)!==0)stop+=2;
  const raw=original.subarray(lo,stop),value=field('term.npc.'+id+'.'+key,'term.npc.'+key,raw,Math.max(length-1,raw.length/2),key==='pronoun'||key.startsWith('ending.'));
  if(!value.equals(raw)||sync){
   if(value.length>length*2 || (value.length===length*2&&!value.equals(raw)))throw Error('NPC terminator space: '+id);
   const dests=[[mainAfter,at],[revised,pos]];
   if(row<160)dests.push([villageAfter,12+row*176]);
   for(const [buf,base] of dests){buf.fill(0,base+lo,base+hi);value.copy(buf,base+lo);}
  }
 }
}
npc.update('NpcDataOfs.rdbt',data,revised);npc.update('NpcData.npdt',main,mainAfter);npc.update('NpcDataVlg.npvdt',village,villageAfter);
npc.finish();
for(const [rel,kind,slots] of [
 ['romfs/item/item_common.tarc','item',[0]],
 ['romfs/ucc/ucc_common.tarc','ucc',[0,1,2,3,4]],
 ['romfs/ui/menu_input_magic.tarc','spell',[1]]
]){
 const archive=open(rel);
 for(const slot of slots){
  const blob=archive.get(slot),count=blob.readUInt32LE(4);
  if(blob.toString('ascii',0,4)!=='RESO'||blob.readUInt32LE(12)!==1||16+8*count>blob.length)throw Error('Unexpected name table '+rel);
  let changed=false;const bodies=[];
  for(let record=0;record<count;record++){
   const size=blob.readUInt32LE(16+8*record),offset=blob.readUInt32LE(20+8*record);
   if(!size){bodies.push(null);continue;}
   if(size%2||offset+size>blob.length)throw Error('Invalid name field '+record);
   const raw=blob.subarray(offset,offset+size),parts=[];
   let start=0,ordinal=0;
   for(let i=0;i<=size;i+=2){
    if(i<size && raw.readUInt16LE(i)!==0)continue;
    const text=raw.subarray(start,i);
    const value=field('term.'+kind+'.'+slot+'.'+record+'.'+ordinal,'term.'+kind,text);
    if(!text.equals(value))changed=true;
    parts.push(value);if(i<size)parts.push(Buffer.alloc(2));
    start=i+2;ordinal++;
   }
   bodies.push(Buffer.concat(parts));
  }
  if(changed)archive.update(slot,blob,packGroup({body:blob,isReso:true},bodies));
 }
 // This last UCC member is a pointer table. Several rows deliberately
 // share one displayed recipe title. Keep every alias and all row metadata.
 if(kind==='ucc' && (!assigned || assigned.some(e=>e.surface==='term.ucc.recipe'))){
  const blob=archive.get(5), count=blob.readUInt32LE(0), start=blob.readUInt32LE(4);
  if(count!==35 || start<4+count*12 || start>blob.length || start%2)throw Error('Unexpected recipe title table');
  const header=Buffer.from(blob.subarray(0,start)), addresses=new Map(), pieces=[header];
  let end=start, consumed=start, changed=false;
  for(let row=0;row<count;row++){
   const at=4+row*12, offset=blob.readUInt32LE(at);
   if(!addresses.has(offset)){
    if(offset!==consumed)throw Error('Unexpected recipe title pointer at row '+row);
    const stop=stringEnd(blob,offset,blob.length), original=blob.subarray(offset,stop);
    const value=field('term.ucc.5.'+row+'.0','term.ucc.recipe',original);
    addresses.set(offset,end);
    pieces.push(value,Buffer.alloc(2));end+=value.length+2;consumed=stop+2;
    changed ||= !value.equals(original);
   }
   header.writeUInt32LE(addresses.get(offset),at);
  }
  if(addresses.size!==23 || consumed!==blob.length)throw Error('Unaccounted recipe title data');
  if(changed)archive.update(5,blob,Buffer.concat(pieces));
 }
 archive.finish();
}
// The pinned English release contains 147 item records, 24 shops and one mall.
const dlcAssigned = !assigned || assigned.some(e => e.surface.startsWith('term.dlc.'));
const dlcDir = path.join(root,'romfs/content');
// The displayed English name and a merchandise ID in the same shop agree.
const merchandiseLinks = { '01':[7303,149], '03':[8004,124], '09':[8013,124],
                           '11':[8008,124], '13':[8001,124] };
if(dlcAssigned && fs.existsSync(dlcDir)){
 for(const filename of fs.readdirSync(dlcDir).sort()){
  const match = /^(dlitem|dlshop|dlmall)_(\d+)\.tarc$/.exec(filename);
  if(!match)continue;
  const [,kind,archiveNumber]=match;
  const archive=open('romfs/content/'+filename);
  const payloads=archive.names.filter(n => n && n.startsWith(kind+'_') && n.endsWith('.bin'));
  if(payloads.length!==1)throw Error('Unexpected downloadable record: '+filename);
  const member=payloads[0], bytes=archive.get(member), edited=Buffer.from(bytes);
  const expectedSize={dlitem:244,dlshop:1912,dlmall:284}[kind];
  const memberId=Number(member.slice(kind.length+1,-4));
  if(bytes.length!==expectedSize || bytes.readUInt16LE(0)!==memberId)throw Error('Unexpected downloadable header: '+filename);
  // Limits exclude adjacent gameplay fields. The mall has a single reference
  // record, so its three labels use the verified text spans in that record.
  const spans={
   dlitem:[['name',2,0x2a]],
   dlshop:[['keeper',0x1c,0x32],['name',0x32,0x64],['recommendation',0x454,0x492],['display-item',0x492,0x4d0]],
   dlmall:[['name',2,12],['hours',0x34,0x62],['keeper',0x68,0x7e]]
  }[kind];
  for(const [label,start,end] of spans){
   const old=bytes.subarray(start,stringEnd(bytes,start,end));
   const id='term.dlc.'+kind.slice(2)+'.'+archiveNumber+'.'+label;
   const translated=field(id,'term.dlc.'+kind.slice(2)+'.'+label,old,(end-start)/2-1);
   if(kind==='dlshop' && label==='display-item' && merchandiseLinks[archiveNumber]){
    const [item,position]=merchandiseLinks[archiveNumber];
    if(bytes.readUInt16LE(position)!==item)throw Error('Unexpected featured item: '+filename);
    entries[entries.length-1].termIds=['term.dlc.item.'+item+'.name'];
   }
   if(!old.equals(translated)){
    // Only overwrite the old string and the space actually needed to grow it.
    const used=Math.max(old.length,translated.length)+2;
    if(bytes.subarray(start+old.length+2,start+used).some(x=>x!==0))throw Error('Occupied downloadable field: '+id);
    edited.fill(0,start,start+used);
    translated.copy(edited,start);
   }
  }
  archive.update(member,bytes,edited);
  archive.finish();
 }
}
const mapping=JSON.parse(fs.readFileSync(process.env.TONGARI_CODE_MAP || new URL('../private/code-text.json',import.meta.url)));
const code=fs.readFileSync(path.join(root,'exefs/code.bin'));
const codeRow=inventory.changes.find(r=>r.path==='exefs/code.bin'),profile=['base','en','it'].find(k=>codeRow[k].sha256===sha(code));
if(!profile)throw Error('Executable profile mismatch');
const labels={};
const extendedCodeAssigned = !assigned || mapping.targets.some(t=>t.legacyAddress && assigned.some(e=>e.id===t.id));
for(const target of mapping.targets){
 if(target.legacyAddress && !extendedCodeAssigned)continue;
 const start=profile==='en'?target.source:profile==='it'?target.italian:target.baseOffset;
 const end=profile==='it'?start+target.itBytes:stringEnd(code,start,code.length);
 const original=code.subarray(start,end);
 const raw=field(target.id,'code.ui',original,Math.max(target.itBytes,original.length,2)/2,target.itBytes===0,target.placeholder);
 if(values)labels[target.id]=raw.toString('utf16le');
}
if(mode==='compile')fs.writeFileSync(path.join(out,'code-text.json'),JSON.stringify(labels),{flag:'wx'});
if(mode==='export')fs.writeFileSync(out,JSON.stringify({entries,rows}),{flag:'wx'});
else if(mode==='compile'){
 const declared=JSON.parse(fs.readFileSync(path.join(folder,'../catalog.json'))).entries.filter(e=>e.surface.startsWith('table.')||(e.surface.startsWith('term.')||e.surface==='code.ui'));
 if(JSON.stringify(declared)!==JSON.stringify(entries))throw Error('Fixed-field catalog differs from source');
}else throw Error('Use export <extract> <private.json> or compile <extract> <overlay> <pack>.');
