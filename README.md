# Atari 7800+ Patcher

Play your own Atari 2600 and 7800 ROM backups from a USB flash drive, or use your original cartridges, on an Atari 7800+.

## TL;DR — get started

You need an **Atari 7800+**, the supported **2.0.1.7 firmware image**, **Python 3 on Windows or macOS**, a **FAT32 flash drive**, and a **powered USB-C OTG adapter or suitable USB Y-cable**. Use a USB data cable when connecting the console to your computer for installation.

1. Get the firmware and tools from [Downloads](#downloads).
2. Follow [Windows installation](#windows-installation) or [Mac installation](#mac-installation) to patch and install the USB menu.
   Optional: add `--message "Your message"` to the patcher command to [personalize the cartridge screen](#personalization-and-usb-status), including accented characters.

3. Copy your own `.a26` (2600) and `.a78` (7800) ROM backups onto the FAT32 drive. Connect the drive and console power through the OTG adapter, then start the console.
4. Choose a game with **Up/Down** and press **Fire 1** to play. Hold the console’s **Select + Reset** buttons for **three seconds** to leave a USB game and return to the menu.

To play a cartridge, choose **Play cartridge** instead of a ROM.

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
- **[Recently played](#recently-played):** reopen your ten most recently launched games, with covers and INI details.
- **[Original cartridges](#original-cartridges):** launch inserted cartridges through Atari’s original menu.
- **[Personalization and USB status](#personalization-and-usb-status):** see a personalized message and USB connection status on the original cartridge screen in customized firmware.
- **[High-score backups](#high-score-backups):** back up and restore Atari 2600 SaveKey/AtariVox and Atari 7800 High Score Cart/AtariVox data on USB.
- **[Cartridge backup](#cartridge-backup):** save an inserted cartridge to USB when the backup option is available in your firmware.
- **[Controller navigation](#controllers-and-menu-controls):** use original joysticks, original paddles, or the CX78+ controller.
- **[Return shortcut](#return-to-the-menu):** leave a USB game with Select + Reset.
- **[Game details](#game-details-and-display-titles):** add display titles, descriptions, ratings, logos, screenshots, and backgrounds.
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

The symbol on the left identifies each entry. Recognized entries use built-in
icons rather than text labels:

| Symbol | Meaning |
| --- | --- |
| Clock | Recently played USB games |
| USB key | A connected USB drive |
| Folder | A folder inside a drive |
| Cartridge | Play the inserted cartridge |
| Cartridge with a direction arrow | Back up or restore data |
| Trophy | High scores or a saved game's score table |
| Joystick / gamepad | An Atari 2600 / Atari 7800 game or high-score system choice |
| Back arrow | Return, Done, or Cancel |

Text tags such as **MENU**, **DIR**, **SCORE**, **2600**, and **7800** are
fallbacks when a row icon cannot be drawn; unrecognized tags remain text.
These small icons are built in and do not depend on artwork on the USB drive.

The main menu lists **Recently played** first, then each connected **USB drive**, **Play cartridge**, **High scores**, and **Backup cartridge to USB** (when available). **Backup cartridge to USB** is a menu action even though it saves its output to a USB drive.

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

### Recently played

Choose **Recently played** (the clock icon) in the root menu to open your ten most
recently launched USB games, newest first. Launching a game again moves it to the
top. Fire starts the selected game immediately; Back returns to the root menu.

Recent games show the same covers and companion INI details as the game browser.
History survives restarts. Games on disconnected drives are hidden until their
drive returns. Filesystem UUIDs keep games linked when USB mount paths change;
drives without a UUID must return at their original mount path. Renamed or deleted
ROMs stay hidden until launched from their new location.

![Recently played selected with its clock icon](docs/images/menu-panel-recent.png)

![Recently played browser showing a saved game and its details](docs/images/recent-games.png)

If none of your recent games are available, the list shows **No recently played games**.

![Recently played with no available games](docs/images/recent-empty.png)

### Original cartridges

Choose **Play cartridge** from the main menu to play an inserted cartridge.

Without a flash drive containing usable games, the console falls back to Atari’s original cartridge menu. An inserted cartridge plays through that menu; without a cartridge, Atari’s “no game detected” screen appears.

### Patch version

The original **No Game Detected** screen displays **Firmware 2.0.1.7** followed
by **USB Menu 1.0.0** directly below it, so you can identify both the original
firmware and the installed patch. The USB menu uses semantic versions without
a `v` prefix. This patch version also appears
in release download filenames, for example
`Atari_Firmware_7800plus_2.0.1.7_USB_Menu_1.0.0.img`.

![No Game Detected screen showing USB Menu 1.0.0 separately from Atari firmware 2.0.1.7](docs/images/cartridge-menu-version.png)

When running the Python patcher, omit the output filename to use its default
versioned filename. Add `--version` instead of a firmware filename to show the
patcher's version without creating an image:

```sh
python3 patch_atari_usb_menu.py --version
```

On Windows, use `py -3` in place of `python3`.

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

### High-score backups

Choose **High scores** from the main menu, then **Atari 2600** or **Atari 7800**. Each console has **View current high scores**, **Back up high scores**, and **Restore high scores** actions, with an icon and instructions in the right-hand panel. Use the same Up/Down, Fire, and Back controls as the game browser.

![High scores selected in the main menu](docs/images/menu-panel-high-scores.png)

**Choose a console**

The side panel shows how many saved-score files are available. This is a file count, not a count of games or individual scores: a shared EEPROM file can hold records for multiple games.

![High-score console menu showing the Atari 2600 icon and saved-file count](docs/images/high-scores-systems.png)

| Console | Included save data |
| --- | --- |
| Atari 2600 | SaveKey and AtariVox EEPROM files |
| Atari 7800 | High Score Cart `.hs` files and the Atari 7800 AtariVox EEPROM file |

This manages saved data for both game systems on the **Atari 7800+**. Compatible games must already support persistent scores and have the relevant saving feature enabled. The manager does not add saving to games that lack it, enable emulator options, or copy ROMs, save states, or emulator settings.

**View current high scores**

Open **High scores → Atari 2600/7800 → View current high scores**. Move through the saved-game list with Up/Down; the selected game's scores appear in the right-hand panel. Longer lists have page controls. Back returns to the console menu. Viewing reads the console's current saves and does not change them or create a backup.

![Saved games with the selected game's high scores in the right-hand panel](docs/images/high-scores-view.png)

The viewer recognizes known Atari 7800 High Score Cart formats and 7800basic SaveKey/AtariVox score tables. Unknown game IDs remain visible. Atari 2600 SaveKey games use individual storage formats: recognized allocations identify the game, but numeric scores require a game-specific layout. Unsupported or damaged data displays an explanation instead of guessed scores. See [custom score layouts](docs/high-score-formats.md) to add a layout or game name.

**Back up high scores**

1. Exit the game normally so its saved data is written.
2. Open **High scores → Atari 2600/7800 → Back up high scores**.
3. Choose the destination USB drive. Leave the drive connected and the console powered on until the result appears.

![Atari 2600 high-score backup action](docs/images/high-scores-2600.png)

![Choosing the USB drive for high-score backup](docs/images/high-scores-drive.png)

Each operation creates a new numbered backup without overwriting earlier sets:

```text
High Score Backups/
  Atari 2600/
    backup-000001/
      manifest.tsv
      info.txt
      files/
  Atari 7800/
    backup-000001/
      manifest.tsv
      info.txt
      files/
```

Back up your scores before installing another firmware image, and keep the USB copies afterward. Keep each backup folder intact when copying it to your computer. The manifest identifies its console and format and records file sizes and SHA-256 checksums. `info.txt` records the firmware version, file count, and whether the set is a recovery copy. Numbering does not depend on the console's clock. A FAT32 drive containing only high-score backups can also open the native menu; ROM files are not required.

![Successful high-score backup result](docs/images/high-scores-saved.png)

**Restore high scores**

1. Open **High scores → Atari 2600/7800 → Restore high scores**.
2. Choose the USB drive, then a numbered backup for that console. The newest backups appear first; use **Older backups** and **Newer backups** to change pages.
3. Review the confirmation screen. **Cancel** is selected by default. Choose **View backup high scores** to browse the games and scores saved in that backup before deciding. Back returns to confirmation with Cancel selected.
4. Choose **Restore selected backup** to proceed.

![Atari 7800 high-score restore action](docs/images/high-scores-7800.png)

![Selecting an Atari 7800 backup](docs/images/high-scores-backups.png)

![Restore confirmation with Cancel selected](docs/images/high-scores-confirm.png)

**View backup high scores** verifies the selected backup and shows the same game list and score panel as the current-saves viewer. It reads the USB copy, leaving the console's current scores unchanged. Longer lists have page controls. The same supported-format and custom-layout rules apply; a damaged or incompatible backup shows an error.

![Reviewing a backup's high scores before restoring](docs/images/high-scores-preview.png)

Restore replaces the current files included in the selected backup. It does not merge scores or remove unrelated save files. Restoring a shared SaveKey/AtariVox file replaces all records in that file, potentially affecting multiple games.

The manager checks the backup before writing, creates a new recovery backup of current scores on the selected USB drive, and stages the restore internally. The result identifies the recovery backup so you can restore it if you change your mind. If no current saves exist, the recovery folder contains an explanatory note instead of restorable score files.

![Successful restore showing its recovery backup](docs/images/high-scores-restored.png)

An interrupted restore is recovered before another game can start, even without USB connected. If recovery cannot complete, the screen reports that games are blocked; retain your USB backups and resolve the storage problem before proceeding. Do not remove power or the USB drive during an operation.

If **No saved scores found** appears, play a compatible game with saving enabled, exit it, then try again. **No backups found** means the chosen drive has no listed backup for that console. Missing files, corrupt checksums, incompatible backup formats, and write failures produce an error result instead of a successful restore.

![High-score result when no saved data exists](docs/images/high-scores-empty.png)

The manager requires the native menu and the supported 2.0.1.7 firmware layout. The separate 2600+ and Pac-Man Edition patchers do not include this feature.

### Controllers and menu controls

Original joysticks, original paddles, and the CX78+ controller are supported. When using paddles, press **Fire** to establish player 1.

| Control | Action |
| --- | --- |
| Up/Down | Choose an item |
| Left/Right | Move between pages |
| Fire 1 | Open a menu or folder, activate the selected action, or start a game |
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

### Game details and display titles

Put optional game metadata and images in a companion folder beside the ROM. Use the
ROM's **full filename, including its extension, followed by `.assets`**:

```text
Atari 7800/
  Ballblazer (USA).a78
  Ballblazer (USA).a78.assets/
    metadata.ini
    screenshot.png
    cover.png
    logo.png
    background.jpg
```

The ROM and its companion folder need different names, so the `.assets` suffix is
required. These folders are hidden from the game browser and excluded from ROM
scans, even if they contain ROM files. Keep playable games outside `.assets` folders.

Create `metadata.ini` as a UTF-8 text file:

```ini
title=Ballblazer
year=1987
genre=Sports
developer=Lucasfilm Games
publisher=Atari
players=2
rating=4.2/5
description=A futuristic ball game played in split screen.
```

Every field is optional. `title` replaces the filename-derived name in the game
list; a selected title that is too wide pauses, scrolls horizontally, pauses at
the end, and repeats. Changing selection resets scrolling. ROM filenames and
launch paths stay unchanged, and list order continues to follow the original
filename order.

You can move quickly through the list without waiting for game details or artwork.
A cover preview appears quickly; rich details load after you pause on a selection
for about **one second**; moving again restarts that pause. Cached display titles remain available, while
uncached games initially show their filename-derived names. Pressing Fire starts
the selected game immediately without waiting for its details to load.

The wider right-hand panel places artwork beside key facts, with a smaller-text
description beneath and a compact filename row with a file icon at the bottom. Long descriptions
scroll upward automatically to reveal the rest, pause at the bottom, then return
to the beginning. Changing games resets the scroll. Short descriptions stay still.
Numeric ratings display as five stars, rounded to the nearest half-star. Use
`rating=4.2/5`, `rating=8.4/10`, or `rating=84%`; plain numbers use a five-point
scale. Non-numeric ratings remain text, and a blank rating is hidden.
Keep each value, including the description, on one line. Lines beginning with `#`
or `;` are comments. Metadata files should be smaller than 4 KiB; titles support
up to 299 UTF-8 bytes and descriptions up to 1,535 bytes.

The initial cover-only view uses a narrow panel with the title centered above
the cover and no filename. After a one-second pause, a readable `metadata.ini`
expands the panel smoothly to twice its width, then slides the cover out as the
rich details slide in.
The background fades in during expansion and fades out when you navigate away.
Games without an INI keep the narrow cover view. Selecting Back within a game directory uses the same narrow panel
and shows the folder with a navigation hint. A back arrow identifies Back. Game rows use top-down controller silhouettes: the classic one-button joystick
for 2600 and a two-button gamepad for 7800, with text tags for other systems. Folder
panels and other menu displays keep their existing console artwork. Icons follow the row's text color, including the
highlight color when selected. Controller, navigation, filename and rating icons
have smooth edges and are included in the firmware; no drive files are needed.

Images are optional and retain their original colors. The quick preview uses
existing game box art, then a companion `cover`, then the current folder image.
Rich details prefer a `screenshot`, falling back to that cover preview. A missing or unreadable logo uses a text title. PNG, JPG, and JPEG
extensions, including uppercase versions, are supported; PNG takes precedence.
You can add metadata now and images later. Restart the menu after changing files.

Add `background.png` or `background.jpg` to show a decorative backdrop across the
entire screen. It fills the screen without stretching, cropping the edges as
needed. The header, footer, and menu highlight are translucent, with a darker
translucent detail panel to keep text readable. Logos and screenshots stay crisp
and full color. Missing or unreadable backgrounds use the plain panel. The same
PNG/JPG/JPEG extension rules apply. A readable `metadata.ini` enables rich details
and the background after one second; games without one keep the cover-only view.

Copy the [example companion folder](examples/game-details/) to get started; no ROM
or game artwork is included.

**Quick cover preview**

Select a game to see its cover in a compact panel. The controller silhouette
follows the selected title's color, and Fire starts the game immediately.

![Game browser with a controller icon, centered title and narrow cover preview](docs/images/game-cover-preview.png)

**Expanded details after a pause**

Pause for about one second to load the companion metadata. The panel widens,
then the cover slides out as the logo, screenshot, facts and star rating
slide in. The background fades in beneath the translucent header, footer and
detail panel. Longer descriptions scroll automatically; the original filename
stays visible in its own row.

![Expanded game details with a full-screen background, logo, screenshot, star rating and filename](docs/images/game-details-artwork.png)

**Back to the parent folder**

Select Back to see the folder artwork and navigation hint in the compact panel.
The selected Back arrow uses the same highlight color as its label.

![Back selected with an arrow icon and a compact folder information panel](docs/images/game-browser-back.png)

Artwork is optional: the [metadata-only example](docs/images/game-details.png)
shows the same feature before you add covers, logos or backgrounds.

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

Position counters such as “1 of 4” appear only while browsing folders or files,
including backup and saved-score lists. Action menus, confirmations and result
screens omit them.

The right-hand panel explains the selected item:

| Selection | Panel contents |
| --- | --- |
| USB drive | Drive name, game count, and “Press Fire to browse” |
| Play cartridge | Cartridge icon and instructions for playing the inserted cartridge |
| Recently played | Clock icon and quick access to your ten most recently launched games |
| High scores | Trophy icon and instructions for managing saved scores |
| Backup cartridge to USB, when available | Backup icon and instructions for saving the cartridge to the drive |
| Folder inside a drive | Matching folder image, folder name, game count, and browsing hint |
| Game | Existing box art, or folder artwork and game details when box art is unavailable |

**Cartridge menu selected**

![Menu showing the cartridge icon and Press Fire to open](docs/images/menu-panel-cartridge.png)

**Cartridge backup selected**

![Backup cartridge to USB with the Fuji-labelled cartridge backup icon and Press Fire to back up](docs/images/menu-panel-backup.png)

**High scores selected**

The cup-shaped trophy identifies the High scores menu and score entries. It is included in the firmware and
appears by default, even without an INI override.

![High scores selected with the trophy icon and saved-score management instructions](docs/images/menu-panel-high-scores.png)

Menu rows use a consistent set of symbols: a Back arrow for return actions, a
USB key for drive entries, a folder for directories within a drive, and a trophy
for saved-score tables and score-view actions. A clock identifies Recently played. The Atari 2600 and Atari 7800 high-score
system choices use the same controller symbols as game rows. Saved high-score
backup files use the backup icon. Cartridge,
backup and restore actions share a cartridge case with a Fuji logo on its label;
direction arrows distinguish saving a backup from restoring one. Row symbols
follow the selected text color and use the same antialiased sizing.

Small row symbols are built into the firmware. The root INI controls the larger
panel illustrations, which also have bundled defaults. To use your own, place an `atari-menu.ini` file in the **root of the USB drive**, with icon paths relative to that root:

```ini
[cartridge]
icon=menu-icons/cartridge.png

[backup]
icon=menu-icons/backup.png

[usb]
icon=menu-icons/usb.png

[high_scores]
icon=menu-icons/high_scores.png

[recent]
icon=menu-icons/recent.png
```

Your drive would look like this:

```text
atari-menu.ini
menu-icons/
  cartridge.png
  backup.png
  usb.png
  high_scores.png
  recent.png
Atari 2600/
  berzerk.a26
Atari 7800/
  game.a78
```

Copy the supplied [example metadata file](examples/atari-menu.ini) and [transparent icons](examples/menu-icons/) to get started. The flat menu icons appear in red. Use transparent RGBA PNGs for your own icons or logos: their alpha channel defines the shape, and the menu applies its primary color in place of the image’s original colors. Icons are fitted into a 200 × 200 area while preserving their proportions.

Editable SVG versions of the cartridge, backup, restore, trophy, folder, Back, clock and USB symbols are included alongside their PNGs. The Atari console icons use the licensed PNG artwork credited below. Export custom SVG edits as transparent PNGs for the menu; the menu loads PNG files. Game box art retains its original colors.

The `cartridge`, `backup`, `usb`, `high_scores`, and `recent` sections control their **large top-level panel illustrations**. The trophy file is named `high_scores.png`. Folder images use the matching-name convention above; game artwork still uses the `images` folder. The `backup` section applies only to firmware that includes the cartridge-backup menu item.

To adopt the redesigned panel icons with an existing INI override, replace the
PNG files on your drive with the updated files from `examples/menu-icons/`.

Omit a section to keep its default panel illustration, or set `icon=none` to hide that illustration. Row icons remain visible. Missing or unreadable custom images fall back to the default. Use relative paths without `..` components. Restart the menu after changing the metadata or images.

The high-score manager also supports these icon sections:

```ini
[high_scores]
icon=menu-icons/high_scores.png

[high_scores_backup]
icon=menu-icons/backup.png

[high_scores_restore]
icon=menu-icons/high_scores_restore.png

[high_scores_view]
icon=menu-icons/high_scores.png

[atari2600]
icon=Atari 2600/Atari 2600.png

[atari7800]
icon=Atari 7800/Atari 7800.png
```

These configure the High scores entry, its viewing, backup, and restore screens, and console selections. They use the same transparent PNG tinting, fallback, and `icon=none` rules.

With multiple drives, each USB-drive entry uses its own metadata. The cartridge, backup, and high-score manager use the first mounted drive's metadata. Backup and restore operations let you explicitly choose their USB drive.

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
