#!/usr/bin/env python3
"""Run the installed ARM draw function with a host SDL adapter to save previews."""
import argparse
import base64
import zlib
from io import BytesIO
from pathlib import Path
import tempfile
from PIL import Image, ImageDraw, ImageFont
from add_transition_screens import ROOT, load_patcher
from build_menu_panel import build
from menu_simulator import MenuMachine


def render_frame(machine, fonts):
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
            if name in ('atari2600.png','atari7800.png'):
                asset=ROOT/'examples/folder-icons'/('Atari '+name[5:9]+'.png')
            else:
                if name=='high_scores_backup.png':name='backup.png'
                if name=='high_scores_view.png':name='high_scores.png'
                asset=ROOT/'examples'/('menu-icons' if path.startswith('/oem/') else 'folder-icons')/name
            icon = Image.open(asset).convert('RGBA')
            alpha = icon.getchannel('A')
            icon = Image.new('RGBA',icon.size,(*tint,255))
            icon.putalpha(alpha)
            icon = icon.resize((w,h),Image.Resampling.LANCZOS)
            screen.alpha_composite(icon,(x,y))
    return screen.convert("RGB")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs=parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--oem', type=Path)
    inputs.add_argument('--firmware', type=Path)
    args = parser.parse_args()
    patcher = load_patcher()
    if args.oem:
        fs = patcher['Ext2'](bytearray(args.oem.read_bytes()))
        font = fs.read(fs.lookup('/vendor/bin/default.ttf'))
    else:
        raw = args.firmware.read_bytes()
        import hashlib
        if len(raw)!=patcher['EXPECT_SIZE'] or hashlib.md5(raw).hexdigest()!=patcher['EXPECT_MD5']:
            raise ValueError('Expected the supported original firmware')
        start=patcher['OFF']+patcher['OEM']
        fs=patcher['Ext2'](bytearray(raw[start:start+patcher['OEMLEN']]))
        font=fs.read(fs.lookup('/vendor/bin/default.ttf'))
    native=zlib.decompress(base64.b64decode(patcher['PANEL_BASE']))
    fonts = {i: ImageFont.truetype(BytesIO(font),size) for i,size in ((1,22),(2,30),(3,44))}
    with tempfile.TemporaryDirectory() as temp:
        base, binary = Path(temp)/'base.bin',Path(temp)/'menu.bin'
        base.write_bytes(native)
        report = build(base,binary)
        root_entries = [(0,'Atari cartridge menu (original)','MENU',-1,''),
                        (0,'Backup cartridge to USB','MENU',-1,''),
                        (4,'High scores','MENU',-1,'highscores'),
                        (2,'usb0','DIR',870,'/media/usb0')]
        scenarios = [(key,'/media',root_entries,selected,None)
                     for selected,key in enumerate(('cartridge','backup','high-scores','usb'))]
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
            screen = render_frame(machine,fonts)
            out = ROOT/'docs/images'/(f'{key}.png' if key.startswith('folder-') else f'menu-panel-{key}.png')
            screen.convert('RGB').save(out)
            if key=='usb':
                screen.convert('RGB').save(ROOT/'docs/images/main-menu-preview.png')
            print(out)
        score_scenarios = [
            ('high-scores-systems', [], 1, None),
            ('high-scores-2600', [1], 2, None),
            ('high-scores-7800', [2], 3, None),
            ('high-scores-drive', [1,2], 1, None),
            ('high-scores-backups', [2,3,1], 1, None),
            ('high-scores-confirm', [2,3,1,1], 0, None),
            ('high-scores-view', [2,1], 1, None),
            ('high-scores-preview', [2,3,1,1,2], 1, None),
            ('high-scores-saved', [], 0, 'Saved backup-000004 for Atari 2600.'),
            ('high-scores-restored', [], 0, 'Restored backup-000003 for Atari 7800. Recovery: backup-000005'),
            ('high-scores-empty', [], 0, 'Failed: No saved scores found for this console.'),
        ]
        for key, choices, selected, result in score_scenarios:
            machine=MenuMachine(binary,dict(report['exports'],draw=0x22cb0))
            machine.files['/tmp/romenu-drives.tsv']=b'/media/usb0\tLexar\n'
            machine.files['/tmp/romenu-highscores.tsv']=(b'S\t2600\t2\t65536\nS\t7800\t3\t67584\n'
                b'B\t7800\t0\tbackup-000003\t3\n')
            machine.u.mem_write(0x44980,b'/media\0');machine.u.mem_write(0x320000,b'/media\0')
            machine.call('menu_enter',[0x320000,0x320006])
            machine.write(0x44b98,1);machine.call('menu_act',[5])
            for choice in choices:
                machine.ticks+=500;machine.write(0x44b98,choice);machine.call('menu_act',[5])
                if machine.exit_code==20 and machine.files.get('/tmp/romenu-highscores-request',b'').split(b'\t')[0] in (b'view',b'preview'):
                    preview=machine.files['/tmp/romenu-highscores-request'].startswith(b'preview\t')
                    machine.exit_code=None;machine.files.pop('/tmp/romenu-highscores-request')
                    machine.files['/tmp/romenu-highscores.tsv']=(b'V\t1_0\tGalaga (mode 1)\tHigh Score Cart - mode 01\t1. ABC  55330\t2. DEF  42100\t3. GHI  30000\t\t\n'
                        b'V\t2_0\tXevious (mode 0)\tHigh Score Cart - mode 00\t1. ABC  6600\t\t\t\t\nP\t0\t0\n')
                    machine.call('hs_load',[]);machine.call('hs_show',[9 if preview else 8])
                if machine.exit_code==20 and machine.files.get('/tmp/romenu-highscores-request',b'').startswith(b'list\t'):
                    machine.exit_code=None;machine.files.pop('/tmp/romenu-highscores-request')
                    machine.call('hs_load',[]);machine.call('hs_show',[5])
            if result:
                machine.files['/tmp/romenu-highscores-result']=result.encode()
                machine.call('hs_load',[]);machine.call('hs_show',[7])
            machine.write(0x44b98,selected)
            for addr,value in ((0x44b84,1),(0x44b88,3),(0x44b8c,2),(0x44b90,1)):machine.write(addr,value)
            machine.u.mem_write(0x44b94,b'\x01')
            machine.call('draw',[])
            out=ROOT/'docs/images'/f'{key}.png';render_frame(machine,fonts).save(out);print(out)



if __name__=='__main__':
    main()
