"""Exercise companion metadata, media and marquee rendering in the compiled ARM menu."""
import struct
import unittest
import test_menu_panel as panel


class GameDetailsTests(unittest.TestCase):
    setUpClass = classmethod(panel.MenuPanelTests.setUpClass.__func__)
    tearDownClass = classmethod(panel.MenuPanelTests.tearDownClass.__func__)
    machine = panel.MenuPanelTests.machine

    def game(self, metadata=b'', filename='Ballblazer (USA).a78', directory='/media/usb0/Atari 7800', settle=True):
        machine = self.machine()
        path = directory+'/'+filename
        machine.entry(kind=3,name=filename.rsplit('.',1)[0],path=path,tag='7800',count=0)
        machine.u.mem_write(0x44da4,directory.encode()+b'\0')
        machine.write(0x44b84,1)
        machine.write(0x44b88,3);machine.write(0x44b8c,2)
        machine.u.mem_write(0x44b94,b'\x01');machine.u.mem_write(0x44980,b'/media\0')
        if metadata is not None:
            machine.files[path+'.assets/metadata.ini']=metadata
        if settle:
            machine.pause();machine.draws.clear();machine.ops.clear();machine.rectangles.clear()
        return machine,path

    def test_metadata_title_details_and_unchanged_launch_path(self):
        machine,path=self.game(b'title=Ballblazer\nyear=1987\ngenre=Sports\nplayers=2\nrating=4.2/5\ndeveloper=Lucasfilm Games\npublisher=Atari\ndescription=A futuristic ball game played in split screen.\n')
        before=bytes(machine.u.mem_read(machine.entries,924))
        machine.label('Ballblazer (USA)')
        self.assertEqual(machine.draws[-1][0],'Ballblazer')
        labels=machine.panel()
        for label in ('1987  |  2 players','Sports','Developer: Lucasfilm Games','Publisher: Atari','Ballblazer (USA).a78'):
            self.assertIn(label,labels)
        self.assertIn('A futuristic ball game',' '.join(op[1][0] for op in machine.ops if op[0]=='marquee'))
        self.assertEqual(before,bytes(machine.u.mem_read(machine.entries,924)))
        for draw in [d for d in machine.draws if d[1]>=900]:
            self.assertGreaterEqual(draw[1],900)
            self.assertLessEqual(draw[2],626)

    def test_missing_empty_and_malformed_metadata(self):
        for data in (None,b'',b'; comment\n[game]\nbroken line\ntitle=\nunknown=ignore\n',b'description='+b'x'*6000):
            with self.subTest(data=data and data[:40]):
                machine,path=self.game(data)
                machine.label('Ballblazer (USA)')
                self.assertEqual(machine.draws[-1][0],'Ballblazer (USA)')
                self.assertIn('Ballblazer (USA)' if data is None else 'Ballblazer (USA).a78',machine.panel())

    def test_companion_art_order_full_color_cache_and_selection_change(self):
        machine,path=self.game(b'title=Ballblazer\n')
        for name in ('logo.png','screenshot.png','cover.png'):
            machine.files[path+'.assets/'+name]=b'image'
        machine.panel()
        self.assertEqual(machine.images,[path+'.assets/logo.png',path+'.assets/screenshot.png',path+'.assets/cover.png'])
        self.assertTrue(all(op[3]==(255,255,255) for op in machine.ops if op[0]=='image'))
        opens=list(machine.opens);machine.panel()
        self.assertEqual(machine.opens,opens)
        machine.entry(kind=3,name='Other',path='/media/usb1/Other.a78')
        machine.draws.clear();machine.ops.clear();machine.panel()
        self.assertIn('Other',[d[0] for d in machine.draws])
        self.assertFalse(any(op[0]=='image' for op in machine.ops))

    def test_corrupt_screenshot_falls_back_to_cover(self):
        machine,path=self.game()
        for name in ('screenshot.png','cover.JPG'):
            machine.files[path+'.assets/'+name]=b'image'
        machine.bad_images.add(path+'.assets/screenshot.png')
        machine.panel()
        self.assertEqual(machine.images,[path+'.assets/screenshot.png',path+'.assets/cover.JPG'])
        self.assertEqual(len([op for op in machine.ops if op[0]=='image']),1)

    def test_background_is_dimmed_behind_crisp_art_and_readable_text(self):
        machine,path=self.game(b'title=Ballblazer\nyear=1987\nplayers=2\ndescription=A futuristic ball game.\n')
        for name in ('logo.png','screenshot.png','background.jpg'):
            machine.files[path+'.assets/'+name]=b'image'
        machine.panel()
        images=[op for op in machine.ops if op[0]=='image']
        self.assertEqual([op[1] for op in images],[path+'.assets/background.jpg',path+'.assets/logo.png',path+'.assets/screenshot.png'])
        self.assertEqual(images[0][2],(0,0,1280,720))
        self.assertEqual(images[0][3],(91,96,103))
        self.assertEqual([op[3] for op in images[1:]],[(255,255,255)]*2)
        self.assertEqual(bytes(machine.u.mem_read(machine.surface_pixels,16)),bytes.fromhex('5b6067ff 5b606780 2b313a00 2b313a40'))
        self.assertNotIn('Filename',[d[0] for d in machine.draws])
        self.assertEqual(next(d[3] for d in machine.draws if d[0]=='Ballblazer (USA).a78'),0xffa29486)
        opens=list(machine.opens);machine.panel();self.assertEqual(machine.opens,opens)
        machine.ops.clear();machine.entry(kind=3,name='Other',path='/media/usb1/Other.a78');machine.panel()
        self.assertFalse(any(op[0]=='image' for op in machine.ops))
        self.assertIn('Other', [d[0] for d in machine.draws])

    def test_missing_corrupt_and_uppercase_background_fallbacks(self):
        machine,path=self.game()
        machine.files[path+'.assets/background.png']=b'bad'
        machine.files[path+'.assets/background.JPG']=b'good'
        machine.bad_images.add(path+'.assets/background.png')
        machine.panel()
        self.assertEqual(machine.images,[path+'.assets/background.png',path+'.assets/background.JPG'])
        self.assertEqual([op[2] for op in machine.ops if op[0]=='image'],[(0,0,1280,720)])
        machine,path=self.game()
        machine.files[path+'.assets/background.png']=b'bad'
        machine.bad_images.add(path+'.assets/background.png')
        self.assertIn('Ballblazer (USA).a78',machine.panel())
        self.assertFalse(any(op[0]=='image' for op in machine.ops))

    def test_background_shading_supports_pixel_formats_and_preserves_alpha(self):
        for layout,top,bottom in [('RGBA','5b6067','2b313a'),('BGRA','67605b','3a312b')]:
            with self.subTest(layout=layout):
                machine,path=self.game();machine.surface_layout=layout
                machine.files[path+'.assets/background.jpg']=b'image';machine.panel()
                self.assertEqual(bytes(machine.u.mem_read(machine.surface_pixels,16)),bytes.fromhex(top+'ff '+top+'80 '+bottom+'00 '+bottom+'40'))
        machine,path=self.game();machine.surface_layout='palette'
        machine.files[path+'.assets/background.png']=b'image';machine.panel()
        self.assertEqual(bytes(machine.u.mem_read(0x3f3100,8)),bytes.fromhex('3b4149ff 3b414980'))

    def test_background_stays_behind_list_and_sidebar_veil_is_translucent(self):
        machine,path=self.game(b'title=Ballblazer\n')
        name=path+'.assets/background.jpg'
        machine.files[name]=b'image';machine.image_sizes[name]=(32,16)
        machine.panel()
        image=next(i for i,op in enumerate(machine.ops) if op[0]=='image')
        self.assertTrue(any(op[0]=='text' for op in machine.ops[image+1:]))
        self.assertFalse(any(op[0]=='rect' and op[1][0]==880 for op in machine.ops))
        self.assertNotIn('No box art',[d[0] for d in machine.draws])
        veils=[op for op in machine.ops if op[0]=='veil']
        self.assertTrue(any(op[1]==(520,80,720,564) and op[2]==(28,34,44,150) for op in veils))
        self.assertTrue(any(op[1]==(0,0,1280,72) and 0<op[2][3]<255 for op in veils))
        self.assertTrue(any(op[1]==(0,650,1280,70) and 0<op[2][3]<255 for op in veils))
        self.assertTrue(any(op[1]==(40,92,456,42) and op[2]==(45,45,61,176) for op in veils))

    def test_missing_ini_keeps_cover_without_loading_rich_assets(self):
        machine,path=self.game(None,settle=False)
        for name in ('cover.jpg','logo.png','screenshot.png','background.jpg'):
            machine.files[path+'.assets/'+name]=b'image'
        machine.call('menu_draw',[]);machine.ticks+=100;machine.call('menu_draw',[])
        self.assertEqual(machine.images,[path+'.assets/cover.jpg'])
        self.assertNotIn(path+'.assets/metadata.ini',machine.opens)
        machine.ticks+=900;machine.call('menu_draw',[])
        self.assertEqual(machine.images,[path+'.assets/cover.jpg'])
        self.assertFalse(any(op[0]=='image' and op[2]==(0,0,1280,720) for op in machine.ops))

    def test_background_text_contrast_on_white_art_exceeds_accessibility_target(self):
        def luminance(rgb):
            values=[v/255 for v in rgb]
            return sum(w*(v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4) for w,v in zip((.2126,.7152,.0722),values))
        background=luminance((91,96,103))
        self.assertGreaterEqual((luminance((242,242,242))+.05)/(background+.05),4.5)
        self.assertGreaterEqual((luminance((184,196,208))+.05)/(luminance((59,65,73))+.05),4.5)

    def test_background_crops_landscape_and_portrait_without_stretching(self):
        for size,crop in [((2560,1440),(0,0,2560,1440)),((360,1000),(0,399,360,202))]:
            with self.subTest(size=size):
                machine,path=self.game();name=path+'.assets/background.jpg'
                machine.files[name]=b'image';machine.image_sizes[name]=size;machine.panel()
                background=next(op for op in machine.ops if op[0]=='image' and op[1]==name)
                self.assertEqual(background[4],crop)
                self.assertEqual(background[2],(0,0,1280,720))

    def test_selected_long_title_scrolls_pauses_and_resets(self):
        title='A very long game title that exceeds the available game list width by several words'
        machine,path=self.game(('title='+title+'\n').encode())
        machine.label()
        self.assertEqual(machine.sources[-1][0],0)
        machine.ticks+=1000;machine.label()
        self.assertEqual(machine.sources[-1][0],0)
        machine.ticks+=1200;machine.label()
        self.assertEqual(machine.sources[-1][0],30)
        machine.ticks=100000;machine.label()
        self.assertGreaterEqual(machine.sources[-1][0],0)
        self.assertEqual(machine.copies[-1][0],106)
        self.assertEqual(machine.copies[-1][2],738)
        machine.entry(kind=2,name='Folder',path='/media/usb0/Folder');machine.label()
        before=len(machine.copies)
        machine.entry(kind=3,name='Long',path=path);machine.label()
        self.assertEqual(len(machine.copies),before)
        machine.ticks+=1000;machine.label()
        self.assertEqual(machine.sources[-1][0],0)

    def test_short_and_unselected_titles_do_not_scroll(self):
        machine,path=self.game(b'title=Short title\n')
        machine.label();self.assertEqual(machine.draws[-1][0],'Short title');self.assertFalse(any(op[0]=='image' for op in machine.ops))
        machine,path=self.game(b'title='+b'A'*150+b'\n')
        machine.write(0x44fac,2);machine.write(0x44b98,1)
        machine.u.mem_write(machine.entries+924,struct.pack('<i300s16si600s',2,b'Folder',b'DIR',0,b'/media/usb0/Folder'))
        machine.label();self.assertFalse(any(op[0]=='image' for op in machine.ops))

    def test_idle_loop_redraws_long_titles_without_controller_input(self):
        machine,path=self.game(b'title='+b'A'*100+b'\n')
        for addr,value in ((0x44b88,3),(0x44b8c,2),(0x44b90,1)):
            machine.write(addr,value)
        machine.u.mem_write(0x44b94,b'\x01')
        machine.u.mem_write(0x44980,b'/media\0')
        machine.label()
        machine.ticks+=2200
        machine.call('menu_delay',[12])
        self.assertEqual(machine.draw_calls,1)
        self.assertTrue(any(op[0]=='marquee' and op[2][2]>0 for op in machine.ops))
        self.assertTrue(any(op[0]=='marquee' and op[2][0]>0 for op in machine.ops))

    def test_utf8_and_long_description_are_wrapped_within_panel(self):
        machine,path=self.game(('title=Étoiles et aventures\ndescription='+('Une aventure très longue avec des étoiles. '*60)+'\n').encode())
        machine.label();self.assertEqual(machine.draws[-1][0],'Étoiles et aventures')
        machine.panel()
        self.assertFalse(any(op[1][0].endswith('...') for op in machine.ops if op[0]=='marquee'))
        frames=[op for op in machine.ops if op[0]=='marquee']
        self.assertTrue(frames)
        self.assertTrue(all(op[3][0]>=548 and op[3][1]>=416 and op[3][1]+op[3][3]<=584 for op in frames))

    def test_description_scrolls_clips_pauses_loops_and_reuses_textures(self):
        machine,path=self.game(b'title=Short\ndescription='+b'A longer description with useful game details. '*24+b'\n')
        machine.panel();started=machine.ticks
        def description_frames():
            return [op for op in machine.ops if op[0]=='marquee' and op[3][0]==548]
        first=description_frames();self.assertTrue(first)
        initial=[(op[1][0],op[2],op[3]) for op in first]
        renders=machine.text_renders;opens=list(machine.opens);images=list(machine.images)
        machine.ops.clear();machine.ticks+=1500;machine.call('menu_delay',[12])
        self.assertEqual([(op[1][0],op[2],op[3]) for op in description_frames()],initial)
        machine.ops.clear();machine.ticks+=1000;machine.call('menu_delay',[12])
        moving=description_frames();self.assertTrue(any(op[2][1]>0 for op in moving))
        self.assertTrue(all(416<=op[3][1] and op[3][1]+op[3][3]<=584 for op in moving))
        count=sum(1 for name,tint in machine.textures.values() if name not in ('text:|','text:MM') and name in machine.text_specs and machine.text_specs[name][1]==1)
        total=(count-1)*28+26;travel=total-168;duration=travel*1000//18;cycle=duration+3200
        machine.ops.clear();machine.ticks=started+1600+duration+500;machine.call('menu_draw',[])
        bottom=[(op[1][0],op[2],op[3]) for op in description_frames()]
        self.assertNotEqual(bottom,initial)
        machine.ops.clear();machine.ticks=started+cycle;machine.call('menu_draw',[])
        self.assertEqual([(op[1][0],op[2],op[3]) for op in description_frames()],initial)
        self.assertEqual(machine.text_renders,renders)
        self.assertEqual(machine.opens,opens);self.assertEqual(machine.images,images)
        machine.ops.clear();machine.entry(kind=3,name='Other',path='/media/usb0/Other.a78',count=0);machine.call('menu_draw',[])
        self.assertFalse(description_frames())
        machine.ops.clear();machine.entry(kind=3,name='Short',path=path,count=0);machine.call('menu_draw',[])
        machine.ticks+=1000;machine.call('menu_draw',[]);machine.ticks+=500;machine.ops.clear();machine.call('menu_draw',[])
        self.assertEqual([(op[1][0],op[2],op[3]) for op in description_frames()],initial)
        self.assertEqual(machine.text_renders,renders)

    def test_description_animation_handles_tick_counter_wraparound(self):
        machine,path=self.game(b'title=Short\ndescription='+b'Long description text to scroll past the viewport. '*20+b'\n',settle=False)
        machine.ticks=0xfffffff0;machine.call('menu_draw',[])
        machine.ticks+=1000;machine.call('menu_draw',[]);machine.ticks+=280;machine.call('menu_draw',[])
        machine.ops.clear();machine.ticks+=2500;machine.call('menu_delay',[12])
        frames=[op for op in machine.ops if op[0]=='marquee' and op[3][0]==548]
        self.assertTrue(frames);self.assertTrue(any(op[2][1]>0 for op in frames))
        self.assertTrue(all(416<=op[3][1] and op[3][1]+op[3][3]<=584 for op in frames))

    def test_short_description_stays_still_without_idle_redraws(self):
        machine,path=self.game(b'title=Short\ndescription=Brief description.\n')
        machine.panel();before=machine.draw_calls
        machine.ticks+=5000;machine.call('menu_delay',[12])
        self.assertEqual(machine.draw_calls,before)

    def test_native_text_is_centered_and_list_fits_next_to_wider_panel(self):
        machine,path=self.game(b'title=Short\n')
        machine.panel()
        title=next(d for d in machine.draws if d[0]=='USB GAMES  /  Atari 7800')
        self.assertEqual(title[2],10)
        row=next(d for d in machine.draws if d[0]=='Short' and d[1]==106)
        self.assertEqual(row[2],95);self.assertLessEqual(row[1]+row[4],496)
        footer=[d for d in machine.draws if d[1]==640 and d[2]>=650]
        self.assertEqual([d[2] for d in footer],[655,682])
        self.assertTrue(any(d[1]==484 and d[2]==606 for d in machine.draws))

    def test_rating_masks_round_half_stars_and_normalize_scales(self):
        machine,path=self.game(b'title=Rated\n')
        cases=[('0/5','EEEEE'),('0.24/5','EEEEE'),('0.25/5','HEEEE'),('4.24/5','FFFFE'),('4.25/5','FFFFH'),('4.75/5','FFFFF'),('8.5/10','FFFFH'),('85%','FFFFH')]
        for index,(rating,expected) in enumerate(cases):
            with self.subTest(rating=rating):
                path='/media/usb0/Rating'+str(index)+'.a78'
                machine.entry(kind=3,name='Rated',path=path,count=0,tag='7800')
                machine.files[path+'.assets/metadata.ini']=('rating='+rating+'\n').encode()
                machine.call('menu_draw',[]);machine.ticks+=1000;machine.call('menu_draw',[]);machine.ticks+=500;machine.ops.clear();machine.call('menu_draw',[])
                stars=[op for op in machine.ops if op[0]=='mask' and op[1][0]>=872 and op[1][2:]==(24,24)]
                kinds=[]
                for op in stars:
                    pixels=op[2][2];colors={tuple(pixels[i:i+3]) for i in range(0,len(pixels),4) if pixels[i+3]}
                    gold=(245,172,64) in colors;grey=(134,148,162) in colors
                    kinds.append('H' if gold and grey else 'F' if gold else 'E')
                self.assertEqual(''.join(kinds),expected)
                self.assertFalse(any(d[0].startswith('Rating:') for d in machine.draws[-8:]))

    def test_filename_mask_matches_small_text_and_vertical_center(self):
        machine,path=self.game(b'title=Short\n');machine.panel()
        filename=next(d for d in machine.draws if d[0]=='Ballblazer (USA).a78')
        op=next(op for op in machine.ops if op[0]=='text' and op[1]=='Ballblazer (USA).a78')
        icon=next(op for op in machine.ops if op[0]=='mask' and op[1][0]==548)
        self.assertEqual(op[2],4);self.assertEqual(filename[3],0xffa29486)
        self.assertEqual(filename[2]+22//2,icon[1][1]+icon[1][3]//2)
        pixels=icon[2][2];self.assertIn(0,pixels[3::4]);self.assertIn(255,pixels[3::4])
        self.assertTrue(all(tuple(pixels[i:i+3])==(134,148,162) for i in range(0,len(pixels),4) if pixels[i+3]))
        self.assertNotIn('Filename',[d[0] for d in machine.draws])

    def test_cover_only_has_centered_title_without_filename(self):
        machine,path=self.game(b'title=Clean title\n',settle=False)
        machine.files[path+'.assets/cover.jpg']=b'image'
        machine.call('menu_draw',[]);machine.ticks+=100;machine.draws.clear();machine.ops.clear();machine.call('menu_draw',[])
        title=next(d for d in machine.draws if d[0]=='Ballblazer (USA)' and d[1]>=520)
        self.assertEqual((title[1],title[5]),(1060,1))
        self.assertNotIn('Ballblazer (USA).a78',[d[0] for d in machine.draws])
        self.assertFalse(any(op[0]=='mask' and op[1][0]>=520 for op in machine.ops))

    def test_controller_masks_match_selection_and_unknown_tags_keep_text(self):
        shapes=[]
        for tag in ('2600','7800'):
            with self.subTest(tag=tag):
                machine,path=self.game(b'title=Short\n');machine.entry(kind=3,name='Short',path=path,count=0,tag=tag)
                machine.panel()
                icon=next(op for op in machine.ops if op[0]=='mask' and op[1][0]<100 and op[1][3]==38)
                pixels=icon[2][2];shapes.append(pixels)
                colors={tuple(pixels[i:i+3]) for i in range(0,len(pixels),4) if pixels[i+3]}
                self.assertEqual(colors,{(245,172,64)});self.assertIn(0,pixels[3::4]);self.assertIn(255,pixels[3::4])
                self.assertTrue(any(d[0]=='Short' and d[1]==106 for d in machine.draws))
                opens=list(machine.opens);images=list(machine.images);renders=machine.text_renders;machine.panel()
                self.assertEqual(machine.opens,opens);self.assertEqual(machine.images,images);self.assertEqual(machine.text_renders,renders)
                self.assertFalse(any('romenu-icon-atari' in name for name in machine.opens))
        self.assertNotEqual(shapes[0],shapes[1])
        machine,path=self.game(b'title=Short\n');machine.entry(kind=3,name='Short',path=path,count=0,tag='5200');machine.panel()
        self.assertIn('5200',[d[0] for d in machine.draws]);self.assertTrue(any(d[0]=='Short' and d[1]==126 for d in machine.draws))

    def test_back_uses_narrow_layout_without_stale_game_details(self):
        machine,path=self.game(b'title=Game title\ndescription=Game description.\n')
        machine.panel();machine.write(0x44fac,2)
        machine.u.mem_write(machine.entries+924,bytes(machine.u.mem_read(machine.entries,924)))
        machine.u.mem_write(machine.entries,struct.pack('<i300s16si600s',1,b'Back',b'MENU',-1,b''))
        machine.draws.clear();machine.ops.clear();machine.call('menu_draw',[])
        self.assertIn((880,80,360,564),[op[1] for op in machine.ops if op[0]=='rect'])
        self.assertIn('Back to parent folder',[d[0] for d in machine.draws])
        self.assertNotIn('Game title',[d[0] for d in machine.draws if d[1]>=520])
        self.assertNotIn('MENU',[d[0] for d in machine.draws])
        self.assertTrue(any(op[0]=='mask' and op[1][0]==59 for op in machine.ops))
        self.assertFalse(any(op[0]=='marquee' and op[3][0]==548 for op in machine.ops))
        machine.write(0x44b98,1);machine.ops.clear();machine.call('menu_draw',[])
        self.assertIn((880,80,360,564),[op[1] for op in machine.ops if op[0]=='rect'])
        machine.ticks+=1000;machine.call('menu_draw',[]);machine.ticks+=280;machine.ops.clear();machine.call('menu_draw',[])
        self.assertIn((520,80,720,564),[op[1] for op in machine.ops if op[0]=='rect'])

    def test_console_and_menu_masks_follow_row_text_colors(self):
        machine,path=self.game(b'title=Short\n')
        asset='/oem/vendor/bin/romenu-icon-atari7800.png';machine.files[asset]=b'image'
        machine.write(0x44fac,2)
        machine.u.mem_write(machine.entries+924,bytes(machine.u.mem_read(machine.entries,924)))
        machine.write(0x44b98,1);machine.panel()
        icons=[op for op in machine.ops if op[0]=='mask' and op[1][0]<100 and op[1][3]==38]
        colors=[]
        for op in icons:
            pixels=op[2][2];colors.append(next(tuple(pixels[i:i+3]) for i in range(0,len(pixels),4) if pixels[i+3]))
        self.assertEqual(colors[-2:],[(141,141,155),(245,172,64)])
        images=list(machine.images);renders=machine.text_renders;machine.write(0x44b98,0);machine.call('menu_draw',[])
        self.assertEqual(machine.images,images);self.assertEqual(machine.text_renders,renders)
        machine=self.machine();machine.entry(kind=0,name='Atari cartridge menu (original)',path='',tag='MENU')
        machine.call('menu_draw',[])
        self.assertNotIn('MENU',[d[0] for d in machine.draws])
        icon=next(op for op in machine.ops if op[0]=='mask' and op[1][0]==59)
        pixels=icon[2][2]
        self.assertTrue(any(tuple(pixels[i:i+4])==(245,172,64,255) for i in range(0,len(pixels),4)))

    def test_header_footer_share_transparency_and_footer_backdrop_brightness(self):
        machine,path=self.game();name=path+'.assets/background.jpg'
        machine.files[name]=b'image';machine.image_sizes[name]=(32,16);machine.panel()
        chrome=[op for op in machine.ops if op[0]=='veil' and op[1][0]==0]
        self.assertEqual([op[2][3] for op in chrome],[160,160])
        pixels=bytes(machine.u.mem_read(machine.surface_pixels,32*16*4))
        self.assertEqual(pixels[:3],pixels[15*32*4:15*32*4+3])
        foot=[d for d in machine.draws if d[1]==640 and d[2]>=650]
        self.assertEqual(foot[1][2]-foot[0][2],27)
        self.assertLessEqual(foot[-1][2]+26,710)

    def test_cover_panel_expands_smoothly_without_asset_reloads(self):
        machine,path=self.game(b'title=Short\n',settle=False)
        machine.files[path+'.assets/cover.jpg']=b'image'
        machine.call('menu_draw',[]);machine.ticks+=100;machine.ops.clear();machine.call('menu_draw',[])
        self.assertIn((880,80,360,564),[op[1] for op in machine.ops if op[0]=='rect'])
        self.assertNotIn(path+'.assets/metadata.ini',machine.opens)
        machine.ticks+=900;machine.ops.clear();machine.call('menu_draw',[])
        opens=list(machine.opens);images=list(machine.images);widths=[]
        for elapsed in (0,70,140,210,280):
            machine.ticks=2000+elapsed;machine.ops.clear();machine.call('menu_draw',[])
            panel=next(op[1] for op in machine.ops if op[0] in ('rect','veil') and op[1][1]==80 and op[1][3]==564)
            widths.append(panel[2]);self.assertEqual(panel[0]+panel[2],1240)
            if elapsed<280:
                cover=next(op[2] for op in machine.ops if op[0]=='image' and op[1].endswith('cover.jpg'))
                self.assertEqual(cover[0]+cover[2]//2,panel[0]+panel[2]//2)
        self.assertEqual(widths[0],360);self.assertEqual(widths[-1],720)
        self.assertTrue(all(a<b for a,b in zip(widths,widths[1:])))
        self.assertEqual(widths[2],540)
        self.assertEqual(machine.opens,opens);self.assertEqual(machine.images,images)

    def test_animation_reaches_last_frame_and_stops_without_input(self):
        machine,path=self.game(b'title=Short\n',settle=False)
        machine.call('menu_draw',[]);machine.ticks+=1000;machine.call('menu_draw',[])
        before=machine.draw_calls;machine.ops.clear()
        for i in range(50):machine.call('menu_delay',[12])
        self.assertGreater(machine.draw_calls,before)
        self.assertIn((520,80,720,564),[op[1] for op in machine.ops if op[0]=='rect'])
        before=machine.draw_calls;machine.ticks+=1000;machine.call('menu_delay',[12])
        self.assertEqual(machine.draw_calls,before)

    def test_missing_ini_stays_narrow_and_navigation_cancels_expansion(self):
        machine,path=self.game(b'title=Short\n',settle=False)
        machine.call('menu_draw',[]);machine.ticks+=1000;machine.call('menu_draw',[])
        machine.ticks+=140;machine.call('menu_draw',[])
        machine.entry(kind=3,name='Other',path='/media/usb0/Other.a78',count=0);machine.ops.clear();machine.call('menu_draw',[])
        self.assertIn((880,80,360,564),[op[1] for op in machine.ops if op[0]=='rect'])
        machine.ticks+=1000;machine.ops.clear();machine.call('menu_draw',[])
        machine.ticks+=1000;machine.ops.clear();machine.call('menu_draw',[])
        self.assertIn((880,80,360,564),[op[1] for op in machine.ops if op[0]=='rect'])
        self.assertNotIn((520,80,720,564),[op[1] for op in machine.ops if op[0]=='rect'])

    def test_expansion_clock_handles_wraparound(self):
        machine,path=self.game(b'title=Short\n',settle=False)
        machine.ticks=0xfffffc00;machine.call('menu_draw',[])
        machine.ticks+=1000;machine.call('menu_draw',[])
        machine.ticks+=140;machine.ops.clear();machine.call('menu_draw',[])
        self.assertIn((700,80,540,564),[op[1] for op in machine.ops if op[0]=='rect'])
        machine.ticks+=140;machine.ops.clear();machine.call('menu_draw',[])
        self.assertIn((520,80,720,564),[op[1] for op in machine.ops if op[0]=='rect'])

    def test_background_fades_in_and_out_without_reloading_assets(self):
        machine,path=self.game(b'title=Short\n',settle=False)
        background=path+'.assets/background.jpg';machine.files[background]=b'image'
        machine.call('menu_draw',[]);machine.ticks+=1000;machine.ops.clear();machine.call('menu_draw',[])
        def fade_alpha():
            return next((op[2][3] for op in machine.ops if op[0]=='veil' and op[1]==(0,0,1280,720)),0)
        self.assertEqual(fade_alpha(),255)
        images=list(machine.images);opens=list(machine.opens);alphas=[]
        for elapsed in (50,100,150,200):
            machine.ticks=2000+elapsed;machine.ops.clear();machine.call('menu_draw',[]);alphas.append(fade_alpha())
        self.assertTrue(all(a>b for a,b in zip(alphas,alphas[1:])));self.assertEqual(alphas[-1],0)
        machine.ticks=2280;machine.call('menu_draw',[])
        machine.entry(kind=3,name='Other',path='/media/usb0/Other.a78',count=0)
        machine.ops.clear();machine.draws.clear();machine.call('menu_draw',[])
        self.assertTrue(any(op[0]=='image' and op[1]==background for op in machine.ops))
        self.assertNotIn('Test.a78',[d[0] for d in machine.draws])
        machine.ticks+=100;machine.ops.clear();machine.call('menu_draw',[])
        self.assertTrue(0<fade_alpha()<255)
        machine.ticks+=100;machine.ops.clear();machine.call('menu_draw',[])
        self.assertFalse(any(op[0]=='image' and op[1]==background for op in machine.ops))
        self.assertEqual(machine.images,images)
        self.assertEqual(machine.opens.count(background),opens.count(background))

    def test_fade_out_finishes_after_a_slow_frame_without_another_button(self):
        machine,path=self.game(b'title=Short\n');background=path+'.assets/background.jpg';machine.files[background]=b'image'
        machine.panel();machine.write(0x44fac,2)
        machine.u.mem_write(machine.entries+924,bytes(machine.u.mem_read(machine.entries,924)))
        machine.u.mem_write(machine.entries,struct.pack('<i300s16si600s',1,b'Back',b'MENU',-1,b''))
        machine.text_delay_once=250;machine.call('menu_draw',[])
        before=machine.draw_calls;machine.ops.clear();machine.call('menu_delay',[12])
        self.assertGreater(machine.draw_calls,before)
        self.assertFalse(any(op[0]=='image' and op[1]==background for op in machine.ops))

    def test_rich_content_slides_in_clipped_and_reuses_loaded_artwork(self):
        machine,path=self.game(b'title=Short\ndescription='+b'Description text for the entrance. '*15+b'\n',settle=False)
        logo=path+'.assets/logo.png';machine.files[logo]=b'image';machine.image_sizes[logo]=(1000,100)
        machine.call('menu_draw',[]);machine.ticks+=1000;machine.call('menu_draw',[])
        opens=list(machine.opens);images=list(machine.images);positions=[]
        for elapsed in (280,335,390,445,500):
            machine.ticks=2000+elapsed;machine.draws.clear();machine.ops.clear();machine.call('menu_draw',[])
            description=next((op for op in machine.ops if op[0]=='marquee' and op[3][0]>=548),None)
            positions.append(description[3][0] if description else 1212)
            self.assertTrue(all(op[3][0]+op[3][2]<=1212 for op in machine.ops if op[0]=='marquee'))
            art=next((op for op in machine.ops if op[0]=='image' and op[1]==logo),None)
            if art:self.assertLessEqual(art[2][0]+art[2][2],1212)
            self.assertTrue(all(d[1]+d[4]<=1212 for d in machine.draws if d[1]>=548 and d[5]==0 and d[4]>0))
        self.assertEqual(positions[0],1212);self.assertEqual(positions[-1],548)
        self.assertTrue(all(a>b for a,b in zip(positions,positions[1:])))
        self.assertEqual(machine.opens,opens);self.assertEqual(machine.images,images)

    def test_navigation_cancels_rich_content_slide_immediately(self):
        machine,path=self.game(b'title=Short\ndescription=Visible description.\n',settle=False)
        machine.call('menu_draw',[]);machine.ticks+=1000;machine.call('menu_draw',[])
        machine.ticks+=320;machine.call('menu_draw',[])
        machine.entry(kind=3,name='Other',path='/media/usb0/Other.a78',count=0)
        machine.ops.clear();machine.draws.clear();machine.call('menu_draw',[])
        self.assertIn((880,80,360,564),[op[1] for op in machine.ops if op[0]=='rect'])
        self.assertFalse(any(op[0]=='marquee' and op[3][0]>=548 for op in machine.ops))
        self.assertNotIn('Short',[d[0] for d in machine.draws])

    def test_back_entry_replaces_native_chevrons_independently_of_tag(self):
        for tag in ('<<','MENU','BACK'):
            with self.subTest(tag=tag):
                machine=self.machine();machine.entry(kind=1,name='Back',path='',count=-1,tag=tag)
                machine.call('menu_draw',[])
                self.assertNotIn(tag,[d[0] for d in machine.draws])
                icon=next(op for op in machine.ops if op[0]=='mask' and op[1][0]==59)
                self.assertEqual(icon[1][2:],(38,38))
                pixels=icon[2][2];self.assertIn(0,pixels[3::4]);self.assertIn(255,pixels[3::4])

    def test_2600_controller_is_top_down_with_single_fire_and_center_stick(self):
        machine,path=self.game(b'title=Short\n');machine.entry(kind=3,name='Short',path=path,count=0,tag='2600');machine.panel()
        icon=next(op for op in machine.ops if op[0]=='mask' and op[1][3]==38)
        w,h,pixels=icon[2]
        def covered(x,y):
            sx=int((x+.5)*w/20);sy=int((y+.5)*h/20)
            return pixels[(sy*w+sx)*4+3]>0
        self.assertTrue(covered(10,3));self.assertTrue(covered(3,10));self.assertTrue(covered(16,10))
        self.assertFalse(covered(5,5));self.assertFalse(covered(10,7));self.assertTrue(covered(10,10))

    def test_inline_icons_are_high_resolution_with_antialiased_alpha(self):
        machine,path=self.game(b'title=Short\nrating=2.5/5\n')
        machine.panel()
        machine.write(0x44fac,2);machine.u.mem_write(machine.entries+924,bytes(machine.u.mem_read(machine.entries,924)))
        machine.u.mem_write(machine.entries,struct.pack('<i300s16si600s',1,b'Back',b'<<',-1,b''));machine.call('menu_draw',[])
        masks=list(machine.masks.values())
        menu=self.machine();menu.entry(kind=0,name='Atari cartridge menu (original)',path='',tag='MENU');menu.call('menu_draw',[])
        masks+=list(menu.masks.values())
        self.assertGreaterEqual(len(masks),7)
        for width,height,pixels in masks:
            self.assertGreaterEqual(width,128);self.assertGreaterEqual(height,128)
            alpha=set(pixels[3::4]);self.assertIn(0,alpha);self.assertIn(255,alpha)
            self.assertGreater(len(alpha),8,'Smooth edges require intermediate alpha coverage')

    def test_highscore_back_actions_share_the_browser_arrow(self):
        machine=self.machine();machine.entry(kind=1,name='Back',path='',tag='<<',count=-1);machine.call('menu_draw',[])
        expected=next(op[2] for op in machine.ops if op[0]=='mask' and op[1][0]==59)
        for level in range(1,10):
            with self.subTest(level=level):
                machine.call('hs_show',[level]);machine.ops.clear();machine.draws.clear();machine.call('menu_draw',[])
                icon=next(op for op in machine.ops if op[0]=='mask' and op[1][1]==94)
                self.assertEqual(icon[2],expected)
                self.assertEqual(icon[1],(59,94,38,38))
                self.assertFalse(any(d[0] in ('MENU','<<') and d[1]<100 for d in machine.draws))

    def test_highscore_system_rows_reuse_game_controller_masks(self):
        for system in ('2600','7800'):
            machine=self.machine();machine.entry(kind=3,name='Game',tag=system,path='/media/usb0/game',count=0)
            machine.call('menu_draw',[])
            expected=next(op[2] for op in machine.ops if op[0]=='mask' and op[1]==(59,94,38,38))
            machine.entry(kind=4,name='Atari '+system,tag='MENU',path=system,count=-1)
            machine.ops.clear();machine.call('menu_draw',[])
            actual=next(op[2] for op in machine.ops if op[0]=='mask' and op[1]==(59,94,38,38))
            self.assertEqual(actual,expected)

    def test_directory_and_score_rows_use_their_semantic_icons(self):
        machine=self.machine();captured={}
        cases=[('folder',2,'Games','DIR','/media/usb0/Games'),('drive_picker',4,'Drive','DIR','drive:0'),('usb',2,'usb0','DIR','/media/usb0'),
               ('trophy',4,'High scores','SCORES','highscores'),('score',4,'Galaga','SCORE','score:1_0'),
               ('view',4,'View current high scores','MENU','view'),
               ('backup_action',4,'Back up high scores','MENU','backup'),('backup_file',4,'backup-000003 (3 files)','MENU','backup-000003')]
        for key,kind,name,tag,path in cases:
            machine.entry(kind=kind,name=name,tag=tag,path=path,count=0);machine.ops.clear();machine.draws.clear();machine.call('menu_draw',[])
            icon=next(op for op in machine.ops if op[0]=='mask' and op[1][1]==94)
            self.assertEqual(icon[1],(59,94,38,38));captured[key]=icon[2]
            self.assertNotIn(tag,[d[0] for d in machine.draws if d[1]<100])
        self.assertEqual(captured['backup_action'],captured['backup_file'])
        self.assertNotEqual(captured['backup_file'],captured['trophy'])
        self.assertEqual(captured['usb'],captured['drive_picker'])
        self.assertNotEqual(captured['folder'],captured['usb'])
        self.assertEqual(captured['trophy'],captured['score']);self.assertEqual(captured['score'],captured['view'])
        self.assertNotEqual(captured['folder'],captured['trophy'])

    def test_unselected_back_row_does_not_restart_game_title_scroll(self):
        machine,path=self.game(b'title='+b'A'*120+b'\n',settle=False)
        machine.u.mem_write(machine.entries+924,bytes(machine.u.mem_read(machine.entries,924)))
        machine.u.mem_write(machine.entries,struct.pack('<i300s16si600s',1,b'Back',b'<<',-1,b''));machine.write(0x44fac,2);machine.write(0x44b98,1)
        machine.call('menu_draw',[]);machine.ticks+=1000;machine.call('menu_draw',[])
        machine.ticks+=2400;machine.ops.clear();machine.call('menu_draw',[])
        self.assertTrue(any(op[0]=='marquee' and op[3][0]==106 and op[2][0]>0 for op in machine.ops))

    def test_scan_skips_companion_directories_even_with_unknown_type(self):
        machine=self.machine()
        machine.directory_entries=[(4,'Ballblazer.a78.assets'),(0,'Berzerk.a26.assets'),(4,'Ordinary folder')]
        machine.call('menu_readdir',[1])
        self.assertEqual(machine.string(machine.u.reg_read(panel.UC_ARM_REG_R0)+11),'Ordinary folder')
        machine.directory_entries=[(8,'game.a78')]
        machine.call('menu_readdir',[1])
        self.assertEqual(machine.string(machine.u.reg_read(panel.UC_ARM_REG_R0)+11),'game.a78')
        machine.call('menu_readdir',[1])
        self.assertEqual(machine.u.reg_read(panel.UC_ARM_REG_R0),0)

    def test_fast_navigation_only_loads_a_cover_before_the_idle_second(self):
        machine,path=self.game(b'title=First game\n',settle=False)
        paths=[path,'/media/usb0/Atari 7800/Second.a78','/media/usb0/Atari 7800/Third.a78']
        for p in paths:
            machine.files[p+'.assets/metadata.ini']=b'title=Clean title\ndescription=Settled details.\n'
            machine.files[p+'.assets/screenshot.png']=b'image'
            machine.files[p+'.assets/cover.png']=b'image'
        for p in paths:
            machine.entry(kind=3,name=p.rsplit('/',1)[1],path=p,count=0,tag='7800')
            machine.write(0x44890,0)
            machine.call('menu_draw',[]);machine.ticks+=50
            self.assertFalse(any('.assets/' in p or '/images/' in p for p in machine.opens))
            self.assertEqual(machine.images,[])
        machine.ticks+=49;machine.call('menu_draw',[])
        self.assertEqual(machine.images,[])
        machine.call('menu_delay',[12])
        self.assertEqual(machine.images,[paths[-1]+'.assets/cover.png'])
        self.assertFalse(any(p.endswith('metadata.ini') for p in machine.opens))
        machine.ticks=2099;machine.call('menu_draw',[])
        self.assertFalse(any(p.endswith('metadata.ini') for p in machine.opens))
        machine.call('menu_delay',[12])
        self.assertEqual(machine.images,[paths[-1]+'.assets/cover.png',paths[-1]+'.assets/screenshot.png'])
        machine.ticks+=500;machine.call('menu_delay',[12])
        self.assertIn('Settled details.',[op[1][0] for op in machine.ops if op[0]=='marquee'])

    def test_short_title_details_load_after_pause_without_another_button(self):
        machine,path=self.game(b'title=Clean title\ndescription=Settled details.\n',settle=False)
        machine.files[path+'.assets/screenshot.png']=b'image'
        machine.call('menu_draw',[])
        self.assertNotIn('Clean title',[d[0] for d in machine.draws])
        before=machine.draw_calls;machine.ticks+=1000
        machine.call('menu_delay',[12])
        self.assertEqual(machine.draw_calls,before+1)
        self.assertIn('Clean title',[d[0] for d in machine.draws])
        self.assertEqual(machine.images,[path+'.assets/screenshot.png'])

    def test_repeated_navigation_resets_pause_even_at_list_boundary(self):
        machine,path=self.game(b'title=Clean title\n',settle=False)
        machine.files[path+'.assets/screenshot.png']=b'image'
        machine.call('menu_draw',[])
        for i in range(3):
            machine.ticks+=200;machine.call('menu_act',[1]);machine.call('menu_draw',[])
            self.assertEqual(machine.images,[])
        machine.ticks+=999;machine.call('menu_draw',[]);self.assertEqual(machine.images,[])
        machine.call('menu_delay',[12]);self.assertEqual(machine.images,[path+'.assets/screenshot.png'])

    def test_return_to_cached_game_reuses_assets_but_hides_them_while_moving(self):
        machine,path=self.game(b'title=Cached title\n',settle=False)
        machine.files[path+'.assets/screenshot.png']=b'image'
        machine.files[path+'.assets/cover.png']=b'image'
        machine.call('menu_draw',[]);machine.ticks+=100;machine.call('menu_delay',[12])
        machine.ticks+=900;machine.call('menu_delay',[12])
        images=list(machine.images);opens=list(machine.opens)
        machine.entry(kind=3,name='Other',path='/media/usb0/Atari 7800/Other.a78',count=0)
        machine.ops.clear();machine.call('menu_draw',[])
        self.assertFalse(any(op[0]=='image' for op in machine.ops))
        machine.ticks+=100;machine.entry(kind=3,name='Ballblazer',path=path,count=0)
        machine.call('menu_draw',[]);machine.ticks+=1000;machine.call('menu_delay',[12])
        self.assertEqual(machine.images,images)
        self.assertEqual(machine.opens,opens)

    def test_legacy_box_art_is_deferred_and_probed_once(self):
        machine,path=self.game(b'title=Ballblazer\n',settle=False)
        legacy='/media/usb0/Atari 7800/images/Ballblazer (USA).png'
        machine.files[legacy]=b'legacy art'
        machine.write(0x44890,0);machine.call('menu_draw',[])
        self.assertNotIn(legacy,machine.opens)
        machine.ticks+=100;machine.call('menu_delay',[12])
        self.assertIn(legacy,machine.images)
        self.assertFalse(any(p.endswith('metadata.ini') for p in machine.opens))
        opens=list(machine.opens);machine.call('menu_draw',[])
        self.assertEqual(machine.opens,opens)
        self.assertTrue(any(op[0]=='image' and op[1]==legacy for op in machine.ops))

    def test_pause_handles_tick_counter_wraparound(self):
        machine,path=self.game(b'title=Clean title\n',settle=False)
        machine.files[path+'.assets/screenshot.png']=b'image'
        machine.ticks=0xfffffff0;machine.call('menu_draw',[])
        machine.ticks+=999;machine.call('menu_draw',[]);self.assertEqual(machine.images,[])
        machine.call('menu_delay',[12]);self.assertEqual(machine.images,[path+'.assets/screenshot.png'])

    def test_fire_launches_immediately_while_details_are_pending(self):
        machine,path=self.game(b'title=Clean title\n',settle=False)
        machine.call('menu_draw',[]);machine.call('menu_act',[5])
        self.assertEqual(machine.exit_code,0)
        self.assertEqual(machine.files['/tmp/romenu.sel'].decode().strip(),path)
        self.assertFalse(any('.assets/' in p for p in machine.opens))

    def test_visible_titles_wait_for_pause_and_are_then_cached(self):
        machine,path=self.game(b'title=First title\n',settle=False)
        second='/media/usb0/Atari 7800/Second.a78'
        machine.files[second+'.assets/metadata.ini']=b'title=Second title\n'
        machine.files[path+'.assets/screenshot.png']=b'image'
        machine.u.mem_write(machine.entries+924,struct.pack('<i300s16si600s',3,b'Second',b'7800',1,second.encode()))
        machine.write(0x44fac,2)
        machine.call('menu_draw',[])
        self.assertFalse(any('.assets/' in p for p in machine.opens))
        machine.ticks+=1000;machine.call('menu_delay',[12])
        self.assertIn('Second title',[d[0] for d in machine.draws])
        opens=list(machine.opens);machine.call('menu_draw',[])
        self.assertEqual(machine.opens,opens)

    def test_same_filename_on_separate_drives_has_own_metadata(self):
        machine,path=self.game(b'title=First drive\n')
        machine.label();self.assertEqual(machine.draws[-1][0],'First drive')
        machine.root_entries=[(3,'Ballblazer (USA)','7800',0,'/media/usb1/Ballblazer (USA).a78')]
        machine.files['/media/usb1/Ballblazer (USA).a78.assets/metadata.ini']=b'title=Second drive\n'
        machine.u.mem_write(0x320000,b'/media/usb1\0')
        machine.call('menu_enter',[0x320000,0]);machine.label()
        machine.pause();machine.label()
        self.assertEqual(machine.draws[-1][0],'Second drive')


if __name__=='__main__':
    unittest.main()
