#!/bin/bash
# Paint fbdev's backing buffer without changing DRM ownership or HDMI mode.
# Games and the native menu own their display plane until they exit.
BIN=${ROMENU_BIN:-/oem/vendor/bin}
FB=${ROMENU_FB:-/dev/fb0}
GFX=${ROMENU_GFX:-/sys/class/graphics/fb0}
[ -w "$FB" ] && [ -r "$BIN/romenu_font.txt" ] || exit 0
case "$1" in
    game) MESSAGE="Loading game...";;
    cartridge) MESSAGE="Loading cartridge...";;
    recovery_failed) MESSAGE="Score recovery failed. Games blocked.";;
    backup_scores) MESSAGE="Backing up high scores...";;
    restore_scores) MESSAGE="Restoring high scores...";;
    menu) MESSAGE="Returning to menu...";;
    *) exit 2;;
esac
XRES=1280; YRES=720; STRIDE=5120; HEIGHT=720
if read -r size < "$GFX/virtual_size"; then
    if [[ "$size" =~ ^([0-9]+),([0-9]+)$ ]]; then
        XRES=${BASH_REMATCH[1]}; YRES=${BASH_REMATCH[2]}
    else exit 0; fi
fi
if read -r stride < "$GFX/stride"; then
    [[ "$stride" =~ ^[0-9]+$ ]] || exit 0
    STRIDE=$stride
else STRIDE=$((XRES*4)); fi
if read -r bpp < "$GFX/bits_per_pixel"; then [ "$bpp" = 32 ] || exit 0; fi
if read -r mode < "$GFX/modes" && [[ "$mode" =~ ([0-9]+)x([0-9]+) ]]; then
    HEIGHT=${BASH_REMATCH[2]}
fi
# Limit writes to a plausible XRGB8888 framebuffer, including virtual pages.
(( XRES >= 320 && XRES <= 4096 && YRES >= 128 && YRES <= 4320 &&
   HEIGHT >= 128 && HEIGHT <= YRES && STRIDE >= XRES*4 &&
   STRIDE <= 32768 && STRIDE%4 == 0 && STRIDE*YRES <= 67108864 )) || exit 0

# Use the menu's 8x16 font at 2x scale. Escaped bytes keep NULs out of shell
# variables; printf expands them only when writing the finished pixel rows.
declare -a FONT
while read -r code glyph; do FONT[$((16#$code))]=$glyph; done < "$BIN/romenu_font.txt"
draw_text() {
    local y=$1 text="  $2" row glyph code bits c r k line pixel blank padding
    local foreground='\350\350\350\377' background='\000\000\000\377'
    text=${text:0:$((XRES/16))}
    padding=$((STRIDE/4 - ${#text}*16))
    blank=""
    for ((k=0; k<padding; k++)); do blank+=$background; done
    {
        for ((r=0; r<16; r++)); do
            row=""
            for ((c=0; c<${#text}; c++)); do
                printf -v code '%d' "'${text:c:1}"
                glyph=${FONT[code]:-${FONT[63]}}
                bits=$((16#${glyph:$((r*2)):2}))
                for ((k=7; k>=0; k--)); do
                    if (( (bits>>k)&1 )); then pixel=$foreground; else pixel=$background; fi
                    row+=$pixel$pixel
                done
            done
            row+=$blank
            printf '%b%b' "$row" "$row"
        done
    } | dd of="$FB" bs="$STRIDE" seek="$y" conv=notrunc 2>/dev/null
}
# Clear every virtual page, so an old cartridge export cannot reappear on a flip.
dd if=/dev/zero of="$FB" bs="$STRIDE" count="$YRES" conv=notrunc 2>/dev/null || exit 0
for ((page=0; page+96<=YRES; page+=HEIGHT)); do
    draw_text "$page" "ATARI 7800+"
    draw_text "$((page+64))" "$MESSAGE"
done
