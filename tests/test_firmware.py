"""Exercise file selection without a cross-compiler or a GitHub connection."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.collect_firmware import select_files


PREFIX = "immortalwrt-25.12.0-ipq40xx-generic"
DEVICE = PREFIX + "-asus_rt-ac42u"
UPGRADE = DEVICE + "-squashfs-sysupgrade.bin"
INITRAMFS = DEVICE + "-initramfs-uImage.itb"
MANIFEST = DEVICE + ".manifest"
SHARED = PREFIX + ".manifest"
CONFIG = 'CONFIG_TARGET_ipq40xx_generic_DEVICE_asus_rt-ac42u=y\nCONFIG_TARGET_PROFILE="DEVICE_asus_rt-ac42u"\n'


class FirmwareTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.target = Path(temp.name)
        self.add(UPGRADE, INITRAMFS, MANIFEST)

    def add(self, *names):
        for name in names:
            (self.target / name).write_text("fixture")

    def selected(self, config=CONFIG):
        return {f.name for f in select_files(self.target, config)}

    def test_prefer_named_manifest_and_exclude_unrelated_files(self):
        other = PREFIX + "-asus_rt-ac58u"
        self.add(SHARED, other + ".manifest", other + "-squashfs-sysupgrade.bin",
                 other + "-initramfs-uImage.itb", "build.log", "feeds.buildinfo")
        self.assertEqual(self.selected(), {UPGRADE, INITRAMFS, MANIFEST, "feeds.buildinfo"})

    def test_optional_filesystem_marker(self):
        (self.target / UPGRADE).unlink()
        for marker in ("", "-squashfs", "-ubifs", "-squashfs-custom"):
            with self.subTest(marker=marker):
                name = DEVICE + marker + "-sysupgrade.bin"
                self.add(name)
                self.assertIn(name, self.selected())
                (self.target / name).unlink()

    def test_single_device_shared_manifest(self):
        (self.target / MANIFEST).unlink()
        self.add(SHARED)
        self.assertEqual(self.selected(), {UPGRADE, INITRAMFS, SHARED})
        for config in ("", CONFIG + "CONFIG_TARGET_MULTI_PROFILE=y\n",
                       CONFIG + "CONFIG_TARGET_ipq40xx_generic_DEVICE_asus_rt-ac58u=y\n"):
            with self.subTest(config=config), self.assertRaises(ValueError):
                self.selected(config)
        self.add(PREFIX + "-asus_rt-ac58u-squashfs-sysupgrade.bin")
        with self.assertRaises(ValueError):
            self.selected()

    def test_mixed_profiles_cannot_use_shared_manifest(self):
        (self.target / MANIFEST).unlink()
        self.add(SHARED)
        (self.target / "profiles.json").write_text(json.dumps({
            "profiles": {"asus_rt-ac42u": {}, "asus_rt-ac58u": {}}
        }))
        with self.assertRaises(ValueError):
            self.selected()

    def test_profile_image_list_excludes_stale_files(self):
        self.add(DEVICE + "-old-initramfs.itb")
        info = self.target / "profiles.json"
        images = [{"name": UPGRADE}, {"name": INITRAMFS}]
        overview = {"profiles": {"asus_rt-ac42u": {"images": images}}}
        info.write_text(json.dumps(overview))
        self.assertEqual(self.selected(), {UPGRADE, INITRAMFS, MANIFEST, "profiles.json"})
        images.pop(0)
        info.write_text(json.dumps(overview))
        with self.assertRaises(ValueError):
            self.selected()

    def test_mixed_profiles_only_stage_matching_device(self):
        self.add(PREFIX + "-asus_rt-ac58u-squashfs-sysupgrade.bin")
        (self.target / "profiles.json").write_text(json.dumps({
            "profiles": {"asus_rt-ac42u": {}, "asus_rt-ac58u": {}}
        }))
        self.assertEqual(self.selected(), {UPGRADE, INITRAMFS, MANIFEST})

    def test_wrong_prefix_and_empty_manifest(self):
        (self.target / MANIFEST).rename(self.target / ("old-" + MANIFEST))
        with self.assertRaises(ValueError):
            self.selected()
        self.add(SHARED)
        (self.target / MANIFEST).touch()
        with self.assertRaises(ValueError):
            self.selected()

    def test_duplicate_and_similar_device(self):
        self.add(DEVICE + "-sysupgrade.bin")
        with self.assertRaises(ValueError):
            self.selected()
        (self.target / UPGRADE).unlink()
        (self.target / (DEVICE + "-sysupgrade.bin")).unlink()
        self.add(DEVICE + "v2-squashfs-sysupgrade.bin")
        with self.assertRaises(ValueError):
            self.selected()

    def test_image_size_limit(self):
        for size in (0, 32 * 1024 * 1024):
            with (self.target / INITRAMFS).open("wb") as image:
                image.truncate(size)
            with self.subTest(size=size), self.assertRaises(ValueError):
                self.selected()

    def test_sysupgrade_size_including_metadata(self):
        for size in (0, 20_439_363, 20_439_364, 20_439_365):
            with self.subTest(size=size):
                with (self.target / UPGRADE).open("wb") as image:
                    image.truncate(size)
                if 0 < size <= 20_439_364:
                    self.assertIn(UPGRADE, self.selected())
                else:
                    with self.assertRaises(ValueError):
                        self.selected()

    def test_device_limit_only_applies_to_sysupgrade(self):
        with (self.target / INITRAMFS).open("wb") as image:
            image.truncate(20_439_365)
        self.assertIn(INITRAMFS, self.selected())
