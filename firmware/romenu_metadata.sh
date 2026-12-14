#!/bin/bash
# Publish mounted drive labels for the native menu; paths remain unchanged.
MEDIA=${ROMENU_MEDIA:-/media/usb}
OUT=${ROMENU_DRIVE_INFO:-/tmp/romenu-drives.tsv}
MOUNTS=${ROMENU_PROC_MOUNTS:-/proc/mounts}
tmp="$OUT.$$"
: > "$tmp" || exit 0
label_value() {
    local result=$1
    case "$result" in
        *'LABEL="'*|*'UUID="'*|*'TYPE="'*|/dev/*:*)
            # Some BusyBox builds ignore -o value and return the complete record.
            # Match the LABEL field, not PARTLABEL, and never evaluate shell text.
            printf '%s\n' "$result" | awk '
                match($0, /(^|[[:space:]:])LABEL="[^"]*"/) {
                    value = substr($0, RSTART, RLENGTH)
                    sub(/^[^=]*="/, "", value)
                    sub(/"$/, "", value)
                    print value
                    exit
                }'
            ;;
        *) printf '%s' "$result";;
    esac
}
for drive in "$MEDIA"[0-9]*; do
    [ -d "$drive" ] || continue
    device=$(awk -v path="$drive" '$2 == path { print $1; exit }' "$MOUNTS")
    [ -n "$device" ] || continue
    label=""
    if command -v blkid >/dev/null 2>&1; then
        result=$(blkid -s LABEL -o value "$device" 2>/dev/null)
        label=$(label_value "$result")
        # Some BusyBox versions lack -o value.
        if [ -z "$label" ]; then
            result=$(blkid "$device" 2>/dev/null)
            label=$(label_value "$result")
        fi
    fi
    # FAT32 stores a label in its boot sector too; use it when blkid is absent.
    if [ -z "$label" ] && [ -r "$device" ]; then
        kind=$(dd if="$device" bs=1 skip=82 count=8 2>/dev/null)
        if [ "$kind" = 'FAT32   ' ]; then
            label=$(dd if="$device" bs=1 skip=71 count=11 2>/dev/null)
            label=$(printf '%s' "$label" | sed 's/ *$//')
            [ "$label" != 'NO NAME' ] || label=""
        fi
    fi
    label=$(printf '%s' "$label" | tr '\t\r\n' '   ')
    [ -n "$label" ] || label="USB drive"
    printf '%s\t%s\n' "$drive" "$label" >> "$tmp"
done
mv -f "$tmp" "$OUT"
