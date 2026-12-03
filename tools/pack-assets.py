"""Export and compile reviewed PNG replacements for Game 4 UI textures."""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import unicodedata
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from urllib.request import urlopen
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
REV='b6187bc5ede2a368a6de0d75f51cc5da47b71cf2'
PINS={'tbaf':'1a9db99edc46f2d11caf0f60b2da8650759729692b7d9ec2a5d100594b4598bc',
      'darc':'ee17ba2ae5f8a39ef54f4626a37d1971c3582405452ffc93508f721d8c5e8aa1',
      'bclim':'377ce034bdbdf39a6aa8abfad51b2a6c1ba9d4beaaf0a1ebe36660942ca40b15','bclyt':'e661e6bca1f8f5b8b3c15105ede69e7eed5864d521cc71fe70ddfcbcb264fed2','cgfx':'5b476e49aef978158b633f31981902ae1c0f9dfe3830230940c0b4a81eb60b2c'}
def codecs(tmp):
    loaded=[]
    for name,digest in PINS.items():
        filename=name+'.py'
        if 'TONGARI_ART_CODECS' in os.environ:
            file=Path(os.environ['TONGARI_ART_CODECS'])/filename
        else:
            file=tmp/filename
            with urlopen(f'https://raw.githubusercontent.com/chokercrave/mahou-no-machi-patch/{REV}/scripts/{filename}',timeout=30) as response:
                file.write_bytes(response.read(256*1024))
        if hashlib.sha256(file.read_bytes()).hexdigest()!=digest:raise ValueError('Art codec hash mismatch: '+name)
        spec=importlib.util.spec_from_file_location(name,file);module=importlib.util.module_from_spec(spec)
        sys.modules[name]=module;spec.loader.exec_module(module);loaded.append(module)
    return loaded

def members(data):
    index=struct.unpack_from('<I',data,20)[0]
    for slot in range(struct.unpack_from('<I',data,8)[0]):
        at=index+32*slot
        ident,name,start,decoded,size,encoding=struct.unpack_from('<6I',data,at)
        if not start and not name:continue
        label=data[name:data.index(0,name)].decode('ascii') if name else f'{slot:03d}.bin'
        yield dict(at=at,id=ident,name=label,start=start,size=size,comp=encoding,data=data[start:start+size])

def replace_members(data,changes,codec):
    items=sorted(members(data),key=lambda m:m['start'])
    result=bytearray(data[:items[0]['start']])
    for m in items:
        result.extend(bytes(-len(result)%16))
        at=m['at'];struct.pack_into('<I',result,at+8,len(result));payload=m['data']
        if at in changes:
            raw=changes[at];payload=codec.lz11_compress(raw) if m['comp'] else raw
            use_lz=bool(m['comp'] and len(payload)<len(raw))
            if not use_lz:payload=raw
            struct.pack_into('<3I',result,at+12,len(raw),len(payload),int(use_lz))
        result.extend(payload)
    struct.pack_into('<I',result,4,len(result))
    return result

def model_levels(body, texture, bpp):
    name, width, height, fmt, offset, size = texture

    def level_size(w, h):
        tiled_w = max(8, 1 << (w - 1).bit_length())
        tiled_h = max(8, 1 << (h - 1).bit_length())
        return tiled_w * tiled_h * bpp // 8

    if min(width, height, size) <= 0 or offset < 0 or offset + size > len(body):
        raise ValueError('Invalid model texture bounds: ' + name)
    if size == level_size(width, height):
        return [texture]

    # Match the image descriptor by its payload, then read its TXOB level count.
    levels = []
    pos = body.find(b'TXOB')
    while pos >= 0:
        obj = pos - 4
        if obj >= 0 and obj + 0x3c <= len(body):
            field = obj + 0x38
            desc = field + struct.unpack_from('<i', body, field)[0]
            if 0 <= desc <= len(body) - 16:
                h, w, total, displacement = struct.unpack_from('<IIIi', body, desc)
                if (w, h, total, desc + 12 + displacement) == (width, height, size, offset):
                    count = struct.unpack_from('<I', body, obj + 0x28)[0]
                    if not 2 <= count <= max(w, h).bit_length():
                        raise ValueError('Invalid mip count: ' + name)
                    cursor = offset
                    for _ in range(count):
                        length = level_size(w, h)
                        levels.append((name, w, h, fmt, cursor, length))
                        cursor += length
                        w, h = max(1, w // 2), max(1, h // 2)
                    if cursor != offset + size:
                        raise ValueError('Mip sizes differ from image descriptor: ' + name)
                    return levels
        pos = body.find(b'TXOB', pos + 4)
    raise ValueError('Missing mip descriptor: ' + name)

def scan(source,tools,pack=None,output=None,preview=None,requested=None,extra_model_ids=None):
    tbaf,darc,bclim,bclyt,cgfx=tools
    entries=[];applied=set();seen=set();layout_rows=[]
    supplied = {p.stem for p in (pack/'art').glob('*.png')} if pack else set()
    translated={}
    use_24h = bool(pack and (pack/"manifest.json").is_file() and json.loads((pack/"manifest.json").read_bytes()).get("clockFormat") == "24h")
    if pack:
        for line in (pack/'strings.tsv').read_text(encoding='utf8').splitlines()[1:]:
            id,value=line.split('\t',1)
            if id.startswith('layout.'):translated[id]=re.sub(r'\\([n\\])',lambda m:'\n' if m[1]=='n' else chr(92),value)

    def scan_model(body, prefix, legacy_member):
        next_model=None
        for tex in cgfx.textures(body):
            levels = model_levels(body, tex, bclim.BPP[tex[3]])
            surface = prefix + '/' + tex[0]
            base_art = None
            for index, level in enumerate(levels):
                _, w, h, fmt, off, size = level
                key = f'{surface}/mip{index}' if index else surface
                id = 'art.' + hashlib.sha256(key.encode()).hexdigest()[:24]
                if id in seen:
                    raise ValueError('Duplicate model texture ' + key)
                seen.add(id)
                if extra_model_ids is not None and (not legacy_member or len(levels) > 1):
                    extra_model_ids.add(id)
                entries.append({'id': id, 'kind': 'image', 'surface': key,
                                'required': False, 'width': w, 'height': h})
                if preview and id == requested:
                    cgfx.decode(body, level).save(preview)
                if id in supplied:
                    with Image.open(pack/'art'/(id+'.png')) as im:
                        if im.size != (w, h):
                            raise ValueError('Model texture dimensions ' + id)
                        art = im.convert('RGBA')
                    applied.add(id)
                elif base_art is not None:
                    art = base_art.resize((w, h), Image.Resampling.BOX)
                else:
                    continue
                if art.tobytes() == cgfx.decode(body, level).convert('RGBA').tobytes():
                    continue
                if index == 0 and len(levels) > 1:
                    base_art = art
                encoded = cgfx.encode(art, body, level)
                if len(encoded) != size:
                    raise ValueError('Changed mip payload size ' + id)
                if next_model is None:
                    next_model = bytearray(body)
                next_model[off:off+size] = encoded
        return next_model

    def scan_chunks(resources):
        from clothing_textures import scan as scan_clothing
        records, edits, used = scan_clothing(resources, cgfx, pack/'art' if pack else None, supplied, requested, preview)
        for entry in records:
            if entry['id'] in seen:
                raise ValueError('Duplicate clothing texture '+entry['surface'])
            seen.add(entry['id'])
        entries.extend(records)
        applied.update(used)
        return edits

    inventory=json.loads((ROOT/'docs/inventory.json').read_text())
    rows={r['path']:r for r in inventory['changes']}
    audit=json.loads((ROOT/'docs/tarc-inventory-verified.json').read_text())
    model_members={r['path']:{x['key'].split('@')[0].rsplit('#',1)[-1] for x in r['changes']} for r in audit['archives'] if r['path'].startswith('romfs/model/')}
    models = source/'romfs/model'
    files = list((source/'romfs/ui').glob('*.tarc'))
    files.extend((source/'romfs/content').glob('*.tarc'))
    files.extend(p for p in models.rglob('*') if p.suffix in ('.tarc', '.bctex', '.bcmdl'))
    loose = [(p.relative_to(source).as_posix(), p) for p in sorted(models.rglob('*.tchnk'))]
    clothing = scan_chunks((key,key,key,p.read_bytes()) for key,p in loose)
    for key,raw in clothing.items():
        dst = output/key
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(raw)
    for file in sorted(files):
        rel=file.relative_to(source).as_posix()
        outer=None;changes={};data=file.read_bytes();ordinals={}
        is_model = rel.startswith('romfs/model/')
        if is_model and file.suffix != '.tarc':
            if not data.startswith(b'CGFX'):
                raise ValueError('Expected CGFX model: ' + rel)
            updated = scan_model(data, rel, False)
            if updated is not None:
                dst = output/rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(updated)
            continue
        archive_members = list(members(data))
        chunk_rows = []
        if is_model or rel.startswith('romfs/content/'):
            occurrences = {}
            for m in archive_members:
                if not m['name'].endswith('.tchnk'):
                    continue
                key = f"{m['name']}#{m['id']:08x}"
                seq = occurrences.get(key,0)
                occurrences[key] = seq+1
                raw = tbaf.decompress(m['data']) if m['comp'] else m['data']
                chunk_rows.append((m['at'], f'{rel}/{key}@{seq}', m['name'], raw))
        if chunk_rows:
            changes.update(scan_chunks(chunk_rows))
        for m in archive_members:
            if m['name'].endswith('.tchnk'):
                continue
            name=m['name']
            identity=f"{name}#{m['id']:08x}"
            seq=ordinals.get(identity,0);ordinals[identity]=seq+1
            identity+=f'@{seq}'
            content_model = rel.startswith('romfs/content/') and name.endswith(('.bcres', '.bctex', '.bcmdl'))
            if not (is_model or content_model or name.endswith(('.arc','.bclim'))):continue
            body=tbaf.decompress(m['data']) if m['comp'] else m['data']
            if is_model or content_model:
                if body[:4]!=b'CGFX':continue
                legacy_member = format(m['id'], '08x') in model_members.get(rel, ())
                next_model = scan_model(body, rel + '/' + identity, legacy_member)
                if next_model is not None:changes[m['at']]=bytes(next_model)
                continue
            nested=body.startswith(b'darc')
            textures=darc.read_files(body) if nested else {name:body}
            subchanges={}
            for inner,raw in textures.items():
                if inner.endswith('.bclyt'):
                    if use_24h and rel=='romfs/ui/menu_pc_action.tarc' and inner=='blyt/pc_action_bg_00.bclyt':
                        from pack_clock import set_layout
                        layout=set_layout(raw,bclyt)
                    else:
                        layout=bytearray(raw)
                    occurrences={}
                    for pos,pane,text,capacity in bclyt.texts(raw):
                        ordinal=occurrences.get(pane,0);occurrences[pane]=ordinal+1
                        if not text.strip():continue
                        key='/'.join([rel,identity,inner,f'{pane}@{ordinal}'])
                        id='layout.'+hashlib.sha256(key.encode()).hexdigest()[:24]
                        if id in seen:raise ValueError('Duplicate layout pane '+key)
                        seen.add(id)
                        tokens=[]
                        def preserve(match):
                            tokens.append(match.group());return '<X'+str(len(tokens))+'>'
                        display=re.sub(r'%[-+0-9.]*[sdifux]|[<>$\[\x00-\x1f\x7f-\x9f\ue000-\uf8ff]',preserve,text)
                        if unicodedata.normalize('NFC',display)!=display:continue
                        tags=['<X'+str(i+1)+'>' for i in range(len(tokens))]
                        entries.append({'id':id,'kind':'text','surface':key,'required':True,'controls':tags,'orderedControls':True})
                        layout_rows.append(id+'\t'+display.replace(chr(92),chr(92)*2)+'\n')
                        if pack and translated[id]!=display:
                            value=translated[id]
                            if re.findall(r'<X[0-9]+>',value)!=tags:raise ValueError('Layout control order '+id)
                            value=re.sub(r'<X([0-9]+)>',lambda m:tokens[int(m[1])-1],value)
                            if len(value.encode('utf-16le'))+2>capacity:raise ValueError('Layout buffer capacity '+id)
                            offset=struct.unpack_from('<I',raw,pos+0x58)[0]
                            size=struct.unpack_from('<I',raw,pos+4)[0]
                            old=struct.unpack_from('<H',raw,pos+0x4e)[0]
                            encoded=value.encode('utf-16le')+bytes(2)
                            if offset+max(old,len(encoded))>size or any(raw[pos+offset+old:pos+offset+len(encoded)]):
                                raise ValueError('Layout text storage '+id)
                            layout[pos+offset:pos+offset+max(old,len(encoded))]=encoded.ljust(max(old,len(encoded)),bytes(1))
                            struct.pack_into('<H',layout,pos+0x4e,len(encoded))
                    if layout!=raw:subchanges[inner]=bytes(layout)
                    continue
                if not inner.endswith('.bclim') or raw[-40:-36]!=b'CLIM':continue
                key='/'.join([rel,identity,inner]) if nested else rel+'/'+identity
                id='art.'+hashlib.sha256(key.encode()).hexdigest()[:24]
                if id in seen:raise ValueError('Duplicate image key '+key)
                seen.add(id);w,h,fmt=bclim.info(raw)
                entries.append({'id':id,'kind':'image','surface':key,'required':False,'width':w,'height':h})
                if preview and id==requested:
                    bclim.decode(raw).save(preview)
                if not pack or not (pack/'art'/(id+'.png')).is_file():continue
                # The names and offsets come exclusively from the trusted local archive.
                if outer is None:
                    outer=rows.get(rel)
                    if outer and hashlib.sha256(file.read_bytes()).hexdigest()!=outer['en']['sha256']:
                        raise ValueError('Artwork source differs from pinned English release: '+rel)
                with Image.open(pack/'art'/(id+'.png')) as im:
                    im.load()
                    if im.size!=(w,h):raise ValueError('Wrong native dimensions '+id)
                    same=im.convert('RGBA').tobytes()==bclim.decode(raw).tobytes()
                    if not same:
                        encoded=bclim.encode_etc(im,raw) if fmt.startswith('ETC') else bclim.encode(im,raw)
                        if len(encoded)!=len(raw) or bclim.info(encoded)!=(w,h,fmt):raise ValueError('Changed native image layout '+id)
                        subchanges[inner]=encoded
                applied.add(id)
            if subchanges:
                # The native encoded texture is fixed-size. Keep DARC offsets and padding verbatim.
                if nested:
                    if any(len(textures[k])!=len(v) for k,v in subchanges.items()):
                        changes[m['at']]=darc.rebuild(body,subchanges)
                        continue
                    new=bytearray(body)
                    for f in darc.parse(body)[1]:
                        if f['path'] in subchanges:new[f['off']:f['off']+f['size']]=subchanges[f['path']]
                    changes[m['at']]=bytes(new)
                else:changes[m['at']]=subchanges[name]
        if changes:
            dst=output/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if dst.exists():
                # Fixed spell names and UI art can share this archive. Reapply
                # image edits by stable slot identity on the compiled table.
                prior=dst.read_bytes()
                old=list(members(data));new=list(members(prior))
                if [(m['id'],m['name']) for m in old]!=[(m['id'],m['name']) for m in new]:raise ValueError('Archive topology changed')
                changes={n['at']:changes[o['at']] for o,n in zip(old,new) if o['at'] in changes}
                data=prior
            dst.write_bytes(replace_members(data,changes,tbaf))
    if pack:
        if supplied!=applied:raise ValueError('Unmapped art: '+str(supplied-applied))
    return entries,layout_rows

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=['export','compile','preview'])
    p.add_argument('source',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--pack',type=Path);p.add_argument('--id');args=p.parse_args()
    sys.dont_write_bytecode=True
    if args.output.exists():raise ValueError('Choose a new output path')
    if args.mode=='compile' and not args.pack:raise ValueError('Missing pack')
    if args.mode=='preview' and not args.id:raise ValueError('Missing image ID')
    with tempfile.TemporaryDirectory(prefix='tongari-art-codecs-') as tmp:
        tools=codecs(Path(tmp))
        if args.mode=='preview':
            scan(args.source,tools,preview=args.output,requested=args.id)
            if not args.output.is_file():raise ValueError('Unknown image ID')
            return
        if args.mode=='export':
            subprocess.run(['node',ROOT/'tools/message-pack.mjs','export',args.source/'romfs/message/message.tarc',args.output],check=True)
            cat=args.output/'catalog.json';c=json.loads(cat.read_text('utf8'));images,layout_rows=scan(args.source,tools)
            fixed=Path(tmp)/'fields.json'
            subprocess.run(['node',ROOT/'tools/fixed-pack.mjs','export',args.source,fixed],check=True)
            fields=json.loads(fixed.read_text('utf8'))
            with (args.output/'pack/strings.tsv').open('ab') as stream:stream.write(''.join(fields['rows']+layout_rows).encode())
            evidence=json.loads((ROOT/'docs/reference-term-links.json').read_text(encoding='utf8'))
            terms={e['id'] for e in fields['entries'] if e['id'].startswith('term.') and e['required'] and not e['controls']}
            candidates={}
            for record,term in evidence['suggestions']:
                if term in terms:candidates.setdefault(record,[]).append(term)
            for entry in c['entries']:
                if entry['id'] in candidates:entry['reviewTermIds']=sorted(candidates[entry['id']])
                references=[k for k in evidence['links'].get(entry['id'],[]) if k in terms]
                if references:entry['termIds']=references
            (args.output/'glossary.tsv').write_bytes(('id\ttext\n'+''.join(r for r in fields['rows'] if r.split('\t',1)[0].startswith('term.'))).encode())
            (args.output/'term-review.tsv').write_bytes(('record\tpossible_term\n'+''.join(a+'\t'+b+'\n' for a,b in evidence['suggestions'] if b in terms)).encode())
            c['entries']+=fields['entries']+images;cat.write_bytes((json.dumps(c,ensure_ascii=False,separators=(',',':'))+'\n').encode())
            manifest=args.output/'pack/manifest.json';m=json.loads(manifest.read_text('utf8'));m['catalogSha256']=hashlib.sha256(cat.read_bytes()).hexdigest()
            manifest.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            print(f'{sum(e["kind"]=="image" for e in images)} texture targets, {len(layout_rows)} layout text targets')
        else:
            args.output.mkdir(parents=True)
            subprocess.run(['node',ROOT/'tools/fixed-pack.mjs','compile',args.source,args.output,args.pack],check=True)
            extra_model_ids=set()
            images,_=scan(args.source,tools,args.pack,args.output,extra_model_ids=extra_model_ids)
            catalog=json.loads((args.pack.parent/'catalog.json').read_text('utf8'))
            assigned = [e for e in catalog['entries'] if e['kind']=='image' or e['id'].startswith('layout.')]
            before_clothing = [entry for entry in images if '.tchnk#' not in entry['surface'] and not entry['surface'].endswith('.tchnk')]
            before_dlc = [entry for entry in before_clothing if not entry['surface'].startswith('romfs/content/')]
            legacy = [entry for entry in before_dlc if entry['id'] not in extra_model_ids]
            if assigned not in (images, before_clothing, before_dlc, legacy):
                raise ValueError('Image catalog differs from installed reference')
            assigned_art = {e['id'] for e in assigned if e['kind'] == 'image'}
            if any(p.stem not in assigned_art for p in (args.pack/'art').glob('*.png')):
                raise ValueError('Additional artwork requires the current catalog')
            manifest=json.loads((args.pack/'manifest.json').read_text(encoding='utf8'))
            if manifest['schema']==2:
                from pack_typography import compile_fonts
                standard=Path(os.environ.get('TONGARI_PACK_STANDARD',ROOT if (ROOT/'validate.mjs').exists() else ROOT.parent/'tongari-3ds-language-pack-standard'))
                report=json.loads(subprocess.check_output(['node',standard/'validate.mjs',args.pack,args.pack.parent/'catalog.json'],encoding='utf8'))
                compile_fonts(args.source,args.pack,args.output,tools,sys.modules[__name__],Path(tmp),set(report['typography']['required']))
if __name__=='__main__':main()
