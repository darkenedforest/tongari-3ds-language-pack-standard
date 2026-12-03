"""Read and rebuild the game's TCHNK clothing textures and their alternate copies."""
from collections import defaultdict
import hashlib
import struct

from PIL import Image


def describe(raw):
    fmt, width, height, total = struct.unpack_from('<4I', raw)
    formats = {3: ('ETC1A4', 1), 5: ('RGBA5551', 2)}
    if fmt not in formats or min(width,height) < 8 or width % 8 or height % 8:
        raise ValueError('Unknown clothing texture layout')
    native, stride = formats[fmt]
    if total != len(raw) or total != 16 + width*height*stride:
        raise ValueError('Clothing texture length differs from its header')
    return ('',width,height,native,16,total-16)


def scan(resources, codec, art_dir, supplied, requested, preview):
    entries, edits, applied = [], {}, set()
    by_name = defaultdict(list)
    images = {}
    replacements = {}
    for slot, surface, name, raw in resources:
        texture = describe(raw)
        _, w, h, fmt, _, _ = texture
        ident = 'art.' + hashlib.sha256(surface.encode()).hexdigest()[:24]
        entries.append(dict(id=ident,kind='image',surface=surface,required=False,width=w,height=h))
        by_name[name].append(slot)
        images[slot] = (name,raw,texture,ident)
        if ident == requested and preview:
            codec.decode(raw,texture).save(preview)
        if ident in supplied:
            with Image.open(art_dir/(ident+'.png')) as png:
                if png.size != (w,h):
                    raise ValueError('Clothing texture dimensions '+ident)
                replacement = png.convert('RGBA')
            applied.add(ident)
            if replacement.tobytes() != codec.decode(raw,texture).convert('RGBA').tobytes():
                replacements[slot] = replacement

    for slot, replacement in list(replacements.items()):
        name, _, tex, _ = images[slot]
        if tex[3] == 'ETC1A4' and not name.endswith('_r.tchnk'):
            other_name = name[:-6]+'_r.tchnk'
        elif tex[3] == 'RGBA5551' and name.endswith('_r.tchnk'):
            other_name = name[:-8]+'.tchnk'
        else:
            continue
        if len(by_name[name]) == len(by_name[other_name]) == 1:
            other, = by_name[other_name]
            _, _, alt, other_id = images[other]
            if alt[1:3] == tex[1:3] and alt[3] != tex[3] and other_id not in supplied:
                replacements[other] = replacement
    for slot, replacement in replacements.items():
        _, raw, texture, _ = images[slot]
        payload = codec.encode(replacement,raw,texture)
        if len(payload) != len(raw)-16:
            raise ValueError('Clothing texture encoder changed the payload length')
        edits[slot] = raw[:16]+payload
    return entries, edits, applied
