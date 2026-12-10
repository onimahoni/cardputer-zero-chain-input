# Cardputer Zero Chain Input

Use an **M5Stack Chain Joystick** as arrow keys and assign **two Chain Keys** to keys of your choice on a Linux-based **Cardputer Zero (CPZ)**.

A small Python script reads the modules through the Grove UART port and sends Linux keyboard events to the built-in keyboard's evdev device. It runs in the background as a systemd user service. Tested with Zero-SL and APPLaunch on a Cardputer Zero; this is a community project, not an official M5Stack driver.

**This does not work out of the box:** the Python service, UART setup and device permissions are required. No pip packages are needed.

[Protocol and implementation](docs/protocol.md) · [3D-print file](CPZ_Chain.stl)

## 3D-print file

Download [CPZ_Chain.stl](CPZ_Chain.stl) from GitHub and open it in your slicer.

## Set up from APPLaunch

On the CPZ, run these commands as your normal user. The installer downloads the arm64 Debian package, registers **Chain Input** in APPLaunch and sets up the account that will run its user service.

```sh
git clone https://github.com/onimahoni/cardputer-zero-chain-input.git
cd cardputer-zero-chain-input
./install-app.sh
```

1. Select **Enable Grove UART** to switch Grove to UART and turn on 5 V.
2. Select **Scan for Chain modules**.
3. Highlight **Chain Key A** or **Chain Key B**. Use Left and Right to select the physical Chain Key. Press Enter, then press the key to assign on the CPZ keyboard.
4. Select **Save and install** to save the mappings and start the bridge.

The joystick is detected automatically and sends Up, Down, Left, and Right. Each Chain Key can send one key at a time. Enter and Esc are the defaults. Existing Enter and Esc mappings are carried over when updating. IDs follow the physical order starting at the CPZ. Selecting an ID already in use swaps the two physical buttons.

The app's Grove button uses the CPZ board controls exposed by compatible Linux images. On those images the app enables Grove UART and power again when the bridge starts after reboot. Turn off `grove_auto` in the configuration if you want to manage Grove yourself. The built-in keyboard can always be used to configure the app.

The installer supports an offline package with `./install-app.sh /path/to/cpz-chain-input_1.1.0_arm64.deb`. [GitHub releases](https://github.com/onimahoni/cardputer-zero-chain-input/releases)

## Hardware and wiring

### Modules

| Quantity | M5Stack module | SKU |
| --- | --- | --- |
| 1 | [Chain Joystick](https://docs.m5stack.com/en/chain/Chain_Joystick) | U205 |
| 2 | [Chain Key](https://docs.m5stack.com/en/chain/Chain_Key) | U206 |

Use the UART modules from the M5Stack Chain series and a Cardputer Zero running Linux with Python 3 and systemd.

### Cable and connectors

- 1 × straight-through 4-pin Grove cable (HY2.0-4P) from the Cardputer Zero's Grove port to the first Chain Key's `IN` port. [M5Stack Grove Cable](https://docs.m5stack.com/en/accessory/cable/Grove_Cable)
- 2 × Chain Bridge connectors (A155) between the three modules. Each module includes one. [M5Stack Chain Bridge](https://docs.m5stack.com/en/accessory/converter/Chain_Bridge)

Tested order, starting at the CPZ:

```text
CPZ Grove → Chain Key (ID 1, Enter) → Chain Key (ID 2, Esc) → Joystick (ID 3)
```

Follow the module/Chain Bridge direction markings and manufacturer wiring instructions. LEDs lighting up only confirm power, not successful communication. Switch off power before rewiring. After changing module order, probe again and update the button IDs.

On the tested CPZ, Grove uses GPIO14/TX and GPIO15/RX. The Grove selector must be in UART mode (GPIO4 low) with Grove 5 V enabled. `/dev/serial0` mapped to `/dev/ttyS0`. Use the app to enable the port or set the mode and power through your Linux image's board settings.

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
cat /sys/class/leds/grove_5v_out/brightness    # nonzero: power enabled
```

These sysfs names are image-specific. Use the board documentation if they are absent.

## Install only the command-line bridge

```sh
git clone https://github.com/onimahoni/cardputer-zero-chain-input.git
cd cardputer-zero-chain-input
./install.sh --boot
```

Run the installer as your normal user. With `--boot`, it enables startup before login and may ask for your sudo password for that setting. Use `./install.sh` to enable the service for your user session, or `./install.sh --check` to check paths, permissions and the systemd session without installing. Rerunning the installer updates the service and preserves your configuration.

The installer uses `/dev/serial0` and the standard CPZ keyboard device by default. If the keyboard symlink is missing, it looks for a uniquely identified TCA8418 keyboard. If your Linux image uses different device paths, create `~/.config/chain-input.json` from the configuration example below before installing and set `port` and `keyboard`.

Installed files:

- `~/.local/lib/chain-input/chain_input.py`
- `~/.config/chain-input.json`
- `~/.config/systemd/user/chain-input.service` (or under `$XDG_CONFIG_HOME/systemd/user`)

## Configure

Edit `~/.config/chain-input.json`:

```json
{
  "port": "/dev/serial0",
  "keyboard": "/dev/input/by-path/platform-3f804000.i2c-event",
  "buttons": [
    {"id": 1, "key": 28},
    {"id": 2, "key": 1}
  ],
  "invert_x": true,
  "invert_y": false
}
```

IDs are positions in the chain, starting at 1. The `key` fields are Linux input key codes. This example uses Enter (28) and Esc (1). Toggle `invert_x` for left/right and `invert_y` for up/down to match the physical orientation. The joystick's own push button is currently unused.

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

To check communication, stop the service with `systemctl --user stop chain-input.service`, then run `python3 chain_input.py --probe` from the checkout. The default wiring should report two keys (type 3, IDs 1 and 2) and one joystick (type 4, ID 3). Start the service again after the probe.

## Troubleshooting

- **No response / only a brief movement:** stop the service, run `--probe`, check connection direction, Grove mode, power and serial-console conflicts. Try one Chain Key alone, then add the joystick and second Key. Do not assume lit LEDs mean data is working.
- **Invalid button IDs:** run a probe and select two distinct IDs belonging to Chain Keys.
- **Wrong directions:** toggle the appropriate inversion setting and restart.
- **Permission denied:** check group membership and actual device permissions. Log in again after changing groups.
- **UART busy:** stop the service before probing; close other serial applications.
- **Works after login only:** check `loginctl show-user "$USER" -p Linger`.
- **Keys logged but app does not react:** this implementation writes to the existing CPZ keyboard evdev device, not `/dev/uinput`. Other kernels, keyboard drivers or apps may behave differently; verify the configured keyboard path. It is not a generic USB/Bluetooth keyboard emulator.

## Remove

```sh
systemctl --user disable --now chain-input.service
rm "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/chain-input.service"
systemctl --user daemon-reload
rm -r ~/.local/lib/chain-input
```

The configuration is retained; remove `~/.config/chain-input.json` separately if desired. Do not disable lingering if other user services need it.

## Tests

```sh
python3 -m unittest -v
```

Unit tests cover protocol parsing, checksum rejection, joystick dead zone and key release behavior. They do not require connected modules and do not replace testing UART and input on hardware. The original device tests verified all four directions and both button mappings; reliability depends on wiring, the OS image and permissions.

## Build the APPLaunch package

Build on arm64 Linux with CMake, a C/C++ toolchain and LVGL 9.5 source.

```sh
cmake -S app -B build/app -DCMAKE_BUILD_TYPE=Release -DLVGL_DIR=/path/to/lvgl
cmake --build build/app -j 3
build/app/cpz-chain-input --self-test
LVGL_DIR=/path/to/lvgl ./package-app.sh
```

## References

- [M5Stack Chain Key](https://docs.m5stack.com/en/chain/Chain_Key)
- [M5Stack Chain Joystick](https://docs.m5stack.com/en/chain/Chain_Joystick)
- [Cardputer Zero](https://docs.m5stack.com/en/CardputerZero)
- [Official M5Chain Arduino/C++ library](https://github.com/m5stack/M5Chain)

This Python implementation uses the protocol documented by the official M5Chain library. It does not require that library at runtime. See [NOTICE](NOTICE) for attribution.
