#!/bin/sh
# Run on the Cardputer Zero as the user who will run the service.
set -eu
[ "$(id -u)" -ne 0 ] || { echo 'Run as your normal user, without sudo.' >&2; exit 1; }
[ "$(uname -s)" = Linux ] || { echo 'Linux is required.' >&2; exit 1; }
command -v python3 >/dev/null
command -v systemctl >/dev/null
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
[ -r /dev/serial0 ] && [ -w /dev/serial0 ] || {
    echo 'Need read/write access to /dev/serial0. See README prerequisites.' >&2; exit 1;
}
keyboard=/dev/input/by-path/platform-3f804000.i2c-event
[ -w "$keyboard" ] || { echo "Need write access to $keyboard. See README." >&2; exit 1; }
install -d "$HOME/.local/lib/chain-input" "$HOME/.config/systemd/user"
install -m 755 "$base/chain_input.py" "$HOME/.local/lib/chain-input/chain_input.py"
if [ ! -e "$HOME/.config/chain-input.json" ]; then
    install -m 600 "$base/chain-input.json" "$HOME/.config/chain-input.json"
fi
install -m 644 "$base/chain-input.service" "$HOME/.config/systemd/user/chain-input.service"
systemctl --user daemon-reload
systemctl --user enable chain-input.service
systemctl --user restart chain-input.service
printf '%s\n' 'Installed. Check: journalctl --user -u chain-input.service -n 30' \
    'For startup before login: sudo loginctl enable-linger "$USER"'
