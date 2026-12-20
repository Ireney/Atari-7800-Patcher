#!/usr/bin/env python3
"""Build downloadable firmware from the supported, owner-supplied stock image."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SIZE = 96520664
SOURCE_SHA256 = 'd002cd2577f6f6080dac472bf73af0225601543a4644207145f76ce08670864b'
OEM_START = 201140
OEM_SIZE = 33554432
IMAGE_NAME = 'Atari_Firmware_7800plus_2.0.1.7_USB_Menu.img'


def verify_source(source):
    if len(source) != SOURCE_SIZE or hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError('Unsupported stock firmware: expected standard Atari 7800+ 2.0.1.7.')


def verify_output(source, patched):
    if len(patched) != len(source):
        raise ValueError('Patched image size differs from the original.')
    if hashlib.md5(patched[:-32]).hexdigest().encode('ascii') != patched[-32:]:
        raise ValueError('Patched firmware package checksum is invalid.')
    # Only the OEM partition and the package CRC/MD5 may change. In particular,
    # preserve the loader, kernel, root filesystem and package partition layout.
    if (patched[:OEM_START] != source[:OEM_START]
            or patched[OEM_START + OEM_SIZE:-36] != source[OEM_START + OEM_SIZE:-36]):
        raise ValueError('The patch changed data outside the OEM partition and package checksums.')
    oem = patched[OEM_START:OEM_START + OEM_SIZE]
    if oem[1080:1082] != b'\x53\xef' or oem == source[OEM_START:OEM_START + OEM_SIZE]:
        raise ValueError('Expected a modified ext2 OEM partition.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--output-dir', required=True, type=Path)
    parser.add_argument('--tag', required=True)
    parser.add_argument('--commit', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*)?', args.tag):
        parser.error('Invalid release version; use v1.0.0 or v1.0.0-beta.1.')
    if not re.fullmatch(r'[0-9a-f]{40}', args.commit):
        parser.error('Commit must be a full Git SHA-1 revision.')
    source = args.source.read_bytes()
    verify_source(source)
    # Refuse reused output folders so stale or personalized files cannot leak
    # into a release. Firmware is always built without --message.
    args.output_dir.mkdir(parents=True, exist_ok=False)
    image = args.output_dir / IMAGE_NAME
    subprocess.run([sys.executable, str(ROOT / 'patch_atari_usb_menu.py'),
                    str(args.source), str(image)], check=True)
    verify_output(source, image.read_bytes())
    (args.output_dir / 'INSTALL.md').write_bytes((ROOT / 'docs/install-prebuilt.md').read_bytes())
    info = {
        'release': args.tag,
        'source_commit': args.commit,
        'console': 'Atari 7800+',
        'base_firmware': '2.0.1.7',
        'personalized_message': None,
        'stock_sha256': SOURCE_SHA256,
        'patcher_sha256': hashlib.sha256((ROOT / 'patch_atari_usb_menu.py').read_bytes()).hexdigest(),
        'image': IMAGE_NAME,
        'image_sha256': hashlib.sha256(image.read_bytes()).hexdigest(),
    }
    (args.output_dir / 'build-info.json').write_text(json.dumps(info, indent=2) + '\n', encoding='utf-8')
    sums = ''.join(f'{hashlib.sha256((args.output_dir / name).read_bytes()).hexdigest()}  {name}\n'
                   for name in (IMAGE_NAME, 'INSTALL.md', 'build-info.json'))
    (args.output_dir / 'SHA256SUMS').write_text(sums, encoding='ascii')
    notes = f'''Download **{IMAGE_NAME}** below for the Atari 7800+ USB menu. The firmware is already patched; you do not need to run the Python patcher.

Based on standard Atari 7800+ firmware **2.0.1.7**, built from commit `{args.commit}`. This image has no personalized message; USB status is included.

Includes the native USB game browser, Recently played, game artwork and metadata, original cartridge launching, cartridge backup, high-score backup/restore and the Select + Reset return shortcut.

**Atari 7800+ only. Do not install on an Atari 2600+ or Pac-Man Edition.** Back up high scores before installation. A FAT32 drive and powered USB-C OTG adapter are needed for USB games.

Download **INSTALL.md** for Windows and Mac installation instructions. Windows uses the extracted standard Atari updater; Mac uses rkdeveloptool with stock 2.0.1.7 installed first. The community Mac graphical updater does not accept this customized firmware.

**SHA256SUMS** verifies the firmware and installation files. **build-info.json** records the source revision and image fingerprints. Choose the named firmware asset rather than GitHub's automatically generated source-code archives.
'''
    (args.output_dir / 'release-notes.md').write_text(notes, encoding='utf-8')
    print(f'Prepared release {args.tag} in {args.output_dir}')


if __name__ == '__main__':
    main()
