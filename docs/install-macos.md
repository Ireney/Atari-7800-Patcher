# Install the USB menu on macOS

Use an Atari 7800+ with stock **2.0.1.7** already installed. If needed, install stock firmware first with the [community Mac updater](https://github.com/lightsixer/Atari-Plus-Update-Tools-for-macOS/releases/tag/2.0.1.7-r1), following its [7800+ instructions](https://github.com/lightsixer/Atari-Plus-Update-Tools-for-macOS#updating-the-atari-7800). Its `.dmg` installs like a normal Mac app. It supports macOS 11 or later on Intel and Apple Silicon.

The procedure below replaces the OEM partition containing the menu and emulator cores. It replaces customizations in that partition, including a personalized cartridge screen. It does not update the cartridge reader, bootloader, kernel, or root filesystem. Keep the supported stock updater package for recovery.

## Why the Mac updater cannot install the patched image

The community Mac updater **2.0.1.7-r1** checks a publisher-signed OEM partition. This project's USB menu and emulator-core changes alter that partition, so the bundled signature does not authenticate the patched payload. Its configurable firmware filename does not remove this requirement. The firmware package's MD5 checksum is a separate check; recalculating it does not create a valid digital signature.

Use the graphical updater for stock firmware and the command-line procedure below for this project's USB menu. No compilation is needed to run the Python patcher. The tool build described separately is only for obtaining the command-line flashing utility.

## Prepare the firmware

Install [Python 3](https://www.python.org/downloads/macos/) and [Homebrew](https://brew.sh/). Install the archive extractor:

```sh
brew install sevenzip
```

Download **Atari7800_Firmware_Updater_2.0.1.7.exe** from the [firmware publisher's thread](https://forums.atariage.com/topic/377898-beta-7800-and-pac-man-edition-updater-builds/). Put it and this project's `patch_atari_usb_menu.py` in a working folder. Open Terminal in that folder and run:

```sh
7zz x Atari7800_Firmware_Updater_2.0.1.7.exe -oAtari7800_Firmware_Updater
python3 patch_atari_usb_menu.py Atari7800_Firmware_Updater/Atari_Firmware.img patched.img
```

To personalize the original cartridge screen, append `--message "Welcome to my Atari"` to the Python command. Accented Latin messages are supported; see [personalization](../README.md#personalization-and-usb-status).

Use the actual extracted firmware filename if it differs. The patcher must finish successfully before continuing. The stock firmware bundled inside the Mac app is not an interchangeable input for this patcher.

Extract the loader and the stock and patched OEM partitions using the supported package layout:

```sh
python3 - <<'PY'
from pathlib import Path
import hashlib

original = Path('Atari7800_Firmware_Updater/Atari_Firmware.img').read_bytes()
patched = Path('patched.img').read_bytes()
if len(original) != 96520664 or hashlib.md5(original).hexdigest() != 'b577ee858b998e392a00b70b9eca4d79':
    raise SystemExit('Unsupported source firmware; stop here.')
if len(patched) != len(original) or hashlib.md5(patched[:-32]).hexdigest().encode() != patched[-32:]:
    raise SystemExit('Invalid patched firmware; stop here.')
start, size = 192948 + 0x2000, 32 * 1024 * 1024
for name, data in [('stock-oem.img', original[start:start+size]),
                   ('patched-oem.img', patched[start:start+size])]:
    if data[1080:1082] != b'\x53\xef':
        raise SystemExit('Unexpected OEM filesystem; stop here.')
    Path(name).write_bytes(data)
if original[102:106] != b'BOOT':
    raise SystemExit('Unexpected loader; stop here.')
Path('atari-loader.bin').write_bytes(original[102:192948])
PY
```

Keep `stock-oem.img` and the original updater package outside the working folder as recovery copies.

## Install the patched OEM partition

You need [Rockchip's rkdeveloptool](https://github.com/rockchip-linux/rkdeveloptool). See [building rkdeveloptool on Mac](../DEVELOPING.md#building-rkdeveloptool-on-mac) if it is not installed. The commands below assume its executable is on your `PATH`.

1. Close graphical firmware updaters. Turn the console off and connect it directly to your Mac using a USB data cable.
2. Hold **Reset**, press **Power**, and keep holding Reset for about 3–5 seconds. Allow the USB accessory connection if macOS asks.
3. Check that exactly one Rockchip device is listed:

   ```sh
   rkdeveloptool ld
   ```

4. Load the recovery loader into RAM:

   ```sh
   rkdeveloptool db atari-loader.bin
   ```

   The commands below use the supported stock 7800+ 2.0.1.7 layout: **OEM starts at sector 124928 (`0x1e800`)**. Use them only after installing that stock firmware, as required above; they are not a general-purpose flashing procedure for other models or layouts. Do not substitute the full `patched.img` package for the partition image below.

5. Write the patched OEM partition:

   ```sh
   rkdeveloptool wl 124928 patched-oem.img
   ```

   Wait for successful completion. Keep power and USB connected throughout the write. If it fails, leave the console in recovery mode and resolve the connection before retrying; do not restart with an incomplete write.

6. After the write succeeds, restart:

   ```sh
   rkdeveloptool rd
   ```

Turn the console off, disconnect it from the Mac, and connect your FAT32 game drive and console power through the powered OTG adapter. Follow the [README](../README.md#tldr--get-started) to browse games.

To restore this partition to stock, repeat the recovery connection and loader steps, then write `stock-oem.img` at the same OEM start sector. The graphical Mac updater can also reinstall its complete stock firmware.
