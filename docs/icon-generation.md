# Menu icon format

Menu symbols are flat, single-color artwork on transparent backgrounds. The menu uses the alpha channel as a coverage mask and applies its primary color to the symbol. Shape and color are independent, so a custom icon or logo can use the same accent as the rest of the interface.

The bundled files in `examples/menu-icons/` include:

- `cartridge.svg` and `cartridge.png`: play an inserted cartridge.
- `backup.svg` and `backup.png`: save a cartridge or high-score backup to USB.
- `high_scores.svg` and `high_scores.png`: open the high-score manager.
- `high_scores_restore.svg` and `high_scores_restore.png`: restore saved scores from USB.
- `usb.svg` and `usb.png`: browse games on a USB drive.
- `recent.svg` and `recent.png`: open Recently played.
- `folder.svg` and `folder.png`: identify a folder.
- `back.svg` and `back.png`: return to the previous menu.

SVG files use `currentColor` and have a red preview color. PNG files are 256 × 256 RGBA images with white RGB values and transparent cutouts. Intermediate alpha values smooth the edges; there are no shaded or multicolored regions.

List rows use a shared 38 × 38 area, centered vertically within each row. Native
Back entries and high-score return/cancel actions share the same arrow. USB
drive entries use the USB key; folders within a drive use the folder. Saved-score
tables and score-view actions use the trophy. Recently played uses the clock.
Game rows and high-score system choices use a 2600 joystick or 7800 gamepad.
Saved high-score backup sets use the backup symbol. Text tags are fallbacks when
a row icon cannot be drawn, and unknown tags retain their text.
Cartridge, backup and restore actions share the Fuji-labelled case, with down/up
arrows distinguishing backup and restore. Small row symbols are built in; INI
paths configure the larger panel artwork.

The menu displays panel icons in a 200 × 200 area while retaining their aspect ratios. Use transparent RGBA PNGs for custom menu icons. Their original RGB colors are replaced with the primary color; alpha is preserved. The menu does not render SVG files directly, so export SVG edits as transparent PNGs.

Folder artwork in `examples/folder-icons/` includes `Atari 2600.png`, `Atari 7800.png`, and `ROM Backups.png`. The console outlines are by tezar tantular from Noun Project under CC BY 3.0; original 512 × 512 PNGs and attribution are in [assets/noun-project](../assets/noun-project/). Their alpha bounds are fitted proportionally within 208 × 208 and centered on 256 × 256 canvases. Only scale, alignment, and RGB mask color change. The backups folder reuses the existing backup symbol and its editable SVG counterpart.

`tools/menu_icon_geometry.py` holds the shared vector geometry for panel and row
icons. `tools/build_menu_icons.py` generates the original menu symbols as SVG/PNG pairs and normalizes the licensed console PNGs. It preserves the downloaded source artwork:

```sh
python3 tools/build_menu_icons.py
python3 tools/build_inline_icons.py
```

The runtime color comes from `menu_primary_color()` in `firmware/romenu_theme.h`, with a default of `#E82020`. Rebuild the embedded menu payloads after changing bundled artwork or the color provider:

```sh
python3 tools/add_menu_panel.py
```

Configure top-level and high-score submenu icon paths through `atari-menu.ini`, as described in the README. For folders, place a matching-name image inside the folder, such as `Atari 7800/Atari 7800.png`. Folder icons use the same tinting behavior; game box art keeps its own colors and takes precedence.
