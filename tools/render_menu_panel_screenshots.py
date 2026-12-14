#!/usr/bin/env python3
"""Run the installed ARM draw function with a host SDL adapter to save previews."""
import argparse
from io import BytesIO
from pathlib import Path
import tempfile
from PIL import Image, ImageDraw, ImageFont
from add_transition_screens import ROOT, load_patcher
from build_menu_panel import build
from menu_simulator import MenuMachine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--oem', required=True, type=Path)
    args = parser.parse_args()
    patcher = load_patcher()
    fs = patcher['Ext2'](bytearray(args.oem.read_bytes()))
    font = fs.read(fs.lookup('/vendor/bin/default.ttf'))
    native = fs.read(fs.lookup('/vendor/bin/romenu.bin.panel-base'))
    if not native:
        raise ValueError('Expected a panel-enabled OEM image with saved base menu')
    fonts = {i: ImageFont.truetype(BytesIO(font),size) for i,size in ((1,22),(2,30),(3,44))}
    with tempfile.TemporaryDirectory() as temp:
        base, binary = Path(temp)/'base.bin',Path(temp)/'menu.bin'
        base.write_bytes(native)
        report = build(base,binary)
        root_entries = [(0,'Atari cartridge menu (original)','MENU',-1,''),
                        (0,'Backup cartridge to USB','',-1,''),
                        (2,'usb0','DIR',870,'/media/usb0')]
        scenarios = [(key,'/media',root_entries,selected,None)
                     for selected,key in enumerate(('cartridge','backup','usb'))]
        folder_entries = [(1,'Back','MENU',-1,'')]+[
            (2,name,'DIR',count,'/media/usb0/'+name)
            for name,count in (('Atari 2600',800),('Atari 7800',68),('ROM Backups',2))]
        for index,(name,key) in enumerate((('Atari 2600','folder-atari-2600'),
                                           ('Atari 7800','folder-atari-7800'),
                                           ('ROM Backups','folder-rom-backups'))):
            scenarios.append((key,'/media/usb0',folder_entries,index+1,name))
        for key,current,entries,selected,folder_art in scenarios:
            machine = MenuMachine(binary,dict(report['exports'],draw=0x22cb0))
            machine.files['/tmp/romenu-drives.tsv'] = b'/media/usb0\tLexar\n'
            if folder_art:
                path='/media/usb0/'+folder_art+'/'+folder_art+'.png'
                machine.files[path]=b'folder icon'
            machine.write(0x44fac,len(entries))
            machine.write(0x44b98,selected)
            for addr,value in ((0x44b84,1),(0x44b88,3),(0x44b8c,2),(0x44b90,1)):
                machine.write(addr,value)
            machine.u.mem_write(0x44b94,b'\x01')
            machine.u.mem_write(0x44980,b'/media\0')
            machine.u.mem_write(0x44da4,current.encode()+b'\0')
            import struct
            for index,(kind,name,tag,count,path) in enumerate(entries):
                machine.u.mem_write(machine.entries+924*index,struct.pack('<i300s16si600s',kind,name.encode(),tag.encode(),count,path.encode()))
            machine.call('draw',[])
            screen = Image.new('RGBA',(1280,720),(0,0,0,255))
            draw = ImageDraw.Draw(screen)
            for op in machine.ops:
                if op[0]=='rect':
                    _,(x,y,w,h),color = op
                    draw.rectangle((x,y,x+w-1,y+h-1),fill=color)
                elif op[0]=='text':
                    _,value,font_id,x,y,color,maxwidth,center = op
                    face = fonts.get(font_id,fonts[1])
                    while maxwidth>0 and value and draw.textlength(value,font=face)>maxwidth:
                        value = value[:-1]
                    if center:
                        x -= round(draw.textlength(value,font=face)/2)
                    rgba = (color&255,(color>>8)&255,(color>>16)&255,255)
                    draw.text((x,y),value,font=face,fill=rgba,anchor='lt')
                elif op[0]=='image':
                    _,path,(x,y,w,h),tint = op
                    name=Path(path).name.replace('romenu-icon-','')
                    asset=ROOT/'examples'/('menu-icons' if path.startswith('/oem/') else 'folder-icons')/name
                    icon = Image.open(asset).convert('RGBA')
                    alpha = icon.getchannel('A')
                    icon = Image.new('RGBA',icon.size,(*tint,255))
                    icon.putalpha(alpha)
                    icon = icon.resize((w,h),Image.Resampling.LANCZOS)
                    screen.alpha_composite(icon,(x,y))
            out = ROOT/'docs/images'/(f'{key}.png' if key.startswith('folder-') else f'menu-panel-{key}.png')
            screen.convert('RGB').save(out)
            if key=='usb':
                screen.convert('RGB').save(ROOT/'docs/images/main-menu-preview.png')
            print(out)


if __name__=='__main__':
    main()
