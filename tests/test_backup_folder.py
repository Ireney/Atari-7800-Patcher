import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT/'firmware/romenu_backup_folder.sh'


class BackupFolderTests(unittest.TestCase):
    def prepare(self, directory, icon):
        return subprocess.run(['/bin/bash','-c','. "$1"; prepare_backup_folder "$2"',
                               'backup-test',str(HELPER),str(directory)],
                              env=dict(os.environ,ROMENU_BACKUP_ICON=str(icon)),
                              capture_output=True,text=True)

    def test_create_spaced_folder_and_matching_icon(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            directory=root/'USB drive'/'ROM Backups'
            icon=ROOT/'examples/menu-icons/backup.png'
            self.assertEqual(self.prepare(directory,icon).returncode,0)
            self.assertEqual((directory/'ROM Backups.png').read_bytes(),icon.read_bytes())
            rom=directory/'cartridge-test.a26'
            rom.write_bytes(b'original ROM')
            self.assertEqual(self.prepare(directory,icon).returncode,0)
            self.assertEqual(rom.read_bytes(),b'original ROM')

    def test_preserve_custom_art_and_allow_missing_optional_icon(self):
        for extension in ('png','PNG','jpg','JPG','jpeg','JPEG'):
            with self.subTest(extension=extension),tempfile.TemporaryDirectory() as temp:
                directory=Path(temp)/'ROM Backups'
                directory.mkdir()
                artwork=directory/f'ROM Backups.{extension}'
                artwork.write_bytes(b'custom artwork')
                result=self.prepare(directory,ROOT/'examples/menu-icons/backup.png')
                self.assertEqual(result.returncode,0)
                self.assertEqual(list(directory.iterdir()),[artwork])
                self.assertEqual(artwork.read_bytes(),b'custom artwork')
        with tempfile.TemporaryDirectory() as temp:
            directory=Path(temp)/'ROM Backups'
            self.assertEqual(self.prepare(directory,Path(temp)/'missing.png').returncode,0)
            self.assertTrue(directory.is_dir())

    def test_destination_creation_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            parent=Path(temp)/'file'
            parent.write_bytes(b'keep')
            result=self.prepare(parent/'ROM Backups',ROOT/'examples/menu-icons/backup.png')
            self.assertNotEqual(result.returncode,0)
            self.assertIn('Cannot create the ROM Backups folder.',result.stdout)
            self.assertEqual(parent.read_bytes(),b'keep')
