#!/bin/sh
set -eu

if [ "${1-}" = --help ] || [ "$#" -gt 1 ]; then
    printf '%s\n' 'Usage: ./install-app.sh [cpz-chain-input_arm64.deb]'
    [ "$#" -le 1 ]
    exit
fi
[ "$(id -u)" -ne 0 ] || { printf '%s\n' 'Run as your normal user.' >&2; exit 1; }
[ "$(uname -s)" = Linux ] && [ "$(dpkg --print-architecture)" = arm64 ] || {
    printf '%s\n' 'Run this installer on an arm64 Linux Cardputer Zero.' >&2
    exit 1
}

temporary=$(mktemp -d)
trap 'rm -rf -- "$temporary"' EXIT
trap 'exit 1' HUP INT TERM
package=${1:-"$temporary/cpz-chain-input_arm64.deb"}
if [ "$#" -eq 0 ]; then
    chmod 755 "$temporary"
    curl --fail --location --show-error --silent \
        https://github.com/onimahoni/cardputer-zero-chain-input/releases/download/v1.1.0/cpz-chain-input_1.1.0_arm64.deb \
        --output "$package"
    chmod 644 "$package"
fi
package=$(realpath -- "$package")
sudo apt-get -o DPkg::Lock::Timeout=60 install -y "$package"

account=$(id -un)
printf '%s\n' "$account" >"$temporary/launcher-user"
sudo install -d -m 755 /etc/chain-input
sudo install -m 644 "$temporary/launcher-user" /etc/chain-input/launcher-user
if [ "$(loginctl show-user "$account" -p Linger --value)" != yes ]; then
    sudo loginctl enable-linger "$account"
fi

needs_login=no
groups=" $(id -nG) "
for device in /dev/serial0 /dev/fb_lcd /dev/fb0 /dev/input/by-path/platform-3f804000.i2c-event \
    /sys/class/leds/grove_fun/brightness /sys/class/leds/grove_5v_out/brightness; do
    [ -e "$device" ] || continue
    group=$(stat -Lc %G "$device")
    case "$group" in
        dialout|input|video|gpio)
            case "$groups" in
                *" $group "*) ;;
                *)
                    sudo usermod -aG "$group" "$account"
                    groups="$groups$group "
                    needs_login=yes ;;
            esac ;;
    esac
done
if [ "$needs_login" = yes ]; then
    printf '%s\n' 'Restart the CPZ so APPLaunch picks up the new device groups.'
else
    printf '%s\n' 'Open Chain Input in APPLaunch. Reopen the launcher if the icon is missing.'
fi
