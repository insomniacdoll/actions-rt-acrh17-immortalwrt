#!/usr/bin/env bash
# Run in the source tree after scripts/feeds update -a.
set -euo pipefail

# Select the official PassWall2 recipe even if LuCI adds its own copy.
./scripts/feeds install -p passwall2 luci-app-passwall2

# Avoid Kconfig dependency cycles in unrelated LuCI apps. Match only real
# package names, leaving the feed installer to resolve their dependencies.
awk '/^CONFIG_PACKAGE_.+=[ym]$/ {
       sub(/^CONFIG_PACKAGE_/, ""); sub(/=[ym]$/, ""); wanted[$0] = 1
     }
     $1 == "Package:" && ($2 in wanted) { print $2; delete wanted[$2] }' \
    "$1" feeds/*.index | xargs -r ./scripts/feeds install

# Base-tree recipes (including autosamba) reference these feeds directly.
./scripts/feeds install -a -p packages
./scripts/feeds install luci-app-samba4
