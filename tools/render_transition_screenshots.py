#!/usr/bin/env python3
"""Render documentation previews using the actual shell framebuffer renderer."""
import base64
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib

from add_transition_screens import ROOT, load_patcher


def chunk(kind, data):
    return (struct.pack('>I', len(data)) + kind + data
            + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff))


def png(framebuffer, width, height):
    rows = []
    for y in range(height):
        row = framebuffer[y*width*4:(y+1)*width*4]
        rgb = bytearray(width*3)
        rgb[0::3], rgb[1::3], rgb[2::3] = row[2::4], row[1::4], row[0::4]
        rows.append(b'\0' + rgb)
    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(b''.join(rows), 9))
            + chunk(b'IEND', b''))


def main():
    destination = ROOT / 'docs/images'
    destination.mkdir(parents=True, exist_ok=True)
    font = load_patcher()['FILES']['romenu_font.txt']
    with tempfile.TemporaryDirectory(prefix='atari-transition-preview-') as directory:
        work = Path(directory)
        (work / 'romenu_font.txt').write_bytes(zlib.decompress(base64.b64decode(font)))
        for name, value in {'virtual_size': '1280,720', 'stride': '5120',
                            'bits_per_pixel': '32', 'modes': 'U:1280x720p-60'}.items():
            (work / name).write_text(value + '\n')
        framebuffer = work / 'framebuffer'
        environment = dict(os.environ, ROMENU_BIN=directory, ROMENU_GFX=directory,
                           ROMENU_FB=str(framebuffer))
        for mode in ('game', 'cartridge', 'menu'):
            framebuffer.write_bytes(bytes(1280*720*4))
            subprocess.run(['/bin/bash', str(ROOT / 'firmware/romenu_transition.sh'), mode],
                           env=environment, check=True, timeout=30)
            data = framebuffer.read_bytes()
            assert len(data) == 1280*720*4
            target = destination / f'transition-{mode}.png'
            target.write_bytes(png(data, 1280, 720))
            print(target.relative_to(ROOT))


if __name__ == '__main__':
    main()
