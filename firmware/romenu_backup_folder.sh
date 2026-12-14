#!/bin/bash
# Prepare a cartridge-backup destination without replacing custom folder artwork.
prepare_backup_folder() {
    local directory=$1 extension icon
    mkdir -p "$directory" || { echo 'Cannot create the ROM Backups folder.'; return 1; }
    for extension in png PNG jpg JPG jpeg JPEG; do
        [ ! -e "$directory/ROM Backups.$extension" ] && [ ! -L "$directory/ROM Backups.$extension" ] || return 0
    done
    icon=${ROMENU_BACKUP_ICON:-${BASH_SOURCE[0]%/*}/romenu-icon-backup.png}
    [ -r "$icon" ] || return 0
    # Missing optional artwork must never prevent a cartridge backup.
    cp -n "$icon" "$directory/ROM Backups.png" 2>/dev/null || :
}
