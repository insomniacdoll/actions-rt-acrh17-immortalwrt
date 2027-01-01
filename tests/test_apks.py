"""Regression tests for the RT-ACRH17 APK feed and package checks."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.verify_apks import ARCH, SNAPSHOTS, check_entries, check_online_feeds


class FeedTests(unittest.TestCase):
    def test_public_indexes(self):
        base = f"{SNAPSHOTS}/packages/{ARCH}"
        active = [f"{SNAPSHOTS}/targets/ipq40xx/generic/packages/packages.adb"]
        active.extend(f"{base}/{feed}/packages.adb" for feed in ("base", "luci", "packages", "routing"))
        for feed in ("video", "passwall2", "passwall_packages"):
            url = f"{base}/{feed}/packages.adb"
            with self.subTest(feed=feed):
                check_online_feeds("\n".join([*active, "# " + url]))
                with self.assertRaises(ValueError):
                    check_online_feeds("\n".join([*active, url]))
        with self.assertRaises(ValueError):
            check_online_feeds("\n".join(active[1:]))


class PackageTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        self.entry = {
            "name": "luci-app-passwall2", "version": "1.0-r1", "arch": "noarch",
            "file-size": 3, "depends": ["xray-core>=0", "sing-box>=0"],
        }
        self.package = self.repo / "luci-app-passwall2-1.0-r1.apk"
        self.package.write_bytes(b"apk")

    def test_passwall_runtime_dependencies(self):
        names, files = check_entries(self.repo, [self.entry])
        self.assertEqual(names, {"luci-app-passwall2"})
        self.assertEqual(files, {self.package.name})
        for deps in (["xray-core"], ["sing-box"], ["xray-core>=0", "!sing-box"]):
            with self.subTest(deps=deps), self.assertRaises(ValueError):
                check_entries(self.repo, [dict(self.entry, depends=deps)])

    def test_library_abi_suffix(self):
        library = {"name": "libatomic1", "version": "1.0-r1", "arch": ARCH,
                   "file-size": 3, "provides": ["libatomic"]}
        self.package.rename(self.repo / "libatomic1-1.0-r1.apk")
        names, _ = check_entries(self.repo, [library])
        self.assertIn("libatomic", names)

    def test_invalid_entries_and_unindexed_files(self):
        for change in ({"file-size": 4}, {"arch": "mipsel_24kc"}, {"name": "../outside"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_entries(self.repo, [self.entry | change])
        with self.assertRaises(ValueError):
            check_entries(self.repo, [self.entry, self.entry])
        (self.repo / "unindexed.apk").write_bytes(b"extra")
        with self.assertRaises(ValueError):
            check_entries(self.repo, [self.entry])
