"""Exercise the actual ABC key-loader, label pointers and UTF-16 insertion code."""
import argparse,json,struct
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
from pack_typography import BASE,KEY_TABLE,STRIDE

def verify(code_path,keyboard,active=None):
    code=code_path.read_bytes();u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(BASE,0x800000);u.mem_write(BASE,code)
    menu,stack=0x800000,0x88e000
    def put32(p,v):u.mem_write(p,struct.pack('<I',v))
    def get32(p):return struct.unpack('<I',u.mem_read(p,4))[0]
    def get16(p):return struct.unpack('<H',u.mem_read(p,2))[0]
    def step(a,b):
        u.emu_start(a,b,count=100000)
        assert u.reg_read(UC_ARM_REG_PC)==b
    def table(site,mode):
        u.mem_write(menu+0x38,bytes([mode]));u.reg_write(UC_ARM_REG_R5,menu);u.reg_write(UC_ARM_REG_SP,stack)
        step(site,site+4);return u.reg_read(UC_ARM_REG_R1)
    if active is not None:
        put32(0x614000,0);assert table(0x262654,0)==KEY_TABLE
        put32(0x614000,active)
    custom=table(0x262654,0);assert custom!=KEY_TABLE
    assert table(0x262940,0)==custom+4*STRIDE
    for restricted in (2,3):
        assert table(0x262654,restricted)==KEY_TABLE and table(0x262940,restricted)==KEY_TABLE+4*STRIDE
    # The only stub is the visual width test. The actual key press and string
    # append instructions run on the original name-entry object and buffer.
    def accept_width(cpu,addr,size,data):
        cpu.reg_write(UC_ARM_REG_R0,1);cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
    u.hook_add(UC_HOOK_CODE,accept_width,begin=0x265bf4,end=0x265bf4)
    written=0
    for case,tab in [('upper',2),('lower',10)]:
        u.reg_write(UC_ARM_REG_R5,menu);u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_R0,0x66666667)
        put32(stack+0x64,custom+2*STRIDE);u.mem_write(menu+0x38,bytes(1))
        if case=='upper':step(0x262710,0x262758)
        else:
            u.reg_write(UC_ARM_REG_R1,0);u.reg_write(UC_ARM_REG_R2,50);u.reg_write(UC_ARM_REG_R9,custom+4*STRIDE)
            step(0x2626cc,0x26270c)
        for i,ch in enumerate(''.join(keyboard[case])):
            y,x=divmod(i,10);expect=ord(ch)
            assert get16(menu+0x56+i*8)==expect
            # The label renderer dereferences this same row/column pointer.
            assert get16(get32(custom+tab*STRIDE+4*(x*6+y)))==expect
            if ch==' ':continue
            u.mem_write(0x5ff814,bytes(16));u.mem_write(menu+0x42,struct.pack('<hh',x,y))
            u.reg_write(UC_ARM_REG_R0,menu);u.reg_write(UC_ARM_REG_SP,stack)
            step(0x265dfc,0x265ff8);assert get16(0x5ff814)==expect and get16(0x5ff816)==0
            written+=1
    print('Both case layers matched the renderer; verified',written,'native UTF-16 key insertions and both restricted-mode tables.')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('code',type=Path);p.add_argument('input',type=Path);p.add_argument('--active',type=int)
    args=p.parse_args();verify(args.code,json.loads(args.input.read_text('utf8'))['keyboard'],args.active)
