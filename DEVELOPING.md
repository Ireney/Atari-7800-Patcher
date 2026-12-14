# Developer notes

The standalone `patch_atari_usb_menu.py` embeds compressed firmware payloads so users only need the Python patcher and their own official firmware image.

The transition renderer source is `firmware/romenu_transition.sh`. It writes text into the existing 32-bit framebuffer without changing HDMI modes or taking the display away from the emulator. It clears all virtual pages and respects framebuffer stride padding.

After editing the renderer or launcher integration, regenerate the embedded payloads:

```sh
python3 tools/add_transition_screens.py
python3 -m unittest discover -s tests -v
```

To add the same screens to an existing customized ext2 OEM partition copy, preserving its other files:

```sh
python3 tools/add_transition_screens.py --oem existing-oem.img --output transition-oem.img
```

This produces an OEM partition image, not a full firmware update package. It does not flash the console. Keep the original partition copy for recovery. The script fails if launcher anchors differ from the supported layouts.

Host tests exercise pixel output, virtual pages, padded stride, unsupported pixel formats, embedded shell syntax, and repeatable payload generation. Transition visibility depends on the console handing the display back to its fbdev buffer.

## Documentation screenshots

Generate the README’s transition screenshots with:

```sh
python3 tools/render_transition_screenshots.py
```

The generator uses the embedded menu font and runs `firmware/romenu_transition.sh` against a temporary 1280 × 720 XRGB8888 framebuffer. It converts the resulting pixels directly to PNG files in `docs/images/`, using only Python’s standard library. Regenerate them whenever the renderer’s text, font, or layout changes.

Generate the main-menu and right-panel screenshots with the native ARM renderer:

```sh
python3 tools/render_menu_panel_screenshots.py --oem panel-enabled-oem.img
```

This executes the menu’s actual ARM `draw()` function and extension through Unicorn, substituting host filesystem and SDL calls. Pillow draws the resulting rectangles, text, and textures using the owner-supplied firmware font.

Generate the original cartridge screen and backup-process screenshots from a customized OEM image with personalization and backup support:

```sh
python3 tools/render_cartridge_screenshots.py --oem panel-enabled-oem.img --owner Alex
```

The cartridge screenshot tool runs the original no-cartridge screen for each USB status. It captures the backup screen function’s reading, saved, and missing-cartridge states using a reader fixture, without accessing a cartridge. Output goes to `docs/images/`.

## Native menu panel extension

Developer dependencies are clang with ARM object generation, Python 3, `pyelftools`, `unicorn`, and Pillow. Install Python packages in your development environment:

```sh
python3 -m pip install pyelftools unicorn pillow
python3 tools/add_menu_panel.py
python3 -m unittest discover -s tests -v
```

`firmware/romenu_panel.c` extends the existing native menu at eight text calls, its menu-color calls, and its presentation call. Navigation, ROM launching, and the original game-artwork renderer are retained. `tools/build_menu_panel.py` validates the expected ARM layout, compiles the extension, resolves its limited ARM relocations, and extends the executable mapping into unused address space. Unsupported layouts fail rather than receiving guessed offsets. The extension stores its caches in the new mapping; the existing menu’s entries and paths are unchanged.

`PANEL_BASE` in the standalone patcher preserves the original native payload for repeatable rebuilds. `romenu_metadata.sh` discovers mounted drives and publishes volume labels before the native menu starts. It uses `blkid`, with a FAT32 boot-sector label fallback, then falls back to “USB drive”. The panel reads a bounded `atari-menu.ini`, permits relative icon paths, caches textures, and uses the original game-artwork behavior for ROM entries.

Folder artwork is resolved from `<folder>/<folder-name>.png`, followed by JPG/JPEG alternatives and uppercase extensions. A separate single-folder texture cache records both hits and misses and is invalidated when the folder changes. Selected folders use their own image; Back and games without box art use the current directory's image. Existing game artwork retains precedence. Drive labels are used in both drive entries and the browsed-drive header.

Cartridge-backup scripts write to the quoted `$drive/ROM Backups` path. `romenu_backup_folder.sh` prepares the destination and adds `ROM Backups.png` from the backup symbol only when no matching custom PNG/JPG/JPEG exists. Missing optional artwork does not block a ROM backup.

Menu symbols use flat SVG artwork and white RGBA PNG masks in `examples/menu-icons/`. Regenerate the bundled geometry and both asset formats with:

```sh
python3 tools/build_menu_icons.py
python3 tools/add_menu_panel.py
```

The same asset builder normalizes the licensed console outlines from `assets/noun-project/` into `examples/folder-icons/` and copies the backup symbol as `ROM Backups.png`. Keep the original PNGs and their CC BY 3.0 attribution with the project. Folder artwork belongs on the USB drive and is discovered by name; it does not require extra firmware metadata or affect ROM counts.

`firmware/romenu_theme.h` supplies `menu_primary_color()`, defaulting to `#E82020`. The native header and footer bars and the backup title bar use the same primary color. The menu replaces each icon’s RGB channels with this color while preserving alpha before creating the SDL texture. RGBA pixel masks and indexed palettes are handled separately; original game-artwork surfaces bypass tinting. Icons are tinted when loaded, so invalidate cached icon textures when changing the active color provider. There is no user-facing theme configuration yet. See [Menu icon format](docs/icon-generation.md) for asset conventions.

To preserve an existing customized firmware partition:

```sh
python3 tools/add_menu_panel.py --oem existing-oem.img --output panel-enabled-oem.img
```

The output is an OEM partition image, not an official full updater package. A `romenu.bin.panel-base` copy is saved in that image to support rebuilding an already extended native menu. Neither build command flashes hardware.

The ARM tests cover drive labels and counts, multiple drives, metadata-selected icons, disabled icons, invalid paths, missing-image fallback, game/folder artwork isolation, and returning through the original presentation call. Separate shell tests cover FAT32 labels and unlabelled-drive fallback. The complete native draw function is exercised by the screenshot tool. On sandboxed macOS, Unicorn’s JIT may need execution outside the sandbox.

## Building rkdeveloptool on Mac

Install Apple's Command Line Tools (`xcode-select --install`) and [Homebrew](https://brew.sh/), then build [Rockchip's tool](https://github.com/rockchip-linux/rkdeveloptool):

```sh
brew install autoconf automake libusb pkg-config
git clone https://github.com/rockchip-linux/rkdeveloptool.git
cd rkdeveloptool
autoreconf -i
./configure
make
mkdir -p "$HOME/.local/bin"
cp rkdeveloptool "$HOME/.local/bin/"
export PATH="$HOME/.local/bin:$PATH"
```

Add the final `export PATH` line to your shell configuration to make the tool available in future terminals. Return to the [Mac installation guide](docs/install-macos.md) for the firmware preparation and console connection procedure.

## Cartridge personalization

The patcher always applies the ARM hook in `firmware/romenu_personalization.S` to the supported original `dmenu2.bin`. It retains the existing version draw and adds USB status. `--message` optionally adds a right-aligned message; an empty message slot skips that draw without affecting USB status. The standalone patcher embeds the assembled payload; end users do not need a compiler or Python packages.

Rebuild the embedded hook after editing its source:

```sh
python3 tools/build_personalization.py
python3 -m unittest discover -s tests -v
```

The builder requires clang with ARM object generation and `pyelftools`; the font tests also use `fonttools`. The patcher validates the original executable and font hashes before editing them. Its standard-library font code builds missing supported Latin accents as composite glyphs from the supplied firmware's own letters and accent marks, including stroked L/l. It preserves existing glyphs and metrics, updates Unicode mappings, and recalculates TrueType checksums. No font file is bundled with the patcher. Messages use a zero-terminated 64-byte UTF-8 slot and are normalized to NFC before validation.

## High-score manager

`firmware/romenu_highscores_menu.c` is included by the native panel extension. Navigation hooks wrap the original `enter`, `act`, and `go_up` routines. The original functions remain callable for normal game browsing. The manager uses the existing entry allocation, drawing, controller dispatch, and primary-color icon loader. The empty-ROM early exit is bypassed so a mounted drive containing only backups can open the menu.

`tools/add_highscores.py` integrates the backend and result loop into the launcher. A confirmed action writes a bounded request to `/tmp/romenu-highscores-request` and exits the native menu with code 20. The launcher invokes the backend with separately quoted arguments, refreshes the catalog, and reopens the result screen. Restore listings are requested separately and paged eight backups at a time, newest first, to bound native memory usage. No score operation runs while RetroArch is active. Recovery runs before the launcher can start either a cartridge or a ROM.

`firmware/romenu_highscores.sh` uses Bash and BusyBox-compatible file tools. It allowlists Atari 2600 `savekey/savekey_eeprom.dat` and `savekey/atarivox_eeprom.dat`; Atari 7800 `hsc/*.hs` and `savekey/atarivox_7800_eeprom.dat`, relative to `/oem/retroarch/cores`. Save files must be regular files, at most 128 KiB each, with at most 256 files per set. The manifest is tab-separated: `ROMENU-HIGHSCORES`, format `1`, console number, file count, total bytes; subsequent rows contain SHA-256, byte length, and an allowlisted relative filename. The format does not interpret or merge EEPROM records.

Backups are written under a hidden pending directory, verified, synchronized, and renamed to a numbered set. Restore validates the complete set and makes a USB recovery backup before staging its manifest and files on internal storage. A checksummed journal and verified original-file copies in `/oem/retroarch/cores/.romenu-score-restore` support rollback after failure or restart. Apply uses same-directory temporary files and renames, then marks the journal committed before removing it. Failed recovery returns status 2 and blocks game launching. Unrelated score files are retained. Test-only path overrides are supplied through `ROMENU_HS_ROOT`, `ROMENU_HS_DRIVES`, `ROMENU_HS_STATE`, and `ROMENU_HS_LOCK`.

Rebuild icons and embedded firmware payloads:

```sh
python3 tools/build_menu_icons.py
python3 tools/add_menu_panel.py
python3 -m unittest discover -s tests -v
```

Generate menu and high-score screenshots using an owner-supplied supported firmware image:

```sh
python3 tools/render_menu_panel_screenshots.py --firmware Atari_Firmware.img
```

The screenshot tool exercises submenu navigation and the ARM drawing routines, with fixture save counts and result messages. Shell tests cover console-specific round trips, corruption and unsafe paths, recovery backups, failed-write rollback, and interrupted-restore recovery. ARM tests cover console and drive selection, metadata icons, missing backups, confirmation defaults, and action dispatch.

The native menu filters repeated Fire/Back activation events until a 300 ms quiet interval, including across submenu transitions. Root entries are stably partitioned so menu actions precede directories while preserving selection.

`romenu_highscores_view.awk` reads bounded decimal byte streams from `od` and emits paged `V` records. `romenu_score_view_menu.c` displays these records without writing saves. View requests use the same launcher boundary as backup requests; resume mode 3 reopens the game list. High Score Cart decoding uses packed initials and known per-game numeric encodings; 7800basic EEPROM score records use BCD. Unsupported layouts remain explicit. See [score format configuration](docs/high-score-formats.md) for mappings and format references.

Backup previews use the `preview` backend action with a bounded `backup-NNNNNN:page` argument. The manifest and every saved file are verified before decoding only manifest-listed paths. Resume mode 4 retains the console, USB drive, and backup ID; the native preview returns to restore confirmation with Cancel selected. The decoder reads the backup file root while live-save statistics remain separate.
