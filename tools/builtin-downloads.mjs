import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {readTarc} from './tarc.mjs';
import {lz11} from './text-slot-audit.mjs';
import {rebuildTarc} from './message-pack.mjs';
import {downloadFields,writeDownloadField} from './download-fields.mjs';

const [extracts,locale,output,characters]=process.argv.slice(2);
const indexOnly=output==='--labels';
if(!['it','ja'].includes(locale))throw Error('Expected Italian or Japanese');
const itemNames=new Map(),shops=new Map();
function rows(file){
 return fs.readFileSync(new URL('../docs/'+file,import.meta.url),'utf8')
          .trimEnd().split(/\r?\n/).slice(1).map(r=>r.split('\t'));
}
function members(file,kind){
 const raw=fs.readFileSync(file),entries=[...readTarc(raw).values()];
 const records=entries.filter(m=>m.name?.startsWith(kind+'_') && m.name.endsWith('.bin'));
 if(records.length!==1)throw Error('Unexpected downloadable record in '+file);
 const member=records[0],data=raw.subarray(member.start,member.start+member.size);
 return {raw,entries,member,body:member.encoding?lz11(data,member.decodedSize):data};
}
const nativeCopies=[];
for(const [id,ja,it] of rows('download-items.tsv')){
 let text=locale==='ja'?ja:it;
 if(text==='@cartridge'){
  const {body,member}=members(path.join(extracts,'base/romfs/pre_download','dlitem_'+id+'.tarc'),'dlitem');
  const [title]=downloadFields('dlitem',id,member.name,body);
  text=title.original.toString('utf16le');nativeCopies.push(id+'\t'+text);
 }
 if(!text || text.length>19 || itemNames.has(id))throw Error('Invalid built-in item '+id);
 itemNames.set(id,text);
}
if(itemNames.size!==147 || (locale==='ja' && nativeCopies.length!==23))throw Error('Incomplete downloadable item registry');
if(locale==='ja' && createHash('sha256').update(nativeCopies.join('\n')).digest('hex')!=='4799087269fa3ee226b7950649302472590dff53f9c8f255b08bd04785e127af')
 throw Error('Cartridge download names differ from the pinned Japanese reference');
for(const [id,...fields] of rows('download-shops.tsv')){
 if(fields.length!==6 || shops.has(id))throw Error('Malformed shop '+id);
 const [name,recommendation,detail]=locale==='ja'?fields.slice(0,3):fields.slice(3);
 const linked=/^@(\d+)$/.exec(detail);
 if(linked && !itemNames.has(linked[1]))throw Error('Unknown featured item '+detail);
 shops.set(id,{name,recommendation,'display-item':linked?itemNames.get(linked[1])+(locale==='ja'?'！':'!'):detail});
}
if(shops.size!==24)throw Error('Incomplete downloadable shop registry');
const keeper=locale==='ja'?'てんいん':'Negoziante';
const mall=locale==='ja'?{name:'イオン',hours:'通常営業',keeper}:{name:'AEON',hours:'Orario normale',keeper};
const inventory=JSON.parse(fs.readFileSync(new URL('../docs/inventory.json',import.meta.url)));
const locked=new Map(inventory.changes.map(r=>[r.path,r.en?.sha256]));
const source=path.join(extracts,'en/romfs/content');
if(!indexOnly)fs.mkdirSync(output);
const table=['id\ttext'];
let records=0,fields=0;
const alphabet=new Set();
for(const filename of fs.readdirSync(source).sort()){
 const match=/^(dlitem|dlshop|dlmall)_(\d+)\.tarc$/.exec(filename);
 if(!match)continue;
 const [,kind,id]=match;
 const {raw,entries,member,body}=members(path.join(source,filename),kind),edited=Buffer.from(body);
 if(createHash('sha256').update(raw).digest('hex')!==locked.get('romfs/content/'+filename))throw Error('Wrong release asset '+filename);
 const labels=kind==='dlitem'?{name:itemNames.get(id)}:kind==='dlshop'?{...shops.get(id),keeper}:mall;
 for(const field of downloadFields(kind,id,member.name,body)){
  const value=labels[field.label];
  if(!value || value!==value.normalize('NFC') || /[\0-\x1f]/u.test(value))throw Error('Invalid built-in label '+field.id);
  for(const c of value)alphabet.add(c);
  table.push(field.id+'\t'+value);
  writeDownloadField(edited,field,Buffer.from(value,'utf16le'));fields++;
 }
 if(!indexOnly)fs.writeFileSync(path.join(output,filename),rebuildTarc(raw,entries,new Map([[member.name,edited]])),{flag:'wx'});
 records++;
}
if(records!==172 || fields!==246)throw Error('Incomplete built-in download fields');

if(indexOnly)fs.writeFileSync(characters,table.join('\n')+'\n',{flag:'wx'});
else if(characters)fs.writeFileSync(characters,[...alphabet].sort().join(''),{flag:'wx'});
