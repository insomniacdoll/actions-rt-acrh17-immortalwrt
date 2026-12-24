# ImmortalWrt for ASUS RT-ACRH17

GitHub Actions builds [ImmortalWrt master](https://github.com/immortalwrt/immortalwrt) every Monday at 00:00 UTC (08:00 in Shanghai). The RT-ACRH17 uses the `asus_rt-ac42u` device profile on `ipq40xx/generic`. The default LAN address is `192.168.88.1`.

## Build outputs

Each successful build produces separate firmware and IPK artifacts. The workflow keeps the three latest GitHub Releases. **Use firmware and IPKs from the same release.**

| File | Purpose |
| --- | --- |
| `*-asus_rt-ac42u-squashfs-sysupgrade.bin` | Upgrade a compatible OpenWrt installation. The filesystem label may vary. |
| `ipks.tar.gz` | Signed opkg repositories with apps, dependencies and kernel modules. |
| `config.full` | Resolved build settings. |
| `*.manifest` | Packages included in the firmware. |
| `release.sha256` | Download all release assets and run `sha256sum -c release.sha256` to verify them. |

## Copy and customize

1. Fork the repository or copy all files, including `.config` and `.github/`. Enable GitHub Actions.
2. Edit [`.config`](.config). Use `=y` for built-in packages and `=m` for separate IPKs. Keep images below 32 MiB and review the [package checks](scripts/check-profile.sh).
3. Adjust the [package feeds](feeds.conf.default), [LAN address](diy-part2.sh) or [build schedule](.github/workflows/build-openwrt.yml).
4. Commit your changes to the default branch. Select **Actions → Build ImmortalWrt for RT-ACRH17 → Run workflow**.

## Main packages

- **Administration** — LuCI with Simplified Chinese translations, Argon, File Manager, CPU frequency control, system statistics and Wake-on-LAN.
- **Networking** — firewall4, nftables, dnsmasq-full, UPnP, nlbwmon and QoSify with CAKE.
- **Optional IPKs** — PassWall2, Xray, sing-box, Hysteria, AdGuard Home, SmartDNS and ZeroTier.

Serve the extracted IPK archive over HTTP and add each directory containing `Packages.gz` as an opkg feed. Installing `luci-app-passwall2` also installs Xray and sing-box.

## Licence

The build scripts are based on [P3TERX/Actions-OpenWrt](https://github.com/P3TERX/Actions-OpenWrt) and use the [MIT Licence](LICENSE). ImmortalWrt and its packages retain their respective licences.
