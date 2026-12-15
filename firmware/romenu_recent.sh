#!/bin/bash
# Persistent launch order; USB UUID + relative path survives mount renumbering.
HISTORY=${ROMENU_RECENT_HISTORY:-/oem/retroarch/cores/.romenu-recent.tsv}
DRIVES=${ROMENU_RECENT_DRIVES:-/tmp/romenu-recent-drives.tsv}
OUT=${ROMENU_RECENT_OUT:-/tmp/romenu-recent.tsv}
MEDIA=${ROMENU_MEDIA:-/media/usb}
MOUNTS=${ROMENU_PROC_MOUNTS:-/proc/mounts}
TAB=$'\t'
valid_relative() {
    case "$1" in ''|/*|../*|*/../*|*/..|.|..|*$'\t'*|*$'\n'*|*$'\r'*) return 1;; esac
}
prepare() {
    local drive device uuid identity id rel path tag name n=0
    : > "$DRIVES.$$" || return
    for drive in "$MEDIA"[0-9]*; do
        [ -d "$drive" ] || continue
        device=$(awk -v path="$drive" '$2 == path { print $1; exit }' "$MOUNTS")
        [ -n "$device" ] || continue
        uuid=$(blkid "$device" 2>/dev/null | sed -n 's/.* UUID="\([^"]*\)".*/\1/p')
        # Without a filesystem UUID, only the original mount path is safe.
        identity=${uuid:+uuid:$uuid}; identity=${identity:-path:$drive}
        printf '%s\t%s\n' "$identity" "$drive" >> "$DRIVES.$$"
    done
    mv -f "$DRIVES.$$" "$DRIVES"
    : > "$OUT.$$" || return
    if [ -f "$HISTORY" ]; then
        while IFS="$TAB" read -r id rel; do
            valid_relative "$rel" || continue
            drive=$(awk -F '\t' -v id="$id" '$1 == id { print $2; exit }' "$DRIVES")
            [ -n "$drive" ] || continue
            path="$drive/$rel"
            [ -f "$path" ] && [ ${#path} -lt 600 ] || continue
            case "$(printf '%s' "$path" | tr '[:upper:]' '[:lower:]')" in *.a78) tag=7800;; *.a26|*.bin) tag=2600;; *) continue;; esac
            name=${rel##*/}; name=${name%.*}
            printf '%s\t%s\t%s\n' "$tag" "$name" "$path" >> "$OUT.$$"
            n=$((n+1)); [ "$n" -lt 10 ] || break
        done < "$HISTORY"
    fi
    mv -f "$OUT.$$" "$OUT"
}
record() {
    local path=$1 id drive rel old_id old_rel count=1 found=0
    [ -f "$path" ] && [ -r "$DRIVES" ] || return 0
    case "$path" in *$'\t'*|*$'\n'*|*$'\r'*) return 0;; esac
    while IFS="$TAB" read -r id drive; do
        case "$path" in "$drive"/*) rel=${path#"$drive"/}; found=1; break;; esac
    done < "$DRIVES"
    [ "$found" = 1 ] && valid_relative "$rel" || return 0
    # Rename only a complete file; a failed write never damages older history.
    {
        printf '%s\t%s\n' "$id" "$rel"
        if [ -f "$HISTORY" ]; then
            while IFS="$TAB" read -r old_id old_rel; do
                [ "$old_id" != "$id" ] || [ "$old_rel" != "$rel" ] || continue
                valid_relative "$old_rel" || continue
                printf '%s\t%s\n' "$old_id" "$old_rel"
                count=$((count+1)); [ "$count" -lt 10 ] || break
            done < "$HISTORY"
        fi
    } > "$HISTORY.$$" && mv -f "$HISTORY.$$" "$HISTORY"
    rm -f "$HISTORY.$$"
}
case "$1" in prepare) prepare;; record) record "$2";; *) exit 1;; esac
