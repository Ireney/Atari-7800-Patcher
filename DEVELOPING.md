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

Host tests exercise pixel output, virtual pages, padded stride, unsupported pixel formats, embedded shell syntax, and repeatable payload generation. Actual visibility depends on the console handing the display back to its fbdev buffer; that timing still needs console verification.

## Documentation screenshots

Generate the README’s transition previews with:

```sh
python3 tools/render_transition_screenshots.py
```

The generator uses the embedded menu font and runs `firmware/romenu_transition.sh` against a temporary 1280 × 720 XRGB8888 framebuffer. It converts the resulting pixels directly to PNG files in `docs/images/`, using only Python’s standard library. The previews show the renderer’s output; they do not demonstrate console display timing or HDMI behavior. Regenerate them whenever the renderer’s text, font, or layout changes.

The separate main-menu reference preview can be reproduced with Pillow installed:

```sh
python3 tools/render_main_menu_preview.py --oem customized-oem.img
```

This writes `docs/images/main-menu-preview.png` with the three menu entries from the supplied reference photo. It uses the font from the supplied OEM image and draws a deterministic reconstruction of the layout. Unlike the transition previews, it does not execute the console’s actual menu renderer and is not a simulator capture. The font remains in memory and is not included as a separate repository asset.

## Local console update record

On December 14, 2026, the loading-screen update was applied to the connected console’s OEM partition. A fresh partition backup was used to retain the customized cartridge-dumping firmware. Nine changed regions totaling 65,536 bytes were written, then the full 104,857,600-byte OEM partition was read back and matched the intended image byte for byte. The console was reset after verification.

The backup, flashed image, readback, write logs, and `flash-verification.json` are stored locally under `Atari7800_Firmware_Updater/diagnostics/transition-screens/`, which is excluded from Git. This verifies the installed bytes; transition captures and visual transition timing have not yet been recorded.
