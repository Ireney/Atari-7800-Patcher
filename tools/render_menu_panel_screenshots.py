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
        # Alpha compositing may replace Pillow's backing image; refresh the draw handle.
        draw = ImageDraw.Draw(screen)
        if op[0]=='mask':
            _,(x,y,w,h),(sw,sh,pixels),*source=op
            icon=Image.frombytes('RGBA',(sw,sh),pixels)
            if source and source[0]:
                sx,sy,sw,sh=source[0];icon=icon.crop((sx,sy,sx+sw,sy+sh))
            screen.alpha_composite(icon.resize((w,h),Image.Resampling.LANCZOS),(x,y))
        elif op[0]=='veil':
            _,(x,y,w,h),color=op
            screen.alpha_composite(Image.new('RGBA',(w,h),color),(x,y))
        elif op[0]=='rect':
            _,(x,y,w,h),color = op
            draw.rectangle((x,y,x+w-1,y+h-1),fill=color)
        elif op[0]=='text':
            _,value,font_id,x,y,color,maxwidth,center = op
            face = fonts.get(font_id,fonts[1])
            while maxwidth>0 and value and draw.textlength(value,font=face)>maxwidth:
                value = value[:-1]
            if center:
                x -= round(draw.textlength(value,font=face)/(2 if center==1 else 1))
            rgba = (color&255,(color>>8)&255,(color>>16)&255,255)
            # Center visible glyphs within native header/footer and list rows.
            box=face.getbbox(value);ink=box[3]-box[1]
            if font_id==4:y=618-ink//2
            elif y<72:y=(72-ink)//2
            elif y>=650:
                # Both lines share a compact, vertically centered footer block.
                line_height=face.getmetrics()[0]+face.getmetrics()[1]
                top=650+(70-(line_height*2+1))//2-3
                y=top+(0 if y<680 else line_height+1)+(line_height-ink)//2
            elif 40<=x<=190 and y<570:
                row=round((y-95)/45);y=92+row*45+(42-ink)//2
            draw.text((x,y),value,font=face,fill=rgba,anchor='lt')
        elif op[0]=='marquee':
            _,(value,font_id,color),(offset,vertical,width,height),(x,y,_,_) = op
            layer=Image.new('RGBA',(width,height))
            if x in (106,126,145):
                box=fonts[font_id].getbbox(value);y=92+round((y-95)/45)*45+(42-(box[3]-box[1]))//2
            ImageDraw.Draw(layer).text((-offset,-vertical),value,font=fonts[font_id],fill=(color&255,(color>>8)&255,(color>>16)&255,255),anchor='lt')
            screen.alpha_composite(layer,(x,y))
        elif op[0]=='image':
            _,path,(x,y,w,h),tint = op[:4]
            if path in machine.visual_assets:
                icon=Image.open(machine.visual_assets[path]).convert('RGBA')
                if Path(path).stem==Path(path).parent.name:
                    alpha=icon.getchannel('A');icon=Image.new('RGBA',icon.size,(*tint,255));icon.putalpha(alpha)
                if Path(path).stem=='background':
                    # Host equivalent of the ARM pixel veil, for full-resolution
                    # screenshot assets (the ARM tests execute it on pixel fixtures).
                    channels=icon.split();shaded=[]
                    for channel,base in zip(channels[:3],(28,34,44)):
                        rows=[]
                        for row in range(icon.height):
                            weight=72-(row*54//max(1,icon.height-1))
                            sx,sy,sw,sh=op[4]
                            if sy+sh*650//720<=row<sy+sh:weight=72
                            line=channel.crop((0,row,icon.width,row+1)).point([(v*weight+base*(256-weight))>>8 for v in range(256)])
                            rows.append(line)
                        layer=Image.new('L',icon.size)
                        for row,line in enumerate(rows):layer.paste(line,(0,row))
                        shaded.append(layer)
                    icon=Image.merge('RGBA',(*shaded,channels[3]))
                if len(op)>4 and op[4]:
                    sx,sy,sw,sh=op[4];icon=icon.crop((sx,sy,sx+sw,sy+sh))
                screen.alpha_composite(icon.resize((w,h),Image.Resampling.LANCZOS),(x,y))
                continue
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


def select_named(machine, name):
    """Follow a menu entry by name so root ordering cannot invalidate fixtures."""
    import struct
    count=struct.unpack('<i',machine.u.mem_read(0x44fac,4))[0]
    for index in range(count):
        if machine.string(machine.entries+924*index+4)==name:
            machine.write(0x44b98,index)
            return
    raise AssertionError(f'Missing screenshot menu entry: {name}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs=parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--oem', type=Path)
    inputs.add_argument('--firmware', type=Path)
    parser.add_argument('--main-preview-output',type=Path,help='Save only the USB-drive-selected main menu at this path')
    parser.add_argument('--recent-preview-output',type=Path,help='Save only the Recently played game preview at this path')
    parser.add_argument('--game-assets',type=Path,help='Optional companion folder for the game detail preview')
    parser.add_argument('--game-preview-output',type=Path,help='Save only the supplied game preview at this path')
    parser.add_argument('--game-preview-back',action='store_true',help='Preview Back selected inside the game directory')
    parser.add_argument('--game-preview-cover-only',action='store_true',help='Preview the initial cover after 100 ms, before metadata loads')
    parser.add_argument('--game-preview-elapsed-ms',type=int,default=0,help='Additional idle time after rich details load, to preview scrolling')
    args = parser.parse_args()
    if args.game_preview_elapsed_ms<0:parser.error('--game-preview-elapsed-ms must be nonnegative')
    if (args.game_preview_output or args.recent_preview_output) and not args.game_assets:
        parser.error('Game and recent preview outputs require --game-assets')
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
    fonts = {i: ImageFont.truetype(BytesIO(font),size) for i,size in ((1,22),(2,30),(3,44),(4,18))}
    with tempfile.TemporaryDirectory() as temp:
        base, binary = Path(temp)/'base.bin',Path(temp)/'menu.bin'
        base.write_bytes(native)
        report = build(base,binary)
        root_entries = [(4,'Recently played','MENU',-1,'recent'),
                        (2,'usb0','DIR',870,'/media/usb0'),
                        (0,'Play cartridge','MENU',-1,''),
                        (4,'High scores','MENU',-1,'highscores'),
                        (4,'Backup cartridge to USB','MENU',-1,'')]
        scenarios = [(key,'/media',root_entries,selected,None)
                     for selected,key in enumerate(('recent','usb','cartridge','high-scores','backup'))]
        folder_entries = [(1,'Back','MENU',-1,'')]+[
            (2,name,'DIR',count,'/media/usb0/'+name)
            for name,count in (('Atari 2600',800),('Atari 7800',68),('ROM Backups',2))]
        for index,(name,key) in enumerate((('Atari 2600','folder-atari-2600'),
                                           ('Atari 7800','folder-atari-7800'),
                                           ('ROM Backups','folder-rom-backups'))):
            scenarios.append((key,'/media/usb0',folder_entries,index+1,name))
        scenarios.append(('game-details','/media/usb0/Atari 7800',[
            (1,'Back','<<',-1,''),
            (3,'Ballblazer (USA)','7800',0,'/media/usb0/Atari 7800/Ballblazer (USA).a78')],1,None))
        for key,current,entries,selected,folder_art in scenarios:
            if args.recent_preview_output:continue
            if args.main_preview_output and key!='usb':continue
            if args.game_preview_output and key!='game-details':continue
            if key=='game-details' and args.game_preview_back:selected=0
            if key=='game-details' and args.game_assets and args.game_assets.name.endswith('.assets'):
                filename=args.game_assets.name[:-7]
                entries[1]=(3,Path(filename).stem,'7800',0,current+'/'+filename)
            machine = MenuMachine(binary,dict(report['exports'],draw=0x22cb0))
            machine.fonts=fonts
            if key=='game-details':
                if args.game_preview_back:
                    folder_path=current+'/'+Path(current).name+'.png'
                    machine.files[folder_path]=b'folder icon';machine.visual_assets[folder_path]=ROOT/'examples/folder-icons/Atari 7800.png'
                for system in ('2600','7800'):
                    machine.files['/oem/vendor/bin/romenu-icon-atari'+system+'.png']=b'console mask'
            if key=='game-details':
                source=args.game_assets or ROOT/'examples/game-details/Ballblazer (USA).a78.assets'
                machine.files[entries[1][4]+'.assets/metadata.ini']=(source/'metadata.ini').read_bytes()
                for asset in source.iterdir():
                    if asset.name.startswith('.') or asset.suffix.lower() not in ('.png','.jpg','.jpeg'):continue
                    path=entries[1][4]+'.assets/'+asset.name
                    machine.files[path]=b'image';machine.visual_assets[path]=asset
                    with Image.open(asset) as im:machine.image_sizes[path]=im.size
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
                if kind==3:machine.game_record(count,path,tag)
            machine.call('menu_draw',[])
            if key=='game-details':
                machine.ticks+=100 if args.game_preview_cover_only else 1000;machine.ops.clear();machine.call('menu_draw',[])
                if not args.game_preview_cover_only:
                    machine.ticks+=500+args.game_preview_elapsed_ms;machine.ops.clear();machine.call('menu_draw',[])
            screen = render_frame(machine,fonts)
            out = ROOT/'docs/images'/(f'{key}.png' if key.startswith('folder-') or key=='game-details' else f'menu-panel-{key}.png')
            if key=='game-details' and args.game_preview_output:out=args.game_preview_output
            if args.main_preview_output:
                args.main_preview_output.parent.mkdir(parents=True,exist_ok=True)
                screen.save(args.main_preview_output);print(args.main_preview_output);return
            screen.convert('RGB').save(out)
            if key=='usb':
                screen.convert('RGB').save(ROOT/'docs/images/main-menu-preview.png')
            print(out)
            if args.game_preview_output:return
        # Enter through the compiled hooks, preserving native catalog indices.
        for key,selected,empty in (('recent-games',1,False),('recent-back',0,False),('recent-empty',1,True)):
            if args.recent_preview_output and key!='recent-games':continue
            machine=MenuMachine(binary,dict(report['exports'],draw=0x22cb0))
            machine.fonts=fonts
            source=args.game_assets or ROOT/'examples/game-details/Ballblazer (USA).a78.assets'
            filename=source.name[:-7] if source.name.endswith('.assets') else 'Ballblazer (USA).a78'
            path='/media/usb0/Atari 7800/'+filename
            if not empty:
                machine.game_record(0,path,'7800')
                machine.files['/tmp/romenu-recent.tsv']=f'7800\t{Path(filename).stem}\t{path}\n'.encode()
                machine.files[path+'.assets/metadata.ini']=(source/'metadata.ini').read_bytes()
                for asset in source.iterdir():
                    if asset.name.startswith('.') or asset.suffix.lower() not in ('.png','.jpg','.jpeg'):continue
                    target=path+'.assets/'+asset.name
                    machine.files[target]=b'image';machine.visual_assets[target]=asset
                    with Image.open(asset) as im:machine.image_sizes[target]=im.size
            machine.u.mem_write(0x320000,b'/media\0')
            machine.call('menu_enter',[0x320000,0x320006])
            select_named(machine,'Recently played');machine.call('menu_act',[5])
            machine.write(0x44b98,selected)
            machine.call('menu_draw',[]);machine.ticks+=1000;machine.call('menu_draw',[])
            machine.ticks+=500;machine.ops.clear();machine.call('menu_draw',[])
            out=args.recent_preview_output or ROOT/'docs/images'/f'{key}.png'
            render_frame(machine,fonts).convert('RGB').save(out);print(out)
            if args.recent_preview_output:return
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
            machine.fonts=fonts
            machine.files['/tmp/romenu-drives.tsv']=b'/media/usb0\tLexar\n'
            machine.files['/tmp/romenu-highscores.tsv']=(b'S\t2600\t2\t65536\nS\t7800\t3\t67584\n'
                b'B\t7800\t0\tbackup-000003\t3\n')
            machine.u.mem_write(0x44980,b'/media\0');machine.u.mem_write(0x320000,b'/media\0')
            machine.call('menu_enter',[0x320000,0x320006])
            select_named(machine,'High scores');machine.call('menu_act',[5])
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
