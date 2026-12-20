# Changelog

Notable user-visible changes are recorded here. USB menu versions use semantic
versioning without a `v` prefix and are separate from Atari's firmware versions.

The initial release is being prepared as **1.0.0**. It has not been published.

## [Unreleased]

### Added

- A standalone Python patcher for the supported Atari 7800+ firmware 2.0.1.7.
- USB browsing for Atari 2600 and 7800 ROM backups, folder navigation, controller
  controls, and a recently played list.
- Game covers, folder artwork, and optional game metadata and detail panels.
- Original cartridge launching and cartridge backups to USB when the backup
  option is available in the customized firmware.
- Viewing, backup, and restore of supported high-score save data.
- A Select + Reset shortcut to return from a USB game to the menu, with loading
  and return status screens.
- Optional personalized cartridge-screen messages and USB connection status.
- An installed USB menu version below the firmware version on the No Game
  Detected screen, versioned default firmware filenames, and a patcher
  `--version` command.
