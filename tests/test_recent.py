"""Persistent launch history and compiled ARM recent-game browser regressions."""
import base64
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from add_transition_screens import load_patcher
from build_menu_panel import build
from menu_simulator import MenuMachine


class RecentBackendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.drive = self.root/'usb0'; self.drive.mkdir()
        self.mounts = self.root/'mounts'
        self.mounts.write_text(f'/dev/test {self.drive} vfat rw 0 0\n')
        helper = self.root/'blkid'
        helper.write_text('#!/bin/sh\necho \'/dev/test: UUID="1234-5678" TYPE="vfat"\'\n')
        helper.chmod(0o755)
        self.history = self.root/'history'
        self.out = self.root/'out'
        self.env = dict(os.environ, ROMENU_RECENT_HISTORY=str(self.history),
                        ROMENU_RECENT_OUT=str(self.out), ROMENU_RECENT_DRIVES=str(self.root/'drives'),
                        ROMENU_MEDIA=str(self.root/'usb'), ROMENU_PROC_MOUNTS=str(self.mounts),
                        PATH=str(self.root)+':'+os.environ['PATH'])

    def run_backend(self, *args):
        subprocess.run(['/bin/bash', str(ROOT/'firmware/romenu_recent.sh'), *map(str,args)],
                       env=self.env, check=True, capture_output=True)

    def test_order_deduplication_limit_and_restart(self):
        self.run_backend('prepare')
        for i in range(12):
            rom = self.drive/f'Game {i}.a78'; rom.touch()
            self.run_backend('record',rom)
        self.assertEqual(len(self.history.read_text().splitlines()),10)
        self.run_backend('record',self.drive/'Game 5.a78')
        self.run_backend('prepare')
        rows = self.out.read_text().splitlines()
        self.assertEqual(len(rows),10)
        self.assertEqual(rows[0],f'7800\tGame 5\t{self.drive}/Game 5.a78')
        self.assertIn('\tGame 11\t',rows[1])
        self.assertEqual(sum('\tGame 5\t' in r for r in rows),1)
        self.assertNotIn('Game 0.a78',self.history.read_text())

    def test_mount_renumber_disconnect_and_missing_files(self):
        rom = self.drive/'Game.a26'; rom.touch()
        self.run_backend('prepare'); self.run_backend('record',rom)
        saved = self.history.read_bytes()
        other = self.root/'usb3'; self.drive.rename(other)
        self.mounts.write_text(f'/dev/test {other} vfat rw 0 0\n')
        self.run_backend('prepare')
        self.assertEqual(self.out.read_text(),f'2600\tGame\t{other}/Game.a26\n')
        self.mounts.write_text(''); self.run_backend('prepare')
        self.assertEqual(self.out.read_text(),''); self.assertEqual(self.history.read_bytes(),saved)
        self.mounts.write_text(f'/dev/test {other} vfat rw 0 0\n')
        self.run_backend('prepare'); self.assertIn('Game.a26',self.out.read_text())
        (other/'Game.a26').unlink(); self.run_backend('prepare')
        self.assertEqual(self.out.read_text(),''); self.assertEqual(self.history.read_bytes(),saved)

    def test_literal_names_and_unusable_history(self):
        self.run_backend('prepare')
        rom = self.drive/'A \\ B $HOME [demo].BIN'; rom.touch()
        self.run_backend('record',rom); self.run_backend('record',rom); self.run_backend('prepare')
        self.assertEqual(len(self.history.read_text().splitlines()),1)
        self.assertIn(str(rom),self.out.read_text())
        self.history.write_text('uuid:1234-5678\t../escape.a78\ninvalid\n')
        self.run_backend('prepare'); self.assertEqual(self.out.read_text(),'')
        self.env['ROMENU_RECENT_HISTORY']=str(self.root/'missing'/'history')
        self.run_backend('record',rom)  # Persistence failure must not stop a launch.

    def test_uuidless_drive_uses_original_mount(self):
        (self.root/'blkid').write_text('#!/bin/sh\nexit 1\n')
        rom = self.drive/'Game.a78'; rom.touch()
        self.run_backend('prepare'); self.run_backend('record',rom); self.run_backend('prepare')
        self.assertIn(str(rom), self.out.read_text())
        other = self.root/'usb2'; self.drive.rename(other)
        self.mounts.write_text(f'/dev/test {other} vfat rw 0 0\n')
        self.run_backend('prepare'); self.assertEqual(self.out.read_text(),'')


class RecentMenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        folder = Path(cls.temp.name); source=folder/'base'; cls.binary=folder/'menu'
        source.write_bytes(zlib.decompress(base64.b64decode(load_patcher()['PANEL_BASE'])))
        cls.report=build(source,cls.binary)

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def machine(self, rows=b''):
        m=MenuMachine(self.binary,self.report['exports'])
        m.files['/tmp/romenu-recent.tsv']=rows
        m.u.mem_write(0x320000,b'/media\0')
        m.call('menu_enter',[0x320000,0x320006])
        return m

    def names(self,m):
        n=struct.unpack('<I',m.u.mem_read(0x44fac,4))[0]
        return [m.string(m.entries+i*924+4) for i in range(n)]

    def choose(self,m,index,action=5):
        m.write(0x44b98,index); m.ticks+=500; m.call('menu_act',[action])

    def counter(self,m):
        m.u.mem_write(0x320800,b'1 of 2\0'); m.draws.clear()
        m.call('menu_text',[4,0x320800,0xffffffff,828,606,100,2])
        return bool(m.draws)

    def test_empty_back_controller_and_clock(self):
        m=self.machine()
        self.assertEqual(self.names(m)[-1],'Recently played')
        self.assertFalse(self.counter(m))
        self.choose(m,2)
        self.assertEqual(self.names(m),['Back','No recently played games'])
        self.assertFalse(self.counter(m))
        self.choose(m,1); self.assertEqual(m.exit_code,None)
        self.choose(m,0,6); self.assertIn('Recently played',self.names(m))
        m.write(0x44b98,2);m.call('menu_text',[1,0x320000,0xffffffff,60,95,60,0])
        self.assertTrue(m.masks)
        self.assertIn('/oem/vendor/bin/romenu-icon-recent.png',m.images+m.panel())

    def test_catalog_index_cover_metadata_and_immediate_launch(self):
        path='/media/usb0/Atari 7800/Ballblazer.a78'
        m=self.machine(f'7800\tBallblazer\t{path}\n'.encode())
        m.game_record(7,path,'7800')
        self.choose(m,2)
        self.assertEqual(self.names(m),['Back','Ballblazer'])
        self.assertTrue(self.counter(m))
        self.assertEqual(struct.unpack('<i',m.u.mem_read(m.entries+924+320,4))[0],7)
        m.files[path+'.assets/metadata.ini']=b'title=Ballblazer title\nyear=1987\nplayers=2\ndescription=Ball game\n'
        m.files[path+'.assets/cover.png']=b'image'
        m.files[path+'.assets/screenshot.png']=b'image'
        m.write(0x44b98,1);m.pause(100);m.panel(settle=False)
        self.assertIn(path+'.assets/cover.png',m.images)
        self.assertNotIn(path+'.assets/metadata.ini',m.opens)
        m.ticks+=1000;m.panel()
        self.assertIn('1987  |  2 players',[d[0] for d in m.draws])
        self.assertIn(path+'.assets/screenshot.png',m.images)
        m.u.mem_write(0x320900,b'Ballblazer\0')
        m.call('menu_text',[1,0x320900,0xffffffff,190,140,638,0])
        self.assertEqual(m.draws[-1][0],'Ballblazer title')
        self.choose(m,1)
        self.assertEqual(m.exit_code,0)
        self.assertEqual(m.files['/tmp/romenu.sel'],path.encode())

    def test_native_cover_and_launch_before_metadata_pause(self):
        path='/media/usb0/Atari 7800/Game.a78'
        m=self.machine(f'7800\tGame\t{path}\n'.encode())
        m.game_record(3,path,'7800');self.choose(m,2)
        legacy='/media/usb0/Atari 7800/images/Game.png';m.files[legacy]=b'legacy art'
        m.write(0x44b98,1);m.write(0x44890,0)
        m.call('menu_draw',[]);m.ticks+=100;m.call('menu_delay',[12])
        self.assertIn(legacy,m.images)
        self.assertFalse(any(p.endswith('metadata.ini') for p in m.opens))
        self.choose(m,1)
        self.assertEqual(m.exit_code,0);self.assertEqual(m.files['/tmp/romenu.sel'],path.encode())

    def test_back_and_unscanned_records(self):
        m=self.machine(b'7800\tMissing\t/media/usb0/missing.a78\n')
        self.choose(m,2);self.assertEqual(self.names(m),['Back','No recently played games'])
        self.choose(m,0);self.assertIn('Recently played',self.names(m))

    def test_packaged_launcher_and_backend(self):
        p=load_patcher();decode=lambda name:zlib.decompress(base64.b64decode(p['FILES'][name]))
        self.assertEqual(decode('romenu_recent.sh'),(ROOT/'firmware/romenu_recent.sh').read_bytes())
        menu=decode('dmenu.bin').decode()
        self.assertIn('"$BIN/romenu_recent.sh" prepare',menu)
        self.assertLess(menu.index('"$BIN/romenu_recent.sh" record'),menu.index('    log "launch $lp'))
        self.assertEqual(decode('romenu-icon-recent.png'),(ROOT/'examples/menu-icons/recent.png').read_bytes())
