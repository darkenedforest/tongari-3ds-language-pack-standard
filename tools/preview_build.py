"""Assemble a single-language playtest image against the pinned common engine."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = 0x100000

def patch_labels(code, header, mapping, strings):
    if hashlib.sha256(code).hexdigest() != '3e8e2ec6bb03c14ac9a1a850f1cd8deb0a614ca6a8f44256a1e4acafd586eb3e':
        raise ValueError('English executable fingerprint mismatch')
    code, header = bytearray(code), bytearray(header)
    veneer = 0x55b000
    for target in mapping['targets']:
        original = target['source']
        stop = original
        while code[stop:stop+2] != bytes(2):
            stop += 2
        value = (strings.get(target['id'], code[original:stop].decode('utf-16le')) if target.get('legacyAddress') else strings[target['id']]).encode('utf-16le')
        if value == code[original:stop] and not target.get('repairEnglish'):
            continue
        if len(value) > max(stop-original, target['itBytes']):
            raise ValueError('Published text capacity exceeded: ' + target['id'])
        address = BASE + len(code)
        code.extend(value + bytes(2))
        for offset, expected in target['refs']:
            if struct.unpack_from('<I',code,offset)[0] != expected:
                raise ValueError('Unexpected string pointer')
            struct.pack_into('<I',code,offset,address)
        for offset, expected in target['adr']:
            site = BASE+offset
            if struct.unpack_from('<I',code,offset)[0] != expected or any(code[veneer-BASE:veneer-BASE+12]) or veneer+12>0x563000:
                raise ValueError('Unexpected string reference')
            register = (expected>>12)&15
            struct.pack_into('<III',code,veneer-BASE,0xe59f0000|(register<<12),0xea000000|(((site+4-veneer-12)//4)&0xffffff),address)
            struct.pack_into('<I',code,offset,(expected&0xf0000000)|0x0a000000|(((veneer-site-8)//4)&0xffffff))
            veneer += 12
    if len(code)>0x514000:
        size=len(code)-0x488000
        pages=(size+4095)//4096
        struct.pack_into('<II',header,0x34,pages,size)
        code.extend(bytes(pages*4096-size))
    return code,header

def preview(workspace, packroot, program, output):
    state=json.loads((workspace/'reference.json').read_text('utf8'))
    rom=Path(state['rom'])
    lock=json.loads((ROOT/'docs/release-lock.json').read_text('utf8'))
    with rom.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=lock['base']['sha256']:
            raise ValueError('Cartridge fingerprint mismatch')
    if output.exists():
        raise ValueError('Choose a new output path')
    output.parent.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(output.parent).free<2*1024**3:
        raise ValueError('Allow 2 GiB for the preview')
    with tempfile.TemporaryDirectory(prefix='tongari-preview-',dir=output.parent) as td:
        work=Path(td).resolve()
        ref=workspace/'en'
        def run(*args):
            subprocess.run([str(a) for a in args],cwd=work,check=True)
        run('node',ROOT/'tools/message-pack.mjs','compile',ref/'romfs/message/message.tarc',work/'message.tarc',packroot/'pack',packroot/'catalog.json',ROOT)
        run(sys.executable,ROOT/'tools/pack-assets.py','compile',ref,work/'overlay','--pack',packroot/'pack')
        def link(src,dst):
            try:os.link(src,dst)
            except OSError:shutil.copyfile(src,dst)
        shutil.copytree(ref/'romfs',work/'romfs',copy_function=link)
        # A solo preview includes the same expanded teacher menu as the installer.
        run('node',ROOT/'tools/event-features.mjs',workspace,work/'events.tarc','expanded')
        os.replace(work/'events.tarc',work/'romfs/script.tarc')
        run('node',ROOT/'tools/standard-menu-messages.mjs',workspace,work/'message.tarc',work/'menus.tarc','contributor','expanded')
        os.replace(work/'menus.tarc',work/'romfs/message/message.tarc')
        for file in (work/'overlay/romfs').rglob('*'):
            if file.is_file():
                os.replace(file,work/'romfs'/file.relative_to(work/'overlay/romfs'))
        shutil.copytree(ref/'exefs',work/'exefs')
        for name,alias in [('banner.bin','banner.bnr'),('icon.bin','icon.icn'),('logo.bin','logo.darc.lz')]:
            (work/'exefs'/name).rename(work/'exefs'/alias)
        mapping=json.loads((workspace/'code-text.json').read_text('utf8'))
        strings=json.loads((work/'overlay/code-text.json').read_text('utf8'))
        code,header=patch_labels((ref/'exefs/code.bin').read_bytes(),(ref/'exheader.bin').read_bytes(),mapping,strings)
        from pack_clock import install as install_clock
        manifest=json.loads((packroot/'pack/manifest.json').read_bytes())
        code=install_clock(code,[manifest.get('clockFormat','12h')])
        if (packroot/'pack/input.json').is_file():
            from pack_typography import install_keyboards
            keyboard=json.loads((packroot/'pack/input.json').read_text(encoding='utf8'))['keyboard']
            code,header=install_keyboards(code,header,[keyboard])
        (work/'exefs/code.bin').write_bytes(code)
        (work/'exheader.bin').write_bytes(header)
        run(program,'-xt017f','cci','original.cxi','manual.cfa','update.cfa',rom,'--header','ncsd.bin')
        run(program,'-xtf','cxi','original.cxi','--header','ncch.bin','--plain','plain.bin','--exefs','exefs.bin')
        (work/'original.cxi').unlink()
        run(program,'-xtf','exefs','exefs.bin','--header','exefshead.bin')
        run(program,'-cztf','exefs','exefs.bin','--header','exefshead.bin','--exefs-dir','exefs')
        run(program,'-ctf','romfs','romfs.bin','--romfs-dir','romfs')
        run(program,'-ctf','cxi','preview.cxi','--header','ncch.bin','--exh','exheader.bin','--plain','plain.bin','--exefs','exefs.bin','--romfs','romfs.bin','--not-encrypt')
        run(program,'-ct017f','cci','preview.cxi','manual.cfa','update.cfa','preview.cci','--header','ncsd.bin','--not-pad')
        os.rename(work/'preview.cci',output)
    print('Local playtest ROM',output)
