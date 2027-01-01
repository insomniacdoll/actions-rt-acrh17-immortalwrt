"""Check ImmortalWrt's signed APK repositories and stage only verified files."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

APK = "staging_dir/host/bin/apk"
ARCH = "arm_cortex-a7_neon-vfpv4"
ARCH_ROOT = Path("bin/packages") / ARCH
SNAPSHOTS = "https://downloads.immortalwrt.org/snapshots"


def check_online_feeds(text):
    # These public snapshots exclude video and the two local PassWall feeds.
    expected = {f"{SNAPSHOTS}/targets/ipq40xx/generic/packages/packages.adb"}
    expected.update(f"{SNAPSHOTS}/packages/{ARCH}/{feed}/packages.adb"
                    for feed in ("base", "luci", "packages", "routing"))
    active = {line.strip() for line in text.splitlines()
              if line.strip() and not line.lstrip().startswith("#")}
    if active != expected:
        raise ValueError(f"Unexpected or missing public APK indexes: {sorted(active ^ expected)}")


def selected_modules(config, target_repo):
    # Map actual packages, excluding Kconfig choices, as in FeedPackageDir.
    selected = set(re.findall(r"^CONFIG_PACKAGE_([^=\s]+)=m$", config, re.M))
    expected = {}
    name = None
    with Path("tmp/.packageinfo").open(errors="replace") as metadata:
        for line in metadata:
            if line.startswith("Package: "):
                name = line.removeprefix("Package: ").strip()
                if name in selected:
                    expected[name] = target_repo
            elif line.startswith("Repository: ") and name in selected:
                expected[name] = ARCH_ROOT / line.removeprefix("Repository: ").strip()
    if not {"luci-app-passwall2", "xray-core", "sing-box"} <= expected.keys():
        raise ValueError("Missing PassWall2 or its core modules in the build metadata")
    return expected


def check_entries(repo, entries):
    names = set()
    files = set()
    for entry in entries:
        name = entry["name"]
        filename = f"{name}-{entry['version']}.apk"
        if Path(filename).name != filename or filename in files:
            raise ValueError(f"{repo}: invalid or duplicate entry {filename}")
        if entry["arch"] not in (ARCH, "noarch"):
            raise ValueError(f"{repo}: wrong architecture for {name}")
        if not entry["file-size"] or (repo / filename).stat().st_size != entry["file-size"]:
            raise ValueError(f"{repo / filename}: size differs from signed index")
        if name == "luci-app-passwall2":
            deps = {re.split(r"[<>=~]", dep, maxsplit=1)[0] for dep in entry.get("depends", [])}
            if not {"xray-core", "sing-box"} <= deps:
                raise ValueError("PassWall2 must depend on xray-core and sing-box")
        names.add(name)
        # ABI-suffixed libraries also provide their original package name.
        names.update(p for p in entry.get("provides", [])
                     if p.startswith("lib") and name.startswith(p))
        files.add(filename)
    if not files or files != {p.name for p in repo.glob("*.apk")}:
        raise ValueError(f"{repo}: empty index or APK file list differs from signed index")
    return names, files


def verify_feed(repo, dest, apk):
    index = repo / "packages.adb"
    subprocess.run([*apk, "verify", index], check=True)
    data = json.loads(subprocess.check_output([*apk, "adbdump", "--format", "json", index]))
    names, files = check_entries(repo, data["packages"])

    # Fetch into an empty directory to verify package identities and data against
    # the signed index. Independently require a valid signature on each APK.
    dest.mkdir(parents=True)
    subprocess.run([*apk, "--repository", index.resolve(), "fetch", "--quiet",
                    "--output", dest, "*"], check=True)
    packages = sorted(dest.iterdir())
    if files != {p.name for p in packages}:
        raise ValueError(f"{repo}: apk fetch did not verify every indexed package")
    # apk verify returns the number of failures. Keep it below the exit code limit.
    for start in range(0, len(packages), 100):
        subprocess.run([*apk, "verify", "--quiet", *packages[start:start + 100]], check=True)
    shutil.copyfile(index, dest / index.name)
    return names


def main(target):
    config = Path(".config").read_text()
    if f'CONFIG_TARGET_ARCH_PACKAGES="{ARCH}"' not in config.splitlines():
        raise ValueError("Unexpected RT-ACRH17 package architecture")
    expected = selected_modules(config, target / "packages")
    roots = list(Path("build_dir").glob("target-*/root-ipq40xx"))
    if len(roots) != 1:
        raise ValueError("Expected one ipq40xx firmware root")
    root = roots[0]
    if not os.access(root / "usr/bin/apk", os.X_OK) or (root / "bin/opkg").exists():
        raise ValueError("Expected APK without opkg in the firmware")
    check_online_feeds((root / "etc/apk/repositories.d/distfeeds.list").read_text())
    key = root / "etc/apk/keys/public-key.pem"
    if key.read_bytes() != Path("public-key.pem").read_bytes():
        raise ValueError("Firmware does not contain this build's APK public key")

    with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
        work = Path(temp)
        # Trust only the matching build key, independent of system or snapshot keys.
        keys = work / "keys"
        keys.mkdir()
        shutil.copyfile(key, keys / key.name)
        apk = [APK, "--arch", ARCH, "--no-network", "--no-cache", "--keys-dir", keys,
               "--repositories-file", "/dev/null"]
        archive = work / "archive"
        repos = {}
        indexes = []
        for repo in [target / "packages", *sorted(ARCH_ROOT.iterdir())]:
            if not repo.is_dir():
                continue
            if not (repo / "packages.adb").exists() and not any(repo.glob("*.apk")):
                continue  # Empty feeds have no index.
            dest = archive / repo.relative_to("bin")
            repos[repo] = verify_feed(repo, dest, [*apk, "--root", work])
            indexes.append(dest / "packages.adb")

        if (target / "packages") not in repos or len(repos) < 2:
            raise ValueError("Missing target or architecture APK repositories")
        missing = [f"{name} ({repo})" for name, repo in expected.items()
                   if name not in repos.get(repo, set())]
        if missing:
            raise ValueError("Missing indexed modules: " + ", ".join(sorted(missing)))

        # Resolve both runtime cores using only the staged feeds and the image.
        sources = [arg for index in indexes for arg in ("--repository", index)]
        subprocess.run([*apk, "--root", root.resolve(), *sources, "add", "--simulate",
                        "luci-app-passwall2"], check=True)
        (archive / "repositories.txt").write_text(
            "".join(f"{index.relative_to(archive)}\n" for index in indexes)
        )
        with tarfile.open(work / "apks.tar.gz", "w:gz", compresslevel=1) as output:
            for item in sorted(archive.iterdir()):
                output.add(item, arcname=item.name)
        (work / "apks.tar.gz").replace("apks.tar.gz")
    print(f"Verified {len(repos)} signed repositories and {len(expected)} module packages")


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]))
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"APK repository check failed: {error}")
