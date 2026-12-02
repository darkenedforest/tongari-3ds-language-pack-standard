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
    a=sub.add_parser('reference');a.add_argument('--profile',choices=['en','it','base'],required=True)
    a=sub.add_parser('lookup');a.add_argument('id');a.add_argument('--profile',choices=['en','it','base'],default='en')
    for cmd in ('explain','image'):
        a=sub.add_parser(cmd)
        a.add_argument('id')
        a.add_argument('--profile', choices=['en','it','base'],default='en')
        if cmd=='image': a.add_argument('output',type=Path)
    for cmd in ('check','build','deliver'):
        a=sub.add_parser(cmd)
        a.add_argument('--locale',required=True)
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
    os.environ['TONGARI_CODE_MAP']=str(w/'code-text.json')
    def reference(profile):
        generator=hashlib.sha256()
        inputs=sorted((ROOT/'tools').glob('*.mjs'))+sorted((ROOT/'tools').glob('*.py'))
        inputs += [ROOT/'validate.mjs',ROOT/'docs/reference-term-links.json',ROOT/'docs/inventory.json',ROOT/'docs/tarc-inventory-verified.json']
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
    if args.command=='lookup':
        source=reference(args.profile);entries=json.loads((source/'catalog.json').read_text('utf8'))['entries']
        target=next((r for r in entries if r['id']==args.id),None)
        if target is None:raise ValueError('Target absent from this reference profile: '+args.id)
        with (source/'pack/strings.tsv').open(encoding='utf8') as rows:
            text=next((row.partition('\t')[2].rstrip('\n') for row in rows if row.startswith(args.id+'\t')),None)
        uses=[e['id'] for e in entries if args.id in e.get('termIds',[])]
        print(json.dumps({'target':target,'text':text,'linkedRecords':uses},ensure_ascii=False,indent=2));return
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
            m.update(locale=args.locale,displayName=args.name,credits=args.credit,rightsNotes=args.rights)
            manifest.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            validate(staged/'pack',staged/'catalog.json')
            os.rename(staged,target)
        print(target)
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
