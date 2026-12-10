#!/usr/bin/python3
"""APPLaunch backend for the per-user Chain Input bridge."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

from chain_input import (
    Chain, DEFAULT_PORT, GROVE_MODE, GROVE_POWER, button_bindings, enable_grove,
    keyboard_path, validate_button_bindings, validate_keyboard_keys,
)


FILES = Path(__file__).resolve().parent
CONFIG = Path.home() / '.config/chain-input.json'
SERVICE = 'chain-input.service'


def systemctl(*args, check=True):
    return subprocess.run(
        ['/usr/bin/systemctl', '--user', *args, SERVICE], check=check,
        stdout=subprocess.DEVNULL, timeout=15,
    )


def config():
    return json.loads((CONFIG if CONFIG.exists() else FILES / 'chain-input.json').read_text())


def status():
    try:
        grove = 'UART on' if GROVE_MODE.read_text().strip() == '0' and int(
            GROVE_POWER.read_text()
        ) > 0 else 'UART / 5 V off'
    except FileNotFoundError:
        grove = 'Grove controls unavailable'
    service = 'Service on' if systemctl('is-active', check=False).returncode == 0 else 'Service off'
    print(f'{grove} | {service}', flush=True)


def activate():
    for path in (GROVE_MODE, GROVE_POWER):
        if not path.is_file():
            raise RuntimeError('This Linux image does not expose the Grove controls.')
        if not os.access(path, os.W_OK):
            raise RuntimeError('GPIO access denied. Run the installer and restart the CPZ.')
    enable_grove()


def scan(current):
    serial = current.get('port', DEFAULT_PORT)
    if not stat.S_ISCHR(os.stat(serial).st_mode):
        raise RuntimeError('The UART path is not a device.')
    resume = systemctl('is-active', check=False).returncode == 0
    if resume:
        systemctl('stop')
    try:
        chain = Chain(serial)
        try:
            return chain.devices()
        finally:
            chain.close()
    finally:
        if resume:
            systemctl('start')


def save(payload):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=CONFIG.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            file.write(payload)
            file.close()
            temporary.replace(CONFIG)
        finally:
            temporary.unlink(missing_ok=True)


def apply(first_id, first_key, second_id, second_key, current):
    devices = scan(current)
    keys = [ident for ident, kind in devices if kind == 3]
    if sum(kind == 4 for _, kind in devices) != 1:
        raise RuntimeError('Connect exactly one Chain Joystick.')
    bindings = [{'id': first_id, 'key': first_key}, {'id': second_id, 'key': second_key}]
    updated = {**current, 'buttons': bindings}
    validate_button_bindings(button_bindings(updated, keys), keys)
    validate_keyboard_keys(keyboard_path(updated), [first_key, second_key])
    result = subprocess.run(
        [str(FILES / 'install.sh'), '--check'], capture_output=True, text=True, timeout=20,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'Device check failed.')
    previous = CONFIG.read_bytes() if CONFIG.exists() else None
    if all(os.access(path, os.W_OK) for path in (GROVE_MODE, GROVE_POWER)):
        updated.setdefault('grove_auto', True)
    save((json.dumps(updated, indent=2) + '\n').encode())
    try:
        result = subprocess.run(
            [str(FILES / 'install.sh')], capture_output=True, text=True, timeout=30,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or 'Installation failed.')
    except (OSError, subprocess.SubprocessError, RuntimeError):
        if previous is None:
            CONFIG.unlink(missing_ok=True)
        else:
            save(previous)
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('status', 'activate', 'scan', 'apply'))
    parser.add_argument('ids', type=int, nargs='*')
    args = parser.parse_args()
    if os.getuid() == 0:
        parser.exit(1, 'Launch the app with a configured user account.\n')
    try:
        if args.action != 'status':
            runtime = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
            with (runtime / 'chain-input-setup.lock').open('a') as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise RuntimeError('Another Chain action is already running.') from None
                if args.action == 'activate':
                    activate()
                elif args.action == 'scan':
                    current = config()
                    devices = scan(current)
                    print(' '.join(str(value) for pair in devices for value in pair))
                    keys = [ident for ident, kind in devices if kind == 3]
                    print(' '.join(str(value) for pair in button_bindings(current, keys) for value in pair))
                else:
                    if len(args.ids) != 4:
                        raise RuntimeError('Chain IDs and key codes are required.')
                    apply(*args.ids, config())
        status()
    except TimeoutError:
        parser.exit(1, 'No response. Enable Grove and check the Chain cable.\n')
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
