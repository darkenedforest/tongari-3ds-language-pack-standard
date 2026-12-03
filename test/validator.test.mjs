import {createHash} from 'node:crypto';
import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,cpSync,readFileSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {validate} from '../validate.mjs';
const example=fileURLToPath(new URL('../examples/valid',import.meta.url));
const cat=fileURLToPath(new URL('../examples/catalog.synthetic.json',import.meta.url));
function run(t,change){
 const p=mkdtempSync(join(tmpdir(),'tongari-pack-'));
 t.after(()=>rmSync(p,{recursive:true,force:true}));
 cpSync(example,p,{recursive:true});
 change?.(p);return validate(p,cat).errors;
}
function edit(p,file,fn){const n=join(p,file);writeFileSync(n,fn(readFileSync(n,'utf8')));}
test('accepts a complete sample',t=>assert.deepEqual(run(t),[]));
test('catches missing canonical spell in dialogue',t=>assert.match(run(t,p=>edit(p,'strings.tsv',s=>s.replace('<c4>Voile de lune','<c4>Feu'))).join(),/Canonical term missing/));
test('accepts an explicit locale variant',t=>assert.deepEqual(run(t,p=>{
 edit(p,'strings.tsv',s=>s.replace('<c4>Voile de lune','<c4>Voiles de lune'));
 edit(p,'manifest.json',s=>JSON.stringify({...JSON.parse(s),termForms:{'term.spell.demo':['Voiles de lune']}}));
}),[]));
test('catches deleted placeholder',t=>assert.match(run(t,p=>edit(p,'strings.tsv',s=>s.replace('<X1>',''))).join(),/Control tokens differ/));
test('catches swapped color tag boundaries',t=>assert.match(run(t,p=>edit(p,'strings.tsv',s=>s.replace('<c4>Voile de lune</c>','</c>Voile de lune<c4>'))).join(),/Color nesting/));
test('rejects missing required title',t=>assert.match(run(t,p=>edit(p,'strings.tsv',s=>s.replace(/^term.*\n/m,''))).join(),/Missing required target/));
test('rejects wrong catalog hash',t=>assert.match(run(t,p=>edit(p,'manifest.json',s=>JSON.stringify({...JSON.parse(s),catalogSha256:'0'.repeat(64)}))).join(),/SHA-256 mismatch/));
test('rejects binary payloads',t=>assert.match(run(t,p=>writeFileSync(join(p,'code.bin'),'no')).join(),/Unexpected/));
test('rejects unknown escapes',t=>assert.match(run(t,p=>edit(p,'strings.tsv',s=>s.replace('essaie','essaie\\q'))).join(),/Malformed TSV row/));
test('allows explicit line breaks',t=>assert.deepEqual(run(t,p=>edit(p,'strings.tsv',s=>s.replace('essaie','essaie\\n'))),[]));
test('rejects duplicate keys',t=>assert.match(run(t,p=>edit(p,'strings.tsv',s=>s+'term.spell.demo\tAutre\n')).join(),/Duplicate/));
function productionFixture(t,modify){
 const tmp=mkdtempSync(join(tmpdir(),'tongari-catalog-'));
 t.after(()=>rmSync(tmp,{recursive:true,force:true}));
 const folder=join(tmp,'pack');cpSync(example,folder,{recursive:true});
 const schema=JSON.parse(readFileSync(cat,'utf8'));
 const target={id:'msg.test',surface:'native.msg',kind:'text',required:true,controls:['<X1>','<X2>'],orderedControls:true,reviewTermIds:['term.spell.demo']};
 schema.entries.push(target,{id:'term.npc.test.pronoun',surface:'term.npc.pronoun',kind:'text',required:true,controls:[],allowEmpty:true});
 const bytes=JSON.stringify(schema),c=join(tmp,'catalog.json');writeFileSync(c,bytes);
 edit(folder,'manifest.json',s=>JSON.stringify({...JSON.parse(s),catalogSha256:createHash('sha256').update(bytes).digest('hex')}));
 edit(folder,'strings.tsv',s=>s+'msg.test\t<X1>Voile de lune<X2>\nterm.npc.test.pronoun\t\n');
 modify?.(folder);
 return validate(folder,c);
}
test('blank approved fields and preserved native control order pass',t=>{
 const r=productionFixture(t);assert.deepEqual(r.errors,[]);assert.equal(r.pendingTerminology,1);
});
test('an omitted review row stays pending',t=>{
 const r=productionFixture(t,p=>writeFileSync(join(p,'terminology.tsv'),'record\tterm\tdecision\tnote\n'));assert.equal(r.pendingTerminology,1);
});
test('an explicit canonical reference resolves its review row',t=>{
 const r=productionFixture(t,p=>writeFileSync(join(p,'terminology.tsv'),'record\tterm\tdecision\tnote\nmsg.test\tterm.spell.demo\treference\t\n'));assert.deepEqual(r.errors,[]);assert.equal(r.pendingTerminology,0);
});
test('native controls cannot change order',t=>{
 const r=productionFixture(t,p=>edit(p,'strings.tsv',s=>s.replace('<X1>Voile de lune<X2>','<X2>Voile de lune<X1>')));assert.match(r.errors.join(),/Control tokens differ/);
});
function inputFixture(t,change){
 return run(t,p=>{
  edit(p,'manifest.json',s=>JSON.stringify({...JSON.parse(s),schema:2,
    menuText:{language:'Langue',more:'Suite',saved:'Enregistré',saveError:'Erreur',reginald:'Magie',expandedReginald:'Menu étendu'}}));
  writeFileSync(join(p,'input.json'),JSON.stringify({schema:1,alphabet:'Aa',displayOnly:'',keyboard:{mode:'inherit'},glyphs:{}}));
  change?.(p);
 });
}
test('schema 2 accepts explicit inherited input and translated menu labels',t=>assert.deepEqual(inputFixture(t),[]));
test('schema 2 requires all title and Reginald labels',t=>assert.match(inputFixture(t,p=>edit(p,'manifest.json',s=>{const m=JSON.parse(s);delete m.menuText.expandedReginald;return JSON.stringify(m);})).join(),/menuText/));
test('drawing a Cyrillic glyph alone does not provide a typing key',t=>assert.match(inputFixture(t,p=>edit(p,'input.json',s=>JSON.stringify({...JSON.parse(s),alphabet:'Ж'}))).join(),/No input key for Ж/));
test('custom keyboard validates exactly five rows and ten BMP keys',t=>assert.match(inputFixture(t,p=>edit(p,'input.json',s=>JSON.stringify({...JSON.parse(s),keyboard:{mode:'custom',upper:['ABC'],lower:['abc']}}))).join(),/five rows/));
test('an unassigned private-use key is rejected',t=>assert.match(inputFixture(t,p=>edit(p,'input.json',s=>JSON.stringify({...JSON.parse(s),alphabet:'\uE100'}))).join(),/Invalid input/));
test('mapped donor cells with no ink require a mask, and inherited dash fallbacks work',t=>{
 const errors=inputFixture(t,p=>edit(p,'input.json',s=>JSON.stringify({...JSON.parse(s),displayOnly:'«€–—·'})));
 assert.ok(errors.some(e=>e.includes('U+AB')));
 assert.ok(errors.some(e=>e.includes('U+20AC')));
 assert.ok(!errors.some(e=>/U\+(2013|2014|B7)\b/.test(e)));
});

test('checks the optional native bag clock format', t => {
 for(const clockFormat of ['12h','24h','25h']){
  const errors=run(t,p=>edit(p,'manifest.json',s=>JSON.stringify({...JSON.parse(s),clockFormat})));
  if(clockFormat==='25h')assert.ok(errors.some(message=>message.includes('clockFormat')));
  else assert.deepEqual(errors,[]);
 }
});
