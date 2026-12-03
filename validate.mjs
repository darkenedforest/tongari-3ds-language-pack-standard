import {validateInput} from './tools/validate-input.mjs';
import {readFileSync,readdirSync,lstatSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
const GAME='00040000000B4A00', ID=/^[a-z][a-z0-9._-]{0,119}$/u;
const token=/<\/?[^<>\r\n]+>|\[\$[^\]\r\n]+\]/gu;
const supported=/^(?:<P>|<X[0-9]+>|<c[0-9]+>|<\/c>|\[\$[0-9]+\])$/u;
const str=x=>typeof x==='string'&&x.trim().length>0;
const nat=x=>Number.isInteger(x)&&x>0;
const obj=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const keys=(o,req,opt=[])=>obj(o)&&req.every(k=>Object.hasOwn(o,k))&&Object.keys(o).every(k=>req.includes(k)||opt.includes(k));
function file(p,max=16*1024*1024){
 const s=lstatSync(p); if(!s.isFile()||s.isSymbolicLink()||s.size>max) throw Error('Expected a bounded ordinary file: '+p); return readFileSync(p);
}
function utf8(b){if(b.subarray(0,3).equals(Buffer.from([239,187,191]))) throw Error('UTF-8 BOM');return new TextDecoder('utf-8',{fatal:true}).decode(b);}
function dir(p){const s=lstatSync(p);if(!s.isDirectory()||s.isSymbolicLink()) throw Error('Expected an ordinary directory: '+p); return readdirSync(p);}
const crcTable=Uint32Array.from({length:256},(_,i)=>{
 for(let j=0;j<8;j++) i=(i>>>1)^((i&1)?0xedb88320:0);return i>>>0;
});
function png(b){
 if(b.length<45||b.subarray(0,8).toString('hex')!=='89504e470d0a1a0a'||b.readUInt32BE(8)!==13||b.toString('ascii',12,16)!=='IHDR') throw Error('invalid PNG header');
 let off=8, data=false;
 while(off+12<=b.length){
  const n=b.readUInt32BE(off),type=b.toString('ascii',off+4,off+8);
  if(off+12+n>b.length) throw Error('truncated PNG');
  let crc=0xffffffff; for(let i=off+4;i<off+8+n;i++) crc=(crc>>>8)^crcTable[(crc^b[i])&255];
  if(((crc^0xffffffff)>>>0)!==b.readUInt32BE(off+8+n)) throw Error('invalid PNG checksum');
  if(type==='IDAT') data=true;
  off+=12+n;
  if(type==='IEND'&&n===0&&data&&off===b.length) return [b.readUInt32BE(16),b.readUInt32BE(20)];
 }
 throw Error('invalid PNG chunks');
}
export function validate(pack,cat){
 const errors=[], defs=new Map(), values=new Map(), images=new Set();let c,m,names,catalogHash,pendingTerms=0,typography;
 try {
  const bytes=file(cat,32*1024*1024);catalogHash=createHash('sha256').update(bytes).digest('hex');c=JSON.parse(utf8(bytes));
  if(!keys(c,['schema','game','profile','entries'])||c.schema!==1||c.game!==GAME||!str(c.profile)||!Array.isArray(c.entries)||!c.entries.length) throw Error('invalid header');
  for(const e of c.entries){
   const core=['id','kind','surface','required'];
   if(!obj(e)||!str(e.id)||!ID.test(e.id)||!str(e.surface)||typeof e.required!=='boolean'||defs.has(e.id)) throw Error('invalid/duplicate target: '+e?.id);
   if(e.kind==='text'){
    if(!keys(e,[...core,'controls'],['termIds','reviewTermIds','maxLines','maxCodePoints','orderedControls','allowEmpty'])||!Array.isArray(e.controls)||!e.controls.every(x=>str(x)&&supported.test(x))||
       ('allowEmpty' in e&&(typeof e.allowEmpty!=='boolean'||(e.allowEmpty&&e.controls.length>0)))||('orderedControls' in e&&typeof e.orderedControls!=='boolean')||('maxLines' in e&&!nat(e.maxLines))||('maxCodePoints' in e&&!nat(e.maxCodePoints))||
       (['termIds','reviewTermIds'].some(k=>k in e&&(!Array.isArray(e[k])||!e[k].every(x=>str(x)&&ID.test(x))||new Set(e[k]).size!==e[k].length)))) throw Error('invalid text target: '+e.id);
   }else if(e.kind!=='image'||!keys(e,[...core,'width','height'])||!nat(e.width)||!nat(e.height)) throw Error('invalid image target: '+e.id);
   defs.set(e.id,e);
  }
  for(const e of defs.values()) for(const id of [...(e.termIds??[]),...(e.reviewTermIds??[])]){
   const d=defs.get(id);if(id===e.id||d?.kind!=='text'||!d.required||!d.surface.startsWith('term.')||d.controls.length) throw Error('invalid term reference: '+e.id+' / '+id);
  }
 }catch(e){return {errors:['Catalog: '+e.message]};}
 try{
  names=dir(pack);for(const n of names) if(!['manifest.json','strings.tsv','art','terminology.tsv','input.json','glyphs'].includes(n)) errors.push('Unexpected pack entry: '+n);
  m=JSON.parse(utf8(file(join(pack,'manifest.json'),262144)));
  if(!keys(m,['schema','game','locale','displayName','catalogSha256','credits','rightsNotes'],['termForms','menuText','clockFormat'])||![1,2].includes(m.schema)||m.game!==GAME||
     !str(m.locale)||Intl.getCanonicalLocales(m.locale)[0]!==m.locale||!str(m.displayName)||!str(m.rightsNotes)||!Array.isArray(m.credits)||!m.credits.length||!m.credits.every(str)) throw Error('invalid manifest');
  if('clockFormat' in m && !['12h','24h'].includes(m.clockFormat))throw Error('clockFormat must be 12h or 24h');
  if(m.schema===2&&!('menuText' in m))throw Error('menuText is required for a new language pack');
  if(m.schema===1&&(names.includes('input.json')||names.includes('glyphs')))throw Error('Use schema 2 for keyboard and font changes');
  if('menuText' in m && (!keys(m.menuText,m.schema===2?['language','more','saved','saveError','reginald','expandedReginald']:['language','more','saved','saveError'])||!Object.values(m.menuText).every(x=>str(x)&&x===x.normalize('NFC')&&!/[\u0000-\u001f]/u.test(x)))) throw Error('invalid menuText');
  if(m.catalogSha256!==catalogHash) errors.push('Catalog SHA-256 mismatch');
  if(Object.hasOwn(m,'termForms')){
   if(!obj(m.termForms)) throw Error('invalid termForms');
   for(const [id,forms] of Object.entries(m.termForms)){
    const e=defs.get(id);
    if(e?.kind!=='text'||!e.surface.startsWith('term.')||e.controls.length||!Array.isArray(forms)||!forms.length||
       !forms.every(v=>str(v)&&v===v.normalize('NFC')&&!/[\u0000-\u001f]/u.test(v))) throw Error('invalid termForms: '+id);
   }
  }
 }catch(e){return {errors:[...errors,'Manifest: '+e.message]};}
 try{
  const lines=utf8(file(join(pack,'strings.tsv'))).split(/\r?\n/u);
  if(lines.pop()!==''||lines.shift()!=='id\ttext') throw Error('need id<TAB>text header and final newline');
  for(const [i,line] of lines.entries()){
   const parts=line.split('\t'),[id,raw]=parts;
   if(parts.length!==2||(!str(raw)&&!(raw===''&&defs.get(id)?.allowEmpty))||raw!==raw.normalize('NFC')||/[\u0000-\u001f\u007f]/u.test(raw)||/\\/u.test(raw.replace(/\\[\\n]/gu,''))){errors.push('Malformed TSV row '+(i+2));continue;}
   const d=defs.get(id);if(d?.kind!=='text'){errors.push('Unknown text target: '+id);continue;}
   if(values.has(id)){errors.push('Duplicate text target: '+id);continue;}
   const value=raw.replace(/\\(n|\\)/gu,(_,x)=>x==='n'?'\n':'\\');
   values.set(id,value);
   const actual=[...value.matchAll(token)].map(x=>x[0]);
   if(JSON.stringify(d.orderedControls?actual:actual.slice().sort())!==JSON.stringify(d.orderedControls?d.controls:d.controls.slice().sort())) errors.push('Control tokens differ: '+id);
   let depth=0;
   for(const t of actual){if(/^<c[0-9]+>$/u.test(t))depth++;if(t==='</c>'&&--depth<0){errors.push('Color nesting: '+id);break;}}
   if(depth>0)errors.push('Color nesting: '+id);
   if(d.maxLines&&value.split('\n').length>d.maxLines) errors.push('Explicit line limit: '+id);
   if(d.maxCodePoints&&[...value.replace(token,'').replace(/\n/gu,'')].length>d.maxCodePoints) errors.push('Fixed text limit: '+id);
  }
  function termPresent(id,t){
   const fold=s=>s.replace(token,' ').replaceAll('▼',' ').replace(/\s+/gu,' ').trim().toLocaleLowerCase(m.locale);
   const plain=fold(values.get(id)??'');
   return [values.get(t),...(m.termForms?.[t]??[])].some(v=>{
    if(!str(v))return false;
    const term=fold(v);if(!term)return false;
    let at=plain.indexOf(term);
    while(at>=0){
     const latin=/[\p{Script=Latin}\p{Script=Greek}\p{Script=Cyrillic}]/u.test(term);
     if(!latin||(!/[\p{L}\p{N}]/u.test(plain[at-1]??'')&&!/[\p{L}\p{N}]/u.test(plain[at+term.length]??'')))return true;
     at=plain.indexOf(term,at+1);
    }
    return false;
   });
  }
  for(const id of values.keys())for(const t of defs.get(id).termIds??[]){
   if(!termPresent(id,t))errors.push('Canonical term missing: '+id+' / '+t);
  }
  const pending=new Set();
  for(const e of defs.values())for(const t of e.reviewTermIds??[])pending.add(e.id+' / '+t);
  if(names.includes('terminology.tsv')){
   const lines=utf8(file(join(pack,'terminology.tsv'))).split(/\r?\n/u),seen=new Set();
   if(lines.pop()!==''||lines.shift()!=='record\tterm\tdecision\tnote')throw Error('Invalid terminology table');
   for(const line of lines){
    const fields=line.split('\t'),[id,term,decision,note]=fields,k=id+' / '+term;
    if(fields.length!==4||!values.has(id)||!defs.get(term)?.surface.startsWith('term.')||seen.has(k)||!['review','reference','unrelated'].includes(decision)) {errors.push('Invalid terminology decision: '+k);continue;}
    seen.add(k);if(decision==='review')pending.add(k);else pending.delete(k);
    if(decision==='reference'&&!termPresent(id,term))errors.push('Canonical term missing: '+k);
    if(decision==='unrelated'&&(!str(note)||defs.get(id).termIds?.includes(term)))errors.push('Unexplained or conflicting terminology exception: '+k);
   }
  }
  pendingTerms=pending.size;
 }catch(e){errors.push('Strings: '+e.message);}
 try{
  if(names.includes('art'))for(const name of dir(join(pack,'art'))){
   const id=name.endsWith('.png')?name.slice(0,-4):'', d=defs.get(id);
   if(d?.kind!=='image'){errors.push('Unknown art entry: '+name);continue;}
   try{const [w,h]=png(file(join(pack,'art',name)));if(w!==d.width||h!==d.height)throw Error('wrong dimensions '+w+'x'+h);images.add(id);}
   catch(e){errors.push('Art '+id+': '+e.message);}
  }
 }catch(e){errors.push('Art: '+e.message);}
 for(const [id,d] of defs)if(d.required&&!(d.kind==='text'?values:images).has(id))errors.push('Missing required target: '+id);
 if(m.schema===2){
  try{
    typography=validateInput(pack,m,file,dir,png,errors,values);
    const root=values.get('msg.32082.4');
    if(root && root.split(/<X\d+>/u).filter(Boolean)[3]!==m.menuText.reginald)errors.push('Reginald caption differs from msg.32082.4');
  }catch(e){errors.push('Input and fonts: '+e.message);}
 }
 return {locale:m.locale,profile:c.profile,textCount:values.size,artCount:images.size,targetCount:defs.size,pendingTerminology:pendingTerms,...(typography?{typography}:{}),errors};
}
if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url){
 if(process.argv.length!==4){console.error('Usage: node validate.mjs <pack> <catalog>');process.exitCode=2;}
 else {const r=validate(process.argv[2],process.argv[3]);console.log(JSON.stringify(r,null,2));if(r.errors.length)process.exitCode=1;}
}
