import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT/'firmware/romenu_highscores.sh'


class HighScoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.cores = self.root/'oem/retroarch/cores'
        (self.cores/'savekey').mkdir(parents=True)
        (self.cores/'hsc').mkdir()
        self.drive = self.root/'Lexar drive';self.drive.mkdir()
        drives = self.root/'drives';drives.write_text(f'{self.drive}\tLexar\n')
        self.env = dict(os.environ, ROMENU_HS_ROOT=str(self.root), ROMENU_BIN=str(ROOT/'firmware'), ROMENU_HS_DRIVES=str(drives),
                        ROMENU_HS_STATE=str(self.root/'state'), ROMENU_HS_LOCK=str(self.root/'lock'))

    def tearDown(self):
        self.temp.cleanup()

    def run_backend(self, *args, ok=True):
        result = subprocess.run(['/bin/bash', str(SCRIPT), *args],env=self.env,
                                text=True,capture_output=True,timeout=30)
        if ok:self.assertEqual(result.returncode,0,result.stderr)
        else:self.assertNotEqual(result.returncode,0,result.stdout)
        return result

    def save(self, name, data):
        path=self.cores/name;path.write_bytes(data);return path

    def backup(self, system):
        self.run_backend('backup',system,'0')
        return self.drive/'High Score Backups'/f'Atari {system}'/'backup-000001'

    def test_both_console_roundtrips_and_scope(self):
        for system,files in [('2600',{'savekey/savekey_eeprom.dat':b'2600 scores',
                                     'savekey/atarivox_eeprom.dat':b'2600 shared'}),
                             ('7800',{'hsc/game123.hs':b'7800 scores',
                                      'savekey/atarivox_7800_eeprom.dat':b'7800 shared'})]:
            with self.subTest(system=system):
                for name,data in files.items():self.save(name,data)
                self.save('hsc/firmware.rom',b'not save data')
                backup=self.backup(system)
                self.assertEqual({p.relative_to(backup/'files').as_posix() for p in (backup/'files').rglob('*') if p.is_file()},set(files))
                for name in files:self.save(name,b'new scores')
                self.run_backend('restore',system,'0','backup-000001')
                for name,data in files.items():self.assertEqual((self.cores/name).read_bytes(),data)
                recovery=backup.parent/'backup-000002'
                for name in files:self.assertEqual((recovery/'files'/name).read_bytes(),b'new scores')
                self.assertFalse((self.cores/'.romenu-score-restore').exists())
        self.run_backend('prepare')
        self.assertIn('S\t2600\t2', (self.root/'state').read_text())
        self.run_backend('list','7800','0','0')
        self.assertIn('B\t7800\t0\tbackup-000001\t2',(self.root/'state').read_text())

    def test_view_decodes_hsc_scores_without_writing_save_data(self):
        data=bytearray(2048);data[2:7]=bytes.fromhex('6883aa559c')
        data[179:248]=bytes([127])*69;data[248:317]=bytes([127])*69
        data[41]=0x86;data[110]=0x26;data[179]=4;data[248]=1
        data[317:322]=bytes([0,66])+int(5533).to_bytes(3,'little')
        file=self.save('hsc/fixture.hs',data)
        self.run_backend('view','7800','0','0')
        table=(self.root/'state').read_text()
        self.assertIn('Galaga (mode 1)',table);self.assertIn('1. ABC  55330',table)
        self.assertEqual(file.read_bytes(),data)
        self.assertFalse((self.drive/'High Score Backups').exists())

    def test_view_decodes_7800basic_eeprom_bcd(self):
        data=bytearray([255])*32768;data[24576:24608]=bytes(32)
        data[24576:24579]=bytes([0x11,0x34,1])
        data[24579:24584]=bytes([0,66,0,0x61,0x50])
        self.save('savekey/atarivox_7800_eeprom.dat',data)
        self.run_backend('view','7800','0','0')
        text=(self.root/'state').read_text()
        self.assertIn('Game ID 1134',text);self.assertIn('1. ABC  6150',text)

    def test_view_2600_custom_layout_and_unknown_format(self):
        data=bytearray([255])*32768;data[128:134]=bytes.fromhex('012345054321')
        self.save('savekey/savekey_eeprom.dat',data)
        self.run_backend('view','2600','0','0')
        self.assertIn('Score decoder unavailable',(self.root/'state').read_text())
        (self.drive/'atari-score-layouts.tsv').write_text('L\t2600\tsavekey/savekey_eeprom.dat\t128\t2\t3\t0\t3\t1\tbcd\tCustom game\n')
        self.run_backend('view','2600','0','0')
        text=(self.root/'state').read_text()
        self.assertIn('Custom game',text);self.assertIn('1. 12345',text);self.assertIn('2. 54321',text)
        self.assertNotIn('Score decoder unavailable',text)

    def test_unknown_hsc_requires_explicit_codec_and_truncated_save_is_preserved(self):
        data=bytearray(2048);data[2:7]=bytes.fromhex('6883aa559c')
        data[179:248]=bytes([127])*69;data[248:317]=bytes([127])*69
        data[41]=0x12;data[110]=0x34;data[179]=0;data[248]=1
        data[317:322]=bytes([0,66])+int(12345).to_bytes(3,'little')
        file=self.save('hsc/unknown.hs',data)
        self.run_backend('view','7800','0','0')
        self.assertIn('Score decoder unavailable',(self.root/'state').read_text())
        (self.drive/'atari-score-layouts.tsv').write_text('G\t7800\t1234\tCustom title\tle\n')
        self.run_backend('view','7800','0','0')
        text=(self.root/'state').read_text()
        self.assertIn('Custom title',text);self.assertIn('1. ABC  12345',text)
        file.write_bytes(data[:100])
        self.run_backend('view','7800','0','0')
        self.assertIn('Unrecognized HSC save file',(self.root/'state').read_text())
        self.assertEqual(file.read_bytes(),data[:100])

    def test_preview_uses_verified_backup_and_leaves_live_scores_unchanged(self):
        data=bytearray(2048);data[2:7]=bytes.fromhex('6883aa559c')
        data[179:248]=bytes([127])*69;data[248:317]=bytes([127])*69
        data[41]=0x86;data[110]=0x26;data[179]=0;data[248]=1
        data[317:322]=bytes([0,66])+int(123).to_bytes(3,'little')
        live=self.save('hsc/game.hs',data);backup=self.backup('7800')
        live.write_bytes(b'current scores')
        self.run_backend('preview','7800','0','backup-000001:0')
        self.assertIn('1. ABC  1230',(self.root/'state').read_text())
        self.assertEqual(live.read_bytes(),b'current scores')
        self.assertEqual((backup/'files/hsc/game.hs').read_bytes(),data)
        self.assertEqual(len(list(backup.parent.iterdir())),1)
        (backup/'files/hsc/game.hs').write_bytes(b'corrupted')
        self.run_backend('preview','7800','0','backup-000001:0',ok=False)
        self.run_backend('preview','7800','0','../../outside:0',ok=False)
        self.assertEqual(live.read_bytes(),b'current scores')

    def test_restore_listing_pages_newest_first(self):
        import shutil
        self.save('hsc/game.hs',b'scores');backup=self.backup('7800')
        for number in range(2,11):shutil.copytree(backup,backup.parent/f'backup-{number:06d}')
        self.run_backend('list','7800','0','0')
        rows=(self.root/'state').read_text().splitlines()
        self.assertIn('backup-000010',rows[2]);self.assertEqual(len([row for row in rows if row.startswith('B\t')]),8)
        self.assertEqual(rows[-1],'P\t0\t1')
        self.run_backend('list','7800','0','1')
        rows=(self.root/'state').read_text().splitlines()
        self.assertIn('backup-000002',rows[2]);self.assertEqual(rows[-1],'P\t1\t0')

    def test_invalid_backup_never_changes_internal_saves(self):
        path=self.save('savekey/savekey_eeprom.dat',b'original')
        backup=self.backup('2600');path.write_bytes(b'current')
        (backup/'files/savekey/savekey_eeprom.dat').write_bytes(b'tampered')
        self.run_backend('restore','2600','0','backup-000001',ok=False)
        self.assertEqual(path.read_bytes(),b'current')
        self.assertFalse((backup.parent/'backup-000002').exists())

    def test_truncated_manifest_is_rejected(self):
        self.save('savekey/savekey_eeprom.dat',b'one');self.save('savekey/atarivox_eeprom.dat',b'two')
        backup=self.backup('2600');manifest=backup/'manifest.tsv'
        manifest.write_text('\n'.join(manifest.read_text().splitlines()[:-1])+'\n')
        result=self.run_backend('restore','2600','0','backup-000001',ok=False)
        self.assertIn('incomplete',result.stderr)

    def test_cross_console_and_path_traversal_are_rejected(self):
        self.save('savekey/savekey_eeprom.dat',b'original');backup=self.backup('2600')
        self.run_backend('restore','7800','0','backup-000001',ok=False)
        with (backup/'manifest.tsv').open('a') as file:
            file.write(f'{hashlib.sha256(b"bad").hexdigest()}\t3\t../../outside\n')
        self.run_backend('restore','2600','0','backup-000001',ok=False)
        self.assertFalse((self.root/'outside').exists())

    def test_interrupted_restore_recovers_without_usb(self):
        path=self.save('hsc/game.hs',b'partly restored')
        work=self.cores/'.romenu-score-restore';(work/'original/hsc').mkdir(parents=True)
        (work/'original/hsc/game.hs').write_bytes(b'previous scores')
        (work/'journal.tsv').write_text('1\t'+hashlib.sha256(b'previous scores').hexdigest()+'\thsc/game.hs\n0\t-\tsavekey/atarivox_7800_eeprom.dat\n')
        (work/'journal.sha256').write_text(hashlib.sha256((work/'journal.tsv').read_bytes()).hexdigest()+'\n')
        (work/'applying').touch()
        self.save('savekey/atarivox_7800_eeprom.dat',b'new file')
        self.env['ROMENU_HS_DRIVES']=str(self.root/'missing')
        journal=(work/'journal.tsv').read_bytes()
        (work/'journal.tsv').write_bytes(journal+b'damaged')
        result=self.run_backend('recover',ok=False)
        self.assertEqual(result.returncode,2)
        self.assertEqual(path.read_bytes(),b'partly restored')
        (work/'journal.tsv').write_bytes(journal)
        self.run_backend('recover')
        self.assertEqual(path.read_bytes(),b'previous scores')
        self.assertFalse((self.cores/'savekey/atarivox_7800_eeprom.dat').exists())
        self.assertFalse(work.exists())

    def test_missing_recovery_copy_blocks_games(self):
        work=self.cores/'.romenu-score-restore';work.mkdir()
        (work/'journal.tsv').write_text('1\t'+hashlib.sha256(b'previous scores').hexdigest()+'\thsc/game.hs\n')
        (work/'journal.sha256').write_text(hashlib.sha256((work/'journal.tsv').read_bytes()).hexdigest()+'\n')
        (work/'applying').touch()
        result=self.run_backend('recover',ok=False)
        self.assertEqual(result.returncode,2)
        self.assertIn('do not launch games',result.stderr)
        self.assertTrue((work/'applying').exists())

    def test_failed_restore_rolls_back_and_keeps_recovery_backup(self):
        path=self.save('hsc/game.hs',b'backup scores');backup=self.backup('7800');path.write_bytes(b'current scores')
        tools=self.root/'bin';tools.mkdir()
        cp=tools/'cp';cp.write_text('#!/bin/bash\ncase "$2" in *.romenu-new) exit 1;; esac\nexec /bin/cp "$@"\n');cp.chmod(0o755)
        self.env['PATH']=str(tools)+os.pathsep+os.environ['PATH']
        self.run_backend('restore','7800','0','backup-000001',ok=False)
        self.assertEqual(path.read_bytes(),b'current scores')
        self.assertEqual((backup.parent/'backup-000002/files/hsc/game.hs').read_bytes(),b'current scores')
        self.assertFalse((self.cores/'.romenu-score-restore').exists())

    def test_backup_publish_failure_is_not_reported_as_success(self):
        self.save('savekey/savekey_eeprom.dat',b'scores')
        tools=self.root/'bin';tools.mkdir()
        mv=tools/'mv';mv.write_text('#!/bin/bash\ncase "$2" in */backup-??????) exit 1;; esac\nexec /bin/mv "$@"\n');mv.chmod(0o755)
        self.env['PATH']=str(tools)+os.pathsep+os.environ['PATH']
        result=self.run_backend('backup','2600','0',ok=False)
        self.assertNotIn('Saved backup-',result.stdout)
        parent=self.drive/'High Score Backups/Atari 2600'
        self.assertEqual(list(parent.iterdir()),[])

    def test_no_saves_busy_game_and_unsafe_directory(self):
        self.run_backend('backup','2600','0',ok=False)
        tools=self.root/'bin';tools.mkdir()
        pidof=tools/'pidof';pidof.write_text('#!/bin/sh\nexit 0\n');pidof.chmod(0o755)
        self.env['PATH']=str(tools)+os.pathsep+os.environ['PATH']
        result=self.run_backend('backup','2600','0',ok=False)
        self.assertIn('Exit the game',result.stderr)
        self.env['PATH']=os.environ['PATH']
        (self.drive/'High Score Backups').rename(self.drive/'old')
        (self.drive/'High Score Backups').symlink_to(self.drive/'old',target_is_directory=True)
        self.save('savekey/savekey_eeprom.dat',b'scores')
        self.run_backend('backup','2600','0',ok=False)


if __name__=='__main__':unittest.main()
