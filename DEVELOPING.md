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
