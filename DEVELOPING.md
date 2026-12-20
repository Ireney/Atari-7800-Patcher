# Developer notes

See [Firmware release automation](docs/releasing.md) for private stock-image
storage, GitHub Actions configuration, draft releases and local packaging.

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

## Versioning and changelog

`PATCH_VERSION` in `patch_atari_usb_menu.py` is the single source of the USB menu
version. Keep it at **`1.0.0`** while preparing the initial release. Keep the
constant in the standalone script so users do not need a separate version file
when downloading and running the Python patcher.

Use semantic versions without a `v` prefix:

| Change | Example following 1.0.0 |
| --- | --- |
| Backwards-compatible bug fix | `1.0.1` |
| Backwards-compatible feature | `1.1.0` |
| Incompatible change | `2.0.0` |
| Prerelease for testing | `1.1.0-beta.1` |

This version is independent of Atari's stock firmware version, `2.0.1.7`.
The patcher uses `PATCH_VERSION` for its `--version` output, installed
`USB Menu 1.0.0` label, and default output filename. Release packaging reads
the same constant for the firmware filename and build metadata. A release tag
must match it exactly, such as `1.0.0`; the workflow rejects a mismatch.
Between releases, use Git commit hashes to identify source revisions rather
than incrementing the patch version on every commit.

Record user-visible additions, changes, fixes, and compatibility limitations in
[CHANGELOG.md](CHANGELOG.md) under **Unreleased** as part of each feature or fix
pull request. Use the relevant `Added`, `Changed`, `Fixed`, `Removed`, or
`Security` subsection only when it has entries. Describe the effect on users;
keep build commands, test results, and implementation notes in developer
documentation or the pull request. Documentation-only edits do not require a
version bump or a changelog entry unless they change user-facing instructions
in a way that deserves release notes.

When the user authorizes preparing the next release:

1. Create a `feature/...` or `fix/...` branch and a pull request. Choose the next
   version according to the changes above and update `PATCH_VERSION` once in
   that release-preparation PR. The initial release stays at `1.0.0`.
2. Move the accumulated changelog entries into a section such as
   `## [1.0.0] - Unreleased`, retaining an **Unreleased** section for subsequent
   work. Do not invent a publication date or describe a pending version as
   already released. Update version examples and screen captures when needed.
3. Check the script's version with
   `python3 patch_atari_usb_menu.py --version`, then run the checks appropriate
   to the code changes. A version-only bump fills the existing screen-label
   slot and does not require recompiling that hook.
4. Obtain explicit approval before merging or pushing to `main`. A reviewed PR
   or version bump does not authorize a draft build or production release.
5. Only when the user explicitly requests a draft or production release, follow
   [Firmware release automation](docs/releasing.md). Keep release automation
   disabled until then. After publication, record the actual release date as
   `YYYY-MM-DD` in the version's changelog heading through a pull request and
   remove any initial-release notice that no longer applies.

## Documentation screenshots

Generate the README’s transition screenshots with:

```sh
python3 tools/render_transition_screenshots.py
```

The generator uses the embedded menu font and runs `firmware/romenu_transition.sh` against a temporary 1280 × 720 XRGB8888 framebuffer. It converts the resulting pixels directly to PNG files in `docs/images/`, using only Python’s standard library. Regenerate them whenever the renderer’s text, font, or layout changes.

Generate the main-menu and right-panel screenshots with the native ARM renderer:

```sh
python3 tools/render_menu_panel_screenshots.py --firmware Atari7800_Firmware_Updater/Atari_Firmware.img
```

Alternatively, pass `--oem panel-enabled-oem.img` to read the font from an OEM
partition. The tool compiles the current extension from source against the saved
`PANEL_BASE`; it does not render an older extension installed in that OEM image.
The fixture game metadata comes from `examples/game-details/`. Root selections
are resolved by entry name so menu reordering does not silently render a different
screen. Custom companion folders skip macOS `._` resource-fork files.

`tools/render_main_menu_preview.py` delegates to this same ARM renderer. Use
`--output /tmp/main-menu.png` to preview only the main menu without overwriting the
other documentation images.

This executes the menu’s actual ARM `draw()` function and extension through Unicorn, substituting host filesystem and SDL calls. Pillow draws the resulting rectangles, text, and textures using the owner-supplied firmware font.

Generate the original cartridge screen and backup-process screenshots from a customized OEM image with personalization and backup support:

```sh
python3 tools/render_cartridge_screenshots.py --oem panel-enabled-oem.img --owner Alex
```

The OEM fixture must retain the cartridge-backup launcher function as well as
personalization. A stock-source patch without that optional backup integration
cannot generate the backup-process images. Keep these fixtures private.

The cartridge screenshot tool runs the original no-cartridge screen for each USB status. It captures the backup screen function’s reading, saved, and missing-cartridge states using a reader fixture, without accessing a cartridge. Output goes to `docs/images/`.

## Native menu panel extension

Developer dependencies are clang with ARM object generation, Python 3, `pyelftools`, `unicorn`, and Pillow. Install Python packages in your development environment:

```sh
python3 -m pip install pyelftools unicorn pillow
python3 tools/add_menu_panel.py
python3 -m unittest discover -s tests -v
```

`firmware/romenu_panel.c` extends the existing native menu at eight text calls, its menu-color calls, and its presentation call. Native navigation and ROM launching are retained; captured original game artwork is reused in the game detail panel. `tools/build_menu_panel.py` validates the expected ARM layout, compiles the extension, resolves its limited ARM relocations, and gives it a separate page-aligned PT_LOAD mapping after every original load segment. The program-header table is relocated into a safely expanded read-only header mapping so Linux 4.4 can find it through AT_PHDR; the extension has its own PT_LOAD. Native code/data, RELRO, stack, and ARM unwind mappings are preserved. Unsupported layouts fail rather than receiving guessed offsets. The extension stores its caches in the new mapping; the existing menu’s entries and paths are unchanged.

Do not extend the original executable mapping toward the next data segment:
Linux maps whole pages, so a subsequent segment can overwrite the tail even when
their declared byte ranges do not overlap. The ARM simulator loads full pages
and zeroes BSS to reproduce this behavior. Regression checks require a disjoint
extension mapping and unchanged native code/data/RELRO headers. They also verify
that the relocated program-header table is mapped at the address computed by
[Linux 4.4](https://github.com/torvalds/linux/blob/v4.4/fs/binfmt_elf.c): the first
load address plus the file header offset. Merely pointing PT_PHDR at a later
segment leaves AT_PHDR unmapped on this kernel. The simulator rejects that layout
before executing any hooks.

`PANEL_BASE` in the standalone patcher preserves the original native payload for repeatable rebuilds. `romenu_metadata.sh` discovers mounted drives and publishes volume labels before the native menu starts. It uses `blkid`, with a FAT32 boot-sector label fallback, then falls back to “USB drive”. The panel reads a bounded `atari-menu.ini`, permits relative icon paths, caches textures, and adds a companion metadata detail view for ROM entries.

Folder artwork is resolved from `<folder>/<folder-name>.png`, followed by JPG/JPEG alternatives and uppercase extensions. A separate single-folder texture cache records both hits and misses and is invalidated when the folder changes. Selected folders use their own image; Back and games without box art use the current directory's image. Existing game artwork retains precedence. Drive labels are used in both drive entries and the browsed-drive header.

Cartridge-backup scripts write to the quoted `$drive/ROM Backups` path. `romenu_backup_folder.sh` prepares the destination and adds `ROM Backups.png` from the backup symbol only when no matching custom PNG/JPG/JPEG exists. Missing optional artwork does not block a ROM backup.

Menu symbols use flat SVG artwork and white RGBA PNG masks in `examples/menu-icons/`. Regenerate the bundled geometry and both asset formats with:

```sh
python3 tools/build_menu_icons.py
python3 tools/build_inline_icons.py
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

## Companion game details implementation

`firmware/romenu_game_details.c` implements bounded INI reading, a twelve-row title
cache, a selected-game metadata/image cache, pixel-measured UTF-8 wrapping, and a
selected-title texture cropped with SDL source rectangles. The native ROM entry
names and paths are untouched. Cache entries are invalidated on directory entry;
selected textures are released on replacement. Missing metadata and images are
cached as well. Fixed asset basenames prevent metadata-controlled path traversal.

The build hooks `readdir` inside the native recursive scanner, skipping `.assets`
names before recursion and game counting. It also captures the original game-art
render copy for reuse in the detail view. The main-loop delay hook redraws
an active title or description scroll at most every 33 ms and wakes the renderer when a pending
selection's 100 ms cover or 1,000 ms rich-detail pause expires, preserving the native delay and controller
handling. It avoids repeated metadata reads and image decoding while scrolling.

`menu_draw` wraps both native draw callers. Navigation resets the quiet interval,
including repeated movement at a list boundary. Visible title lookups use cached
values or native names while navigation is active; companion files are only read
after the pause. The pending panel uses the native title and cover. The wrapper probes native cover artwork after 100 ms, falling back to
companion covers. After 1,000 ms, a readable INI enables logos, screenshots and
backgrounds. Missing INIs retain the cover-only view without rich asset probes.
Legacy artwork is captured without drawing the original large cover. Selecting
another item hides old details while keeping the last rich game cached.
Fire does not wait for the detail deadline. Timer comparisons use unsigned subtraction for tick wrap.

After changing the extension, regenerate the shipped payload and run regressions:

```sh
python3 tools/add_menu_panel.py
python3 -m unittest discover -s tests -v
```

`tests/test_game_details.py` exercises the compiled ARM metadata reader, fallback
paths, cache isolation, original entry preservation, scan filtering, text wrapping,
marquee pauses/reset, and idle-loop redraws. The screenshot command above also
renders `docs/images/game-details.png` using the example companion metadata.

Companion `background` images are cached separately from logos and screenshots.
The loader preserves alpha while mixing RGB toward the panel's navy color, with
image contribution fading from 72/256 at the top to 18/256 in the lower body.
The footer band restores 72/256 so its backdrop remains as visible as the header. Palette
images use a uniform 36/256 contribution. The renderer crops the background to
fill the entire 1280×720 screen while preserving aspect ratio. Native fill hooks
replace the game list highlight with a narrower translucent fill and suppress the
old artwork placeholder. The game list spans x=40–496; the detail panel spans
x=520–1240 (720 pixels, twice its previous width). Artwork and facts occupy the
upper panel; 22-pixel description text has a 664×168 viewport at (548,416). The
filename uses a separate single row below it, in 18-pixel text with a matching
alpha-mask file icon. Both share the vertical centerline y=618. The initial
cover-only view has a centered title and omits the filename. Back uses the narrow 360-pixel panel with
centered folder artwork and text. Cover mode uses a 360-pixel
panel at x=880. A readable INI after the idle deadline starts a 280 ms smoothstep
expansion to 720 pixels at x=520, keeping the right edge at x=1240. The cover
remains centered during expansion. At full width, a second 220 ms smoothstep transition slides the cover card left
and the detail card in from the right. Source cropping and measured text clipping
keep both cards inside x=548–1212, including logos, stars, description slices and
the filename. Description scrolling begins after this entrance finishes. The background fades in over 200 ms during expansion and fades out on
navigation. The list highlight and text clipping follow the moving boundary.
Navigation cancels the transition immediately. A pending-frame flag guarantees
the final frame is drawn even when an idle-loop tick crosses the end deadline.
Animation frames reuse loaded artwork and metadata; no repeated file reads or
image decoding are needed. Background fading reuses the cached background with
up to seventeen tiny, cached alpha veils over the original menu clear color. Its
pending flag is cleared only after a frame paints the final opacity, so a slow
frame cannot prematurely stop the fade.

Three small, cached RGBA textures provide header/footer (160/255 opacity),
highlight (176/255), and panel (150/255) veils using SDL's surface-to-texture alpha
blending. A native owned glyph surface supplies a valid SDL surface, whose pixels
are replaced with uniform RGBA values before upload. No extra dynamic imports or
renderer blend-state changes are needed. If allocation fails, a solid navy fill
keeps text readable. Header/footer veils also apply to the cover and Back views, keeping their
translucency consistent as backgrounds fade.

Description lines are measured and wrapped at UTF-8 boundaries, then cached as
individual textures in the small font with a 28-pixel line step. Only visible source slices are drawn;
they are clipped to the viewport without affecting surrounding facts or filename.
Overflow scrolls at 18 pixels/second, pauses for 1.6 seconds at each end, and
loops. Navigation resets the scroll; short descriptions do not trigger animation.
Textures are reused on a cached return and released when rich metadata changes.
Native header, footer, and menu-row text use measured vertical centering; the host
screenshot renderer centers visible glyphs and mirrors alpha compositing and
vertical clipping.

Controller row icons fit a 38×38 box centered within the 42-pixel row. Original
procedural masks show a top-down, square one-button joystick for 2600 and a
top-down two-button gamepad for 7800. The 128×128 antialiased masks preserve their proportions independently
of the backing SDL surface. Each controller and tint has its own cache; unknown
tags retain text. These masks are used only for list rows: folder panels and
other menu displays keep their existing console artwork. Menu
and back-arrow masks are generated once per tint. Back is recognized by entry
type, independently of its native `<<` tag or a `MENU` label. The file, star, menu and arrow
masks use owned RGBA surfaces and cached textures without new external assets.
Five rating masks use full, left-half-filled and outlined stars. Decimal ratings
are normalized from /5, /10 or percent and rounded to half-star steps; invalid
text retains its text fallback. Footer lines form a centered compact block with
a one-pixel line-box gap, shifted upward three pixels for bottom clearance.

Render a preview using an existing companion folder without replacing documentation
screenshots:

```sh
python3 tools/render_menu_panel_screenshots.py --oem existing-oem.img \
  --game-assets '/Volumes/Lexar/Atari 7800/Ballblazer (1987) (Atari-Lucasfilm).a78.assets' \
  --game-preview-output /tmp/game-details-background.png
```

To refresh the artwork examples, use an owner-supplied companion folder containing
`metadata.ini`, `cover`, `logo`, `screenshot`, and `background` images. The source
art is not bundled. Run the same command for each output below:

```sh
python3 tools/render_menu_panel_screenshots.py --firmware Atari7800_Firmware_Updater/Atari_Firmware.img \
  --game-assets '/Volumes/Lexar/Atari 7800/Ballblazer (1987) (Atari-Lucasfilm).a78.assets' \
  --game-preview-output docs/images/game-details-artwork.png
```

Use `--game-preview-output docs/images/game-cover-preview.png
--game-preview-cover-only` for the initial cover, and
`--game-preview-output docs/images/game-browser-back.png --game-preview-back`
for the native Back entry. These output overrides leave the metadata-only example
and all other documentation screenshots unchanged. Inspect the resulting header,
footer, row alignment, icon colors, and submenu content before committing PNGs.

Use the same artwork folder for the Recently played screenshot:

```sh
python3 tools/render_menu_panel_screenshots.py --firmware Atari7800_Firmware_Updater/Atari_Firmware.img \
  --game-assets '/Volumes/Lexar/Atari 7800/Ballblazer (1987) (Atari-Lucasfilm).a78.assets' \
  --recent-preview-output docs/images/recent-games.png
```

This enters Recently played through the compiled menu hooks and waits for the
rich-detail transition to finish. It changes only the requested output. Without
supplied artwork, the bundled fixture shows metadata only.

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

The patcher always applies the ARM hook in `firmware/romenu_personalization.S` to the supported original `dmenu2.bin`. It displays `Firmware 2.0.1.7` at y=600 and `USB Menu 1.0.0` directly below at y=620, followed by the native console model at y=640. USB status is at y=580. `--message` optionally adds a right-aligned message at y=560; an empty message slot skips that draw without affecting the version or USB status. The standalone patcher embeds the assembled payload; end users do not need a compiler or Python packages. `PATCH_VERSION` in the standalone patcher is the single version source. Both message and patch-version labels have separate 64-byte slots, filled when the original menu is patched. The version and every other new label use the native font and shared right-alignment helper.

Rebuild the embedded hook after editing its source:

```sh
python3 tools/build_personalization.py
python3 -m unittest discover -s tests -v
```

The builder requires clang with ARM object generation and `pyelftools`; the font tests also use `fonttools`. The patcher validates the original executable and font hashes before editing them. Its standard-library font code builds missing supported Latin accents as composite glyphs from the supplied firmware's own letters and accent marks, including stroked L/l. It preserves existing glyphs and metrics, updates Unicode mappings, and recalculates TrueType checksums. No font file is bundled with the patcher. Messages use a zero-terminated 64-byte UTF-8 slot and are normalized to NFC before validation.

Render the installed version from a patched OEM partition made without a message:

```sh
python3 tools/render_cartridge_screenshots.py --oem patched-oem.img --version-preview
```

This captures `docs/images/cartridge-menu-version.png` from the compiled ARM
no-cartridge draw function and the firmware's actual font, without changing any
text. The ordinary screenshot command still renders the personalized examples.

## High-score manager

`firmware/romenu_highscores_menu.c` is included by the native panel extension. Navigation hooks wrap the original `enter`, `act`, and `go_up` routines. The original functions remain callable for normal game browsing. The manager uses the existing entry allocation, drawing, controller dispatch, and primary-color icon loader. The empty-ROM early exit is bypassed so a mounted drive containing only backups can open the menu.

`tools/add_highscores.py` integrates the backend and result loop into the launcher. A confirmed action writes a bounded request to `/tmp/romenu-highscores-request` and exits the native menu with code 20. The launcher invokes the backend with separately quoted arguments, refreshes the catalog, and reopens the result screen. Restore listings are requested separately and paged eight backups at a time, newest first, to bound native memory usage. No score operation runs while RetroArch is active. Recovery runs before the launcher can start either a cartridge or a ROM.

`firmware/romenu_highscores.sh` uses Bash and BusyBox-compatible file tools. It allowlists Atari 2600 `savekey/savekey_eeprom.dat` and `savekey/atarivox_eeprom.dat`; Atari 7800 `hsc/*.hs` and `savekey/atarivox_7800_eeprom.dat`, relative to `/oem/retroarch/cores`. Save files must be regular files, at most 128 KiB each, with at most 256 files per set. The manifest is tab-separated: `ROMENU-HIGHSCORES`, format `1`, console number, file count, total bytes; subsequent rows contain SHA-256, byte length, and an allowlisted relative filename. The format does not interpret or merge EEPROM records.

Backups are written under a hidden pending directory, verified, synchronized, and renamed to a numbered set. Restore validates the complete set and makes a USB recovery backup before staging its manifest and files on internal storage. A checksummed journal and verified original-file copies in `/oem/retroarch/cores/.romenu-score-restore` support rollback after failure or restart. Apply uses same-directory temporary files and renames, then marks the journal committed before removing it. Failed recovery returns status 2 and blocks game launching. Unrelated score files are retained. Test-only path overrides are supplied through `ROMENU_HS_ROOT`, `ROMENU_HS_DRIVES`, `ROMENU_HS_STATE`, and `ROMENU_HS_LOCK`.

Rebuild icons and embedded firmware payloads:

```sh
python3 tools/build_menu_icons.py
python3 tools/build_inline_icons.py
python3 tools/add_menu_panel.py
python3 -m unittest discover -s tests -v
```

Generate menu and high-score screenshots using an owner-supplied supported firmware image:

```sh
python3 tools/render_menu_panel_screenshots.py --firmware Atari_Firmware.img
```

The screenshot tool exercises submenu navigation and the ARM drawing routines, with fixture save counts and result messages. Shell tests cover console-specific round trips, corruption and unsafe paths, recovery backups, failed-write rollback, and interrupted-restore recovery. ARM tests cover console and drive selection, metadata icons, missing backups, confirmation defaults, and action dispatch.

The native menu filters repeated Fire/Back activation events until a 300 ms quiet interval, including across submenu transitions. Root entries are stably ordered as Recently played, connected USB drives, Play cartridge, High scores, then remaining actions (including cartridge backup), preserving the selected entry and native drive order.

`romenu_highscores_view.awk` reads bounded decimal byte streams from `od` and emits paged `V` records. `romenu_score_view_menu.c` displays these records without writing saves. View requests use the same launcher boundary as backup requests; resume mode 3 reopens the game list. High Score Cart decoding uses packed initials and known per-game numeric encodings; 7800basic EEPROM score records use BCD. Unsupported layouts remain explicit. See [score format configuration](docs/high-score-formats.md) for mappings and format references.

Backup previews use the `preview` backend action with a bounded `backup-NNNNNN:page` argument. The manifest and every saved file are verified before decoding only manifest-listed paths. Resume mode 4 retains the console, USB drive, and backup ID; the native preview returns to restore confirmation with Cancel selected. The decoder reads the backup file root while live-save statistics remain separate.

## Built-in icon masks

Run `python3 tools/build_inline_icons.py` with Pillow installed to regenerate
`firmware/romenu_inline_icons.h`. Original vector geometry is drawn at 512×512,
then downsampled to 128×128 alpha coverage using Lanczos filtering. The firmware
embeds run-length encoded masks for the controllers, Back, menu, filename and
stars. Tinting preserves the fractional alpha values. The 7800 silhouette uses a
round directional control at upper left and two circular buttons at lower right.

A cached 128-point font supplies owned RGBA surfaces large enough to carry these
masks. Each mask/tint is decoded and uploaded once, then its texture is reused.
No drive assets or new SDL imports are needed. The native renderer already sets
`SDL_RENDER_SCALE_QUALITY=1` for smooth texture downsampling. The ARM harness
checks fractional alpha coverage, source size, caching and native Back entries.

## Consistent menu item symbols

`game_row_kind()` classifies native entries and high-score actions by semantics.
Native Back entries and high-score back/done/cancel actions share the Back mask;
Drive entries and drive selections use the USB key mask; directories within a
drive use the folder mask; SCORE/SCORES and score-view actions
use the trophy. Cartridge, backup and restore use a shared Fuji-labelled case.
High-score system choices reuse the corresponding game controller masks.
Saved high-score backup files use the backup mask; navigation keeps its Back arrow.
The row cache is indexed by icon kind and text tint. All row symbols occupy a
38×38 box centered in the 42-pixel selection row, with titles aligned at x=106.

Shared geometry in `tools/menu_icon_geometry.py` feeds both PNG/SVG panel assets
and the embedded 128×128 row masks. Regenerate both icon sets before rebuilding
the standalone payload. Firmware installation must update the bundled cartridge,
backup, trophy, score-view, score-backup and restore PNGs as well as `romenu.bin`.
A USB INI override continues to select its drive file; refresh copied example
PNGs separately when adopting the new artwork.

## Menu design rules

Use these conventions for future menu changes. Keep the native SDL interface,
smooth fonts, controller behavior and immediate game launch intact.

- Classify symbols by entry semantics. All Back and high-score return/cancel
  actions use the same arrow; USB drive entries use the USB key; DIR within a drive uses a folder; SCORE/SCORES and score-view
  actions use the handled-cup trophy. Cartridge, backup and restore share the
  rectangular Fuji-labelled cartridge, with arrows indicating backup/restore.
- Generate panel PNG/SVG artwork and inline masks from shared vector geometry.
  Use high-resolution antialiased alpha coverage, preserve transparency while
  tinting, and cache textures by icon kind and text color. Use the selected text
  color for the selected row. Center a 38×38 icon in each 42-pixel row; align
  recognized row titles at x=106.
- Game-row and high-score system-choice controllers are top-down silhouettes: one-button 2600 joystick and
  7800 gamepad with round left control and two lower-right buttons. Retain console
  artwork in other panels. Unknown game-system tags keep their text fallback.
- Vertically center text in headers, footers and menu rows, including screenshots.
  Keep the two footer lines compact with lower-edge clearance. Preserve the
  translucent header, footer and highlight and readable shading behind text.
- Show position counters only for nonempty folder/file browsers, including drive
  pickers, backup lists and saved-score files. Hide them in the root action menu,
  system/action selectors, confirmations, results and empty placeholder lists.
- Show covers quickly; defer INI and rich artwork until one second idle. Keep
  cover and Back panels at 360 pixels. A readable INI starts the 280 ms expansion
  to 720 pixels followed by a 220 ms clipped cover-out/detail-in transition.
  Fade backgrounds over 200 ms. Navigation cancels pending transitions at once.
- Reuse decoded art and rasterized text during animations. Guarantee the final
  frame is painted even if a slow frame crosses a deadline. Test cancellation,
  cache reuse and unsigned tick wraparound. Preserve scrolling display titles,
  looping descriptions, half-star ratings, and aligned subdued filename icons.
- Keep root INI overrides for larger panel artwork. When designs change, refresh
  shared vectors, embedded masks, bundled default PNGs, USB example assets and
  relevant documentation previews. Existing USB override files require a separate
  refresh. Rebuild the standalone patcher payload after changing firmware/assets.
- Preserve the Linux 4.4-compatible ELF mapping described above. Validate the
  compiled ARM hooks and real menu paths, including native `<<` Back tags and
  high-score return actions. Inspect screenshots using the actual console font.

The local, Git-excluded `AGENTS.md` points to these rules. README content remains
focused on user features and usage; build and validation details belong here.

The packaged `PANEL_BASE` must retain the native cartridge-backup builder and
action hooks. Rebuilding from the older ROM-only base removes the backup menu
entry even when the launcher and icon assets still support it. Preserve these
hooks when refreshing the saved base and verify them in packaging regressions.

## Recently played implementation

`firmware/romenu_recent.sh` stores at most ten unique UUID/relative-path pairs in
`/oem/retroarch/cores/.romenu-recent.tsv`, using a temporary file and rename. The
launcher records a game after the ROM copy succeeds. Before each native menu
session it resolves mounted UUIDs and publishes `/tmp/romenu-recent.tsv`; missing
files remain in history but do not appear in the browser. UUID-less drives use
the original mount path. History write failures do not prevent game launch.

The recent browser uses native kind-3 ROM entries and resolves each catalog index
for the native cover lookup, while preserving absolute ROM paths for INI/assets
and launch. It uses the shared navigation hooks, cover/detail timers and renderer.
The `[recent]` root INI section configures the large clock artwork.

Backend tests override `ROMENU_RECENT_HISTORY`, `ROMENU_RECENT_DRIVES`,
`ROMENU_RECENT_OUT`, `ROMENU_MEDIA` and `ROMENU_PROC_MOUNTS` with fixtures.
Run `python3 -m unittest discover -s tests -p 'test_recent*.py' -v` after rebuilding
icons and `tools/add_menu_panel.py` using the commands above.
