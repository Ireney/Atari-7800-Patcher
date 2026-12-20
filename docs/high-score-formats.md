# Custom score layouts

Choose **High scores → Atari 2600/7800 → View current high scores** to browse the saves currently on the console. Selecting a game shows its score table in the right-hand panel. The trophy marks score-table entries; the Back arrow returns to the previous menu. Saves are read without modification. Different difficulty modes may appear as separate entries.

Known High Score Cart game IDs have built-in titles and decoders. 7800basic SaveKey score tables are decoded automatically; an unknown title appears as `Game ID XXXX`. Other SaveKey games have individual layouts. A recognized Atari 2600 page allocation can identify a game without providing its numeric score format.

To describe an additional game, place `atari-score-layouts.tsv` in the root of the first mounted USB drive. Use actual tab separators, one record per line, and keep the file under 32 KiB. Reopen the viewer after changing it.

You can also use **View backup high scores** on a restore confirmation screen.
The same layouts and game-name mappings apply to the verified USB copy, without
changing current saves.

## SaveKey layouts

A layout record has these eleven tab-separated fields:

```text
L  console  file  offset  count  stride  score-offset  bytes  multiplier  codec  title
```

- `console`: `2600` or `7800`.
- `file`: `savekey/savekey_eeprom.dat`, `savekey/atarivox_eeprom.dat`, or `savekey/atarivox_7800_eeprom.dat`, matching the selected console's save.
- `offset`: decimal byte position of the first record in the 32768-byte EEPROM.
- `count`: one to five score records; `stride`: distance between records, 1–128 bytes.
- `score-offset`: position of the score within each record, 0–127 bytes.
- `bytes`: score width, 1–4 bytes; `multiplier`: 1–1000.
- `codec`: `le` for little-endian binary, `be` for big-endian binary, or `bcd` for packed decimal, most significant byte first.
- `title`: game name to display.

For example, a game storing two three-byte BCD scores starting at byte 128, three bytes apart, would use this tab-separated record:

```tsv
L	2600	savekey/savekey_eeprom.dat	128	2	3	0	3	1	bcd	Custom game
```

This example describes a hypothetical layout. Use the game's documented storage format. Layouts only display numeric rankings; they do not infer player initials. Out-of-bounds layouts are ignored and invalid BCD values show an explanation.

## Game names and High Score Cart encodings

A five-field record supplies a game ID, title, and known High Score Cart encoding:

```tsv
G	7800	1134	My game	le
```

The ID is four hexadecimal digits. Use `le` for standard High Score Cart little-endian scores, or `bcd` for a game using packed decimal. Standard High Score Cart IDs with the high bit set apply the format's ×10 multiplier. This record also names matching 7800basic EEPROM entries, whose score encoding remains BCD. Specify an encoding only when the game's format is known.

## Format references and credits

The decoder and mappings use the documented [Atari 7800 High Score Cart format](https://7800.8bitdev.org/index.php?title=7800_HSC_CART), community [High Score Cart game IDs](https://forums.atariage.com/topic/128432-high-score-cart-values/), the [AtariVox memory allocation list](https://atariage.com/atarivox/atarivox_mem_list.html), and the CC0 [7800basic high-score implementation](https://github.com/7800-devtools/7800basic/blob/master/includes/hiscore.asm).
