# Install the prebuilt Atari 7800+ USB menu

The release firmware is already patched. You do not need Python or the patcher.
Use it only on the **Atari 7800+**, with the standard **2.0.1.7** firmware and
matching cartridge-reader update installed. Do not use it on an Atari 2600+ or
Pac-Man Edition. This is a community customization, not an official Atari release.

Download these assets from the same release:

- `Atari_Firmware_7800plus_2.0.1.7_USB_Menu_v1.1.0.img`
- `SHA256SUMS`
- `INSTALL.md`
- `build-info.json`

The filename includes the USB menu patch version (for example, `v1.1.0`),
separate from Atari firmware `2.0.1.7`. The original **No Game Detected** screen
shows the installed patch version as **USB Menu v1.1.0**.

The source-code ZIP/TAR downloads are project sources, not firmware updates.
Back up your high scores to USB before updating. Keep the official stock updater
for recovery. Keep power and USB connected until flashing reports success.

## Verify your download

On Windows, run PowerShell in the download folder:

```powershell
Get-FileHash .\Atari_Firmware_7800plus_2.0.1.7_USB_Menu_v1.1.0.img -Algorithm SHA256
```

Compare the hash with the image's entry in `SHA256SUMS`. Stop if it differs.

On Mac, with all four files in the same folder:

```sh
shasum -a 256 -c SHA256SUMS
```

Continue only when every file reports `OK`.

## Windows

1. Get **Atari7800_Firmware_Updater_2.0.1.7.exe**, the standard 7800+ package,
   from the [firmware publisher's thread](https://forums.atariage.com/topic/377898-beta-7800-and-pac-man-edition-updater-builds/).
2. Install stock 2.0.1.7 and its matching cartridge-reader update first if needed.
   Follow the official updater's connection and driver prompts.
3. Extract the updater with [7-Zip](https://www.7-zip.org/).
   Move its original `Atari_Firmware.img` outside the extracted updater folder
   and retain it for recovery.
4. Copy the downloaded USB menu image into the extracted updater folder and
   rename that copy to `Atari_Firmware.img`.
5. Run the extracted Atari 7800+ updater. Follow its connection, driver and
   power-cycle prompts. Wait for successful completion before disconnecting.

## Mac

Install stock **2.0.1.7** and the matching cartridge-reader update first if needed,
using the [community 7800+ Mac updater](https://github.com/lightsixer/Atari-Plus-Update-Tools-for-macOS/releases/tag/2.0.1.7-r1).
That graphical updater installs stock firmware; it does not accept the customized
image. Use **rkdeveloptool** for the USB menu installation below. See
[building rkdeveloptool](https://github.com/Ireney/Atari-7800-Patcher/blob/main/DEVELOPING.md#building-rkdeveloptool-on-mac)
if it is not already installed.

After verifying the download, open Terminal in its folder. Extract the loader
and patched OEM partition using macOS's built-in tools:

```sh
test "$(stat -f%z Atari_Firmware_7800plus_2.0.1.7_USB_Menu_v1.1.0.img)" = 96520664 || exit 1
tail -c +103 Atari_Firmware_7800plus_2.0.1.7_USB_Menu_v1.1.0.img | head -c 192846 > atari-loader.bin
tail -c +201141 Atari_Firmware_7800plus_2.0.1.7_USB_Menu_v1.1.0.img | head -c 33554432 > patched-oem.img
test "$(stat -f%z atari-loader.bin)" = 192846 || exit 1
test "$(stat -f%z patched-oem.img)" = 33554432 || exit 1
```

These offsets and the sector below apply only to standard 7800+ 2.0.1.7.
The partition write replaces the OEM menu, cores and customizations, including
personalized messages. It does not update the reader, bootloader, kernel or root
filesystem.

1. Close graphical updaters. Turn the console off and connect it directly to
   your Mac with a USB data cable.
2. Hold **Reset**, press **Power**, and keep holding Reset for about 3–5 seconds.
   Allow the USB accessory connection if macOS asks.
3. Run `rkdeveloptool ld`. Continue only if exactly one Rockchip device is listed.
4. Load the recovery loader into RAM:

   ```sh
   rkdeveloptool db atari-loader.bin
   ```

5. After that succeeds, write the **partition image** at the supported OEM sector:

   ```sh
   rkdeveloptool wl 124928 patched-oem.img
   ```

   Do not use the full release firmware `.img` in this command. Wait for success.
   If writing fails, leave the console in recovery mode and resolve the
   connection before retrying; do not restart with an incomplete write.

6. After the write succeeds, restart:

   ```sh
   rkdeveloptool rd
   ```

The community graphical updater can reinstall stock firmware for recovery.

## Play games

Turn the console off. Connect a **FAT32 USB drive** and console power through a
**powered USB-C OTG adapter or suitable USB Y-cable**, then start the console.
Use your own `.a26` and `.a78` ROM backups. Choose a game with Up/Down and press
Fire 1 to play; Fire 2 goes back. Hold the console's **Select + Reset** buttons for
**three seconds** to leave a USB game and return to the menu.

Choose **Play cartridge** to play an inserted cartridge. See the
[feature and usage guide](https://github.com/Ireney/Atari-7800-Patcher#features)
for covers, game metadata, recently played and score backups. Personalized
messages still require creating a custom image with the Python patcher.
