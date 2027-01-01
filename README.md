# ImmortalWrt for ASUS RT-ACRH17

GitHub Actions builds [ImmortalWrt master](https://github.com/immortalwrt/immortalwrt) every Monday at 00:00 UTC (08:00 in Shanghai). The RT-ACRH17 uses the `asus_rt-ac42u` device profile on `ipq40xx/generic`. The default LAN address is `192.168.88.1`.

## Build outputs

Each successful build produces separate firmware and APK artifacts. The workflow keeps the three latest GitHub Releases. **Use the firmware and APK repositories from the same release.** Each build signs the indexes and individual packages with its own key and embeds the public key in the firmware.

| File | Purpose |
| --- | --- |
| `*-asus_rt-ac42u-squashfs-sysupgrade.bin` | Upgrade a compatible OpenWrt installation. The filesystem label may vary. |
| `apks.tar.gz` | Signed APK repositories with apps, dependencies, matching kernel modules and an index path list (`repositories.txt`). |
| `config.full` | Resolved build settings. |
| `*.manifest` | Packages included in the firmware. |
| `release.sha256` | Download all release assets and run `sha256sum -c release.sha256` to verify them. |

The final sysupgrade image, including metadata, must fit the [device limit](https://github.com/immortalwrt/immortalwrt/blob/master/target/linux/ipq40xx/image/generic.mk) of **20,439,364 bytes**. Other images must remain below 32 MiB.

## Copy and customize

1. Fork the repository or copy all files, including `.config` and `.github/`. Enable GitHub Actions.
2. Edit [`.config`](.config). Use `=y` for built-in packages and `=m` for separate APKs. Review the [profile checks](scripts/check-profile.sh) and [repository checks](scripts/verify_apks.py).
3. Adjust the [package feeds](feeds.conf.default), [LAN address](diy-part2.sh) or [build schedule](.github/workflows/build-openwrt.yml).
4. Commit your changes to the default branch. Select **Actions → Build ImmortalWrt for RT-ACRH17 → Run workflow**.

## Main packages

- **Administration** — LuCI with Simplified Chinese translations, Argon, File Manager, CPU frequency control, system statistics and Wake-on-LAN.
- **Networking** — firewall4, nftables, dnsmasq-full, UPnP, nlbwmon and QoSify with CAKE.
- **Optional APKs** — PassWall2, Xray, sing-box, Hysteria, AdGuard Home, SmartDNS and ZeroTier.

## Installing optional packages

The firmware uses `apk-openssl`. Reinstall extra packages from compatible APK repositories after migrating from opkg. All six source feeds remain available for compilation. The firmware comments out the unavailable public snapshot URLs for `video`, `passwall2` and `passwall_packages`. Their selected packages are included in the release archive.

Extract `apks.tar.gz` on a web server reachable by the router. Preserve the directory structure. On the router, set `base` to the URL of the extracted directory without a trailing slash. These commands create a dedicated repository list and install PassWall2 from this release with both Xray and sing-box.

```sh
base='https://example.org/acrh17'
wget -O /tmp/acrh17-repositories.txt "$base/repositories.txt" &&
  sed "s|^|$base/|" /tmp/acrh17-repositories.txt > /etc/apk/repositories.d/acrh17.list &&
  apk --repositories-file /etc/apk/repositories.d/acrh17.list --no-cache add luci-app-passwall2
```

After a firmware upgrade, repeat the procedure using the matching archive. The workflow checks the signatures, verifies each package against its index and simulates installing PassWall2 from the staged repositories before publishing.

## Licence

The build scripts are based on [P3TERX/Actions-OpenWrt](https://github.com/P3TERX/Actions-OpenWrt) and use the [MIT Licence](LICENSE). ImmortalWrt and its packages retain their respective licences.
