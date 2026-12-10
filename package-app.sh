#!/bin/sh
set -eu
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$base"
binary=${1:-build/app/cpz-chain-input}
output=${2:-dist/cpz-chain-input_1.1.0_arm64.deb}
lvgl_license=${LVGL_DIR:?Set LVGL_DIR to the LVGL source directory}/LICENCE.txt
[ "$(dpkg --print-architecture)" = arm64 ] || {
    printf '%s\n' 'Build and package on arm64 Linux.' >&2
    exit 1
}
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
trap 'exit 1' HUP INT TERM
launcher="$stage/usr/share/APPLaunch"
library="$launcher/lib/chain-input"
install -d "$stage/DEBIAN" "$launcher/applications" "$launcher/bin" \
    "$launcher/share/images" "$library"
chmod 755 "$stage"
install -m 755 "$binary" "$launcher/bin/cpz-chain-input"
install -m 755 install.sh app/manage-launch "$library/"
install -m 644 chain_input.py chain-input.json chain-input.service app/manage.py "$library/"
install -m 644 app/chain-input.desktop "$launcher/applications/cpz-chain-input.desktop"
install -m 644 app/icon.png "$launcher/share/images/cpz-chain-input.png"
install -d "$stage/usr/share/doc/cpz-chain-input"
install -m 644 LICENSE "$stage/usr/share/doc/cpz-chain-input/copyright"
install -m 644 "$lvgl_license" "$stage/usr/share/doc/cpz-chain-input/lvgl-license.txt"
cat >"$stage/DEBIAN/control" <<'EOF'
Package: cpz-chain-input
Version: 1.1.0
Architecture: arm64
Maintainer: onimahoni <onimahoni@users.noreply.github.com>
Section: utils
Priority: optional
Depends: python3, systemd, libc6, libstdc++6
Description: Configure Chain keys and joystick on Cardputer Zero
 Select Grove UART, detect Chain modules and assign keys from the CPZ keyboard.
EOF
mkdir -p "$(dirname -- "$output")"
dpkg-deb --root-owner-group --build "$stage" "$output"
