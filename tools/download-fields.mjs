// The displayed English name and a merchandise ID in the same shop agree.
const merchandiseLinks = { '01':[7303,149], '03':[8004,124], '09':[8013,124],
                           '11':[8008,124], '13':[8001,124] };

export function downloadFields(kind,archiveNumber,member,bytes){
 const filename=kind+'_'+archiveNumber+'.tarc';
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
  return spans.map(([label,start,end])=>{
   let stop=start;
   while(stop+2<=end && bytes.readUInt16LE(stop)!==0)stop+=2;
   if(stop+2>end)throw Error('Unterminated downloadable label: '+filename);
   const id='term.dlc.'+kind.slice(2)+'.'+archiveNumber+'.'+label;
   let merchandise=null;
   if(kind==='dlshop' && label==='display-item' && merchandiseLinks[archiveNumber]){
    const [item,position]=merchandiseLinks[archiveNumber];
    if(bytes.readUInt16LE(position)!==item)throw Error('Unexpected featured item: '+filename);
    merchandise='term.dlc.item.'+item+'.name';
   }
   return {label,start,end,id,merchandise,original:bytes.subarray(start,stop)};
  });
}

export function writeDownloadField(edited,spec,translated){
 const {id,start,end,original}=spec;
 if(!translated.length || translated.length%2 || translated.length+2>end-start)throw Error('Downloadable label length: '+id);
 if(original.equals(translated))return;
 const used=Math.max(original.length,translated.length)+2;
 if(edited.subarray(start+original.length+2,start+used).some(x=>x!==0))throw Error('Occupied downloadable field: '+id);
 edited.fill(0,start,start+used);translated.copy(edited,start);
}
