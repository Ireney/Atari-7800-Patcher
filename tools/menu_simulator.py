"""ARM renderer harness with filesystem/SDL boundaries supplied by the host."""
import struct
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *

class MenuMachine:
    def __init__(self, binary, exports, config=''):
        self.u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        self.u.reg_write(UC_ARM_REG_C1_C0_2, 0xf << 20)
        self.u.reg_write(UC_ARM_REG_FPEXC, 1 << 30)
        self.u.mem_map(0x10000, 0x100000)
        self.u.mem_map(0x200000, 0x100000)
        self.u.mem_map(0x300000, 0x200000)
        with binary.open('rb') as handle:
            for segment in ELFFile(handle).iter_segments():
                if segment['p_type'] == 'PT_LOAD':
                    self.u.mem_write(segment['p_vaddr'], segment.data())
        self.exports, self.draws, self.images, self.copies = exports, [], [], []
        self.exit_code = None
        self.ticks = 1000
        self.root_selected = 0
        self.root_entries = [(0,"Atari cartridge menu (original)","MENU",-1,"")]
        self.entered = []
        self.rectangles = []
        self.presents = 0
        self.ops = []
        self.color = (0,0,0,255)
        self.current_image = None
        self.surface_pixels = 0x3f2000
        self.surface_layout = "RGBA"
        self.image_tint = (255,255,255)
        self.textures = {}
        self.bad_images = set()
        self.files = {'/tmp/romenu-drives.tsv': b'/media/usb0\tATARI GAMES\n/media/usb1\tSECOND DRIVE\n',
                      '/media/usb0/atari-menu.ini': config.encode()}
        self.descriptors = {}
        self.entries = 0x300000
        self.write(0x44fa4, self.entries)
        self.write(0x44fac, 1)
        self.write(0x44b98, 0)
        self.write(0x44b90, 1)
        self.u.hook_add(UC_HOOK_CODE, self.hook)

    def write(self, address, value):
        self.u.mem_write(address, struct.pack('<I', value & 0xffffffff))

    def string(self, address):
        result = bytearray()
        while len(result) < 4096:
            c = bytes(self.u.mem_read(address+len(result), 1))
            if c == b'\0':
                return result.decode('utf-8')
            result += c
        raise AssertionError('Unterminated string')

    def entry(self, kind=2, name='usb0', path='/media/usb0', count=870, tag='DIR'):
        data = struct.pack('<i300s16si600s', kind, name.encode(), tag.encode(), count, path.encode())
        self.u.mem_write(self.entries, data)

    def hook(self, u, address, size, data):
        if address == 0x10000:
            u.emu_stop()
            return
        regs = [u.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        r0,r1,r2,r3 = regs
        sp = u.reg_read(UC_ARM_REG_SP)
        result = 0
        if address == 0x222c8:
            self.exit_code=r0;u.emu_stop();return
        elif address == 0x24418:
            self.files[self.string(r0)]=self.string(r1).encode()
        elif address == 0x24610:
            result=self.ticks
        elif address == 0x24650:
            import re
            match=re.match(r'\s*([+-]?\d+)',self.string(r0));result=int(match.group(1)) if match else 0
        elif address == 0x24770:
            u.mem_write(r0,bytes(u.mem_read(r1,r2)));result=r0
        elif address == 0x24520:
            u.mem_write(r0,bytes([r1&255])*r2);result=r0
        elif address == 0x22320:
            # Navigation filesystem boundary: a minimal root populated by the host.
            path=self.string(r0);self.entered.append(path)
            u.mem_write(0x44da4,path.encode()+b'\0')
            for i,(kind,name,tag,count,entry_path) in enumerate(self.root_entries):
                u.mem_write(self.entries+i*924,struct.pack('<i300s16si600s',kind,name.encode(),tag.encode(),count,entry_path.encode()))
            self.write(0x44fac,len(self.root_entries));self.write(0x44fb0,256);self.write(0x44b98,self.root_selected);self.write(0x44da0,0)
        elif address == 0x23fec:
            y,maxwidth,center = struct.unpack('<III', u.mem_read(sp,12))
            self.draws.append((self.string(r1),r3,y,r2,maxwidth,center))
            self.ops.append(("text", self.string(r1),r0,r3,y,r2,maxwidth,center))
        elif address == 0x24510:  # snprintf
            fmt = self.string(r2)
            values = [r3]+list(struct.unpack('<8I',u.mem_read(sp,32)))
            args = []
            import re
            for spec,value in zip(re.findall('%[sd]',fmt),values):
                args.append(self.string(value) if spec == '%s' else (value if value < 0x80000000 else value-0x100000000))
            rendered = (fmt % tuple(args)).encode()
            u.mem_write(r0,rendered[:max(0,r1-1)]+b'\0')
            result = len(rendered)
        elif address == 0x24530:
            a,b = self.string(r0)[:r2],self.string(r1)[:r2]
            result = (a>b)-(a<b)
        elif address in (0x245f0,0x246e0):
            value=self.string(r0).encode()
            needle=bytes([r1&255])
            index=value.find(needle) if address==0x245f0 else value.rfind(needle)
            result=r0+index if index>=0 else 0
        elif address == 0x246b0:
            result=len(self.string(r0).encode())
        elif address == 0x24600:
            a,b = self.string(r0),self.string(r1)
            result = (a>b)-(a<b)
        elif address == 0x245c0:
            name = self.string(r0)
            if name in self.files:
                result = len(self.descriptors)+3
                self.descriptors[result] = self.files[name]
            else:
                result = -1
        elif address == 0x245d0:
            payload = self.descriptors[r0][:r2]
            u.mem_write(r1,payload)
            result = len(payload)
        elif address == 0x245e0:
            pass
        elif address == 0x24710:
            name = self.string(r0)
            self.images.append(name)
            self.current_image = name
            if name.endswith('missing.png') or name in self.bad_images:
                result = 0
            else:
                result = 0x3f0000
                format_address = 0x3f1000
                red,blue,red_shift,blue_shift = (0xff,0xff0000,0,16) if self.surface_layout=='RGBA' else (0xff0000,0xff,16,0)
                palette_address = 0x3f3000 if self.surface_layout=='palette' else 0
                u.mem_write(format_address,struct.pack('<II4B4I8B',0,palette_address,32,4,0,0,
                            red,0xff00,blue,0xff000000,0,0,0,0,red_shift,8,blue_shift,24))
                if palette_address:
                    u.mem_write(palette_address,struct.pack('<II',2,0x3f3100))
                    u.mem_write(0x3f3100,bytes.fromhex('ffffffff ffffff80'))
                u.mem_write(result,struct.pack('<6I',0,format_address,2,2,8,self.surface_pixels))
                u.mem_write(self.surface_pixels,bytes.fromhex('ffffffff ffffff80 ffffff00 ffffff40'))
        elif address == 0x24720:
            self.image_tint = tuple(u.mem_read(self.surface_pixels,3))
            result = 0xbeef+len(self.textures)
            self.textures[result] = (self.current_image,self.image_tint)
        elif address == 0x24740:
            self.copies.append(struct.unpack('<4i',u.mem_read(r3,16)))
            image_name,tint = self.textures[r1]
            self.ops.append(('image',image_name,self.copies[-1],tint))
        elif address == 0x246d0:
            self.rectangles.append(struct.unpack('<4i',u.mem_read(r1,16)))
            self.ops.append(('rect',self.rectangles[-1],self.color))
        elif address == 0x246c0:
            alpha = struct.unpack('<I',u.mem_read(sp,4))[0]
            self.color = (r1,r2,r3,alpha)
        elif address == 0x24700:
            self.textures.pop(r0,None)
        elif address == 0x24750:
            self.presents += 1
        elif address not in (0x246c0,0x24730,0x24700):
            return
        u.reg_write(UC_ARM_REG_R0,result & 0xffffffff)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))

    def call(self, name, args):
        sp = 0x2f0000
        self.u.reg_write(UC_ARM_REG_SP,sp)
        self.u.reg_write(UC_ARM_REG_LR,0x10000)
        for index,value in enumerate(args):
            if index < 4:
                self.u.reg_write((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)[index],value)
            else:
                self.write(sp+4*(index-4),value)
        self.u.emu_start(self.exports[name],0x10004,count=1000000)
        if self.exit_code is not None:return
        assert self.u.reg_read(UC_ARM_REG_PC) == 0x10000, 'ARM hook did not return'
        assert self.u.reg_read(UC_ARM_REG_SP) == sp, 'ARM stack not preserved'

    def label(self, value='usb0  (870)'):
        self.u.mem_write(0x310000,value.encode()+b'\0')
        self.call('menu_text',[1,0x310000,0xffeeeeee,190,95,638,0])

    def panel(self):
        self.call('menu_present',[1])
        return [value[0] for value in self.draws]
