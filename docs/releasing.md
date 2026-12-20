# Firmware release automation

The public project's `Build firmware draft release` workflow downloads the
unmodified stock image from the private
[`Ireney/atari-firmware-inputs`](https://github.com/Ireney/atari-firmware-inputs)
repository, runs regressions, patches the image, verifies the result and creates
a draft release. It never publishes a release or flashes hardware.

**Release work is paused.** The GitHub release workflow is disabled, and the
source workflow has only a manual trigger. Do not enable or run it, create a
draft build, or publish a release until the user explicitly requests that
release action. Code changes, version changes and verification do not authorize
a release. The initial USB menu version is `1.0.0`; use no `v` prefix in labels,
filenames or release tags.

## Private input storage

Keep `atari-firmware-inputs` private. Its `stock-2.0.1.7` release contains
`Atari_Firmware.img` as a binary attachment, outside Git history. That input
release must be published within the private repository so a read-only token
can download it; this does not make the repository or its release public.

The expected image is 96,520,664 bytes with SHA-256:

```text
d002cd2577f6f6080dac472bf73af0225601543a4644207145f76ce08670864b
```

The public project needs a repository Actions secret named
`FIRMWARE_INPUTS_TOKEN`. Use a fine-grained personal access token selecting only
`Ireney/atari-firmware-inputs`, with **Contents: Read-only** and the automatic
Metadata read permission. Choose an expiration and replace the secret before
it expires. Do not use a broad account token or commit credentials or firmware.
The public project's default `GITHUB_TOKEN` cannot read the private repository.

Only the stock download step receives `FIRMWARE_INPUTS_TOKEN`. Draft creation
uses the public project's built-in `GITHUB_TOKEN`, with Contents write access.
The workflow has no pull-request trigger. Keep release runs on trusted source
revisions; anyone able to change and run a workflow with repository secrets can
use those secrets.

## Create a draft

`PATCH_VERSION` in `patch_atari_usb_menu.py` is the single source for the patch
version, independent of stock Atari firmware `2.0.1.7`. Update it before each
release using semantic versions: bug fixes increment the patch number; new
backwards-compatible features increment the minor number; incompatible changes
increment the major number. Prereleases such as `1.2.0-beta.1` are supported.
The on-console label, patcher `--version`, default output filename, release
filename and build information all use this value. A version bump does not
require recompiling the screen hook: the patcher fills its reserved label slot.

Only after the user requests a draft, enable the workflow and open
**Actions → Build firmware
draft release → Run workflow**. Select the trusted source branch and enter a
version matching the selected source's `PATCH_VERSION`, such as `1.0.0`.
A mismatched tag stops the workflow before tests, private downloads or release
creation. Manual runs target the exact source commit. If the
version tag does not exist, GitHub creates it when the draft is published. If
the tag already exists, it must resolve to that same commit.

Pushing a tag does not trigger a build. The workflow accepts `MAJOR.MINOR.PATCH`
without a `v` prefix and optional prerelease suffixes such as
`1.0.0-beta.1`. An existing draft or published release with that version causes
the run to stop rather than replacing its firmware. If a previous upload failed
partway through, inspect the existing draft and rerun with a new version, or
remove the incomplete draft yourself before retrying. Check which commit its
tag points to before retrying.

The draft attaches the full firmware image (for example,
`Atari_Firmware_7800plus_2.0.1.7_USB_Menu_1.0.0.img`), `INSTALL.md`, `build-info.json`,
and `SHA256SUMS`. The run summary links to the draft. Build information records
the stock image, patcher and output hashes and source commit. Firmware has no
personalized message. Only the OEM partition and package checksums may change.
Input and output firmware files are removed from the runner at the end of the
job; the stock input is never uploaded as a public artifact.

Review the release notes, attachments and source revision, then publish the
draft from GitHub's Releases page when ready. Draft downloads are visible only
to users with the necessary repository access until publication.

## Local packaging and checks

Regression dependencies are separate from the standalone patcher's requirements:

```sh
python3 -m pip install -r tools/release-test-requirements.txt
python3 -m unittest discover -s tests -v
python3 tools/build_firmware_release.py /path/to/Atari_Firmware.img \
  --output-dir dist/1.0.0 --tag 1.0.0 --commit "$(git rev-parse HEAD)"
cd dist/1.0.0
shasum -a 256 -c SHA256SUMS
```

The output directory must not already exist. This prevents stale files from
being included. The script uses the committed standalone payload directly;
it does not regenerate menu code, icons or personalization at release time.
Update those payloads with the existing builders before releasing code changes.
