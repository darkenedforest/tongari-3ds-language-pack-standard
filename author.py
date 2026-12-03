"""Local contributor workflow. Run python author.py --help."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
from submission import package, validate

LOCK = json.loads((ROOT / 'docs/release-lock.json').read_text('utf8'))

def digest(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def run(*args, **kwargs):
    subprocess.run([str(arg) for arg in args], check=True, **kwargs)

def fetch(url, file, limit, fingerprint):
    with urlopen(url, timeout=90) as response, file.open('xb') as dest:
        total = 0
        while chunk := response.read(1024 * 1024):
            total += len(chunk)
            if total > limit:
                raise ValueError('Download too large: ' + file.name)
            dest.write(chunk)
    if digest(file) != fingerprint:
        raise ValueError('Download checksum mismatch: ' + file.name)

def tool(name):
    found = shutil.which(str(name))
    if found:
        return found
    return Path(name).resolve(strict=True)

def prepare(w, args):
    rom = args.rom.resolve()
    if digest(rom) != LOCK['base']['sha256']:
        raise ValueError('Japanese cartridge fingerprint mismatch')
    if w.exists():
        raise ValueError('Reference already exists. Use start with that workspace.')
    w.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(w.parent).free < 2 * 1024**3:
        raise ValueError('Allow 2 GiB for reference preparation')
    ctr, xd = tool(args.ctrtool), tool(args.xdelta3)
    with tempfile.TemporaryDirectory(prefix='pack-prepare-', dir=w.parent) as td:
        temp = Path(td).resolve()
        reference = temp / 'reference'
        reference.mkdir()
        for lang in ('base','en','it'):
            image = rom
            if lang != 'base':
                release = LOCK[lang]
                patch = getattr(args, lang + '_patch')
                if patch is None:
                    patch = temp / (lang + '.xdelta')
                    fetch(release['patchUrl'], patch, 40*1024**2, release['patchSha256'])
                if digest(patch) != release['patchSha256']:
                    raise ValueError('Incorrect release delta: ' + lang)
                image = temp / 'patched.cci'
                run(xd, '-q', '-d', '-s', rom, patch, image)
                if digest(image) != release['patchedSha256']:
                    raise ValueError('Incorrect reconstructed ROM: ' + lang)
            dest = reference / lang
            dest.mkdir()
            run(ctr, '-q', '--exefsdir=' + str(dest/'exefs'), '--romfsdir=' + str(dest/'romfs'),
                '--exheader=' + str(dest/'exheader.bin'), image)
            if lang != 'base':
                image.unlink()
        tsv = args.code_list
        if tsv is None:
            tsv = temp / 'code_it.tsv'
            fetch('https://raw.githubusercontent.com/chokercrave/mahou-no-machi-patch/b6187bc5ede2a368a6de0d75f51cc5da47b71cf2/work/trad/code_it.tsv', tsv, 1024**2,
                  '44106943892e9635b04a61e274293e17781b7ba6849d1f1852884799be4f37ef')
        with (reference/'code-text.json').open('wb') as out:
            run(sys.executable, ROOT/'tools/map-code-text.py', reference, tsv, stdout=out)
        (reference/'reference.json').write_text(json.dumps({'rom':str(rom),'game':LOCK['titleId']})+'\n', encoding='utf8')
        os.rename(reference, w)
    print(w)

def main():
    # Windows pipes can otherwise default to an encoding without this locale's alphabet.
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf8')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace', type=Path, default=ROOT/'private/reference')
    sub = p.add_subparsers(dest='command', required=True)
    a = sub.add_parser('prepare')
    a.add_argument('--rom', type=Path, required=True)
    a.add_argument('--ctrtool', default='ctrtool')
    a.add_argument('--xdelta3', default='xdelta3')
    for flag in ('en-patch','it-patch','code-list'):
        a.add_argument('--'+flag, type=Path)
    a = sub.add_parser('start')
    a.add_argument('--locale',required=True)
    a.add_argument('--name',required=True)
    a.add_argument('--credit',required=True,action='append')
    a.add_argument('--rights',required=True)
    a.add_argument('--clock-format',choices=['12h','24h'],help='Bag clock format for this language')
    a.add_argument('--alphabet',help='Required lower-case typing alphabet for a custom locale')
    a=sub.add_parser('reference');a.add_argument('--profile',choices=['en','it','base'],required=True)
    a=sub.add_parser('download-names');a.add_argument('--locale',choices=['ja','it'],required=True);a.add_argument('output',type=Path)
    a=sub.add_parser('lookup');a.add_argument('id');a.add_argument('--profile',choices=['en','it','base'],default='en')
    for cmd in ('explain','image'):
        a=sub.add_parser(cmd)
        a.add_argument('id')
        a.add_argument('--profile', choices=['en','it','base'],default='en')
        if cmd=='image': a.add_argument('output',type=Path)
    for cmd in ('check','build','deliver','input','proof','upgrade'):
        a=sub.add_parser(cmd)
        a.add_argument('--locale',required=True)
        if cmd=='upgrade':a.add_argument('--alphabet')
        if cmd=='proof':a.add_argument('--out',type=Path,help='New directory for font and menu proof sheets')
        if cmd=='input':a.add_argument('--templates',type=Path,help='Write empty 11x11 masks outside the pack for missing donor glyphs')
        if cmd=='build':
            a.add_argument('--3dstool',dest='builder',default='3dstool')
            a.add_argument('--output',type=Path)
        if cmd=='deliver':
            a.add_argument('--qa',type=Path)
            a.add_argument('--out',type=Path,default=ROOT/'private/submissions')
    args=p.parse_args()
    w=args.workspace.resolve()
    if args.command=='prepare': return prepare(w,args)
    state=json.loads((w/'reference.json').read_text('utf8'))
    code_map=w/'code-text.json'
    cached=json.loads(code_map.read_bytes())
    if 'referenceCopies' not in cached:
        import runpy
        mapper=runpy.run_path(str(ROOT/'tools/map-code-text.py'))
        updated=mapper['record_literal_copies'](mapper['extend_mapping'](cached), w)
        with tempfile.TemporaryDirectory(prefix='refresh-map-',dir=w) as tmp:
            current=Path(tmp)/'code-text.json'
            current.write_text(json.dumps(updated,indent=2)+'\n',encoding='utf8')
            os.replace(current,code_map)
    os.environ['TONGARI_CODE_MAP']=str(code_map)
    def reference(profile):
        generator=hashlib.sha256()
        inputs=sorted((ROOT/'tools').glob('*.mjs'))+sorted((ROOT/'tools').glob('*.py'))
        inputs += [ROOT/'docs/code-text-additions.json',ROOT/'validate.mjs',ROOT/'docs/reference-term-links.json',ROOT/'docs/inventory.json',ROOT/'docs/tarc-inventory-verified.json']
        for source in inputs:
            generator.update(source.name.encode()+b'\0'+source.read_bytes().replace(b'\r\n',b'\n'))
        target=w/'catalogs'/generator.hexdigest()[:16]/profile
        if not target.exists():
            target.parent.mkdir(exist_ok=True,parents=True)
            with tempfile.TemporaryDirectory(prefix='catalog-',dir=target.parent) as td:
                staged=Path(td)/'reference'
                run(sys.executable,ROOT/'tools/pack-assets.py','export',w/profile,staged)
                validate(staged/'pack',staged/'catalog.json')
                os.rename(staged,target)
        return target
    if args.command=='reference':
        print(reference(args.profile));return
    if args.command=='download-names':
        return run('node',ROOT/'tools/builtin-downloads.mjs',w,args.locale,'--labels',args.output)
    if args.command=='lookup':
        source=reference(args.profile);entries=json.loads((source/'catalog.json').read_text('utf8'))['entries']
        target=next((r for r in entries if r['id']==args.id),None)
        if target is None:raise ValueError('Target absent from this reference profile: '+args.id)
        with (source/'pack/strings.tsv').open(encoding='utf8') as rows:
            text=next((row.partition('\t')[2].rstrip('\n') for row in rows if row.startswith(args.id+'\t')),None)
        uses=[e['id'] for e in entries if args.id in e.get('termIds',[])]
        result={'target':target,'text':text,'linkedRecords':uses}
        copies=[r for r in json.loads(code_map.read_bytes())['referenceCopies'] if r['targetId']==args.id]
        if copies:result['referenceCopies']=copies
        print(json.dumps(result,ensure_ascii=False,indent=2));return
    if args.command=='explain':
        return run('node',ROOT/'tools/message-pack.mjs','explain',w/args.profile/'romfs/message/message.tarc',args.id)
    if args.command=='image':
        return run(sys.executable,ROOT/'tools/pack-assets.py','preview',w/args.profile,args.output,'--id',args.id)
    if not re.fullmatch(r'[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*',args.locale):
        p.error('Invalid locale')
    target=w/'packs'/args.locale
    pack,cat=target/'pack',target/'catalog.json'
    if args.command=='start':
        if target.exists():raise ValueError('Working pack already exists')
        target.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='pack-init-',dir=target.parent) as td:
            staged=Path(td)/'working'
            shutil.copytree(reference('en'),staged)
            lines=(staged/'term-review.tsv').read_text('utf8').splitlines()[1:]
            (staged/'pack/terminology.tsv').write_bytes(('record\tterm\tdecision\tnote\n'+''.join(line+'\treview\t\n' for line in lines)).encode())
            manifest=staged/'pack/manifest.json'
            m=json.loads(manifest.read_text('utf8'))
            sys.path.insert(0,str(ROOT/'tools'))
            from pack_typography import standard_input
            tag=args.locale.split('-')[0]
            labels={
                'en':['Language','More','Saved for restart','Save failed','Town Magic','Expanded Reginald menu'],
                'it':['Lingua','Altre','Salvato. Riavvia.','Errore salvataggio','Opzioni','Menu esteso di Reginaldo'],
                'ja':['言語','次へ','再起動で反映','保存できません','町の魔法','テツの拡張メニュー'],
                'ru':['Язык','Ещё','Сохранено','Ошибка','Магия города','Расширенное меню Реджинальда'],
            }
            m['schema']=2
            m['menuText']=dict(zip(('language','more','saved','saveError','reginald','expandedReginald'),labels.get(tag,labels['en'])))
            typ=standard_input(args.locale,args.alphabet)
            (staged/'pack/input.json').write_text(json.dumps(typ,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            table=staged/'pack/strings.tsv';lines=table.read_text('utf8').splitlines()
            for index,line in enumerate(lines):
                if line.startswith('msg.32082.4\t'):lines[index]=line.replace('Town Magic',m['menuText']['reginald'])
            table.write_bytes(('\n'.join(lines)+'\n').encode())
            feature_prefixes=('msg.32082.','msg.32083.','msg.52000.','msg.52001.','msg.52100.','msg.52101.','msg.52102.')
            worklist=['id\ttext']+[line for line in lines if line.startswith(feature_prefixes)]
            (staged/'reginald-worklist.tsv').write_bytes(('\n'.join(worklist)+'\n').encode())
            m.update(locale=args.locale,displayName=args.name,credits=args.credit,rightsNotes=args.rights)
            m['clockFormat']=args.clock_format or ('24h' if tag=='it' else '12h')
            manifest.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            check=subprocess.run(['node',ROOT/'validate.mjs',staged/'pack',staged/'catalog.json'],capture_output=True,text=True,encoding='utf8')
            report=json.loads(check.stdout)
            if any(not msg.startswith('Provide a glyph mask for ') for msg in report['errors']):raise ValueError(check.stdout[:2000])
            if report['errors']:print('Font artwork required:',*report['errors'],sep='\n')
            os.rename(staged,target)
        print(target)
    elif args.command=='upgrade':
        sys.path.insert(0,str(ROOT/'tools'))
        from pack_typography import standard_input
        m=json.loads((pack/'manifest.json').read_text('utf8'))
        if m['schema']==2:raise ValueError('This pack already uses schema 2')
        if (pack/'input.json').exists():raise ValueError('Existing input.json requires manual migration')
        words=next((v.split('\t',1)[1] for v in (pack/'strings.tsv').read_text('utf8').splitlines() if v.startswith('msg.32082.4\t')),None)
        captions=[v for v in re.split(r'<X\d+>',words or '') if v]
        if len(captions)!=5:raise ValueError('Use the common-engine catalog with its five Reginald choices')
        mapping=standard_input(args.locale,args.alphabet)
        m['menuText']={**{'language':'Language','more':'More','saved':'Saved for restart','saveError':'Save failed'},**m.get('menuText',{}),'reginald':captions[3],'expandedReginald':'Expanded Reginald menu'}
        m['schema']=2
        with tempfile.TemporaryDirectory(prefix='input-upgrade-',dir=target) as td:
            tmp=Path(td);(tmp/'input.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2)+'\n',encoding='utf8');(tmp/'manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            os.replace(tmp/'input.json',pack/'input.json')
            try:os.replace(tmp/'manifest.json',pack/'manifest.json')
            except OSError:(pack/'input.json').unlink();raise
        print('Review menuText, input.json and msg.32082.4, then run check.')
    elif args.command=='proof':
        sys.path.insert(0,str(ROOT/'tools'))
        from input_proof import proof
        proof(w/'en',pack,cat,args.out or target/'proof')
    elif args.command=='input':
        from PIL import Image
        check=subprocess.run(['node',ROOT/'validate.mjs',pack,cat],capture_output=True,text=True,encoding='utf8')
        report=json.loads(check.stdout)
        profile=json.loads((pack/'input.json').read_text('utf8'))
        reference=json.loads((ROOT/'docs/input-reference.json').read_text('utf8'))
        print('Keyboard',profile['keyboard']['mode'])
        layout=reference['keyboard'] if profile['keyboard']['mode']=='inherit' else profile['keyboard']
        for layer in ('upper','lower'):print(layer,*layout[layer],sep='\n')
        print('Font coverage',json.dumps(report.get('typography',{}),ensure_ascii=False))
        for error in report['errors']:
            print(error)
            if args.templates and error.startswith('Provide a glyph mask for '):
                args.templates.mkdir(parents=True,exist_ok=True)
                id=error.split('U+',1)[1].split(' ',1)[0].zfill(4)
                out=args.templates/('U'+id+'.png')
                if not out.exists():Image.new('RGBA',tuple(reference['donorCell']),(255,255,255,0)).save(out)
        if report['errors']:sys.exit(1)
    elif args.command=='check':
        print(json.dumps(validate(pack,cat),indent=2))
    elif args.command=='build':
        sys.path.insert(0,str(ROOT/'tools'))
        from preview_build import preview
        preview(w,target,tool(args.builder),(args.output or target/'preview.cci').resolve())
    else:
        file,checksum,_=package(pack,cat,args.qa or target/'QA.md',args.out)
        print(file.resolve());print('SHA-256',checksum)
        print('Submit at https://github.com/darkenedforest/tongari-3ds-language-pack-standard/issues/new?template=language-pack.yml')

if __name__=='__main__':
    main()
