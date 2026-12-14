"""Wire the score manager into both standalone and customized launchers."""
from add_transition_screens import ROOT, replace_once

RECOVERY = r'''# Recover interrupted high-score restores. Never launch a game after failed recovery.
if ! /bin/bash "$BIN/romenu_highscores.sh" recover > /tmp/romenu-highscores-recovery.log 2>&1; then
    /bin/bash "$BIN/romenu_transition.sh" recovery_failed 2>/dev/null || :
    sleep 5
    exit 1
fi'''
HANDLER = r'''    if [ "$nrc" = 20 ]; then
        hs_action=""; hs_system=""; hs_drive=""; hs_backup=""
        IFS=$'\t' read -r hs_action hs_system hs_drive hs_backup < /tmp/romenu-highscores-request 2>/dev/null
        case "$hs_action" in
            backup) transition backup_scores;;
            restore) transition restore_scores;;
        esac
        /bin/bash "$BIN/romenu_highscores.sh" "$hs_action" "$hs_system" "$hs_drive" "$hs_backup" > /tmp/romenu-highscores-result.pending 2>&1
        hs_rc=$?
        if [ "$hs_rc" != 0 ]; then
            { echo "Failed:"; cat /tmp/romenu-highscores-result.pending; } > /tmp/romenu-highscores-result
            rm -f /tmp/romenu-highscores-result.pending
        else mv /tmp/romenu-highscores-result.pending /tmp/romenu-highscores-result; fi
        if [ "$hs_rc" = 2 ]; then exit 1; fi
        if [ "$hs_action" = preview ] && [ "$hs_rc" = 0 ]; then
            printf "4\t%s\t%s\t%s\n" "$hs_system" "$hs_drive" "${hs_backup%:*}" > /tmp/romenu-highscores-resume
            continue
        fi
        if [ "$hs_action" = view ] && [ "$hs_rc" = 0 ]; then
            printf "3\t%s\t0\n" "$hs_system" > /tmp/romenu-highscores-resume
            continue
        fi
        if [ "$hs_action" = list ] && [ "$hs_rc" = 0 ]; then
            printf "2\t%s\t%s\n" "$hs_system" "$hs_drive" > /tmp/romenu-highscores-resume
            continue
        fi
        /bin/bash "$BIN/romenu_highscores.sh" prepare > /tmp/romenu-highscores-prepare.log 2>&1 || :
        echo 1 > /tmp/romenu-highscores-resume
        continue
    fi
'''


def update(files):
    files = dict(files)
    menu = files['dmenu.bin'].decode()
    if '# Recover interrupted high-score restores.' not in menu:
        menu = replace_once(menu, 'STOCK="$BIN/dmenu2.bin"', '''STOCK="$BIN/dmenu2.bin"
# Recover interrupted high-score restores. Never launch a game after failed recovery.
if ! /bin/bash "$BIN/romenu_highscores.sh" recover > /tmp/romenu-highscores-recovery.log 2>&1; then
    /bin/bash "$BIN/romenu_transition.sh" recovery_failed 2>/dev/null || :
    sleep 5
    exit 1
fi''')
        menu = replace_once(menu, '    rm -f /tmp/romenu.sel /tmp/romenu_native.log', '''    /bin/bash "$BIN/romenu_highscores.sh" prepare > /tmp/romenu-highscores-prepare.log 2>&1 || :
    rm -f /tmp/romenu-highscores-resume
    while :; do
    rm -f /tmp/romenu-highscores-request
    rm -f /tmp/romenu.sel /tmp/romenu_native.log''')
        menu = replace_once(menu, '    case $nrc in', HANDLER + '    case $nrc in')
        menu = replace_once(menu, '    log "native menu unavailable (rc=$nrc): using the bash menu"',
                            '    break\n    done\n    log "native menu unavailable (rc=$nrc): using the bash menu"')
    else:
        start = menu.index('# Recover interrupted high-score restores.')
        end = menu.index('\nfi', start) + 3
        menu = menu[:start] + RECOVERY + menu[end:]
        start = menu.rfind('    if [ "$nrc" = ', 0, menu.index('        hs_action=""'))
        end = menu.index('    case $nrc in', start)
        menu = menu[:start] + HANDLER + menu[end:]
    files['dmenu.bin'] = menu.encode()
    files['romenu_transition.sh'] = (ROOT/'firmware/romenu_transition.sh').read_bytes()
    files['romenu_highscores_view.awk'] = (ROOT/'firmware/romenu_highscores_view.awk').read_bytes()
    files['romenu_score_games.tsv'] = (ROOT/'firmware/romenu_score_games.tsv').read_bytes()
    files['romenu_highscores.sh'] = (ROOT/'firmware/romenu_highscores.sh').read_bytes()
    return files
