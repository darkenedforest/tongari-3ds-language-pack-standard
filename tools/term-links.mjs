import fs from 'node:fs';
import path from 'node:path';
import {loadArchive} from './message-pack.mjs';

const [root,fieldsDir,dest]=process.argv.slice(2);
const languages=['base','en','it'];
const tidy=s=>s.normalize('NFC').replaceAll('▼',' ').replace(/<X\d+>/g,' ').toLowerCase().replace(/\s+/gu,' ').trim();
function matcher(entries,language){
 const nodes=[{edges:new Map(),fail:0,out:[]}],names=new Map();
 for(const [id,term] of entries){
  if(!id.startsWith('term.')|| (id.startsWith('term.npc.')&&!/\.(name|catchphrase)$/.test(id)) || typeof term!=='string'||term.includes('<X'))continue;
  const key=tidy(term);
  if(key.length<(language==='base'?2:3)||!/[\p{L}]/u.test(key)||key.length>90)continue;
  names.set(key,names.has(key)?null:id);
 }
 for(const [word,id] of names){
  if(!id)continue;let n=0;
  for(const ch of word){if(!nodes[n].edges.has(ch)){nodes[n].edges.set(ch,nodes.length);nodes.push({edges:new Map(),fail:0,out:[]});}n=nodes[n].edges.get(ch);}
  nodes[n].out.push([word,id]);
 }
 const queue=[...nodes[0].edges.values()];
 for(let i=0;i<queue.length;i++)for(const [ch,v] of nodes[queue[i]].edges){
  queue.push(v);let f=nodes[queue[i]].fail;
  while(f&&!nodes[f].edges.has(ch))f=nodes[f].fail;
  nodes[v].fail=nodes[f].edges.get(ch)??0;nodes[v].out.push(...nodes[nodes[v].fail].out);
 }
 return text=>{
  const s=tidy(text),hits=new Set();let pos=0,n=0;
  for(const ch of s){pos+=ch.length;while(n&&!nodes[n].edges.has(ch))n=nodes[n].fail;n=nodes[n].edges.get(ch)??0;
   for(const [word,id] of nodes[n].out){
    if(language!=='base'&&(/[\p{L}\p{N}]/u.test(s[pos-word.length-1]??'')||/[\p{L}\p{N}]/u.test(s[pos]??'')))continue;
    hits.add(id);
   }
  }return hits;
 };
}
const docs=languages.map(l=>JSON.parse(fs.readFileSync(path.join(fieldsDir,l+'.json'))));
const dictionaries=docs.map(doc=>new Map(doc.rows.map(row=>row.trimEnd().split('\t'))));
const find=dictionaries.map((d,i)=>matcher(d,languages[i]));
const models=languages.map(l=>loadArchive(path.join(root,l,'romfs/message/message.tarc')));
const links={},suggestions=[],used=new Set();
for(const [id,e] of models[0].entries){
 const values=[e,models[1].entries.get(id),models[2].entries.get(id)];if(values.some(x=>!x))continue;
 const hits=values.map((v,i)=>find[i](v.value));
 for(const term of hits[1]){
  if(!hits[2].has(term)||!hits[0].has(term))continue;
  // All three releases name the same unambiguous canonical record. Enforce
  // proper NPC names; item/spell nouns also need semantic context review.
  const names=dictionaries.map(d=>tidy(d.get(term)??''));
  const isolated=[1,2].every(i=>values[i].value.split(/<X\d+>/u).some(fragment=>tidy(fragment)===names[i]));
  const phrase=[1,2].every(i=>names[i].includes(' ') && names[i].length>=8);
  if((term.startsWith('term.npc.')&&term.endsWith('.name'))||isolated||phrase){
    (links[id]??=[]).push(term);used.add(term);
  }else suggestions.push([id,term]);
 }
}
for(const ids of Object.values(links))ids.sort();
fs.writeFileSync(dest,JSON.stringify({basis:'Unique literal and same logical slot in Japanese, English 1.5 and Italian 1.9',links,suggestions})+'\n',{flag:'wx'});
console.log(JSON.stringify({messages:Object.keys(links).length,links:Object.values(links).flat().length,distinctTerms:used.size,reviewPairs:suggestions.length}));
