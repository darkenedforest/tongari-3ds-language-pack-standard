"""Game 4 font extension and ABC key-table adapter (pinned common engine)."""
import hashlib, importlib.util, json, os, struct, sys
from pathlib import Path
from urllib.request import urlopen
from PIL import Image

REV='b6187bc5ede2a368a6de0d75f51cc5da47b71cf2'
FONT_PINS={'bcfnt':'6b804f0cc30350d898ae7d36e76f8fef306f847b8767050948b11f3087bc250b',
           'font_patch':'8b720dc57ead7acd6f5e9b9aefd8b65cfa176e4d2f19c265bac08a8798a8daa9'}
FAMILIES=('LC','DF_kyougeki','DF_shm_gothic')
BASE=0x100000
KEY_TABLE=0x59bed8
STRIDE=66*4
RUSSIAN='йцукенгшщзхъфывапролджэячсмитьбюё'
LATIN='abcdefghijklmnopqrstuvwxyz'
def standard_input(locale, alphabet=None):
    tag=locale.split('-')[0]
    latin_extras={'en':'','it':'àèéìòù','fr':'àâæçéèêëîïôœùûüÿ','de':'äöüß','es':'áéíóúüñ','pt':'áàâãçéêíóôõú'}
    if tag=='ja' and not alphabet:
        return {'schema':1,'alphabet':'あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん','displayOnly':'','keyboard':{'mode':'inherit'},'glyphs':{}}
    if alphabet is None and tag not in latin_extras and tag!='ru':
        raise ValueError('Supply --alphabet with the letters required for typing this locale')
    lower=alphabet or (RUSSIAN if tag=='ru' else LATIN+latin_extras[tag])
    upper=''.join(c.upper() if len(c.upper())==1 else c for c in lower)
    keyboard={'mode':'inherit'}
    if lower!=LATIN:
        if len(set(lower))!=len(lower) or len(lower)>50:raise ValueError('A custom ABC layer supports up to 50 distinct printable keys per case')
        if lower.startswith(LATIN):
            # Keep A–Z in their native positions; substitute only symbol keys.
            base='abcdef&%~-ghijkl*_"#mnopqr:;|,stuvwx!?/\\yz[]<>(){}'
            extra=iter(lower[len(LATIN):]);lower_grid=''.join(c if c in LATIN else next(extra,c) for c in base)
        else:
            lower_grid=(lower+'1234567890.,!?-()'+' '*50)[:50]
        table=dict(zip(lower,upper));upper_grid=''.join(table.get(c,c) for c in lower_grid)
        keyboard={'mode':'custom','upper':[upper_grid[i:i+10] for i in range(0,50,10)],'lower':[lower_grid[i:i+10] for i in range(0,50,10)]}
    return {'schema':1,'alphabet':''.join(dict.fromkeys(upper+lower)),'displayOnly':'','keyboard':keyboard,'glyphs':{}}

def font_readers(work):
    modules=[]
    for name,sha in FONT_PINS.items():
        file=Path(os.environ.get('TONGARI_ART_CODECS',work))/(name+'.py')
        if not file.is_file() and 'TONGARI_ART_CODECS' not in os.environ:
            with urlopen(f'https://raw.githubusercontent.com/chokercrave/mahou-no-machi-patch/{REV}/scripts/{name}.py',timeout=30) as r:file.write_bytes(r.read(256*1024))
        if hashlib.sha256(file.read_bytes()).hexdigest()!=sha:raise ValueError('Incorrect font codec '+name)
        spec=importlib.util.spec_from_file_location(name,file);module=importlib.util.module_from_spec(spec)
        sys.modules[name]=module;spec.loader.exec_module(module);modules.append(module)
    return modules

def key_rows(code,table=KEY_TABLE):
    def row(case,y):
        tab=2 if case=='upper' else 10
        ptrs=[struct.unpack_from('<I',code,table-BASE+STRIDE*tab+4*(x*6+y))[0] for x in range(10)]
        return ''.join(chr(struct.unpack_from('<H',code,p-BASE)[0]) for p in ptrs)
    return {case:[row(case,y) for y in range(5)] for case in ['upper','lower']}

def unicode_ranges(chars):
    result=[]
    for n in sorted(set(chars)):
        if result and result[-1][1]+1==n:result[-1][1]=n
        else:result.append([n,n])
    return result

def load_face(tbaf,reader,archive,name):
    m=next(m for m in tbaf.parse(archive.read_bytes()) if m['name']==name+'.bcfnt')
    return reader.Bcfnt(tbaf.decompress(m['data']) if m['comp'] else m['data'])

def compile_fonts(source,pack,output,tools,assets,work,required):
    reader,patcher=font_readers(work);tbaf=tools[0]
    spec=json.loads((pack/'input.json').read_text('utf8')) if pack is not None else {'glyphs':{}}
    if not required:return
    original=source/'romfs/ui/menu_font.tarc';raw=original.read_bytes()
    donor=load_face(tbaf,reader,source/'romfs/ui/menu_acceptable_use_policy.tarc','LC_full')
    donor_sheets=[donor.sheet_pixels(i) for i in range(donor.nsheets)]
    changes={}
    for m in assets.members(raw):
        if m['name'] not in {n+'.bcfnt' for n in FAMILIES}:continue
        face=reader.Bcfnt(tbaf.decompress(m['data']) if m['comp'] else m['data'])
        add={}
        for char in sorted(required):
            point=ord(char)
            if point in face.cmap:continue
            key=f'U{point:04X}'
            if key in spec['glyphs']:
                with Image.open(pack/'glyphs'/(key+'.png')) as image:
                    if image.mode!='RGBA':raise ValueError('Use an RGBA alpha mask for '+key)
                    if image.size!=(donor.cell_w,donor.cell_h):raise ValueError('Wrong donor-cell size for '+key)
                    mask=image.convert('RGBA').getchannel('A')
                metrics=spec['glyphs'][key]
                width=(metrics['left'],metrics['width'],metrics['advance'])
            elif point in donor.cmap:
                glyph=donor.cmap[point];width=donor.widths.get(glyph,(None,None,donor.default_width))[2]
                pixels=donor.glyph_cell(glyph,donor_sheets)
                mask=Image.frombytes('L',(donor.cell_w,donor.cell_h),bytes((n&15)*17 for row in pixels for n in row))
            else:raise ValueError('Provide an authored glyph mask for '+key)
            if mask.getbbox() is None and not char.isspace():raise ValueError('Blank glyph '+key)
            sx=face.cell_w/donor.cell_w;sy=face.cell_h/donor.cell_h
            scaled=mask.resize((face.cell_w,face.cell_h),Image.Resampling.NEAREST)
            cell=Image.new('L',scaled.size);cell.paste(scaled,(0,face.baseline-round(donor.baseline*sy)))
            data=cell.tobytes()
            pixels=[bytes((0xf0|round(v/17)) for v in data[y*face.cell_w:(y+1)*face.cell_w]) for y in range(face.cell_h)]
            metrics=(round(width[0]*sx),min(face.cell_w,max(1,round(width[1]*sx))),max(1,round(width[2]*sx)))
            add[char]=(pixels,metrics)
        if add:
            built,_=patcher.patch(face,add);verify=reader.Bcfnt(built)
            for char,(pixels,width) in add.items():
                idx=verify.cmap[ord(char)]
                if verify.widths[idx][2]!=width or verify.glyph_cell(idx)!=pixels:raise ValueError('Glyph replay failed '+char)
            changes[m['at']]=built
    if changes:
        dest=output/'romfs/ui/menu_font.tarc';dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(assets.replace_members(raw,changes,tbaf))

def install_keyboards(code,header,layouts,active_address=None):
    """Clone the user-editable ABC pages and preserve the original restricted input tables."""
    if not any(x and x.get('mode')=='custom' for x in layouts):return code,header
    code,header=bytearray(code),bytearray(header)
    for site,expected in [(0x262654,0xe59f12a4),(0x262940,0xe59f1400)]:
        if struct.unpack_from('<I',code,site-BASE)[0]!=expected:raise ValueError('Unexpected keyboard lookup at '+hex(site))
    template=bytes(code[KEY_TABLE-BASE:KEY_TABLE-BASE+11*STRIDE])
    def append(blob,alignment):
        code.extend(bytes(-len(code)%alignment));addr=BASE+len(code);code.extend(blob);return addr
    tables=[];chars={}
    for layout in layouts:
        if not layout or layout['mode']=='inherit':tables.append(KEY_TABLE);continue
        table=bytearray(template)
        for case,page in [('upper',2),('lower',10)]:
            rows=layout[case]
            if len(rows)!=5 or any(len(row)!=10 for row in rows):raise ValueError('Keyboard requires five rows of ten keys')
            for y,row in enumerate(rows):
                for x,char in enumerate(row):
                    if char not in chars:chars[char]=append(char.encode('utf-16le')+bytes(2),2)
                    struct.pack_into('<I',table,page*STRIDE+4*(x*6+y),chars[char])
        tables.append(append(table,4))
    lut=append(struct.pack('<'+'I'*len(tables),*tables),4)
    for site,entry,offset in [(0x262654,0x562e00,0),(0x262940,0x562e80,4*STRIDE)]:
        # The original function keeps its keyboard object in r5. Mode 2 is
        # restricted to ASCII capitals/kana and mode 3 is numeric. Keep both intact.
        words=[0xe92d000c,0xe10f2000,0,0,0xe5933000 if active_address else 0xe1a03003,0xe7911103,0xe5d53038,0xe3530002,0x13530003,0,0xe2811e42 if offset else 0xe1a01001,0xe128f002,0xe8bd000c,0]
        def load(rd,i,lit,cond=14):return cond<<28|0x059f0000|rd<<12|(4*(len(words)+lit-i)-8)
        words[2]=load(1,2,0)
        words[3]=load(3,3,1) if active_address else 0xe3a03000
        words[9]=load(1,9,2,0)
        words[13]=0xea000000|(((site+4-(entry+4*13)-8)//4)&0xffffff)
        words.extend([lut,active_address or 0,KEY_TABLE]);blob=struct.pack('<'+'I'*len(words),*words)
        if any(code[entry-BASE:entry-BASE+len(blob)]):raise ValueError('Keyboard adapter space occupied')
        code[entry-BASE:entry-BASE+len(blob)]=blob
        struct.pack_into('<I',code,site-BASE,0xea000000|(((entry-site-8)//4)&0xffffff))
    size=len(code)-(0x588000-BASE);pages=(size+4095)//4096
    struct.pack_into('<II',header,0x34,pages,size);code.extend(bytes(pages*4096-size))
    return code,header
