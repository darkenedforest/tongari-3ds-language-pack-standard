"""Keep the bag's hour calculation and native time panes in agreement."""
import struct

BASE = 0x100000
HOUR = 0x2ecdb8
STUB = 0x562c00
PANES = {10:77, 11:88, 12:106, 13:117, 14:128, 15:139, 16:150}


def set_layout(raw, bclyt):
    changed = bytearray(raw)
    found = set()
    for kind, pos, size in bclyt.sections(raw):
        if kind != b'pan1' or size < 0x4c:
            continue
        name = raw[pos+12:pos+36].split(b'\0',1)[0]
        for number, original in PANES.items():
            if name == f'Pos_date_num_{number:02d}'.encode():
                if number in found or struct.unpack_from('<f',raw,pos+0x24)[0] != original:
                    raise ValueError('Unexpected time pane '+name.decode())
                found.add(number)
                struct.pack_into('<f',changed,pos+0x24,original-(1000 if number < 12 else 4))
    if found != set(PANES):
        raise ValueError('Missing bag time panes')
    return changed


def install(code, formats, active_address=None):
    if not formats or any(f not in ('12h','24h') for f in formats):
        raise ValueError('Invalid clock format')
    if '24h' not in formats:
        return code
    if struct.unpack_from('<I',code,HOUR-BASE)[0] != 0xe1a021a2:
        raise ValueError('Unexpected bag hour instruction')
    result = bytearray(code)
    if '12h' not in formats:
        struct.pack_into('<I',result,HOUR-BASE,0xe3a02000)
        return result
    if not active_address or len(formats)>200:
        raise ValueError('Missing active language for the clock')
    def branch(src,dst):
        return 0xea000000 | (((dst-src-8)//4)&0xffffff)
    # Preserve registers and flags. LSR by 3 gives the original quotient.
    # LSR by 32 gives zero, leaving the original 0..23 hour in the display.
    words=(0xe92d0009,0xe59f0014,0xe5903000,0xe28f0010,0xe7d03003,
           0xe1a02332,0xe8bd0009,branch(STUB+28,HOUR+4),active_address)
    body=struct.pack('<9I',*words)+bytes(32 if f=='24h' else 3 for f in formats)
    start=STUB-BASE
    if any(result[start:start+len(body)]) or start+len(body)>len(result):
        raise ValueError('Bag clock overlaps existing code')
    result[start:start+len(body)] = body
    struct.pack_into('<I',result,HOUR-BASE,branch(HOUR,STUB))
    return result
