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

from chain_input import Chain, DEFAULT_PORT, GROVE_MODE, GROVE_POWER, enable_grove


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
        grove = 'UART an' if GROVE_MODE.read_text().strip() == '0' and int(
            GROVE_POWER.read_text()
        ) > 0 else 'UART / 5 V aus'
    except FileNotFoundError:
        grove = 'Grove-Steuerung fehlt'
    service = 'Dienst an' if systemctl('is-active', check=False).returncode == 0 else 'Dienst aus'
    print(f'{grove} | {service}', flush=True)


def activate():
    for path in (GROVE_MODE, GROVE_POWER):
        if not path.is_file():
            raise RuntimeError('Grove-Schalter fehlen auf diesem Linux-Image.')
        if not os.access(path, os.W_OK):
            raise RuntimeError('Kein GPIO-Zugriff. Installation und Anmeldung pruefen.')
    enable_grove()


def scan(current):
    serial = current.get('port', DEFAULT_PORT)
    if not stat.S_ISCHR(os.stat(serial).st_mode):
        raise RuntimeError('Der UART-Pfad ist kein Geraet.')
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


def apply(enter, esc, current):
    devices = scan(current)
    keys = [ident for ident, kind in devices if kind == 3]
    if enter == esc or enter not in keys or esc not in keys:
        raise RuntimeError('Enter und Esc brauchen zwei verschiedene Chain Keys.')
    if sum(kind == 4 for _, kind in devices) != 1:
        raise RuntimeError('Genau ein Chain Joystick wird benoetigt.')
    result = subprocess.run(
        [str(FILES / 'install.sh'), '--check'], capture_output=True, text=True, timeout=20,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'Geraetepruefung fehlgeschlagen.')
    previous = CONFIG.read_bytes() if CONFIG.exists() else None
    if all(os.access(path, os.W_OK) for path in (GROVE_MODE, GROVE_POWER)):
        current.setdefault('grove_auto', True)
    current.update(enter_id=enter, esc_id=esc)
    save((json.dumps(current, indent=2) + '\n').encode())
    try:
        result = subprocess.run(
            [str(FILES / 'install.sh')], capture_output=True, text=True, timeout=30,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or 'Installation fehlgeschlagen.')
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
        parser.exit(1, 'Starte die App mit einem eingerichteten Benutzerkonto.\n')
    try:
        if args.action != 'status':
            runtime = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
            with (runtime / 'chain-input-setup.lock').open('a') as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise RuntimeError('Eine andere Chain-Aktion laeuft bereits.') from None
                if args.action == 'activate':
                    activate()
                elif args.action == 'scan':
                    current = config()
                    devices = scan(current)
                    print(' '.join(str(value) for pair in devices for value in pair))
                    print(current.get('enter_id', 1), current.get('esc_id', 2))
                else:
                    if len(args.ids) != 2:
                        raise RuntimeError('Enter- und Esc-ID fehlen.')
                    apply(*args.ids, config())
        status()
    except TimeoutError:
        parser.exit(1, 'Keine Antwort. Grove einschalten und Chain-Kabel pruefen.\n')
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
