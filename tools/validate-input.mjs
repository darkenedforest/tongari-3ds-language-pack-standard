import fs from 'node:fs';
import path from 'node:path';
const ref=JSON.parse(fs.readFileSync(new URL('../docs/input-reference.json',import.meta.url)));
const fallback=JSON.parse(fs.readFileSync(new URL('./fallback-glyphs.json',import.meta.url)));
const blank=new Set([...ref.blankDonorCodepoints,...Object.values(ref.fonts).flatMap(f=>f.blankCodepoints)]);
const scalar=s=>typeof s==='string'&&[...s].every(ch=>ch.length===1&&!/[\p{C}\p{M}]/u.test(ch))&&s===s.normalize('NFC');
const covers=(ranges,cp)=>ranges.some(([first,last])=>first<=cp&&cp<=last);
export function validateInput(pack,manifest,read,dir,png,errors,values){
 const input=JSON.parse(read(path.join(pack,'input.json')).toString('utf8'));
 const {keyboard,glyphs,alphabet,displayOnly}=input;
 if(input.schema!==1||Object.keys(input).some(k=>!['schema','keyboard','glyphs','alphabet','displayOnly'].includes(k))||
    !scalar(alphabet)||!alphabet.length||!scalar(displayOnly)||!glyphs||typeof glyphs!=='object'||Array.isArray(glyphs))throw Error('Invalid input.json');
 if(!keyboard||!['inherit','custom'].includes(keyboard.mode))throw Error('Choose inherit or custom ABC keyboard');
 const custom=keyboard.mode==='custom',layout=custom?keyboard:ref.keyboard;
 if(Object.keys(keyboard).some(k=>!(custom?['mode','upper','lower']:['mode']).includes(k)))throw Error('Unknown keyboard field');
 for(const name of ['upper','lower'])if(!Array.isArray(layout[name])||layout[name].length!==5||layout[name].some(row=>!scalar(row)||row.length!==10))throw Error(name+' keyboard requires five rows of ten printable BMP characters');
 const keys=new Set([...layout.upper.join(''),...layout.lower.join('')]);
 for(const c of alphabet)if(!keys.has(c)&&!(keyboard.mode==='inherit'&&(ref.otherInput??'').includes(c)))errors.push('No input key for '+c);
 const required=new Set(alphabet+displayOnly+layout.upper.join('')+layout.lower.join('')+manifest.displayName+Object.values(manifest.menuText).join(''));
 const seen=new Set();
 for(const text of values.values())for(const ch of text)if(ch.charCodeAt(0)>31)seen.add(ch);
 for(const ch of seen)if(!covers(ref.englishSeed,ch.codePointAt(0))||blank.has(ch.codePointAt(0)))required.add(ch);
 const names=new Set();
 for(const [id,metrics] of Object.entries(glyphs)){
  if(!/^U[0-9A-F]{4}$/.test(id)||!scalar(String.fromCharCode(parseInt(id.slice(1),16)))||!metrics||Object.keys(metrics).sort().join()!=='advance,left,width'||
     !Object.values(metrics).every(Number.isInteger)||metrics.left<0||metrics.width<1||metrics.left+metrics.width>ref.donorCell[0]||metrics.advance<1||metrics.advance>ref.donorCell[0]+1)throw Error('Invalid custom glyph '+id);
  const name=id+'.png';names.add(name);
  const mask=read(path.join(pack,'glyphs',name));const [w,h]=png(mask);
  if(mask[25]!==6)errors.push('Glyph mask must be an RGBA PNG: '+id);if(w!==ref.donorCell[0]||h!==ref.donorCell[1])errors.push('Wrong glyph mask dimensions: '+id);
  required.add(String.fromCharCode(parseInt(id.slice(1),16)));
 }
 if(names.size||fs.existsSync(path.join(pack,'glyphs'))){
  const actual=dir(path.join(pack,'glyphs'));if(actual.length!==names.size||actual.some(n=>!names.has(n)))throw Error('Undeclared or missing glyph PNG');
 }
 let count=0;
 for(const char of required){
  const cp=char.charCodeAt(0);
  if(char.length!==1)throw Error('Unsupported multi-unit menu glyph: '+char);
  if(Object.values(ref.fonts).every(f=>covers(f.codepoints,cp)&&!f.blankCodepoints.includes(cp)))continue;
  ++count;
  const key='U'+cp.toString(16).toUpperCase().padStart(4,'0');
  if((!covers(ref.donorCodepoints,cp)||ref.blankDonorCodepoints.includes(cp))&&!fallback[key]&&!names.has(key+'.png'))errors.push('Provide a glyph mask for U+'+cp.toString(16).toUpperCase()+' ('+char+')');
 }
 return {mode:keyboard.mode,required:[...required].sort().join(''),charactersRequiringFontChanges:count};
}
