#!/usr/bin/env python3
"""Render a deterministic main-menu reference preview from an owner's OEM image.

This reconstructs the photographed layout; it does not execute the native menu.
Requires Pillow. The firmware's font is read into memory and is not redistributed.
"""
import argparse
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from add_transition_screens import ROOT, load_patcher


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--oem', required=True, type=Path)
    parser.add_argument('--output', type=Path,
                        default=ROOT / 'docs/images/main-menu-preview.png')
    args = parser.parse_args()
    fs = load_patcher()['Ext2'](bytearray(args.oem.read_bytes()))
    inode = fs.lookup('/vendor/bin/default.ttf')
    if not inode:
        parser.error('The OEM image does not contain /vendor/bin/default.ttf')
    font_data = fs.read(inode)
    fonts = {size: ImageFont.truetype(BytesIO(font_data), size)
             for size in (24, 28, 32)}
    screen = Image.new('RGB', (1280, 720), '#181818')
    draw = ImageDraw.Draw(screen)

    def text(x, y, value, size=28, color='white'):
        draw.text((x, y), value, font=fonts[size], fill=color, anchor='lt')

    def centered(y, value, size):
        width = draw.textlength(value, font=fonts[size])
        text(round((1280-width)/2), y, value, size)

    draw.rectangle((0, 0, 1279, 55), fill='#e82020')
    centered(12, 'USB GAMES', 32)
    draw.rectangle((896, 80, 1215, 607), fill='#343946')
    text(48, 88, 'MENU')
    text(176, 88, 'Atari cartridge menu (original)')
    text(176, 132, 'Backup cartridge to USB')
    draw.rectangle((32, 168, 863, 211), fill='#526fa6')
    text(48, 176, 'DIR')
    text(176, 176, 'usb0 (870)', color='#ffff00')
    text(784, 624, '3 of 3')
    draw.rectangle((0, 656, 1279, 719), fill='#e82020')
    centered(664, 'JOYSTICK / SELECT: Move    FIRE / RESET: Play', 24)
    centered(694, 'Hold SELECT: Back    Choose cartridge play or backup', 24)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    screen.save(args.output)
    print(args.output)


if __name__ == '__main__':
    main()
