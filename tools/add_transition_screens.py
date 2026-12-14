#!/usr/bin/env python3
"""Embed transition screens, or add them to an existing OEM partition copy."""
import argparse
import ast
import base64
from pathlib import Path
import zlib

ROOT = Path(__file__).resolve().parents[1]
PATCHER = ROOT / 'patch_atari_usb_menu.py'


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Expected one launcher anchor: {old!r}')
    return text.replace(old, new, 1)


def update(files):
    files = dict(files)
    menu = files['dmenu.bin'].decode()
    if '# Transition screens v1' not in menu:
        menu = replace_once(menu, 'stock() {\n', '''# Transition screens v1
transition() { /bin/bash "$BIN/romenu_transition.sh" "$1" 2>/dev/null || :; }
stock() {
    transition cartridge
''')
        menu = replace_once(menu, '    cleanup\n    rm -f /tmp/atari2600.',
                            '    cleanup\n    transition game\n    rm -f /tmp/atari2600.')
        menu = replace_once(menu, 'kill \\$HK 2>/dev/null\n',
                            'kill \\$HK 2>/dev/null\n/bin/bash "$BIN/romenu_transition.sh" menu 2>/dev/null || :\n')
        # Paint before kick_display exposes the framebuffer, and before USB waits.
        menu = replace_once(menu, 'START=$(up); SHOWN=0',
                            'transition menu\nSTART=$(up); SHOWN=0')
        # Atari can leave its own last screen behind after preparing a cartridge.
        menu = replace_once(menu, '    local rc=$?\n',
                            '    local rc=$?\n    transition cartridge\n')
    files['dmenu.bin'] = menu.encode()
    hotkey = files['romenu_hotkey.sh'].decode()
    if '# Prime the return screen' not in hotkey:
        hotkey = replace_once(hotkey, '    local p\n', '''    # Prime the return screen while the game still owns its display plane.
    /bin/bash "${ROMENU_BIN:-/oem/vendor/bin}/romenu_transition.sh" menu 2>/dev/null || :
    local p
''')
    files['romenu_hotkey.sh'] = hotkey.encode()
    if 'romenu_cartridge.sh' in files:
        cartridge = files['romenu_cartridge.sh'].decode()
        if '# Cartridge transition screens' not in cartridge:
            cartridge = replace_once(cartridge, '    /bin/sh "$script"\n', '''    # Cartridge transition screens
    /bin/bash "$bin/romenu_transition.sh" cartridge 2>/dev/null || :
    /bin/sh "$script"
''')
            cartridge = replace_once(cartridge, '    rc=$?\n',
                                     '    rc=$?\n    /bin/bash "$bin/romenu_transition.sh" menu 2>/dev/null || :\n')
        files['romenu_cartridge.sh'] = cartridge.encode()
    files['romenu_transition.sh'] = (ROOT / 'firmware/romenu_transition.sh').read_bytes()
    return files


def load_patcher():
    tree = ast.parse(PATCHER.read_text())
    # Load definitions without invoking the command-line entry point.
    assert isinstance(tree.body[-1], ast.Expr)
    assert ast.unparse(tree.body[-1]) == 'main()'
    tree.body.pop()
    namespace = {}
    exec(compile(tree, str(PATCHER), 'exec'), namespace)
    return namespace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--oem', type=Path, help='Existing ext2 OEM partition to preserve')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    patcher = load_patcher()
    if args.oem:
        if not args.output or args.output.resolve() == args.oem.resolve():
            parser.error('--oem requires a separate --output path')
        fs = patcher['Ext2'](bytearray(args.oem.read_bytes()))
        names = ['dmenu.bin', 'romenu_hotkey.sh']
        if fs.lookup('/vendor/bin/romenu_cartridge.sh'):
            names.append('romenu_cartridge.sh')
        files = {name: fs.read(fs.lookup('/vendor/bin/' + name)) for name in names}
        for name, data in update(files).items():
            ino = fs.lookup('/vendor/bin/' + name)
            if ino:
                fs.set_data(ino, data)
                fs.setmeta(ino, 0o100775)
            else:
                fs.create('/vendor/bin', name, data, 0o100775)
        args.output.write_bytes(fs.b)
        print(f'Wrote {args.output}')
    else:
        files = {name: zlib.decompress(base64.b64decode(blob))
                 for name, blob in patcher['FILES'].items()}
        encoded = {name: base64.b64encode(zlib.compress(data, 9)).decode()
                   for name, data in update(files).items()}
        modes = dict(patcher['MODES'], **{'romenu_transition.sh': 0o100775})
        lines = PATCHER.read_text().splitlines(keepends=True)
        for index, line in enumerate(lines):
            if line.startswith('FILES = '):
                lines[index] = f'FILES = {encoded!r}\n'
            elif line.startswith('MODES = '):
                lines[index] = f'MODES = {modes!r}\n'
        PATCHER.write_text(''.join(lines))
        print('Updated standalone patcher payloads')


if __name__ == '__main__':
    main()
