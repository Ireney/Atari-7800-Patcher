"""Execute the compiled ARM hooks with mocked filesystem and SDL boundaries."""
import base64
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from add_transition_screens import load_patcher
from build_menu_panel import build
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *


from menu_simulator import MenuMachine


class MenuPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.temp.name)/'base.bin'
        cls.binary = Path(cls.temp.name)/'panel.bin'
        patcher = load_patcher()
        cls.base.write_bytes(zlib.decompress(base64.b64decode(patcher['PANEL_BASE'])))
        cls.report = build(cls.base,cls.binary)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def machine(self, config=''):
        return MenuMachine(self.binary,self.report['exports'],config)

    def test_drive_label_count_and_panel(self):
        machine = self.machine()
        machine.entry()
        machine.label()
        self.assertEqual(machine.draws[0][0],'ATARI GAMES (870 games)')
        self.assertIn('870 games available',machine.panel())
        self.assertIn('/oem/vendor/bin/romenu-icon-usb.png',machine.images)
        self.assertEqual(machine.copies,[(960,110,200,200)])
        self.assertEqual(machine.presents,1)

    def test_special_menu_icons_and_custom_metadata(self):
        for name,key,expected in [('Atari cartridge menu (original)','cartridge','Play a cartridge'),
                                  ('Backup cartridge to USB','backup','Back up your cartridge')]:
            with self.subTest(key=key):
                machine = self.machine(f'[{key}]\nicon = menu-icons/custom.png\n')
                machine.entry(kind=0,name=name,path='',count=-1,tag='MENU')
                self.assertIn(expected,machine.panel())
                self.assertEqual(machine.images,[f'/media/usb0/menu-icons/custom.png'])

    def test_menu_icon_tint_preserves_transparency(self):
        for layout,expected in [('RGBA','e82020'),('BGRA','2020e8')]:
            with self.subTest(layout=layout):
                machine = self.machine()
                machine.surface_layout = layout
                machine.entry()
                machine.panel()
                pixels = bytes(machine.u.mem_read(machine.surface_pixels,16))
                self.assertEqual(pixels,bytes.fromhex(' '.join(expected+alpha for alpha in ('ff','80','00','40'))))
        machine = self.machine()
        machine.surface_layout = 'palette'
        machine.entry()
        machine.panel()
        self.assertEqual(bytes(machine.u.mem_read(0x3f3100,8)),bytes.fromhex('e82020ff e8202080'))

    def test_menu_chrome_uses_icon_primary_color(self):
        machine=self.machine()
        machine.call('menu_color',[1,151,40,21,255])
        self.assertEqual(machine.color,(232,32,32,255))
        machine.call('menu_color',[1,28,34,44,255])
        self.assertEqual(machine.color,(28,34,44,255))
        machine.entry()
        machine.panel()
        self.assertEqual(machine.image_tint,(232,32,32))

    def test_backup_labels_and_legacy_metadata(self):
        machine = self.machine('[dump]\nicon=custom.png\n')
        machine.entry(kind=0,name='Dump cartridge to USB',path='',count=-1,tag='MENU')
        machine.label('Dump cartridge to USB')
        self.assertEqual(machine.draws[-1][0], 'Backup cartridge to USB')
        machine.label('Hold SELECT: Back      Choose cartridge play or dump')
        self.assertIn('Choose cartridge play or backup',machine.draws[-1][0])
        self.assertIn('Press Fire to back up',machine.panel())
        self.assertEqual(machine.images,['/media/usb0/custom.png'])
        for config in ('[dump]\nicon=old.png\n[backup]\nicon=new.png\n',
                       '[backup]\nicon=new.png\n[dump]\nicon=old.png\n'):
            machine = self.machine(config)
            machine.entry(kind=0,name='Backup cartridge to USB',path='',count=-1,tag='MENU')
            machine.panel()
            self.assertEqual(machine.images,['/media/usb0/new.png'])

    def test_contents_never_use_menu_icons(self):
        machine = self.machine('[usb]\nicon=menu-icons/custom.png\n')
        machine.entry(kind=2,name='Adventure',path='/media/usb0/Adventure',count=12)
        machine.label('Adventure  (12)')
        self.assertEqual(machine.draws[0][0],'Adventure  (12)')
        self.assertIn('12 games available',machine.panel())
        self.assertEqual(machine.images,[])
        machine = self.machine()
        machine.entry(kind=3,name='Berzerk',path='/media/usb0/berzerk.a26',count=0,tag='2600')
        self.assertEqual(machine.panel(),[])
        self.assertEqual(machine.rectangles,[])
        machine.label('No box art')
        self.assertIn('Artwork unavailable',machine.panel())
        self.assertEqual(machine.images,[])

    def test_matching_folder_icons_and_cache(self):
        path='/media/usb0/Atari 7800'
        icon=path+'/Atari 7800.png'
        machine=self.machine('[usb]\nicon=menu-icons/usb.png\n')
        machine.files[icon]=b'icon'
        machine.entry(kind=2,name='Atari 7800',path=path,count=40)
        self.assertIn('40 games available',machine.panel())
        self.assertEqual(machine.images,[icon])
        self.assertEqual(len(machine.copies),1)
        machine.panel()
        self.assertEqual(machine.images,[icon])
        self.assertEqual(len(machine.copies),2)
        machine.entry(kind=2,name='Atari 2600',path='/media/usb0/Atari 2600',count=800)
        machine.panel()
        self.assertEqual(len(machine.copies),2, 'Previous folder image must not leak')

    def test_browsed_folder_icon_and_game_art_precedence(self):
        path='/media/usb0/Atari 2600'
        icon=path+'/Atari 2600.png'
        machine=self.machine()
        machine.files[icon]=b'icon'
        machine.u.mem_write(0x44da4,path.encode()+b'\0')
        machine.entry(kind=1,name='Back',path='',count=-1,tag='MENU')
        self.assertIn('Atari 2600',machine.panel())
        self.assertEqual(machine.images,[icon])
        machine=self.machine()
        machine.files[icon]=b'icon'
        machine.u.mem_write(0x44da4,path.encode()+b'\0')
        machine.entry(kind=3,name='Berzerk',path=path+'/berzerk.a26',count=0,tag='2600')
        machine.panel()
        self.assertEqual(machine.images,[], 'Existing game art must retain precedence')
        machine.label('No box art')
        self.assertIn('Berzerk',machine.panel())
        self.assertEqual(machine.images,[icon])

    def test_browsed_drive_header_uses_volume_label(self):
        machine=self.machine()
        machine.u.mem_write(0x44da4,b'/media/usb0\0')
        machine.entry()
        machine.label('USB GAMES  /  usb0')
        self.assertEqual(machine.draws[-1][0],'USB GAMES  /  ATARI GAMES')

    def test_folder_image_extension_order_and_exact_name(self):
        path='/media/usb0/ROM Backups'
        machine=self.machine()
        machine.files[path+'/unrelated.png']=b'ignore'
        machine.files[path+'/ROM Backups.png']=b'bad'
        machine.files[path+'/ROM Backups.jpg']=b'good'
        machine.bad_images.add(path+'/ROM Backups.png')
        machine.entry(kind=2,name='ROM Backups',path=path,count=2)
        machine.panel()
        self.assertEqual(machine.images,[path+'/ROM Backups.png',path+'/ROM Backups.jpg'])
        machine=self.machine()
        machine.files[path+'/ROM Backups.PNG']=b'icon'
        machine.entry(kind=2,name='ROM Backups',path=path,count=2)
        machine.panel()
        self.assertEqual(machine.images,[path+'/ROM Backups.PNG'])

    def test_icon_none_and_bad_paths(self):
        for value in ('none','../other.png','/etc/passwd','menu-icons/../../other.png'):
            with self.subTest(value=value):
                machine = self.machine('[usb]\nicon='+value+'\n')
                machine.entry()
                machine.panel()
                self.assertEqual(machine.images,[] if value=='none' else ['/oem/vendor/bin/romenu-icon-usb.png'])

    def test_missing_custom_icon_uses_default(self):
        machine = self.machine('[usb]\nicon=missing.png\n')
        machine.entry()
        machine.panel()
        self.assertEqual(machine.images, ['/media/usb0/missing.png',
                                         '/oem/vendor/bin/romenu-icon-usb.png'])
        self.assertEqual(len(machine.copies),1)

    def test_multiple_drive_labels_and_icons(self):
        machine = self.machine()
        machine.files['/media/usb1/atari-menu.ini'] = b'[usb]\nicon=custom.png\n'
        machine.entry(name='usb1',path='/media/usb1',count=2)
        machine.label('usb1  (2)')
        self.assertEqual(machine.draws[0][0],'SECOND DRIVE (2 games)')
        self.assertIn('SECOND DRIVE',machine.panel())
        self.assertEqual(machine.images,['/media/usb1/custom.png'])


if __name__ == '__main__':
    unittest.main()
