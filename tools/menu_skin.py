"""Build native title button layouts from the active release's original button art."""
import hashlib, importlib.util, json, os, struct, sys
from pathlib import Path
from urllib.request import urlopen
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

HERE=Path(__file__).resolve().parents[1]
def load_module(file,name):
    spec=importlib.util.spec_from_file_location(name,file)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def resources(work):
    assets=load_module(HERE/'tools/pack-assets.py','pack_assets')
    tbaf,darc,bclim,*_=assets.codecs(work)
    pins={'scripts/ui_font.py':'5a8b042f39f7b69629067df3f304e18ecbb9ec8f37a984b509e929d42e3bce76',
          'tools/fonts/Grandstander.ttf':'fbc7d1d934e6aa7842f7e8420cd833eca9eb123d61880075eec68751369e2f13'}
    files=[]
    for remote,hash in pins.items():
        file=Path(os.environ.get('TONGARI_ART_CODECS',work))/Path(remote).name
        if not file.exists() and 'TONGARI_ART_CODECS' not in os.environ:
            with urlopen(f'https://raw.githubusercontent.com/chokercrave/mahou-no-machi-patch/{assets.REV}/{remote}',timeout=30) as r:file.write_bytes(r.read(512*1024))
        if hashlib.sha256(file.read_bytes()).hexdigest()!=hash:raise ValueError('Incorrect source artwork tool '+remote)
        files.append(file)
    font=load_module(files[0],'title_font');font.FONT=str(files[1])
    return assets,tbaf,darc,bclim,font

def archive(original,darc,files):
    nodes,_=darc.parse(original);table=bytearray();names=bytearray();indices={};items=[]
    def insert(name,parent,payload=None):
        index=len(items);items.append([name,parent,payload,0]);return index
    root=insert('',0);dot=insert('.',0)
    for folder in sorted({k.split('/')[0] for k in files}):
        idx=insert(folder,dot)
        for file in sorted(f for f in files if f.startswith(folder+'/')):
            name=file.split('/',1)[1]
            if '/' in name:raise ValueError('Unexpected title asset tree')
            insert(name,idx,files[file])
        items[idx][3]=len(items)
    items[0][3]=items[1][3]=len(items)
    head=bytearray(original[:28])
    for name,_,_,_ in items:
        if name not in indices:
            indices[name]=len(names);names.extend((name+'\0').encode('utf-16le'))
    dataoff=28+len(items)*12+len(names);dataoff+=-dataoff%4;pos=dataoff;data=bytearray()
    for name,parent,blob,end in items:
        if blob is None:table.extend(struct.pack('<III',0x1000000|indices[name],parent,end));continue
        pad=-pos%(128 if name.endswith(('.bclim','.bcfnt')) else 4)
        pos+=pad;data.extend(bytes(pad));table.extend(struct.pack('<III',indices[name],pos,len(blob)))
        data.extend(blob);pos+=len(blob)
    struct.pack_into('<I',head,12,pos);struct.pack_into('<III',head,16,28,len(table)+len(names),dataoff)
    header=head+table+names;header.extend(bytes(dataoff-len(header)));result=bytes(header+data)
    if darc.read_files(result)!=files:raise ValueError('Title asset round trip failed')
    return result

def english_letters(files,bclim):
    # Recover letter masks at their original baseline from published title art.
    words=['Continue','Enroll','Other','Erase Data','Change Character','Data','Change School','Erase School','Delete Character']
    alphabet={}
    for index,word in enumerate(words):
        im=bclim.decode(files[f'timg/main_btn_{index*2:02d}.bclim'])
        light=np.asarray(im.convert('RGB'),dtype=float)@np.array([.2126,.7152,.0722])
        crop=light[20:44,46:211];floor=crop.min();word=word.replace(' ','')
        for tolerance in [22,30,12,36,6,45,52]:
            solid=crop<floor+tolerance
            edges=np.flatnonzero(np.diff(np.r_[False,solid.any(axis=0),False]))
            if len(edges)!=2*len(word):continue
            for char,(left,right) in zip(word,zip(edges[::2],edges[1::2])):
                if char in alphabet:continue
                region=Image.fromarray(np.uint8(solid[:,left:right])*255)
                allowed=np.asarray(region.filter(ImageFilter.MaxFilter(3)))>0
                ink=np.clip((255-crop[:,left:right])/(255-floor),0,1)
                alphabet[char]=Image.fromarray(np.uint8(np.where(allowed,ink,0)*255))
            break
    # The I and L stems use the same capital E stroke and baseline.
    e=np.array(alphabet['E'])
    lower=np.flatnonzero((e>120).any(axis=1))[-1]
    stem=e[:,:max(2,e.shape[1]//3)]
    alphabet['I']=Image.fromarray(stem.copy())
    cap_l=np.zeros_like(e);cap_l[:,:stem.shape[1]]=stem
    cap_l[lower-1:lower+1]=e[lower-1:lower+1]
    alphabet['L']=Image.fromarray(cap_l)
    return alphabet

def text_metrics(reference,word,font):
    rgb=np.asarray(reference.convert('RGB'))[20:45,78:182]
    y,x=np.nonzero(rgb.min(axis=2)>225)
    sample=font.text(word,px=20,ow=2.4,spacing=1)
    return ((x.max()-x.min()+1)/sample.width,(y.max()-y.min()+1)/sample.height,20+int(y.min()),word)

def fallback_letter(char,alphabet,font):
    # Use one size and one baseline for additional characters in an English
    # menu. The scale is measured against the recovered uppercase E and n.
    face=font._font(20)
    l,t,r,b=face.getbbox(char,anchor='ls')
    if char==' ':return Image.new('L',(4,24))
    letter=Image.new('L',(max(1,r-l), max(1,b-t)))
    ImageDraw.Draw(letter).text((-l,-t),char,anchor='ls',font=face,fill=255)
    cap=np.nonzero(np.asarray(alphabet['E'])>120)[0]
    cap_top,cap_base=int(cap.min()),int(cap.max())+1
    capbox=face.getbbox('E',anchor='ls');nbox=face.getbbox('n',anchor='ls')
    sx=alphabet['n'].width/(nbox[2]-nbox[0]);sy=(cap_base-cap_top)/(capbox[3]-capbox[1])
    glyph=Image.new('L',(max(1,round(letter.width*sx)),24))
    glyph.paste(letter.resize((glyph.width,max(1,round(letter.height*sy))),Image.Resampling.LANCZOS),(0,cap_base+round(t*sy)))
    return glyph

def japanese_letters(work,archive_path,tools,chars=None):
    """Rasterize the cartridge's own Japanese title-menu glyphs on a common baseline."""
    assets,tbaf,_,_,_=tools
    filename='bcfnt.py'
    code=Path(os.environ.get('TONGARI_ART_CODECS',work))/filename
    if not code.exists():
        with urlopen(f'https://raw.githubusercontent.com/chokercrave/mahou-no-machi-patch/{assets.REV}/scripts/{filename}',timeout=30) as response:
            code.write_bytes(response.read(256*1024))
    if hashlib.sha256(code.read_bytes()).hexdigest()!='6b804f0cc30350d898ae7d36e76f8fef306f847b8767050948b11f3087bc250b':
        raise ValueError('Incorrect BCFNT reader')
    member=next(m for m in assets.members(archive_path.read_bytes()) if m['name']=='DF_kyougeki.bcfnt')
    face=load_module(code,'japanese_font').Bcfnt(tbaf.decompress(member['data']) if member['comp'] else member['data'])
    cache=[face.sheet_pixels(i) for i in range(face.nsheets)]
    letters={}
    for ch in (chars if chars is not None else set('日本語言語次へ再起動で反映保存できません')):
        index=face.cmap[ord(ch)]
        pixels=np.asarray([list(r) for r in face.glyph_cell(index,cache)],dtype=np.uint8)
        mask=Image.fromarray((pixels&15)*17)
        advance=face.widths.get(index,(None,None,face.default_width))[2][2]
        glyph=Image.new('L',(max(1,round(advance*1.4)),24))
        glyph.paste(mask.resize((round(face.cell_w*1.4),round(face.cell_h*1.4)),Image.Resampling.LANCZOS),(0,2))
        letters[ch]=glyph
    return letters

def button_texture(raw,word,font,bclim,alphabet,metrics):
    original=bclim.decode(raw);plate=original.copy()
    for x in range(78,182):
        sx=56+(x-56)%16
        plate.paste(original.crop((sx,18,sx+1,47)),(x,18))
    ref=np.asarray(original.convert('RGB'))[20:45,78:182].reshape(-1,3)
    ink=tuple(map(int,ref[np.argmin(ref@np.array([.2126,.7152,.0722]))]))
    if alphabet:
        glyphs=[alphabet[c] if c in alphabet else fallback_letter(c,alphabet,font) for c in word]
        mask=Image.new('L',(sum(g.width+2 for g in glyphs)+4,28),0);x=2
        for glyph in glyphs:mask.paste(glyph,(x,2));x+=glyph.width+2
        rim=font.halo(mask,1.9,1.2)
        label=Image.new('RGBA',mask.size,'white');label.putalpha(rim)
        color=Image.new('RGBA',mask.size,ink+(255,));color.putalpha(mask);label.alpha_composite(color)
        top=18
    else:
        sx,sy,ref_top,ref_word=metrics
        label=font.text(word,fill=ink,px=20,ow=2.4,spacing=1)
        label=label.resize((max(1,round(label.width*sx)),max(1,round(label.height*sy))),Image.Resampling.LANCZOS)
        face=font._font(20)
        top=ref_top+round((face.getbbox(word,anchor='ls')[1]-face.getbbox(ref_word,anchor='ls')[1])*sy/font.S)
    if label.width>184 or top<12 or top+label.height>52:raise ValueError('Title label exceeds native button; supply a shorter label: '+word)
    plate.alpha_composite(label,((256-label.width)//2,top))
    return bclim.encode(plate,raw)

def make(work,source,dest,codes,labels,active,tools,menu_text=None,donor=None,japanese_glyphs=None):
    assets,tbaf,darc,bclim,font=tools
    original=source.read_bytes()
    members=list(assets.members(original))
    def get(s):
        m=next(m for m in members if m['name']==s)
        return m,tbaf.decompress(m['data']) if m['comp'] else m['data']
    arc,body=get('mainmenu.arc');dm,descriptor=get('mainmenu_bottom.dmst');files=darc.read_files(body)
    pool_offset=struct.unpack_from('<I',descriptor,4)[0]
    # The pinned title descriptors have five 10-byte animations before the 36 native parts.
    if pool_offset!=346 or descriptor[:4]!=b'DMST' or not all(descriptor[i:i+2]==b'\0\x03' for i in range(58,pool_offset,8)):
        raise ValueError('Unsupported main menu part list')
    pool=bytearray(descriptor[pool_offset:]);parts=bytearray(descriptor[8:pool_offset]);partcount=36
    def string(name):
        key=name.encode()+b'\0';pos=pool.find(key)
        if pos<0:pos=len(pool);pool.extend(key)
        return pos
    def part(anchor,style):
        nonlocal partcount
        parts.extend(struct.pack('<BB3H',0,3,string(anchor),string(style),0))
        idx=partcount;partcount+=1;return idx
    textures={};italian=active=='it'
    templates=files.copy()
    if donor is not None:
        entry=next(m for m in assets.members(donor.read_bytes()) if m['name']=='mainmenu.arc')
        templates=darc.read_files(tbaf.decompress(entry['data']) if entry['comp'] else entry['data'])
    words=menu_text or {'language':'Lingua' if italian else 'Language','more':'Altre' if italian else 'More','saved':'Salvato. Riavvia.' if italian else 'Saved for restart','saveError':'Errore salvataggio' if italian else 'Save failed'}
    if active=='ja':words={'language':'言語','more':'次へ','saved':'再起動で反映','saveError':'保存できません'}
    alphabet=None if italian else english_letters(templates,bclim)
    if alphabet and japanese_glyphs:alphabet.update(japanese_glyphs)
    metrics=text_metrics(bclim.decode(templates['timg/main_btn_04.bclim']),'Altro' if italian else 'Other',font)
    def skin(word,blue=False):
        key=(word,blue)
        if key in textures:return textures[key]
        index=len(textures);style=f'lngbtn_{index:04d}';textures[key]=style
        # Enroll and Other use the same native diamond plate geometry in distinct colors.
        normal=2 if blue else 4
        srcstyle='main_btn_01' if blue else 'main_btn_02'
        for state in [0,1]:
            old=f'main_btn_{normal+state:02d}';new=f'lngtex_{2*index+state:04d}'
            letters=japanese_glyphs if japanese_glyphs and all(ch in japanese_glyphs for ch in word) else alphabet
            files['timg/'+new+'.bclim']=button_texture(templates['timg/'+old+'.bclim'],word,font,bclim,letters,metrics)
        for name,data in list(files.items()):
            if not name.startswith(('anim/'+srcstyle+'_','blyt/'+srcstyle+'.')):continue
            target=name.replace(srcstyle,style)
            for state in [0,1]:
                data=data.replace(f'main_btn_{normal+state:02d}.bclim'.encode(),f'lngtex_{2*index+state:04d}.bclim'.encode())
            files[target]=data
        return style
    row=lambda i:f'Pos_btn3_{i:02d}'
    other=[part(row(0),'main_btn_04'),part(row(1),skin(words['language'],True)),part(row(2),'main_btn_14')]
    choices=[];more=[]
    for i,label in enumerate(labels):
        if len(labels)<=4:tag=(f'Pos_btn4_{i:02d}' if len(labels)==4 else row(i))
        else:
            page=i//3;count=min(3,len(labels)-page*3)+1
            tag=f'Pos_btn{4 if count==4 else 3}_{i%3:02d}'
        choices.append(part(tag,skin(label)))
    if len(labels)>4:
        for first in range(0,len(labels),3):
            n=min(3,len(labels)-first);position=f'Pos_btn{4 if n==3 else 3}_{n:02d}'
            more.append(part(position,skin(words['more'])))
    saved=part(row(1),skin(words['saved'],True))
    error=part(row(1),skin(words['saveError'],True))
    newdm=b'DMST'+struct.pack('<I',8+len(parts))+parts+pool
    newarc=archive(body,darc,files)
    dest.write_bytes(assets.replace_members(original,{arc['at']:newarc,dm['at']:newdm},tbaf))
    return dict(first=36,end=partcount,other=other,choices=choices,more=more,saved=saved,error=error)
