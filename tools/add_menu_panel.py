#!/usr/bin/env python3
"""Embed the native menu panel or update a separate customized OEM image."""
import argparse
import base64
import re
from pathlib import Path
import tempfile
import zlib

from add_transition_screens import ROOT, PATCHER, load_patcher, replace_once
from build_menu_panel import build
from add_highscores import update as add_highscores


def update(files, base=None):
    files = dict(files)
    # Keep backend filenames compatible while renaming every visible message.
    replacements = {
        'Dump cartridge to USB': 'Backup cartridge to USB',
        'DUMP CARTRIDGE TO USB': 'BACKUP CARTRIDGE TO USB',
        'before dumping a cartridge': 'before backing up a cartridge',
        'until dumping finishes': 'until the backup finishes',
        'No complete Atari 2600 dump is available.': 'No complete Atari 2600 backup is available.',
        'Cannot create the dumps folder.': 'Cannot create the cartridge backup folder.',
        'cartridge dump rc=': 'cartridge backup rc=',
        '$drive/dumps': '$drive/ROM Backups',
    }
    for name in ('dmenu.bin', 'romenu_dump.sh', 'romenu_copy.sh'):
        if name in files:
            script = files[name].decode()
            for old, new in replacements.items():
                script = script.replace(old, new)
            files[name] = script.encode()
    if 'romenu_copy.sh' in files:
        script = files['romenu_copy.sh'].decode()
        if '# Prepare named ROM backup folders.' not in script:
            script = replace_once(script, 'copy_rom_file() {\n',
                                  'copy_rom_file() {\n'
                                  '    # Prepare named ROM backup folders.\n'
                                  '    . "${BASH_SOURCE[0]%/*}/romenu_backup_folder.sh" || return 1\n')
            script = replace_once(script,
                                  '    mkdir -p "$directory" || { echo \'Cannot create the cartridge backup folder.\'; return 1; }',
                                  '    prepare_backup_folder "$directory" || return 1')
        files['romenu_copy.sh'] = script.encode()
        files['romenu_backup_folder.sh'] = (ROOT/'firmware/romenu_backup_folder.sh').read_bytes()
    primary = re.search(r'#define ROMENU_PRIMARY_COLOR 0x([0-9A-Fa-f]{6})u',
                        (ROOT/'firmware/romenu_theme.h').read_text()).group(1).lower()
    menu = files['dmenu.bin'].decode()
    menu = re.sub(r'colour [0-9a-fA-F]{6}; BGC\[t\]=\$REPLY',
                  'colour '+primary+'; BGC[t]=$REPLY', menu)
    files['dmenu.bin'] = menu.encode()
    files.pop('romenu-icon-dump.png', None)
    native = files['romenu.bin']
    if b'ROMENU_PANEL_V1' in native:
        if base is None:
            raise ValueError('Extended menu needs its saved original panel-base payload')
        native = base
    with tempfile.TemporaryDirectory() as temp:
        source, output = Path(temp)/'native.bin', Path(temp)/'panel.bin'
        source.write_bytes(native)
        report = build(source, output)
        files['romenu.bin'] = output.read_bytes()
    menu = files['dmenu.bin'].decode()
    if '# Read USB volume labels for menu details.' not in menu:
        menu = replace_once(menu, '    rm -f /tmp/romenu.sel /tmp/romenu_native.log',
                            '    # Read USB volume labels for menu details.\n'
                            '    /bin/bash "$BIN/romenu_metadata.sh" 2>/dev/null || :\n'
                            '    rm -f /tmp/romenu.sel /tmp/romenu_native.log')
    if '# Prepare recently played games.' not in menu:
        menu = replace_once(menu, '    rm -f /tmp/romenu.sel /tmp/romenu_native.log',
                            '    # Prepare recently played games.\n'
                            '    /bin/bash "$BIN/romenu_recent.sh" prepare 2>/dev/null || :\n'
                            '    rm -f /tmp/romenu.sel /tmp/romenu_native.log')
        menu = replace_once(menu, '    log "launch $lp with $core as $dest"',
                            '    /bin/bash "$BIN/romenu_recent.sh" record "$lp" 2>/dev/null || :\n'
                            '    log "launch $lp with $core as $dest"')
    files['romenu_recent.sh'] = (ROOT/'firmware/romenu_recent.sh').read_bytes()
    files['romenu-icon-recent.png'] = (ROOT/'examples/menu-icons/recent.png').read_bytes()
    files['dmenu.bin'] = menu.encode()
    files['romenu_metadata.sh'] = (ROOT/'firmware/romenu_metadata.sh').read_bytes()
    for name in ('cartridge', 'backup', 'usb'):
        files[f'romenu-icon-{name}.png'] = (ROOT/f'examples/menu-icons/{name}.png').read_bytes()
    files['romenu-icon-high_scores_view.png'] = (ROOT/'examples/menu-icons/high_scores.png').read_bytes()
    files['romenu-icon-high_scores.png'] = (ROOT/'examples/menu-icons/high_scores.png').read_bytes()
    files['romenu-icon-high_scores_backup.png'] = (ROOT/'examples/menu-icons/backup.png').read_bytes()
    files['romenu-icon-high_scores_restore.png'] = (ROOT/'examples/menu-icons/high_scores_restore.png').read_bytes()
    for system in ('2600','7800'):
        files[f'romenu-icon-atari{system}.png'] = (ROOT/f'examples/folder-icons/Atari {system}.png').read_bytes()
    files = add_highscores(files)
    return files, native, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--oem', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    patcher = load_patcher()
    if args.oem:
        if not args.output or args.output.resolve() == args.oem.resolve():
            parser.error('--oem requires a separate --output path')
        fs = patcher['Ext2'](bytearray(args.oem.read_bytes()))
        files = {n: fs.read(fs.lookup('/vendor/bin/'+n)) for n in ('romenu.bin','dmenu.bin')}
        for name in ('romenu_dump.sh', 'romenu_copy.sh'):
            inode = fs.lookup('/vendor/bin/'+name)
            if inode:
                files[name] = fs.read(inode)
        saved = fs.lookup('/vendor/bin/romenu.bin.panel-base')
        updated, native, report = update(files, fs.read(saved) if saved else None)
        updated['romenu.bin.panel-base'] = native
        for name, data in updated.items():
            mode = 0o100775 if name.endswith(('.bin','.sh')) else 0o100644
            inode = fs.lookup('/vendor/bin/'+name)
            if inode:
                fs.set_data(inode, data)
                fs.setmeta(inode, mode)
            else:
                fs.create('/vendor/bin', name, data, mode)
        args.output.write_bytes(fs.b)
        print('Wrote', args.output)
    else:
        files = {n: zlib.decompress(base64.b64decode(b)) for n,b in patcher['FILES'].items()}
        base = zlib.decompress(base64.b64decode(patcher['PANEL_BASE'])) if 'PANEL_BASE' in patcher else None
        updated, native, report = update(files, base)
        blobs = {n: base64.b64encode(zlib.compress(b, 9)).decode() for n,b in updated.items()}
        modes = dict(patcher['MODES'])
        for name in updated:
            modes.setdefault(name, 0o100775 if name.endswith(('.bin','.sh')) else 0o100644)
        lines = PATCHER.read_text().splitlines(keepends=True)
        lines = [line for line in lines if not line.startswith('PANEL_BASE = ')]
        for index,line in enumerate(lines):
            if line.startswith('FILES = '):
                lines[index] = f'FILES = {blobs!r}\n'
            elif line.startswith('MODES = '):
                lines[index] = f'MODES = {modes!r}\n'
        lines.insert(16, 'PANEL_BASE = '+repr(base64.b64encode(zlib.compress(native,9)).decode())+'\n')
        PATCHER.write_text(''.join(lines))
        print('Updated standalone panel payloads')
    print(report)


if __name__ == '__main__':
    main()
