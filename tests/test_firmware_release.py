"""Ensure release packaging rejects broken images and changes outside OEM."""

import hashlib
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    'firmware_release', Path(__file__).resolve().parents[1] / 'tools/build_firmware_release.py')
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


def with_md5(data):
    return data[:-32] + hashlib.md5(data[:-32]).hexdigest().encode('ascii')


class FirmwareReleaseTests(unittest.TestCase):
    def test_release_tag_filename_and_install_guide_share_patch_version(self):
        version = release.patch_version()
        self.assertEqual(release.validate_tag('v' + version), version)
        filename = release.image_name(version)
        self.assertIn('_v' + version + '.img', filename)
        self.assertIn(filename, release.install_guide(version))
        self.assertIn(release.image_name('2.3.4-beta.1'), release.install_guide('2.3.4-beta.1'))
        with patch.object(release, 'patch_version', return_value='1.2.3'):
            for tag in ('v1.2.4', 'v1.2.3-beta.1', '1.2.3', '../bad'):
                with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, 'match PATCH_VERSION'):
                    release.validate_tag(tag)

    def setUp(self):
        # Keep the fixtures small; real firmware is exercised separately by the
        # release build, and must not be committed as a test fixture.
        self.original_start = release.OEM_START
        self.original_size = release.OEM_SIZE
        release.OEM_START, release.OEM_SIZE = 128, 2048
        self.addCleanup(self.restore_layout)
        self.source = bytes(4096)
        patched = bytearray(self.source)
        patched[128 + 1080:128 + 1082] = b'\x53\xef'
        self.patched = with_md5(patched)

    def restore_layout(self):
        release.OEM_START = self.original_start
        release.OEM_SIZE = self.original_size

    def test_accepts_oem_only_patch_and_package_checksums(self):
        release.verify_output(self.source, self.patched)

    def test_rejects_truncated_or_corrupt_download(self):
        with self.assertRaisesRegex(ValueError, 'size'):
            release.verify_output(self.source, self.patched[:-1])
        bad = bytearray(self.patched)
        bad[129] ^= 1
        with self.assertRaisesRegex(ValueError, 'checksum'):
            release.verify_output(self.source, bad)

    def test_rejects_changes_to_loader_or_other_partitions_even_with_valid_md5(self):
        for offset in (0, 127, 128 + 2048, len(self.source) - 37):
            with self.subTest(offset=offset):
                bad = bytearray(self.patched)
                bad[offset] ^= 1
                with self.assertRaisesRegex(ValueError, 'outside'):
                    release.verify_output(self.source, with_md5(bad))

    def test_rejects_unchanged_or_invalid_filesystem(self):
        with self.assertRaisesRegex(ValueError, 'modified ext2'):
            release.verify_output(self.patched, self.patched)
        bad = bytearray(self.patched)
        bad[128 + 1080] = 0
        with self.assertRaisesRegex(ValueError, 'modified ext2'):
            release.verify_output(self.source, with_md5(bad))

    def test_rejects_wrong_stock_input(self):
        with self.assertRaisesRegex(ValueError, 'Unsupported stock firmware'):
            release.verify_source(self.source)


if __name__ == '__main__':
    unittest.main()
