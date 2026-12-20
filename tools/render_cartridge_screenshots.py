#!/usr/bin/env python3
"""Create cartridge-menu and backup-process documentation images."""
import argparse
from io import BytesIO
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from PIL import Image, ImageDraw, ImageFont
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
from add_transition_screens import ROOT, load_patcher


def cartridge_frame(binary, font_bytes, connected=(), owner='Alex'):
    """Run the installed original no-cartridge screen's drawing routine."""
    u=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    for address,size in ((0x10000,0x200000),(0x500000,0x1000),(0x600000,0x1000),(0x700000,0x10000)):
        u.mem_map(address,size)
    with BytesIO(binary) as handle:
        elf=ELFFile(handle)
        for segment in elf.iter_segments():
            if segment['p_type']=='PT_LOAD':u.mem_write(segment['p_vaddr'],segment.data())
    u.reg_write(UC_ARM_REG_C1_C0_2,0xf<<20)
    u.reg_write(UC_ARM_REG_FPEXC,1<<30)
    u.mem_write(0x38228,struct.pack('<II',0x500004,0x500000))
    u.mem_write(0x2d20c,struct.pack('<I',1))
    u.reg_write(UC_ARM_REG_SP,0x70ff00)
    u.reg_write(UC_ARM_REG_LR,0x600000)
    u.reg_write(UC_ARM_REG_R0,0x500100)
    fonts={0x500000:ImageFont.truetype(BytesIO(font_bytes),14),
           0x500004:ImageFont.truetype(BytesIO(font_bytes),24)}
    image=Image.new('RGB',(1280,720),'black')
    drawing=ImageDraw.Draw(image)
    labels=[]
    def string(address):
        data=bytearray()
        while len(data)<4096:
            char=bytes(u.mem_read(address+len(data),1))
            if char==b'\0':return data.decode('utf-8')
            data+=char
        raise ValueError('Unterminated menu text')
    def hook(emu,address,size,data):
        if address==0x600000:emu.emu_stop();return
        r0,r1,r2,r3=[emu.reg_read(reg) for reg in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)]
        result=0
        if address==0x172f4:
            result=3000;emu.reg_write(UC_ARM_REG_R1,0)
        elif address in (0x14b84,0x11b58,0x11d20,0x17354):
            pass
        elif address==0x11c24:
            emu.mem_write(r0,string(r1).encode()+b'\0')
        elif address==0x11e64:
            result=0 if string(r0) in connected else 0xffffffff
        elif address==0x11f18:
            value=owner if owner is not None and emu.reg_read(UC_ARM_REG_R9)==580 else string(r1)
            face=fonts[r0]
            width=round(face.getlength(value));height=sum(face.getmetrics())
            emu.mem_write(r2,struct.pack('<I',width));emu.mem_write(r3,struct.pack('<I',height))
        elif address==0x1abe8:
            sp=emu.reg_read(UC_ARM_REG_SP);pointer,surface=struct.unpack('<II',emu.mem_read(sp,8))
            value=owner if owner is not None and r1==580 else string(pointer)
            color=tuple(bytes(emu.mem_read(r3,3)))
            drawing.text((r0,r1),value,font=fonts[r2],fill=color,anchor='lt')
            labels.append(value)
        else:return
        emu.reg_write(UC_ARM_REG_R0,result)
        emu.reg_write(UC_ARM_REG_PC,emu.reg_read(UC_ARM_REG_LR))
    u.hook_add(UC_HOOK_CODE,hook)
    u.emu_start(0x1a54c,0x600004,count=100000)
    assert u.reg_read(UC_ARM_REG_PC)==0x600000,'Cartridge draw did not return'
    assert 'No Game Detected' in labels
    if owner is not None:
        assert owner in labels,'Expected personalized cartridge firmware'
    return image,labels


def backup_frames(menu, message, return_code):
    """Capture the original shell screen function's bands without invoking a reader."""
    found=re.search(r'(?ms)^dump_cartridge_to_usb\(\) \{.*?^\}',menu)
    if not found:raise ValueError('OEM image lacks cartridge backup support')
    with tempfile.TemporaryDirectory(prefix='atari-backup-screens-') as temp:
        work=Path(temp)
        reader=work/'romenu_dump.sh'
        reader.write_text('#!/bin/bash\nprintf "%s\\n" "$SCREENSHOT_RESULT"\nexit "$SCREENSHOT_RC"\n')
        reader.chmod(0o755)
        output=work/'bands'
        script='''BIN=$SCREENSHOT_BIN
kick_display() { :; }
log() { :; }
sleep() { :; }
render() { cat >> "$SCREENSHOT_BANDS"; printf '\\036\\n' >> "$SCREENSHOT_BANDS"; }
'''+found.group()+'\ndump_cartridge_to_usb\n'
        env=dict(os.environ,SCREENSHOT_BIN=temp,SCREENSHOT_BANDS=str(output),
                 SCREENSHOT_RESULT=message,SCREENSHOT_RC=str(return_code))
        subprocess.run(['/bin/bash'],input=script,text=True,env=env,check=True)
        return [frame for frame in output.read_text().split('\x1e\n') if frame.strip()]


def draw_bands(bands,menu,font_bytes):
    palette={}
    for color,kind,style in re.findall(r'colour ([0-9a-fA-F]{6}); ([FB]GC)\[([a-z])\]=\$REPLY',menu):
        palette[kind,style]='#'+color
    glyphs={int(code,16):glyph for code,glyph in
            (line.split() for line in font_bytes.decode().splitlines() if line.strip())}
    image=Image.new('RGB',(1280,720),palette['BGC','n'])
    draw=ImageDraw.Draw(image)
    for line in bands.splitlines():
        y,style,text=line.split('\t',2);y=int(y)
        draw.rectangle((0,y,1279,min(719,y+31)),fill=palette['BGC',style])
        for column,char in enumerate(text[:80]):
            glyph=glyphs.get(ord(char),glyphs[63])
            for row in range(16):
                value=int(glyph[row*2:row*2+2],16)
                for bit in range(8):
                    if value & (1<<(7-bit)):
                        x=column*16+bit*2;top=y+row*2
                        draw.rectangle((x,top,x+1,top+1),fill=palette['FGC',style])
    return image


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--oem',required=True,type=Path)
    parser.add_argument('--owner',default='Alex',help='Name shown in the documentation images')
    parser.add_argument('--version-preview',action='store_true',
                        help='Render only the installed firmware version screen, without replacing a message')
    args=parser.parse_args()
    p=load_patcher();fs=p['Ext2'](bytearray(args.oem.read_bytes()))
    font=fs.read(fs.lookup('/vendor/bin/default.ttf'))
    stock=fs.read(fs.lookup('/vendor/bin/dmenu2.bin'))
    target=ROOT/'docs/images';target.mkdir(exist_ok=True)
    if args.version_preview:
        image,labels=cartridge_frame(stock,font,owner=None)
        assert 'USB Menu v'+p['PATCH_VERSION'] in labels,'Expected current patch-version label'
        path=target/'cartridge-menu-version.png';image.save(path);print(path)
        return
    menu=fs.read(fs.lookup('/vendor/bin/dmenu.bin')).decode()
    bitmap_font=fs.read(fs.lookup('/vendor/bin/romenu_font.txt'))
    states=[('no-usb',()),('usb-connected',('/sys/bus/usb/devices/1-1',)),
            ('usb-drive',('/sys/bus/usb/devices/1-1','/sys/block/sda'))]
    for state,connected in states:
        image,labels=cartridge_frame(stock,font,connected,args.owner)
        path=target/f'cartridge-menu-{state}.png';image.save(path);print(path)
    saved='Saved: cartridge-50ec5067119fb62f0a5d91f67eb545c5.a78'
    stages=backup_frames(menu,saved,0)
    error='No cartridge detected. Insert it firmly, then choose Backup cartridge to USB.'
    errors=backup_frames(menu,error,1)
    for name,bands in [('reading',stages[0]),('saved',stages[1]),('no-cartridge',errors[1])]:
        path=target/f'backup-{name}.png';draw_bands(bands,menu,bitmap_font).save(path);print(path)


if __name__=='__main__':
    main()
