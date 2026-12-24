#!/usr/bin/env bash
# Run from the ImmortalWrt source root after compilation.
set -euo pipefail

scripts="$(dirname "$0")/scripts"
target=targets/ipq40xx/generic
if ! python3 "$scripts/collect_firmware.py" "bin/$target"; then
    echo "::group::Files in bin/$target"
    ls -lah "bin/$target" || true
    echo "::endgroup::"
    exit 1
fi

# The collector stages exactly one matching manifest.
bash "$scripts/check-profile.sh" manifest firmware/*.manifest
python3 "$scripts/verify-ipks.py" "bin/$target"
tar -czhf ipks.tar.gz -C bin packages "$target/packages"
cp .config firmware/config.full
# Both artifacts are downloaded to the same directory before publishing.
(cd firmware && sha256sum -- *) > release.sha256
sha256sum ipks.tar.gz >> release.sha256
mv release.sha256 firmware/
