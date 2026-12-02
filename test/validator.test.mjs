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
