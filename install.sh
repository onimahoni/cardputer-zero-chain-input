#!/bin/sh
# Run on the Cardputer Zero as the user who will run the service.
set -eu

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

case "${1-}" in
    --help|-h)
        printf '%s\n' 'Usage: ./install.sh [--check | --boot]' \
            '  --check  Check hardware paths and access without installing.' \
            '  --boot   Also start the user service at boot, before login.'
        exit 0 ;;
    ''|--check|--boot) [ "$#" -le 1 ] || fail 'Usage: ./install.sh [--check | --boot]' ;;
    *) fail 'Usage: ./install.sh [--check | --boot]' ;;
esac

[ "$(id -u)" -ne 0 ] || fail 'Run as your normal user, without sudo.'
[ "$(uname -s)" = Linux ] || fail 'Run this installer on a Linux-based Cardputer Zero.'
[ -x /usr/bin/python3 ] || fail 'Install the system python3 package and rerun the installer.'
command -v systemctl >/dev/null || fail 'This installer requires systemd.'

base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
config="$HOME/.config/chain-input.json"
systemd_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
program_dir="$HOME/.local/lib/chain-input"

config_to_check=$config
if [ ! -e "$config" ]; then
    config_to_check="$base/chain-input.json"
fi
/usr/bin/python3 "$base/chain_input.py" --check --config "$config_to_check"
systemctl --user show-environment >/dev/null || fail 'No systemd user session. Log in normally on the CPZ.'
[ "${1-}" != --check ] || exit 0

if [ "${1-}" = --boot ]; then
    account=$(id -un)
    if [ "$(loginctl show-user "$account" -p Linger --value)" != yes ]; then
        sudo loginctl enable-linger "$account"
    fi
fi

install -d "$program_dir" "$systemd_dir" "$HOME/.config"
staged_file=
trap 'if [ -n "$staged_file" ]; then rm -f -- "$staged_file"; fi' EXIT
trap 'exit 1' HUP INT TERM

stage_file() {
    staged_file=$(mktemp "$2.XXXXXX")
    install -m "$3" "$1" "$staged_file"
}

if [ ! -e "$config" ]; then
    stage_file "$base/chain-input.json" "$config" 600
    # Publish a complete config without replacing one created by another install.
    if ! ln -T -- "$staged_file" "$config" 2>/dev/null && [ ! -f "$config" ]; then
        fail "Could not create $config."
    fi
    rm -- "$staged_file"
fi
stage_file "$base/chain_input.py" "$program_dir/chain_input.py" 755
mv -fT -- "$staged_file" "$program_dir/chain_input.py"
stage_file "$base/chain-input.service" "$systemd_dir/chain-input.service" 644
mv -fT -- "$staged_file" "$systemd_dir/chain-input.service"
staged_file=

systemctl --user daemon-reload
systemctl --user enable chain-input.service
systemctl --user restart chain-input.service
printf '%s\n' 'Chain Input installed. Test each direction and button in your launcher.' \
    'Service logs: journalctl --user -u chain-input.service -n 30'
