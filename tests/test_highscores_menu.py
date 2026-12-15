import base64
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from add_transition_screens import load_patcher
from build_menu_panel import build
from menu_simulator import MenuMachine


class HighScoreMenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();folder=Path(cls.temp.name)
        source=folder/'base';cls.binary=folder/'menu'
        source.write_bytes(zlib.decompress(base64.b64decode(load_patcher()['PANEL_BASE'])))
        cls.report=build(source,cls.binary)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def machine(self):
        m=MenuMachine(self.binary,self.report['exports'])
        m.files['/tmp/romenu-drives.tsv']=b'/media/usb0\tLexar\n/media/usb1\tSecond drive\n'
        m.files['/tmp/romenu-highscores.tsv']=(b'S\t2600\t2\t65536\nS\t7800\t3\t67584\n'
            b'B\t2600\t0\tbackup-000001\t2\nB\t7800\t0\tbackup-000003\t3\n')
        m.u.mem_write(0x44980,b'/media\0');m.u.mem_write(0x320000,b'/media\0')
        m.call('menu_enter',[0x320000,0x320006])
        return m

    def entries(self,m):
        n=struct.unpack('<I',m.u.mem_read(0x44fac,4))[0]
        return [m.string(m.entries+i*924+4) for i in range(n)]

    def choose(self,m,index):
        m.ticks+=500;m.write(0x44b98,index);m.call('menu_act',[5])
        if m.exit_code==20 and m.files.get('/tmp/romenu-highscores-request',b'').startswith(b'list\t'):
            m.exit_code=None;m.files.pop('/tmp/romenu-highscores-request')
            m.call('hs_load',[]);m.call('hs_show',[5])

    def open_scores(self,m):
        self.assertEqual(self.entries(m),['Recently played','Play cartridge','High scores'])
        self.choose(m,2)
        self.assertEqual(self.entries(m),['Back','Atari 2600','Atari 7800'])

    def test_fire_bounce_and_hold_do_not_activate_new_submenu(self):
        m=self.machine();self.open_scores(m)
        for _ in range(12):
            m.ticks+=40;m.call('menu_act',[5])
            self.assertEqual(self.entries(m),['Back','Atari 2600','Atari 7800'])
        self.choose(m,1)
        self.assertEqual(self.entries(m),['Back','View current high scores','Back up high scores','Restore high scores'])
        m.ticks+=20;m.call('menu_act',[5])
        self.assertEqual(self.entries(m),['Back','View current high scores','Back up high scores','Restore high scores'])

    def test_root_menu_order_preserves_drive_selection(self):
        m=MenuMachine(self.binary,self.report['exports'])
        m.root_selected=1
        m.root_entries=[(0,'Atari cartridge menu (original)','MENU',-1,''),
            (2,'Lexar','DIR',10,'/media/usb0'),(4,'Backup cartridge to USB','',-1,''),
            (2,'Second drive','DIR',4,'/media/usb1')]
        m.u.mem_write(0x44980,b'/media\0');m.u.mem_write(0x320000,b'/media\0')
        m.call('menu_enter',[0x320000,0x320006])
        self.assertEqual(self.entries(m),['Recently played','Lexar','Second drive','Play cartridge','High scores','Backup cartridge to USB'])
        self.assertEqual(struct.unpack('<I',m.u.mem_read(0x44b98,4))[0],1)
        self.assertEqual(m.string(m.entries+3*924+304),'MENU')

    def test_submenu_navigation_panel_and_return(self):
        m=self.machine();self.open_scores(m)
        m.write(0x44b98,1);self.assertIn('2 saved-score files',m.panel())
        self.assertIn('/oem/vendor/bin/romenu-icon-atari2600.png',m.images)
        self.choose(m,1)
        self.assertEqual(self.entries(m),['Back','View current high scores','Back up high scores','Restore high scores'])
        m.ticks+=500;m.call('menu_act',[6]);self.assertEqual(self.entries(m),['Back','Atari 2600','Atari 7800'])
        m.ticks+=500;m.call('menu_act',[6]);self.assertIn('High scores',self.entries(m))

    def test_backup_requests_selected_console_and_drive(self):
        for console,index in ((2600,1),(7800,2)):
            with self.subTest(console=console):
                m=self.machine();self.open_scores(m);self.choose(m,index);self.choose(m,2)
                self.assertEqual(self.entries(m),['Back','Lexar','Second drive'])
                self.choose(m,2)
                self.assertEqual(m.exit_code,20)
                self.assertEqual(m.files['/tmp/romenu-highscores-request'],f'backup\t{console}\t1\t\n'.encode())

    def test_restore_requires_confirmation_with_cancel_default(self):
        m=self.machine();self.open_scores(m);self.choose(m,2);self.choose(m,3);self.choose(m,1)
        self.assertEqual(self.entries(m),['Back','backup-000003 (3 files)'])
        self.choose(m,1)
        self.assertEqual(self.entries(m),['Cancel','Restore selected backup','View backup high scores'])
        self.assertEqual(struct.unpack('<I',m.u.mem_read(0x44b98,4))[0],0)
        self.assertNotIn('/tmp/romenu-highscores-request',m.files)
        self.choose(m,0);self.assertEqual(self.entries(m),['Back','backup-000003 (3 files)'])
        self.choose(m,1);self.choose(m,1)
        self.assertEqual(m.exit_code,20)
        self.assertEqual(m.files['/tmp/romenu-highscores-request'],b'restore\t7800\t0\tbackup-000003\n')

    def test_backup_preview_resume_paging_and_return_to_confirmation(self):
        m=MenuMachine(self.binary,self.report['exports'])
        m.files['/tmp/romenu-highscores-resume']=b'4\t7800\t0\tbackup-000003\n'
        m.files['/tmp/romenu-highscores.tsv']=b'V\t1_0\tGalaga\tBackup score\t1. ABC  12345\t\t\t\t\nP\t0\t1\n'
        m.u.mem_write(0x44980,b'/media\0');m.u.mem_write(0x320000,b'/media\0')
        m.call('menu_enter',[0x320000,0x320006])
        self.assertEqual(self.entries(m),['Back','Galaga','More games'])
        self.assertIn('1. ABC  12345',m.panel())
        self.choose(m,2)
        self.assertEqual(m.files['/tmp/romenu-highscores-request'],b'preview\t7800\t0\tbackup-000003:1\n')
        m.exit_code=None;m.ticks+=500;m.call('menu_act',[6])
        self.assertEqual(self.entries(m),['Cancel','Restore selected backup','View backup high scores'])
        self.choose(m,2)
        self.assertEqual(m.files['/tmp/romenu-highscores-request'],b'preview\t7800\t0\tbackup-000003:0\n')
        m.exit_code=None;self.choose(m,1)
        self.assertEqual(m.files['/tmp/romenu-highscores-request'],b'restore\t7800\t0\tbackup-000003\n')

    def test_view_requests_and_read_only_scores_in_panel(self):
        m=self.machine();self.open_scores(m);self.choose(m,2);self.choose(m,1)
        self.assertEqual(m.exit_code,20)
        self.assertEqual(m.files['/tmp/romenu-highscores-request'],b'view\t7800\t0\t0\n')
        m.exit_code=None
        m.files['/tmp/romenu-highscores.tsv']=b'V\t1_0\tGalaga (mode 1)\tHigh Score Cart\t1. ABC  55330\t2. DEF  12000\t\t\t\nP\t0\t0\n'
        m.call('hs_load',[]);m.call('hs_show',[8])
        self.assertEqual(self.entries(m),['Back','Galaga (mode 1)'])
        texts=m.panel();self.assertIn('1. ABC  55330',texts);self.assertIn('2. DEF  12000',texts)
        self.choose(m,1);self.assertIsNone(m.exit_code)
        m.ticks+=500;m.call('menu_act',[6])
        self.assertIn('View current high scores',self.entries(m))

    def test_launcher_resume_returns_to_restore_list(self):
        m=MenuMachine(self.binary,self.report['exports'])
        m.files['/tmp/romenu-highscores-resume']=b'2\t7800\t0\n'
        m.files['/tmp/romenu-highscores.tsv']=b'S\t2600\t0\t0\nS\t7800\t1\t10\nB\t7800\t0\tbackup-000003\t1\nP\t0\t0\n'
        m.u.mem_write(0x44980,b'/media\0');m.u.mem_write(0x320000,b'/media\0')
        m.call('menu_enter',[0x320000,0x320006])
        self.assertEqual(self.entries(m),['Back','backup-000003 (1 file)'])
        self.assertIsNone(m.exit_code)

    def test_backup_pagination_requests_older_page(self):
        m=self.machine();m.files['/tmp/romenu-highscores.tsv']+=b'P\t0\t1\n'
        self.open_scores(m);self.choose(m,2);self.choose(m,3);self.choose(m,1)
        self.assertEqual(self.entries(m)[-1],'Older backups')
        m.ticks+=500;m.write(0x44b98,2);m.call('menu_act',[5])
        self.assertEqual(m.exit_code,20)
        self.assertEqual(m.files['/tmp/romenu-highscores-request'],b'list\t7800\t0\t1\n')

    def test_missing_backups_and_custom_icon(self):
        m=self.machine();m.files['/media/usb0/atari-menu.ini']=b'[high_scores]\nicon=menu-icons/trophy.png\n'
        m.write(0x44b98,2);m.panel();self.assertIn('/media/usb0/menu-icons/trophy.png',m.images)
        self.open_scores(m);self.choose(m,1);self.choose(m,3);self.choose(m,2)
        self.assertEqual(self.entries(m),['Back','No backups found'])
        self.choose(m,1);self.assertIsNone(m.exit_code)

    def test_position_counter_is_only_for_nonempty_browser_lists(self):
        m=self.machine();self.open_scores(m);self.choose(m,1)
        m.files['/tmp/romenu-highscores.tsv']+=b'V\t1_0\tGalaga\tSaved scores\t1. ABC  12345\t\t\t\t\n'
        m.call('hs_load',[])
        for level in (1,2,6,7):
            with self.subTest(action_level=level):
                m.call('hs_show',[level]);m.draws.clear();m.call('menu_draw',[])
                self.assertFalse(any(d[2]==606 for d in m.draws))
        for level in (3,4,5,8,9):
            with self.subTest(browser_level=level):
                m.call('hs_show',[level]);m.draws.clear();m.call('menu_draw',[])
                self.assertTrue(any(d[2]==606 for d in m.draws))
        m.files['/tmp/romenu-highscores.tsv']=b'';m.call('hs_load',[])
        for level in (5,8,9):
            m.call('hs_show',[level]);m.draws.clear();m.call('menu_draw',[])
            self.assertFalse(any(d[2]==606 for d in m.draws))

class HighScorePackagingTests(unittest.TestCase):
    def test_launcher_refresh_is_repeatable_and_keeps_cartridge_backup(self):
        from add_highscores import update
        import subprocess
        files={name:zlib.decompress(base64.b64decode(value)) for name,value in load_patcher()['FILES'].items()}
        menu=files['dmenu.bin'].decode()
        if '6) dump_cartridge_to_usb;' not in menu:
            menu=menu.replace('        5) stock no-games;;','        5) stock no-games;;\n        6) dump_cartridge_to_usb; exec /bin/bash "$0";;')
        files['dmenu.bin']=menu.encode()
        updated=update(files)
        self.assertIn(b'6) dump_cartridge_to_usb;',updated['dmenu.bin'])
        self.assertIn(b'"$nrc" = 20',updated['dmenu.bin'])
        self.assertEqual(updated,update(updated))
        for name in ('dmenu.bin','romenu_highscores.sh','romenu_transition.sh'):
            subprocess.run(['/bin/bash','-n'],input=updated[name],check=True)


if __name__=='__main__':unittest.main()
