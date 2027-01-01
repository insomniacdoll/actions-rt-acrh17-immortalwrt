#!/usr/bin/env bash
set -euo pipefail

required=(
  apk-openssl openwrt-keyring
  kmod-ath10k-ct ath10k-firmware-qca4019-ct ath10k-firmware-qca9984-ct wpad-openssl
  luci-base luci-i18n-base-zh-cn luci-app-package-manager
  firewall4 nftables-json dnsmasq-full miniupnpd-nftables ipset kmod-ipt-ipset
  kmod-nft-core kmod-nft-fib kmod-nft-nat kmod-nft-fullcone kmod-nft-offload
  kmod-nft-socket kmod-nft-tproxy ip-full
  luci-app-qosify luci-i18n-qosify-zh-cn qosify tc-bpf kmod-ifb
  kmod-sched-core kmod-sched-cake kmod-sched-bpf kmod-sched-flower
)
forbidden=(
  opkg apk-mbedtls firewall miniupnpd-iptables iptables ip6tables iptables-zz-legacy ip6tables-zz-legacy
  iptables-nft ip6tables-nft xtables-legacy xtables-nft iptables-mod-tproxy kmod-ipt-offload
  luci-app-qos-legacy qos-scripts tc-tiny
  luci-app-passwall2 xray-core sing-box hysteria luci-app-adguardhome adguardhome
  luci-app-smartdns smartdns luci-app-zerotier zerotier
)

profile="$(dirname "$0")/../.config"
# Enforce the app selection in the firmware manifest as well as in Kconfig.
while IFS= read -r app; do
  required+=("$app")
done < <(sed -nE 's/^CONFIG_PACKAGE_(luci-app-[[:alnum:]-]+)=y$/\1/p' "$profile")

case "$1" in
  config)
    if grep -Eq '^CONFIG_PACKAGE_(opkg|apk-mbedtls)=[ym]$' "$2"; then
      echo "::error::Unexpected package manager alongside apk-openssl"
      exit 1
    fi
    # Kconfig can silently discard settings or turn modules into built-ins.
    while IFS= read -r setting; do
      case "$setting" in
        CONFIG_*|'# CONFIG_'*) grep -Fxq "$setting" "$2" || {
          echo "::error::defconfig did not retain $setting"
          exit 1
        } ;;
      esac
    done < "$profile"
    grep -Fxq 'CONFIG_USE_LLVM_HOST=y' "$2" || {
      echo "::error::Expected the host LLVM toolchain for QoSify"
      exit 1
    }
    forbidden+=(luci-app-passwall2_Iptables_Transparent_Proxy)
    packages=$(sed -n 's/^CONFIG_PACKAGE_\([^=]*\)=y$/\1/p' "$2")
    ;;
  manifest) packages=$(awk '{print $1}' "$2") ;;
  *) echo "Usage: $0 config|manifest FILE" >&2; exit 2 ;;
esac

failed=0
for pkg in "${required[@]}"; do
  if ! grep -Fxq "$pkg" <<< "$packages"; then
    echo "::error::Missing $pkg in $2"
    failed=1
  fi
done
for pkg in "${forbidden[@]}"; do
  if grep -Fxq "$pkg" <<< "$packages"; then
    echo "::error::Unexpected $pkg in $2"
    failed=1
  fi
done
exit "$failed"
