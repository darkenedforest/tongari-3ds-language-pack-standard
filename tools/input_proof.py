"""Render private typography proofs from the same cartridge assets as a build."""
import json,os,subprocess,sys,tempfile
from pathlib import Path
from PIL import Image,ImageDraw
from menu_skin import resources,make,japanese_letters
from pack_typography import load_face,font_readers,compile_fonts
ROOT=Path(__file__).resolve().parents[1]

def proof(source,pack,catalog,out):
    if out.exists():raise ValueError('Choose a new proof output directory')
    m=json.loads((pack/'manifest.json').read_text('utf8'))
    if m['schema']!=2:raise ValueError('Use a schema 2 input profile to render these proofs')
    report=json.loads(subprocess.check_output(['node',ROOT/'validate.mjs',pack,catalog],encoding='utf8'))
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='input-proof-',dir=out.parent) as tmp:
        work=Path(tmp);ready=work/'proof';ready.mkdir();tools=resources(work)
        assets,tbaf,darc,bclim,_=tools
        required=set(report['typography']['required']);inp=json.loads((pack/'input.json').read_text('utf8'))
        compile_fonts(source,pack,work/'overlay',(tbaf,),assets,work,required)
        font_path=work/'overlay/romfs/ui/menu_font.tarc'
        if not font_path.exists():font_path=source/'romfs/ui/menu_font.tarc'
        reader,_=font_readers(work)
        f=load_face(tbaf,reader,font_path,'DF_kyougeki')
        cache=[f.sheet_pixels(i) for i in range(f.nsheets)]
        reference=json.loads((ROOT/'docs/input-reference.json').read_text('utf8'))
        keys=inp['keyboard'] if inp['keyboard']['mode']=='custom' else reference['keyboard']
        image=Image.new('RGB',(320,384),'white');draw=ImageDraw.Draw(image)
        for case,top in [('upper',4),('lower',194)]:
            draw.text((8,top),case+' ABC layer',fill='black')
            for y,row in enumerate(keys[case]):
                for x,ch in enumerate(row):
                    i=f.cmap[ord(ch)];cell=f.glyph_cell(i,cache)
                    mask=Image.frombytes('L',(f.cell_w,f.cell_h),bytes((v&15)*17 for r in cell for v in r)).resize((26,26),Image.Resampling.NEAREST)
                    left=5+x*31;h=top+18+y*32
                    draw.rectangle((left,h,left+29,h+29),outline='#abb1b9');image.paste((15,38,68),(left+2,h+2),mask)
        image.save(ready/'keyboard.png')
        labels=['English','Italiano','日本語','Français',m['displayName']]
        chars={c for c in ''.join(labels)+''.join(m['menuText'].values()) if ord(c)>255}
        glyphs=japanese_letters(work,font_path,tools,chars) if chars else {}
        src=source/'romfs/ui/menu_mainmenu.tarc';dst=work/'menu.tarc'
        make(work,src,dst,['en','it','ja','fr',m['locale']],labels,m['locale'],tools,m['menuText'],src,glyphs)
        member=next(x for x in assets.members(dst.read_bytes()) if x['name']=='mainmenu.arc')
        files=darc.read_files(tbaf.decompress(member['data']) if member['comp'] else member['data'])
        names=sorted(k for k in files if k.startswith('timg/lngtex_'))
        sheet=Image.new('RGB',(512,64*(len(names)//2)),'#f8f5ed')
        for i,n in enumerate(names):
            b=bclim.decode(files[n]);sheet.paste(b,((i%2)*256,(i//2)*64),b)
        sheet.save(ready/'menu-buttons.png')
        os.rename(ready,out)
    print(out.resolve())
