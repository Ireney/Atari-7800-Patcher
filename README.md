# Atari 7800+ Patcher

Play your own Atari 2600 and 7800 ROM backups from a USB flash drive, or use your original cartridges, on an Atari 7800+.

## TL;DR — get started

You need an **Atari 7800+**, the supported **2.0.1.7 firmware image**, **Python 3 on Windows or macOS**, a **FAT32 flash drive**, and a **powered USB-C OTG adapter or suitable USB Y-cable**. Use a USB data cable when connecting the console to your computer for installation.

1. Get the firmware and tools from [Downloads](#downloads).
2. Follow [Windows installation](#windows-installation) or [Mac installation](#mac-installation) to patch and install the USB menu.
   Optional: add `--message "Your message"` to the patcher command to [personalize the cartridge screen](#personalization-and-usb-status), including accented characters.

3. Copy your own `.a26` (2600) and `.a78` (7800) ROM backups onto the FAT32 drive. Connect the drive and console power through the OTG adapter, then start the console.
4. Choose a game with **Up/Down** and press **Fire 1** to play. Hold the console’s **Select + Reset** buttons for **three seconds** to leave a USB game and return to the menu.

To play a cartridge, choose the original Atari cartridge menu instead of a ROM.

## Downloads

| Download | What to choose |
| --- | --- |
| [Windows updater and supported 2.0.1.7 firmware](https://forums.atariage.com/topic/377898-beta-7800-and-pac-man-edition-updater-builds/) | Download **Atari7800_Firmware_Updater_2.0.1.7.exe**, the standard Atari 7800+ package. Extract it to obtain `Atari_Firmware.img`. This is also the source image for patching on a Mac. |
| [Mac updater installer (.dmg)](https://github.com/lightsixer/Atari-Plus-Update-Tools-for-macOS/releases/download/2.0.1.7-r1/Atari_7800%2B_Update_Tool_2.0.1.7-r1.dmg) · [release page](https://github.com/lightsixer/Atari-Plus-Update-Tools-for-macOS/releases/tag/2.0.1.7-r1) | Community updater by lightsixer, for macOS 11 or later on Intel and Apple Silicon. Use the **7800+** version to install stock firmware; install this project's patched menu using the Mac instructions below. |
| [Atari’s firmware download and update guide](https://atari.com/blogs/newsroom/updating-atari-firmware) | Official update instructions and stock downloads. The USB patcher requires the specific 2.0.1.7 image above; other versions are rejected. |
| [Python for Windows](https://www.python.org/downloads/windows/) · [Python for macOS](https://www.python.org/downloads/macos/) | Install Python 3 before running the patcher. |
| [7-Zip for Windows](https://www.7-zip.org/) · [Homebrew for Mac](https://brew.sh/) | Extract the Windows firmware package without running its installer. On Mac, install `sevenzip` through Homebrew. |

The patcher checks the source image's size and checksum. Do not bypass that check: the firmware bundled inside the Mac updater is a different package and is not accepted as patcher input.

## Windows installation

1. Extract the standard 2.0.1.7 Windows updater with 7-Zip and copy `patch_atari_usb_menu.py` into the extracted folder.
2. Open a terminal in that folder and run:

   ```sh
   py -3 patch_atari_usb_menu.py Atari_Firmware.img patched.img
   ```

   Substitute the extracted firmware filename if it differs.

3. Back up the original image outside the updater folder. Rename `patched.img` to the filename the updater expects, normally `Atari_Firmware.img`.
4. Run the extracted Atari 7800+ updater and follow its connection, driver, and power-cycle prompts. Keep the console connected until the updater reports success.

## Mac installation

The Python patcher runs natively on macOS. The Windows `.exe` is used only to extract the supported firmware image; you do not need Windows or Wine.

Follow [Install the USB menu on macOS](docs/install-macos.md) for extraction, patching, and installation with Rockchip's command-line tool. The Mac graphical updater linked above installs stock firmware. Version **2.0.1.7-r1** requires the publisher's digital signature on the OEM partition, which this project changes. Pointing its configuration at `patched.img` or replacing its bundled image does not make it accept the patched firmware. Use the command-line installation guide for the USB menu; Python alone is sufficient to create the patched image.

## Features

- **[USB game browser](#usb-game-browser):** browse Atari 2600 and 7800 ROMs in folders up to five levels deep.
- **[Original cartridges](#original-cartridges):** launch inserted cartridges through Atari’s original menu.
- **[Personalization and USB status](#personalization-and-usb-status):** see a personalized message and USB connection status on the original cartridge screen in customized firmware.
- **[Cartridge backup](#cartridge-backup):** save an inserted cartridge to USB when the backup option is available in your firmware.
- **[Controller navigation](#controllers-and-menu-controls):** use original joysticks, original paddles, or the CX78+ controller.
- **[Return shortcut](#return-to-the-menu):** leave a USB game with Select + Reset.
- **[Box art](#box-art):** display your own JPG or PNG artwork beside your games.
- **[Folder icons](#folder-icons):** show a matching-name image for each game folder.
- **[Menu details and icons](#menu-details-and-icons):** see drive names, game counts, action hints, and configurable menu icons.
- **[Transition screens](#transition-screens):** see a status message while a game, cartridge, or menu loads.

## Feature details

### USB game browser

With a flash drive containing supported ROMs connected, the console opens the USB game menu. Browse folders and choose a game to launch it through the console’s built-in RetroArch emulator cores.

**Main menu**

![Main menu showing the cartridge options and Lexar with 870 games, a USB icon, and a browsing hint](docs/images/main-menu-preview.png)

This menu shows an example drive named “Lexar” and includes the customized firmware’s cartridge-backup option. The menu reads your drive’s volume label automatically, showing a name such as **Lexar (870 games)** instead of `usb0 (870)`. Unlabelled drives appear as **USB drive**. The count changes with the games found on your drive.

The menu searches folders up to **five levels deep** and accepts these file types:

| File extension | Console |
| --- | --- |
| `.a26` | Atari 2600 |
| `.a78` | Atari 7800 |
| `.bin` | Launched as Atari 2600 |

Use `.a78` for Atari 7800 games. You can organize games into folders, for example:

```text
Atari 2600/
  berzerk.a26
Atari 7800/
  game.a78
```

Keep the drive formatted as FAT32 and connect it through a powered USB-C OTG adapter or suitable USB Y-cable so the console receives power while accessing the drive.

This USB menu patcher targets the **Atari 7800+ with official firmware 2.0.1.7**. Other console models and firmware versions require their corresponding patchers.

### Original cartridges

Choose the original Atari cartridge menu from the USB browser to play an inserted cartridge.

Without a flash drive containing usable games, the console falls back to Atari’s original cartridge menu. An inserted cartridge plays through that menu; without a cartridge, Atari’s “no game detected” screen appears.

### Personalization and USB status

Add **`--message "Your message"`** when running the patcher to show a personalized message above the firmware version and console model on the original cartridge screen.

**Windows:**

```sh
py -3 patch_atari_usb_menu.py Atari_Firmware.img patched.img --message "Welcome to my Atari"
```

**Mac:**

```sh
python3 patch_atari_usb_menu.py Atari7800_Firmware_Updater/Atari_Firmware.img patched.img --message "Welcome to my Atari"
```

Then install the resulting `patched.img` using the installation instructions for your platform. Keep quotation marks around messages containing spaces. Accented Latin text such as `José`, `Łukasz`, and `Bereźniak` is supported; the patcher adds missing supported accents using the console font's own letter shapes. Messages are normalized to Unicode NFC and must fit within **63 UTF-8 bytes**. Unsupported characters, including emoji, produce an error instead of a missing-glyph symbol.

The message is stored in the firmware, so changing it requires creating and installing another image from the supported original firmware. Omit `--message` to leave out the personalized message. **USB connection status is always included**, whether or not you specify a message. `atari-menu.ini` controls menu icons and does not change the personalized message.

When no cartridge is inserted, the screen shows **No Game Detected** and the current USB status:

| Status | Meaning |
| --- | --- |
| USB: No device | No USB device is detected. |
| USB: Device connected | A USB device is detected, but no USB drive is detected. |
| USB: Drive detected | A USB storage device is detected. This does not confirm that it is mounted or contains usable games. |

**No USB device**

![Original cartridge screen without a cartridge, showing a personalized message and USB: No device](docs/images/cartridge-menu-no-usb.png)

**USB device connected**

![Original cartridge screen without a cartridge, showing a personalized message and USB: Device connected](docs/images/cartridge-menu-usb-connected.png)

**USB drive detected**

![Original cartridge screen without a cartridge, showing a personalized message and USB: Drive detected](docs/images/cartridge-menu-usb-drive.png)

### Cartridge backup

On customized firmware with **Backup cartridge to USB**, insert your cartridge, select that menu option, and press **Fire**. Keep the cartridge inserted and the console powered on until the backup finishes. The result screen shows the saved filename or explains why the backup could not be completed.

Backups are saved in **ROM Backups** at the root of the USB drive. The folder is created automatically when needed. It also receives `ROM Backups.png`, using the backup icon, unless matching folder artwork already exists. Existing ROM files and custom artwork are preserved.

**Reading the cartridge**

Keep the cartridge inserted and leave the console powered on while this screen is displayed.

![Cartridge backup in progress](docs/images/backup-reading.png)

**Backup saved**

The result shows the backup filename before returning to the USB menu. Find the file in **ROM Backups**.

![Successful cartridge backup with the saved filename](docs/images/backup-saved.png)

**No cartridge detected**

Insert the cartridge firmly, then select **Backup cartridge to USB** again.

![Cartridge backup message when no cartridge is detected](docs/images/backup-no-cartridge.png)

### Controllers and menu controls

Original joysticks, original paddles, and the CX78+ controller are supported. When using paddles, press **Fire** to establish player 1.

| Control | Action |
| --- | --- |
| Up/Down | Choose an item |
| Left/Right | Move between pages |
| Fire 1 | Open a folder or start a game |
| Fire 2 | Go back |

### Return to the menu

While playing a USB game, hold the console’s **Select + Reset** buttons together for **three seconds**. The game closes and the USB menu returns, so you can choose another game without cycling the console’s power.

### Box art

Put `.jpg` or `.png` artwork in an `images` folder beside the ROM. The image and ROM must have the same base filename:

```text
Atari 2600/
  berzerk.a26
  images/
    berzerk.jpg
```

### Folder icons

Put an image **inside a folder with the same base name as that folder**. For example, the image for `Atari 7800` is `Atari 7800/Atari 7800.png`:

```text
Atari 2600/
  Atari 2600.png
  berzerk.a26
  images/
    berzerk.jpg
Atari 7800/
  Atari 7800.png
  game.a78
ROM Backups/
  ROM Backups.png
  cartridge-example.a78
```

The side panel shows this image when you select the folder. While browsing inside it, the folder image also appears for **Back**, or as a fallback for a game without box art. A game's own box art takes precedence.

PNG, JPG, and JPEG files are recognized, including uppercase extensions; PNG takes precedence. Use transparent RGBA PNGs for flat icons that take the menu's primary color. No metadata entry is needed for folder images. Restart the menu after changing artwork.

The supplied [folder icons](examples/folder-icons/) include Atari 2600 and Atari 7800 console designs and the existing backup symbol named `ROM Backups.png`.

**Atari 2600 folder**

![Atari 2600 folder selected with a flat console icon](docs/images/folder-atari-2600.png)

**Atari 7800 folder**

![Atari 7800 folder selected with a flat console icon](docs/images/folder-atari-7800.png)

**ROM Backups folder**

![ROM Backups selected with the backup icon](docs/images/folder-rom-backups.png)

### Menu details and icons

The right-hand panel explains the selected item:

| Selection | Panel contents |
| --- | --- |
| USB drive | Drive name, game count, and “Press Fire to browse” |
| Atari cartridge menu | Cartridge icon and instructions for playing the inserted cartridge |
| Backup cartridge to USB, when available | Backup icon and instructions for saving the cartridge to the drive |
| Folder inside a drive | Matching folder image, folder name, game count, and browsing hint |
| Game | Existing box art, or folder artwork and game details when box art is unavailable |

**Cartridge menu selected**

![Menu showing the cartridge icon and Press Fire to open](docs/images/menu-panel-cartridge.png)

**Cartridge backup selected**

![Menu showing the backup icon and Press Fire to back up](docs/images/menu-panel-backup.png)

The menu includes transparent default icons. To use your own, place an `atari-menu.ini` file in the **root of the USB drive**, with icon paths relative to that root:

```ini
[cartridge]
icon=menu-icons/cartridge.png

[backup]
icon=menu-icons/backup.png

[usb]
icon=menu-icons/usb.png
```

Your drive would look like this:

```text
atari-menu.ini
menu-icons/
  cartridge.png
  backup.png
  usb.png
Atari 2600/
  berzerk.a26
Atari 7800/
  game.a78
```

Copy the supplied [example metadata file](examples/atari-menu.ini) and [transparent icons](examples/menu-icons/) to get started. The flat menu icons appear in red. Use transparent RGBA PNGs for your own icons or logos: their alpha channel defines the shape, and the menu applies its primary color in place of the image’s original colors. Icons are fitted into a 200 × 200 area while preserving their proportions.

Editable SVG versions of the cartridge, backup, and USB symbols are included alongside their PNGs. The Atari console icons use the licensed PNG artwork credited below. Export custom SVG edits as transparent PNGs for the menu; the menu loads PNG files. Game box art retains its original colors.

These three sections control **top-level menu icons only**. Folder images use the matching-name convention above; game artwork still uses the `images` folder. The `backup` section applies only to firmware that includes the cartridge-backup menu item.

Omit a section to keep its default icon, or set `icon=none` to hide that icon. Missing or unreadable custom images fall back to the default. Use relative paths without `..` components. Restart the menu after changing the metadata or images.

With multiple drives, each USB-drive entry uses its own metadata. The cartridge and backup menu entries use the first mounted drive’s metadata.

### Transition screens

Short status screens appear when starting a USB game, starting a cartridge through Atari’s menu, or returning to the USB menu. No button press is needed; the next game or menu takes over automatically.

These messages identify the transition; they do not show a percentage or estimated loading time. How long they remain visible depends on the display handoff.

**Starting a USB game**

![Transition screen showing ATARI 7800+ and Loading game...](docs/images/transition-game.png)

**Starting a cartridge**

![Transition screen showing ATARI 7800+ and Loading cartridge...](docs/images/transition-cartridge.png)

**Returning to the menu**

![Transition screen showing ATARI 7800+ and Returning to menu...](docs/images/transition-menu.png)

Developer documentation is in [DEVELOPING.md](DEVELOPING.md).

## Credits

This project is a fork of [hiretsume/Atari-7800-Patcher](https://github.com/hiretsume/Atari-7800-Patcher). Thanks to hiretsume for the original firmware patcher and USB game menu.

### Icons

- [Atari 2600](https://thenounproject.com/icon/atari-2600-2012291/) by **tezar tantular**, from Noun Project, licensed under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
- [Atari 7800](https://thenounproject.com/icon/atari-7800-2012293/) by **tezar tantular**, from Noun Project, licensed under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

The console artwork is scaled proportionally and centered on 256 × 256 transparent canvases, with white RGB masks for the menu's primary-color tinting. Icon shapes are unchanged. Original sources and attribution are in [assets/noun-project](assets/noun-project/).
