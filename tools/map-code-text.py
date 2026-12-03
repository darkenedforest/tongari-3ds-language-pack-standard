"""Map the tagged maintainer string list onto the two pinned released executables."""
import argparse, collections, hashlib, json, struct
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
def utf16(b,p):
    end=p
    while end+2<=len(b) and b[end:end+2]!=b'\0\0':end+=2
    return b[p:end]
def extend_mapping(mapping):
    additions = json.loads((Path(__file__).resolve().parents[1]/'docs/code-text-additions.json').read_bytes())
    known = {r['id'] for r in mapping['targets']}
    if all(r['id'] in known for r in additions):
        return mapping
    resolved = {r['legacyAddress'] for r in additions}
    if not resolved.issubset(mapping['unresolvedBaseAddresses']) or any(r['id'] in known for r in additions):
        raise ValueError('Unexpected legacy executable map')
    claimed = {pos for row in mapping['targets'] for pos,_ in row['refs']+row['adr']}
    for row in additions:
        for pos,_ in row['refs']+row['adr']:
            if pos in claimed:raise ValueError('Overlapping executable label site')
            claimed.add(pos)
    mapping['targets'].extend(additions)
    mapping['unresolvedBaseAddresses'] = [p for p in mapping['unresolvedBaseAddresses'] if p not in resolved]
    mapping['otherLegacyTargets'] = len(mapping['unresolvedBaseAddresses'])
    return mapping

def record_literal_copies(mapping, local):
    # These inline copies and their separately referenced labels can differ by
    # release. Keep the released English name fallback distinct from "Empty".
    cases = [(0x54b180,0x343d1c), (0x54b18c,0x343d14)]
    targets = {t['baseOffset']:t for t in mapping['targets']}
    images = {l:(local/l/'exefs/code.bin').read_bytes() for l in ('base','en','it')}
    copies = []
    for address, canonical in cases:
        offset=address-0x100000
        target=targets[canonical-0x100000]
        jp=utf16(images['base'],offset)
        en=utf16(images['en'],offset)
        it=utf16(images['it'],offset+0x1000)
        if (jp!=utf16(images['base'],target['baseOffset']) or en!=jp
                or sha(it)!=target['itHash'] or len(it)!=target['itBytes']):
            raise ValueError('Unexpected bytes in legacy literal copy '+hex(address))
        copies.append({'legacyAddress':hex(address),'targetId':target['id'],
                       'offsets':{'base':offset,'en':offset,'it':offset+0x1000},
                       'sourceHashes':{'base':sha(jp),'en':sha(en),'it':sha(it)}})
    mapping['referenceCopies']=copies
    return mapping

def mapping(local,tsv):
    raw=tsv.read_bytes()
    if sha(raw)!='44106943892e9635b04a61e274293e17781b7ba6849d1f1852884799be4f37ef':raise ValueError('Wrong upstream code catalog')
    rows=[line.split('\t') for line in raw.decode().splitlines() if line.startswith('0x')]
    base,en,it=[(local/l/'exefs/code.bin').read_bytes() for l in ['base','en','it']]
    vas={int(r[0],16) for r in rows};pointers=collections.defaultdict(list);adrs=collections.defaultdict(list)
    for i,(w,) in enumerate(struct.iter_unpack('<I',base)):
        off=4*i
        if w in vas:pointers[w].append(off)
        op=w&0x0fff0000
        if off>=0x44ac88 or op not in (0x028f0000,0x024f0000):continue
        imm=w&255;rotate=((w>>8)&15)*2
        if rotate:imm=((imm>>rotate)|(imm<<(32-rotate)))&0xffffffff
        dest=0x100000+off+8+(imm if op==0x028f0000 else -imm)
        if dest in vas and base[off:off+4]==en[off:off+4] and ((w>>12)&15)<13:adrs[dest].append([off,w])
    result=[];unresolved=[];claimed=set()
    for row in rows:
        va=int(row[0],16);slot=va-0x100000
        jp=row[1].encode('utf-16le');word=struct.unpack_from('<I',en,slot)[0]
        if not base.startswith(jp+b'\0\0',slot):raise ValueError('Wrong clean literal')
        want=(row+[''])[2].encode('utf-16le')
        match=it.find(want+b'\0\0') if want else 0
        refs=[];sites=[];source=slot
        if 0x611f58<=word<0x614000 and word%2==0:
            refs=[[slot,word]];source=word-0x100000
        elif en.startswith(jp+b'\0\0',slot):
            for p in pointers[va]:
                enVA=struct.unpack_from('<I',en,p)[0]
                if enVA==va or 0x611f58<=enVA<0x614000 and enVA%2==0:refs.append([p,enVA])
            sites=adrs[va]
            if refs:source=refs[0][1]-0x100000
        text=utf16(en,source)
        if match<0 or not(refs or sites) or not text or len(text)>600 or any(utf16(en,p-0x100000)!=text or k in claimed for k,p in refs) or (sites and text!=jp):
            unresolved.append(row[0]);continue
        claimed.update(k for k,_ in refs)
        result.append(dict(id='code.ui.'+sha(jp+slot.to_bytes(4,'little'))[:16],refs=refs,adr=sites,baseOffset=slot,source=source,italian=match,enHash=sha(text),itHash=sha(want),itBytes=len(want)))
    return record_literal_copies(extend_mapping({'sourceCommit':'b6187bc5ede2a368a6de0d75f51cc5da47b71cf2','targets':result,'otherLegacyTargets':len(unresolved),'unresolvedBaseAddresses':unresolved}),local)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('extracts',type=Path);p.add_argument('tsv',type=Path);args=p.parse_args()
    print(json.dumps(mapping(args.extracts,args.tsv),indent=2))
