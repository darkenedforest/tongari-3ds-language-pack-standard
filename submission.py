"""Package or receive one validated translation. Requires Python 3.10+ and Node."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parent
def sha(blob):return hashlib.sha256(blob).hexdigest()
def validate(pack,catalog):
    check=subprocess.run(['node',ROOT/'validate.mjs',pack,catalog],capture_output=True,text=True,encoding='utf8')
    if check.returncode:raise ValueError(check.stdout[:2000] or check.stderr[:2000])
    return json.loads(check.stdout)
def package(pack,catalog,qa,directory):
    report=validate(pack,catalog);manifest=json.loads((pack/'manifest.json').read_text('utf8'))
    if manifest['schema']!=2:raise ValueError('New submissions require menu and keyboard metadata. Run author.py upgrade --locale LOCALE first.')
    directory.mkdir(exist_ok=True,parents=True)
    files=[p for p in sorted(pack.rglob('*')) if p.is_file()]
    hashes={'pack/'+p.relative_to(pack).as_posix():sha(p.read_bytes()) for p in files}
    notes=qa.read_bytes() if qa and qa.is_file() else b'Runtime QA has not been recorded.\n'
    hashes['QA.md']=sha(notes)
    receipt={'schema':1,'game':manifest['game'],'locale':manifest['locale'],'catalogSha256':manifest['catalogSha256'],'pendingTerminology':report['pendingTerminology'],'files':hashes}
    def add(z,name,data):
        entry=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
        entry.compress_type=zipfile.ZIP_DEFLATED
        entry.external_attr=(stat.S_IFREG|0o644)<<16
        z.writestr(entry,data)
    with tempfile.TemporaryDirectory(prefix='.pack-',dir=directory) as td:
        tmp=Path(td)/'bundle.zip'
        with zipfile.ZipFile(tmp,'x') as z:
            add(z,'submission.json',(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
            add(z,'QA.md',notes)
            for p in files:add(z,'pack/'+p.relative_to(pack).as_posix(),p.read_bytes())
        digest=sha(tmp.read_bytes())
        out=directory/f"tongari4-{manifest['locale']}-{digest[:12]}.zip"
        if out.exists():
            if sha(out.read_bytes())!=digest:raise ValueError('Output filename collision')
        else:os.rename(tmp,out)
    return out,digest,report
def receive(archive,catalog,destination):
    if destination.exists():raise ValueError('Choose a new receipt directory')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.receive-',dir=destination.parent) as td:
        root=Path(td)/'verified';root.mkdir()
        with zipfile.ZipFile(archive) as z:
            entries=z.infolist();allowed={'submission.json','QA.md','pack/strings.tsv','pack/manifest.json','pack/terminology.tsv','pack/input.json'}
            trusted=catalog.read_bytes();schema=json.loads(trusted)
            allowed.update('pack/art/'+d['id']+'.png' for d in schema['entries'] if d['kind']=='image')
            seen=set()
            for e in entries:
                if (e.filename not in allowed and not re.fullmatch(r'pack/glyphs/U[0-9A-F]{4}\.png',e.filename)) or e.filename in seen or stat.S_ISLNK(e.external_attr>>16):raise ValueError('Unexpected or duplicate ZIP entry '+e.filename)
                if e.file_size>16*1024*1024:raise ValueError('Oversized entry '+e.filename)
                seen.add(e.filename)
            if not {'submission.json','QA.md','pack/manifest.json','pack/strings.tsv'}<=seen:raise ValueError('Incomplete submission')
            receipt=json.loads(z.read('submission.json'))
            if receipt.get('schema')!=1 or receipt.get('game')!='00040000000B4A00' or receipt.get('catalogSha256')!=sha(trusted) or set(receipt.get('files',{}))!=seen-{'submission.json'}:raise ValueError('Submission receipt mismatch')
            for name,expected in receipt['files'].items():
                data=z.read(name)
                if sha(data)!=expected:raise ValueError('Changed submission entry '+name)
                path=root/PurePosixPath(name);path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
        (root/'catalog.json').write_bytes(trusted)
        report=validate(root/'pack',root/'catalog.json')
        if report['locale']!=receipt['locale']:raise ValueError('Locale mismatch')
        os.rename(root,destination)
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);c=p.add_subparsers(dest='cmd',required=True)
    a=c.add_parser('create');a.add_argument('pack',type=Path);a.add_argument('catalog',type=Path);a.add_argument('--qa',type=Path);a.add_argument('--out',type=Path,default=Path('dist'))
    a=c.add_parser('receive');a.add_argument('zip',type=Path);a.add_argument('catalog',type=Path);a.add_argument('output',type=Path)
    args=p.parse_args()
    if args.cmd=='create':
        file,digest,_=package(args.pack,args.catalog,args.qa,args.out)
        print(file.resolve());print('SHA-256',digest);print('Submit at https://github.com/darkenedforest/tongari-3ds-language-pack-standard/issues/new?template=language-pack.yml')
    else:print(json.dumps(receive(args.zip,args.catalog,args.output)))
