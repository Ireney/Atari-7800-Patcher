#!/usr/bin/env python3
"""Rebuild the standalone cartridge personalization payload; requires clang and pyelftools."""
import base64
from pathlib import Path
import subprocess
import tempfile
import zlib
from elftools.elf.elffile import ELFFile

ROOT = Path(__file__).resolve().parents[1]


def build():
    with tempfile.TemporaryDirectory() as temp:
        obj = Path(temp) / 'personalization.o'
        subprocess.run(['clang', '--target=armv7-linux-gnueabihf', '-c',
                        str(ROOT / 'firmware/romenu_personalization.S'), '-o', str(obj)], check=True)
        with obj.open('rb') as handle:
            elf = ELFFile(handle)
            if any(section.name.startswith('.rel') for section in elf.iter_sections()):
                raise ValueError('Personalization payload must not contain relocations')
            data = elf.get_section_by_name('.text').data()
            offset = next(symbol['st_value'] for symbol in elf.get_section_by_name('.symtab').iter_symbols()
                          if symbol.name == 'personalized_message')
            version_offset = next(symbol['st_value'] for symbol in elf.get_section_by_name('.symtab').iter_symbols()
                                  if symbol.name == 'patch_version_label')
    if (len(data) > 0xcec0 - 0xcb98 or data[offset:offset+64] != bytes(64)
            or data[version_offset:version_offset+64] != bytes(64)):
        raise ValueError('Personalization payload exceeds the supported code cave')
    return data, offset, version_offset


def main():
    data, offset, version_offset = build()
    values = {'PERSONALIZATION': repr(base64.b64encode(zlib.compress(data, 9)).decode()),
              'PERSONALIZATION_MESSAGE_OFFSET': repr(offset),
              'PERSONALIZATION_VERSION_OFFSET': repr(version_offset)}
    path = ROOT / 'patch_atari_usb_menu.py'
    lines = path.read_text().splitlines(keepends=True)
    for name, value in values.items():
        line = f'{name} = {value}\n'
        indices = [i for i, existing in enumerate(lines) if existing.startswith(name+' = ')]
        if indices:
            lines[indices[0]] = line
        else:
            lines.insert(15, line)
    path.write_text(''.join(lines))
    print(f'Embedded {len(data)} bytes; message slot at {offset}')


if __name__ == '__main__':
    main()
