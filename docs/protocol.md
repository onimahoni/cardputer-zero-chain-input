# Protocol and implementation

The implementation uses Python's standard library (`termios`, `fcntl`, `select`, `struct`, `os`) on Linux. There are no third-party runtime dependencies.

## UART

115200 baud, 8 data bits, no parity, one stop bit; default `/dev/serial0`. The port is opened nonblocking and locked with `flock` to prevent a second cooperating bridge instance. Existing terminal settings are restored when the script closes normally.

Packet format:

```text
AA 55 | length (uint16 little-endian) | device ID | command | payload | checksum | 55 AA
```

`length` counts ID, command, payload and checksum: `3 + payload length`. Total packet size is `length + 6`. Checksum is the sum of ID, command and payload bytes modulo 256. The parser accepts fragmented input, searches for the header and rejects invalid checksums or tails.

| Command | Target | Purpose |
| --- | --- | --- |
| `0xFD` | 255 | Heartbeat |
| `0xFE` with payload `00` | 255 | Enumerate chain; response contains module count |
| `0xFB` | Individual ID | Type as little-endian uint16; 3 = Key, 4 = Joystick |
| `0x35` | Joystick | X/Y as two signed 8-bit values |
| `0xE1` | Key | State byte: 0 released, 1 pressed |

See the [official implementation](https://github.com/m5stack/M5Chain/tree/main/src) for protocol details and commands not implemented here.

## Keyboard output

The bridge writes native Linux `input_event` structures (`struct.pack('llHHi', ...)`) to the configured existing keyboard event device. Each EV_KEY event is followed by SYN_REPORT. Codes are Up 103, Down 108, Left 105, Right 106, Enter 28 and Escape 1. Values are 1 for press, 0 for release and 2 for repeat.

Using the existing keyboard device lets CPZ apps which open only that device receive the events. This depends on the kernel/input driver and permissions; it does not create a separate uinput keyboard.

## Timing and direction

- Polling loop sleeps 75 ms after each successful cycle; UART request duration adds to that interval.
- Heartbeat approximately once per second.
- Activation threshold: 45; release threshold: 25 (hysteresis).
- The dominant axis selects one cardinal direction; no diagonal output.
- Axis inversion is applied before direction selection.
- Where the device does not advertise EV_REP, repeats begin after 450 ms and repeat approximately every 140 ms, limited by polling frequency.
- On timeout/invalid data, held keys are released and discovery retries after two seconds.
- SIGINT/SIGTERM cause normal cleanup and key release. Forced termination cannot guarantee cleanup.

Configuration is read at process startup; restart the service after changing it. The service restarts after process failures. It intentionally does not configure UART boot settings or Grove power/multiplexing.
