# Cardputer Zero Chain Input

Use an **M5Stack Chain Joystick and two Chain Keys** as arrow keys, Enter and Escape on a Linux-based **Cardputer Zero (CPZ)**.

A small Python script reads the modules through the Grove UART port and sends Linux keyboard events to the built-in keyboard's evdev device. It runs in the background as a systemd user service. Tested with Zero-SL and APPLaunch on a Cardputer Zero; this is a community project, not an official M5Stack driver.

**This does not work out of the box:** the Python service, UART setup and device permissions are required. No pip packages are needed.

[Deutsche Anleitung](README.de.md) · [Protocol and implementation](docs/protocol.md)

## Hardware and wiring

- Cardputer Zero running Linux, Python 3 and systemd
- One M5Stack **Chain Joystick**, two **Chain Keys**, Chain Bridge connections and the appropriate Grove cable
- These must be the UART **Chain** modules, not similarly named I²C units.

Tested order, starting at the CPZ:

```text
CPZ Grove → Chain Key (ID 1, Enter) → Chain Key (ID 2, Esc) → Joystick (ID 3)
```

Follow the module/Chain Bridge direction markings and manufacturer wiring instructions. LEDs lighting up only confirm power, not successful communication. Switch off power before rewiring. After changing module order, probe again and update the button IDs.

On the tested CPZ, Grove uses GPIO14/TX and GPIO15/RX. The Grove selector must be in UART mode (GPIO4 low) with Grove 5 V enabled. `/dev/serial0` mapped to `/dev/ttyS0`. The service does not change the GPIO multiplexer, power, boot configuration or serial-console configuration.

## Prerequisites

Run these checks **on the CPZ**, logged in as your normal user:

```sh
python3 --version
ls -l /dev/serial0 /dev/input/by-path/platform-3f804000.i2c-event
id
```

The user needs read/write access to the UART and write access to the keyboard event device. On the tested image these were provided by the `dialout` and `input` groups. If required:

```sh
sudo usermod -aG dialout,input "$USER"
```

Log out and back in after changing groups. Do not make input devices world-writable. The input group provides access to keyboard events beyond this application.

UART must be enabled and not used by a serial console or another application. On Raspberry Pi OS, use `sudo raspi-config`, enable the serial hardware and disable the serial login shell, then reboot if requested. Check the CPZ's Grove mode/power using its board settings. On the tested image the read-only checks are:

```sh
cat /sys/class/leds/grove_fun/brightness       # tested UART mode: 0
cat /sys/class/leds/grove_5v_out/brightness    # tested power enabled: 255
```

These sysfs names are image-specific. Use the board documentation if they are absent.

## Download and test the connection

```sh
git clone https://github.com/onimahoni/cardputer-zero-chain-input.git
cd cardputer-zero-chain-input
python3 chain_input.py --probe
```

Stop any existing bridge first (`systemctl --user stop chain-input.service`). Only one process can use the UART at a time. A successful probe lists three modules: Key type `3`, Key type `3`, Joystick type `4`, with IDs `1`, `2`, `3`. Probe reads status only; it does not generate keyboard events.

## Install

```sh
./install.sh
sudo loginctl enable-linger "$USER"
```

Run the installer **without sudo**. The separate linger command allows the user service to start at boot without an interactive login. The installer preserves an existing configuration and restarts the service. It checks basic device access, but an active service alone does not prove the chain is responding.

Installed files:

- `~/.local/lib/chain-input/chain_input.py`
- `~/.config/chain-input.json`
- `~/.config/systemd/user/chain-input.service`

## Configure

Edit `~/.config/chain-input.json`:

```json
{
  "keyboard": "/dev/input/by-path/platform-3f804000.i2c-event",
  "enter_id": 1,
  "esc_id": 2,
  "invert_x": true,
  "invert_y": false
}
```

IDs are positions in the chain, starting at 1. Swap `enter_id` and `esc_id` to swap buttons. Toggle `invert_x` for left/right and `invert_y` for up/down. The example reflects the tested physical orientation; yours may need different inversion settings. The joystick ID is detected automatically. The joystick's own push button is currently unused.

Apply changes:

```sh
systemctl --user restart chain-input.service
```

## Check and control

```sh
systemctl --user status chain-input.service
journalctl --user -u chain-input.service -n 50
systemctl --user stop chain-input.service
systemctl --user start chain-input.service
```

Test all four directions and both buttons in the target app. Logs show mappings and key presses. The bridge supports one cardinal direction at a time, a center dead zone and held-key repeat. Errors release held keys and trigger rediscovery.

## Troubleshooting

- **No response / only a brief movement:** stop the service, run `--probe`, check connection direction, Grove mode, power and serial-console conflicts. Try one Chain Key alone, then add the joystick and second Key. Do not assume lit LEDs mean data is working.
- **Invalid button IDs:** run a probe and set IDs belonging to Chain Keys, not the joystick.
- **Wrong directions:** toggle the appropriate inversion setting and restart.
- **Permission denied:** check group membership and actual device permissions. Log in again after changing groups.
- **UART busy:** stop the service before probing; close other serial applications.
- **Works after login only:** check `loginctl show-user "$USER" -p Linger`.
- **Keys logged but app does not react:** this implementation writes to the existing CPZ keyboard evdev device, not `/dev/uinput`. Other kernels, keyboard drivers or apps may behave differently; verify the configured keyboard path. It is not a generic USB/Bluetooth keyboard emulator.

## Remove

```sh
systemctl --user disable --now chain-input.service
rm ~/.config/systemd/user/chain-input.service
systemctl --user daemon-reload
rm -r ~/.local/lib/chain-input
```

The configuration is retained; remove `~/.config/chain-input.json` separately if desired. Do not disable lingering if other user services need it.

## Tests

```sh
python3 -m unittest -v test_chain_input.py
```

Unit tests cover protocol parsing, checksum rejection, joystick dead zone and key release behavior. They do not require connected modules and do not replace testing UART and input on hardware. The original device tests verified all four directions and both button mappings; reliability depends on wiring, the OS image and permissions.

## References

- [M5Stack Chain Key](https://docs.m5stack.com/en/chain/Chain_Key)
- [M5Stack Chain Joystick](https://docs.m5stack.com/en/chain/Chain_Joystick)
- [Cardputer Zero](https://docs.m5stack.com/en/CardputerZero)
- [Official M5Chain Arduino/C++ library](https://github.com/m5stack/M5Chain)

This Python implementation uses the protocol documented by the official M5Chain library. It does not require that library at runtime. See [NOTICE](NOTICE) for attribution.
