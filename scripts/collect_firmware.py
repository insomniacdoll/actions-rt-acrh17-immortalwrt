"""Stage only RT-ACRH17 images and metadata from one ImmortalWrt build."""

import json
from pathlib import Path
import re
import shutil
import sys

DEVICE = "asus_rt-ac42u"
# The device IMAGE_SIZE applies to the final sysupgrade file, including metadata.
SYSUPGRADE_MAX_BYTES = 20_439_364
UPGRADE = re.compile(rf"(?P<base>.+)-{DEVICE}(?:-[\w.+-]+)?-sysupgrade\.bin")
IMAGE_SUFFIXES = {".bin", ".itb", ".ubi", ".img", ".fit", ".uImage"}
BUILD_INFO = {"config.buildinfo", "feeds.buildinfo", "version.buildinfo"}


def single_device(config):
    devices = re.findall(r"^CONFIG_TARGET_\S+_DEVICE_\S+=y$", config, re.M)
    profile = re.search(r'^CONFIG_TARGET_PROFILE="(.+)"$', config, re.M)
    return (
        devices == [f"CONFIG_TARGET_ipq40xx_generic_DEVICE_{DEVICE}=y"]
        and not re.search(r"^CONFIG_TARGET_(MULTI_PROFILE|ALL_PROFILES)=y$", config, re.M)
        and (not profile or profile[1] == f"DEVICE_{DEVICE}")
    )


def select_files(target, config):
    files = {p.name: p for p in target.iterdir() if p.is_file() and not p.is_symlink()}
    upgrades = [match for name in files if (match := UPGRADE.fullmatch(name))]
    if len(upgrades) != 1:
        raise ValueError(f"Expected one {DEVICE} sysupgrade image, found {len(upgrades)}")

    upgrade = upgrades[0]
    base = upgrade["base"]
    prefix = f"{base}-{DEVICE}"
    images = [p for p in files.values() if p.suffix in IMAGE_SUFFIXES]
    selected = [p for p in images if p.name.startswith(prefix + "-")]

    metadata = BUILD_INFO.intersection(files)
    mixed_profiles = False
    if "profiles.json" in files:
        devices = json.loads(files["profiles.json"].read_text())["profiles"]
        if not isinstance(devices, dict) or DEVICE not in devices:
            raise ValueError(f"Missing {DEVICE} in profiles.json")
        mixed_profiles = len(devices) > 1
        # When available, use the build's device index to exclude lookalike images.
        if "images" in devices[DEVICE]:
            listed = {item["name"] for item in devices[DEVICE]["images"]}
            if upgrade[0] not in listed:
                raise ValueError(f"{upgrade[0]} missing from the {DEVICE} image list")
            selected = [p for p in selected if p.name in listed]
        if not mixed_profiles:
            metadata.add("profiles.json")

    for image in selected:
        limit = SYSUPGRADE_MAX_BYTES if image.name == upgrade[0] else 32 * 1024 * 1024 - 1
        size = image.stat().st_size
        if not 0 < size <= limit:
            raise ValueError(f"{image.name} is {size} bytes, expected 1 to {limit} bytes")

    # The manifest may be shared by a target. Never use it to mask a stale
    # device manifest, a different build prefix, or a mixed-device output.
    manifest = prefix + ".manifest"
    if manifest not in files:
        shared = base + ".manifest"
        if (
            not single_device(config) or mixed_profiles or len(images) != len(selected)
            or {n for n in files if n.endswith(".manifest")} != {shared}
        ):
            raise ValueError(f"Missing {manifest}, no unambiguous single-device manifest")
        manifest = shared
    if not files[manifest].stat().st_size:
        raise ValueError(f"Empty manifest: {manifest}")

    sbom = manifest.removesuffix(".manifest") + ".bom.cdx.json"
    if sbom in files:
        metadata.add(sbom)
    return [files[manifest], *selected, *(files[name] for name in sorted(metadata))]


if __name__ == "__main__":
    target = Path(sys.argv[1])
    try:
        artifacts = select_files(target, Path(".config").read_text())
        output = Path("firmware")
        output.mkdir()
        for artifact in artifacts:
            print(f"Collecting {artifact.name} ({artifact.stat().st_size} bytes)")
            shutil.copyfile(artifact, output / artifact.name)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"::error::Cannot collect firmware from {target}: {exc}")
