import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DriveMetadataTests(unittest.TestCase):
    def test_blkid_value_and_busybox_records(self):
        cases = [
            ('Lexar', '', 'Lexar'),
            ('/dev/sda1:LABEL="Lexar" UUID="1234" TYPE="vfat"', '', 'Lexar'),
            ('/dev/sda1: LABEL="Lexar Games" UUID="1234" TYPE="vfat"', '', 'Lexar Games'),
            ('/dev/sda1: UUID="1234" TYPE="vfat" LABEL="Lexar"', '', 'Lexar'),
            ('', '/dev/sda1: LABEL="Lexar" UUID="1234" TYPE="vfat"', 'Lexar'),
            ('/dev/sda1: UUID="1234" TYPE="vfat"', '', 'USB drive'),
            ('/dev/sda1: PARTLABEL="Wrong" UUID="1234" TYPE="vfat"', '', 'USB drive'),
            ('/dev/sda1: PARTLABEL="Wrong" LABEL="Lexar" UUID="1234"', '', 'Lexar'),
            ('/dev/sda1: LABEL="" UUID="1234" TYPE="vfat"', '', 'USB drive'),
        ]
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            tools = folder/'bin'
            tools.mkdir()
            stub = tools/'blkid'
            stub.write_text('#!/bin/sh\ncase "$1" in -s) printf "%s\\n" "$TEST_BLKID_VALUE";; '
                            '*) printf "%s\\n" "$TEST_BLKID_RECORD";; esac\n')
            stub.chmod(0o755)
            drive = folder/'usb0'
            drive.mkdir()
            proc = folder/'mounts'
            proc.write_text(f'/dev/not-a-real-atari-test-device {drive} vfat rw 0 0\n')
            out = folder/'drives.tsv'
            for value,record,expected in cases:
                with self.subTest(value=value, record=record):
                    env = dict(os.environ,PATH=str(tools)+':'+os.environ['PATH'],
                               ROMENU_MEDIA=str(folder/'usb'),ROMENU_PROC_MOUNTS=str(proc),
                               ROMENU_DRIVE_INFO=str(out), TEST_BLKID_VALUE=value,
                               TEST_BLKID_RECORD=record)
                    subprocess.run(['/bin/bash',str(ROOT/'firmware/romenu_metadata.sh')],
                                   env=env,check=True)
                    self.assertEqual(out.read_text(),f'{drive}\t{expected}\n')

    def test_fat_label_and_unlabelled_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            tools = folder/'bin'
            tools.mkdir()
            # Force the FAT boot-sector path even if a host blkid is installed.
            stub = tools/'blkid'
            stub.write_text('#!/bin/sh\nexit 1\n')
            stub.chmod(0o755)
            mounts = []
            for index,label in enumerate((b'ATARI GAMES',b'NO NAME    ')):
                drive = folder/f'usb{index}'
                drive.mkdir()
                device = folder/f'device{index}'
                sector = bytearray(512)
                sector[71:82] = label
                sector[82:90] = b'FAT32   '
                device.write_bytes(sector)
                mounts.append(f'{device} {drive} vfat rw 0 0\n')
            proc = folder/'mounts'
            proc.write_text(''.join(mounts))
            out = folder/'drives.tsv'
            env = dict(os.environ,PATH=str(tools)+':'+os.environ['PATH'],
                       ROMENU_MEDIA=str(folder/'usb'),ROMENU_PROC_MOUNTS=str(proc),
                       ROMENU_DRIVE_INFO=str(out))
            subprocess.run(['/bin/bash',str(ROOT/'firmware/romenu_metadata.sh')],env=env,check=True)
            self.assertEqual(out.read_text(),f'{folder}/usb0\tATARI GAMES\n{folder}/usb1\tUSB drive\n')
            self.assertFalse(list(folder.glob('drives.tsv.*')))
