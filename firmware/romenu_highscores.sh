#!/bin/bash
# Save-data backend. No ROMs, save states, or emulator settings are copied.
set -e
ROOT=${ROMENU_HS_ROOT:-}
BIN=${ROMENU_BIN:-/oem/vendor/bin}
STATE=${ROMENU_HS_STATE:-/tmp/romenu-highscores.tsv}
DRIVES=${ROMENU_HS_DRIVES:-/tmp/romenu-drives.tsv}
RESULT=${ROMENU_HS_RESULT:-/tmp/romenu-highscores-result}
LOCK=${ROMENU_HS_LOCK:-/tmp/romenu-highscores.lock}
CORES="$ROOT/oem/retroarch/cores"
WORK="$CORES/.romenu-score-restore"
TAB=$(printf '\t')
fail() { echo "$*" >&2; exit 1; }
system_ok() { [ "$1" = 2600 ] || [ "$1" = 7800 ]; }
# An allowlist prevents a backup from choosing arbitrary restore targets.
allowed() {
    case "$1:$2" in
        2600:savekey/savekey_eeprom.dat|2600:savekey/atarivox_eeprom.dat|7800:savekey/atarivox_7800_eeprom.dat) return 0;;
        7800:hsc/*.hs)
            local base=${2#hsc/}
            case "$base" in ''|.*|*[!a-zA-Z0-9_.-]*) return 1;; esac
            [ ${#base} -le 128 ]; return;;
    esac
    return 1
}
regular() { [ -f "$1" ] && [ ! -L "$1" ]; }
size() { wc -c < "$1" | tr -d ' '; }
hash() { sha256sum "$1" | cut -d ' ' -f 1; }
source_paths() {
    local sys=$1 path rel
    if [ "$sys" = 2600 ]; then
        for rel in savekey/savekey_eeprom.dat savekey/atarivox_eeprom.dat; do
            path="$CORES/$rel"; regular "$path" && printf '%s\n' "$rel" || :
        done
    else
        for path in "$CORES"/hsc/*.hs "$CORES"/savekey/atarivox_7800_eeprom.dat; do
            rel=${path#"$CORES/"}; allowed "$sys" "$rel" && regular "$path" && printf '%s\n' "$rel" || :
        done
    fi
}
check_parent() {
    [ ! -L "$CORES" ] && [ ! -L "$CORES/savekey" ] && [ ! -L "$CORES/hsc" ] || fail 'Save directory is a symbolic link.'
}
drive_path() {
    case "$1" in ''|*[!0-9]*) fail 'Invalid USB drive selection.';; esac
    local index=0 path label
    while IFS="$TAB" read -r path label; do
        if [ "$index" = "$1" ]; then
            [ -d "$path" ] && [ ! -L "$path" ] || fail 'USB drive unavailable.'
            if [ -z "$ROOT" ]; then mountpoint -q "$path" || fail 'USB drive is no longer mounted.'; fi
            printf '%s\n' "$path"; return
        fi
        index=$((index+1))
    done < "$DRIVES"
    fail 'USB drive unavailable.'
}
backup_root() {
    local drive=$1 sys=$2
    [ ! -L "$drive/High Score Backups" ] && [ ! -L "$drive/High Score Backups/Atari $sys" ] || fail 'Backup directory is a symbolic link.'
    printf '%s/High Score Backups/Atari %s\n' "$drive" "$sys"
}
# Validate the complete set before touching internal saves. TSV is deliberately simple.
validate() (
    set -e
    local dir=$1 sys=$2 magic version stored expected_count expected_total digest bytes rel extra count=0 total=0 seen='|'
    [ -d "$dir" ] && [ ! -L "$dir" ] && [ ! -L "$dir/files" ] || fail 'Invalid backup directory.'
    regular "$dir/manifest.tsv" || fail 'Backup manifest missing.'
    [ "$(size "$dir/manifest.tsv")" -le 65536 ] || fail 'Backup manifest is too large.'
    exec 3< "$dir/manifest.tsv"
    IFS="$TAB" read -r magic version stored expected_count expected_total extra <&3
    [ "$magic" = ROMENU-HIGHSCORES ] && [ "$version" = 1 ] && [ "$stored" = "$sys" ] && [ -z "$extra" ] || fail 'Incompatible high-score backup.'
    case "$expected_count:$expected_total" in *[!0-9:]*|:*) fail 'Invalid backup totals.';; esac
    [ -n "$expected_count" ] && [ -n "$expected_total" ] && [ ${#expected_count} -le 3 ] && [ ${#expected_total} -le 8 ] || fail 'Invalid backup totals.'
    while IFS="$TAB" read -r digest bytes rel extra <&3 || [ -n "$digest$bytes$rel$extra" ]; do
        [ -z "$extra" ] && allowed "$sys" "$rel" || fail 'Backup contains an unsupported file.'
        case "$digest" in *[!a-f0-9]*|'') fail 'Invalid backup checksum.';; esac
        [ ${#digest} = 64 ] || fail 'Invalid backup checksum.'
        case "$bytes" in ''|*[!0-9]*|?????????*) fail 'Invalid backup size.';; esac
        [ "$bytes" -gt 0 ] && [ "$bytes" -le 131072 ] || fail 'Unsupported save-file size.'
        case "$seen" in *"|$rel|"*) fail 'Duplicate backup file.';; esac
        seen="$seen$rel|"
        [ ! -L "$dir/files/${rel%%/*}" ] && regular "$dir/files/$rel" || fail 'Backup file missing or unsafe.'
        [ "$(size "$dir/files/$rel")" = "$bytes" ] && [ "$(hash "$dir/files/$rel")" = "$digest" ] || fail 'Backup verification failed.'
        count=$((count+1)); total=$((total+bytes))
        [ "$count" -le 256 ] && [ "$total" -le 33554432 ] || fail 'Backup exceeds supported limits.'
    done
    [ "$count" -gt 0 ] || fail 'Backup has no saved scores.'
    [ "$count" = "$expected_count" ] && [ "$total" = "$expected_total" ] || fail 'Backup manifest is incomplete.'
    printf '%s\t%s\n' "$count" "$total"
)
create_backup() (
    set -e
    local drive=$1 sys=$2 recovery=${3:-0} base id n=1 temp rel bytes count=0 total=0
    base=$(backup_root "$drive" "$sys"); mkdir -p "$base"
    while :; do
        id=$(printf 'backup-%06d' "$n")
        [ ! -e "$base/$id" ] && [ ! -L "$base/$id" ] && break
        n=$((n+1)); [ "$n" -lt 1000000 ] || fail 'Backup folder is full.'
    done
    temp="$base/.pending-$$"; mkdir "$temp"
    pending_backup=$temp
    trap 'rm -rf "$pending_backup"' EXIT
    printf 'ROMENU-HIGHSCORES\t1\t%s\n' "$sys" > "$temp/manifest.tsv"
    while IFS= read -r rel; do
        bytes=$(size "$CORES/$rel")
        [ "$bytes" -gt 0 ] && [ "$bytes" -le 131072 ] || fail 'Unsupported save-file size.'
        mkdir -p "$temp/files/${rel%%/*}"
        cp "$CORES/$rel" "$temp/files/$rel"
        cmp -s "$CORES/$rel" "$temp/files/$rel" || fail 'Backup copy verification failed.'
        printf '%s\t%s\t%s\n' "$(hash "$temp/files/$rel")" "$bytes" "$rel" >> "$temp/manifest.tsv"
        count=$((count+1));total=$((total+bytes))
        [ "$count" -le 256 ] || fail 'Too many saved-score files.'
    done < <(source_paths "$sys")
    mv "$temp/manifest.tsv" "$temp/manifest.body"
    printf 'ROMENU-HIGHSCORES\t1\t%s\t%s\t%s\n' "$sys" "$count" "$total" > "$temp/manifest.tsv"
    tail -n +2 "$temp/manifest.body" >> "$temp/manifest.tsv";rm "$temp/manifest.body"
    if [ "$count" = 0 ]; then
        [ "$recovery" = 1 ] || fail 'No saved scores found for this console.'
        printf 'No existing saved scores.\n' > "$temp/empty-recovery.txt"
    else
        validate "$temp" "$sys" >/dev/null
    fi
    printf 'console=Atari %s\nfirmware=2.0.1.7\nrecovery=%s\nfiles=%s\nbytes=%s\n' "$sys" "$recovery" "$count" "$total" > "$temp/info.txt"
    sync
    mv "$temp" "$base/$id"
    sync
    trap - EXIT
    printf '%s\n' "$id"
)
# The journal and original copies stay on internal storage until commit. Recovery
# runs before the launcher can start a game, even when no USB drive is present.
recover() {
    [ -d "$WORK" ] || return 0
    [ ! -L "$WORK" ] || fail 'Unsafe restore recovery directory.'
    if [ -f "$WORK/applying" ]; then
        local exists digest rel target
        regular "$WORK/journal.tsv" && [ -s "$WORK/journal.tsv" ] && regular "$WORK/journal.sha256" || fail 'Restore recovery journal missing.'
        local expected_journal
        read -r expected_journal < "$WORK/journal.sha256"
        [ "$(hash "$WORK/journal.tsv")" = "$expected_journal" ] || fail 'Restore recovery journal checksum failed.' 
        while IFS="$TAB" read -r exists digest rel; do
            case "$rel" in savekey/*|hsc/*) ;; *) fail 'Invalid restore journal.';; esac
            allowed 2600 "$rel" || allowed 7800 "$rel" || fail 'Invalid restore journal.'
            target="$CORES/$rel"; [ ! -L "$target" ] || fail 'Unsafe restore target.'
            case "$exists:$digest" in
                1:*) ;;
                0:-) ;;
                *) fail 'Invalid restore recovery journal.';;
            esac
            if [ "$exists" = 1 ]; then
                regular "$WORK/original/$rel" || fail 'Restore recovery file missing.'
                [ "$(hash "$WORK/original/$rel")" = "$digest" ] || fail 'Restore recovery checksum failed.' 
                [ ! -L "$target.romenu-recover" ] || return 1
                cp "$WORK/original/$rel" "$target.romenu-recover" || return 1
                mv "$target.romenu-recover" "$target" || return 1
                [ "$(hash "$target")" = "$digest" ] || return 1
            else rm -f "$target" || return 1; fi
            rm -f "$target.romenu-new" || return 1
        done < "$WORK/journal.tsv" || return 1
        sync || return 1
    fi
    rm -rf "$WORK" || return 1
    sync || return 1
}
restore_backup() {
    local drive=$1 sys=$2 id=$3 base dir digest bytes rel extra target recovery
    case "$id" in backup-[0-9][0-9][0-9][0-9][0-9][0-9]) ;; *) fail 'Invalid backup selection.';; esac
    base=$(backup_root "$drive" "$sys");dir="$base/$id"
    validate "$dir" "$sys" >/dev/null
    recovery=$(create_backup "$drive" "$sys" 1)
    mkdir "$WORK";mkdir "$WORK/original" "$WORK/files"
    cp "$dir/manifest.tsv" "$WORK/manifest.tsv"
    : > "$WORK/journal.tsv"
    while IFS="$TAB" read -r digest bytes rel extra || [ -n "$digest$bytes$rel$extra" ]; do
        [ "$digest" != ROMENU-HIGHSCORES ] || continue
        allowed "$sys" "$rel" || fail 'Unsafe staged restore path.'
        [ ! -L "$dir/files/${rel%%/*}" ] && regular "$dir/files/$rel" || fail 'Unsafe staged restore source.'
        target="$CORES/$rel";[ ! -L "$target" ] || fail 'Unsafe restore target.'
        mkdir -p "$WORK/original/${rel%%/*}" "$WORK/files/${rel%%/*}" "${target%/*}"
        if regular "$target"; then
            cp "$target" "$WORK/original/$rel"
            cmp -s "$target" "$WORK/original/$rel" || fail 'Recovery staging verification failed.'
            printf '1\t%s\t%s\n' "$(hash "$WORK/original/$rel")" "$rel" >> "$WORK/journal.tsv"
        else printf '0\t-\t%s\n' "$rel" >> "$WORK/journal.tsv";fi
        cp "$dir/files/$rel" "$WORK/files/$rel"
        [ "$(size "$WORK/files/$rel")" = "$bytes" ] && [ "$(hash "$WORK/files/$rel")" = "$digest" ] || fail 'Restore staging verification failed.'
    done < "$WORK/manifest.tsv"
    validate "$WORK" "$sys" >/dev/null
    hash "$WORK/journal.tsv" > "$WORK/journal.sha256"
    sync
    touch "$WORK/applying";sync
    while IFS="$TAB" read -r digest bytes rel extra || [ -n "$digest$bytes$rel$extra" ]; do
        [ "$digest" != ROMENU-HIGHSCORES ] || continue
        target="$CORES/$rel"
        [ ! -L "$target.romenu-new" ] || fail 'Unsafe restore staging target.'
        cp "$WORK/files/$rel" "$target.romenu-new"
        mv "$target.romenu-new" "$target"
        [ "$(hash "$target")" = "$digest" ] || fail 'Restored save verification failed.'
    done < "$WORK/manifest.tsv"
    sync
    mv "$WORK/applying" "$WORK/committed";sync
    rm -rf "$WORK";sync
    printf 'Restored %s for Atari %s. Recovery: %s\n' "$id" "$sys" "$recovery"
}
stats() {
    local sys count bytes rel
    for sys in 2600 7800; do
        count=0;bytes=0
        while IFS= read -r rel; do count=$((count+1));bytes=$((bytes+$(size "$CORES/$rel")));done < <(source_paths "$sys")
        printf 'S\t%s\t%s\t%s\n' "$sys" "$count" "$bytes"
    done
}
list_backups() {
    local sys=$1 index=$2 page=$3 drive base dir id count total=0 start end more=0
    case "$page" in ''|*[!0-9]*|???????*) fail 'Invalid backup page.';; esac
    [ "$page" -le 999999 ] || fail 'Invalid backup page.'
    drive=$(drive_path "$index");base=$(backup_root "$drive" "$sys")
    : > "$STATE.list"
    for dir in "$base"/backup-*; do
        [ -d "$dir" ] && [ ! -L "$dir" ] || continue
        id=${dir##*/}
        case "$id" in backup-[0-9][0-9][0-9][0-9][0-9][0-9]) ;; *) continue;; esac
        regular "$dir/manifest.tsv" || continue
        [ "$(size "$dir/manifest.tsv")" -le 65536 ] || continue
        count=$(wc -l < "$dir/manifest.tsv");count=$((count-1))
        [ "$count" -gt 0 ] && [ "$count" -le 256 ] || continue
        printf 'B\t%s\t%s\t%s\t%s\n' "$sys" "$index" "$id" "$count" >> "$STATE.list"
        total=$((total+1))
    done
    start=$((page*8+1));end=$((page*8+8))
    [ "$total" -le "$end" ] || more=1
    stats > "$STATE.pending"
    sort -r "$STATE.list" | tail -n +"$start" | head -n 8 >> "$STATE.pending"
    printf 'P\t%s\t%s\n' "$page" "$more" >> "$STATE.pending"
    mv "$STATE.pending" "$STATE";rm -f "$STATE.list"
}
view_current() {
    local sys=$1 page=$2 source=${3:-$CORES} manifest=${4:-} rel kind serial=0 total start more=0 layouts="" drive label
    case "$page" in ''|*[!0-9]*|???????*) fail 'Invalid score page.';; esac
    if [ -f "$DRIVES" ]; then
        IFS="$TAB" read -r drive label < "$DRIVES" || :
        if regular "$drive/atari-score-layouts.tsv" && [ "$(size "$drive/atari-score-layouts.tsv")" -le 32768 ]; then
            layouts="$drive/atari-score-layouts.tsv"
        fi
    fi
    : > "$STATE.view"
    while IFS= read -r rel; do
        [ "$(size "$source/$rel")" -le 32768 ] || continue
        serial=$((serial+1));kind=eeprom
        case "$rel" in hsc/*.hs) kind=hsc;; esac
        od -An -v -tu1 "$source/$rel" | awk -v console="$sys" -v kind="$kind" \
            -v file="$rel" -v file_index="$serial" -v fallback="${rel##*/}" \
            -v mapping="$BIN/romenu_score_games.tsv" -v layouts="$layouts" \
            -f "$BIN/romenu_highscores_view.awk" >> "$STATE.view"
    done < <(if [ -n "$manifest" ]; then tail -n +2 "$manifest" | cut -f3; else source_paths "$sys"; fi)
    total=$(wc -l < "$STATE.view");start=$((page*8+1))
    [ "$total" -le $((page*8+8)) ] || more=1
    stats > "$STATE.pending"
    sort -t "$TAB" -k3,3 "$STATE.view" | tail -n +"$start" | head -n 8 >> "$STATE.pending"
    printf 'P\t%s\t%s\n' "$page" "$more" >> "$STATE.pending"
    mv "$STATE.pending" "$STATE";rm -f "$STATE.view"
}

prepare() { stats > "$STATE.pending";mv "$STATE.pending" "$STATE"; }

main() {
    mkdir "$LOCK" 2>/dev/null || fail 'High-score operation already running.'
    trap 'rc=$?; trap - EXIT; if [ "$rc" != 0 ] && [ -d "$WORK" ]; then ( recover ) || { echo "Restore recovery required; do not launch games." >&2; rc=2; }; fi; rmdir "$LOCK"; exit "$rc"' EXIT
    if pidof retroarch >/dev/null 2>&1; then fail 'Exit the game before managing saved scores.'; fi
    check_parent;recover
    case "$1" in
        recover) ;;
        prepare) prepare;;
        view)
            system_ok "$2" || fail 'Invalid console selection.'
            view_current "$2" "$4";;
        preview)
            system_ok "$2" || fail 'Invalid console selection.'
            drive=$(drive_path "$3")
            id=${4%:*};page=${4##*:}
            case "$id" in backup-[0-9][0-9][0-9][0-9][0-9][0-9]) ;; *) fail 'Invalid backup selection.';; esac
            dir="$drive/High Score Backups/Atari $2/$id"
            validate "$dir" "$2" >/dev/null
            view_current "$2" "$page" "$dir/files" "$dir/manifest.tsv";;
        list)
            system_ok "$2" || fail 'Invalid console selection.'
            list_backups "$2" "$3" "$4";;
        backup|restore)
            system_ok "$2" || fail 'Invalid console selection.'
            drive=$(drive_path "$3")
            [ -w "$drive" ] || fail 'USB drive is read-only.'
            if [ "$1" = backup ]; then id=$(create_backup "$drive" "$2");printf 'Saved %s for Atari %s.\n' "$id" "$2"
            else restore_backup "$drive" "$2" "$4";fi;;
        *) fail 'Unknown high-score action.';;
    esac
}
main "$@"
