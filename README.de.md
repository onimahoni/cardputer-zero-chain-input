# M5-Chain-Tasten und Joystick am Cardputer Zero

Ein Python-Skript liest einen **Chain Joystick und zwei Chain Keys** über UART am Grove-Port aus. Daraus erzeugt es Pfeiltasten, Enter und Esc für Zero-SL und APPLaunch. Es läuft automatisch als systemd-Benutzerdienst.

**Die Module funktionieren damit nicht ohne Einrichtung:** Python-Dienst, UART und Zugriffsrechte müssen passen. Das Projekt wurde auf einem Linux-basierten Cardputer Zero getestet. Es ist kein offizieller M5Stack-Treiber und benötigt keine pip-Pakete.

## Anschluss

Getestete Reihenfolge:

```text
CPZ → Taste 1 (Enter) → Taste 2 (Esc) → Joystick
```

Die Geräte müssen aus der UART-**Chain-Serie** stammen. Richtung der Chain Bridges und Herstellerhinweise beachten, zum Umstecken die Versorgung ausschalten. Leuchtende Tasten bestätigen nur die Stromversorgung.

Am getesteten CPZ: GPIO14 = TX, GPIO15 = RX, Grove-Umschaltung GPIO4 niedrig = UART; Grove-5-V-Versorgung eingeschaltet. Das Skript verändert diese Einstellungen nicht. Die Gerätenummern entsprechen der Reihenfolge, beginnend mit 1.

## Voraussetzungen auf dem CPZ

Python 3, systemd sowie Lese-/Schreibzugriff auf `/dev/serial0` und Schreibzugriff auf `/dev/input/by-path/platform-3f804000.i2c-event`.

```sh
python3 --version
ls -l /dev/serial0 /dev/input/by-path/platform-3f804000.i2c-event
id
```

Falls nötig den normalen Benutzer zu den Gruppen hinzufügen:

```sh
sudo usermod -aG dialout,input "$USER"
```

Danach ab- und wieder anmelden. Die Gruppe `input` erlaubt Zugriff auf Tastatureingaben; Gerätedateien nicht für alle beschreibbar machen.

UART-Hardware muss aktiviert sein, eine serielle Login-Konsole deaktiviert. Auf Raspberry Pi OS lässt sich das über `sudo raspi-config` einstellen. Bei Aufforderung neu starten. Grove-Modus und Stromversorgung über die Board-Einstellungen prüfen. Die getestete Firmware zeigt den Zustand hier:

```sh
cat /sys/class/leds/grove_fun/brightness       # UART: 0
cat /sys/class/leds/grove_5v_out/brightness    # Versorgung ein: 255
```

Die Pfade sind firmwareabhängig. Bei anderen Images die Board-Dokumentation verwenden.

## Herunterladen, prüfen, installieren

Auf dem CPZ als normaler Benutzer:

```sh
git clone https://github.com/onimahoni/cardputer-zero-chain-input.git
cd cardputer-zero-chain-input
python3 chain_input.py --probe
```

Falls der Dienst schon läuft, vorher `systemctl --user stop chain-input.service` ausführen. Der Probe-Befehl liest nur Geräteinformationen und erzeugt keine Tastendrücke. Erwartet werden Key/Typ 3 mit ID 1, Key/Typ 3 mit ID 2 und Joystick/Typ 4 mit ID 3.

```sh
./install.sh
sudo loginctl enable-linger "$USER"
```

Den Installer **ohne sudo** starten. Eine vorhandene Konfiguration bleibt erhalten. `enable-linger` erlaubt den Start des Benutzerdienstes beim Booten ohne Anmeldung. Prüfen:

```sh
systemctl --user status chain-input.service
journalctl --user -u chain-input.service -n 50
```

„active“ allein bestätigt noch keine funktionierende Verbindung. Alle Richtungen und beide Tasten in der gewünschten App testen.

## Belegung ändern

Datei `~/.config/chain-input.json` bearbeiten:

- `enter_id`: Nummer der Enter-Taste, aktuell 1.
- `esc_id`: Nummer der Esc-Taste, aktuell 2.
- `invert_x`: Links/Rechts spiegeln, aktuell `true`.
- `invert_y`: Hoch/Runter spiegeln, aktuell `false`.
- `keyboard`: Pfad des vorhandenen Tastatur-Eingabegeräts.

Die Achseneinstellungen hängen von der Einbaurichtung ab. Zum Tauschen der Tasten die beiden IDs tauschen. Bei anderer Anschlussreihenfolge zuerst erneut `--probe` ausführen. Die Joystick-ID wird automatisch erkannt; sein eingebauter Drucktaster wird nicht verwendet.

Änderungen übernehmen:

```sh
systemctl --user restart chain-input.service
```

## Fehler suchen

- **Keine Antwort oder nur kurzes Zucken:** Dienst stoppen, `--probe` ausführen; Steckrichtung, Versorgung, UART-Modus und Konflikte mit anderen seriellen Programmen prüfen. Erst einen Key allein testen, dann weitere Module ergänzen.
- **Falsche Tasten:** IDs prüfen. Enter und Esc müssen auf Chain Keys zeigen.
- **Falsche Richtung:** Passende Achse über `invert_x` oder `invert_y` umkehren.
- **Keine Berechtigung:** Gruppen und Gerätedateien prüfen; nach Gruppenänderung neu anmelden.
- **Start erst nach Anmeldung:** `loginctl show-user "$USER" -p Linger` prüfen.
- **Tastendrücke im Log, aber keine Reaktion:** Tastaturpfad prüfen. Das Skript schreibt in das vorhandene evdev-Gerät; andere Kernel, Treiber oder Apps können sich anders verhalten.

## Dateien und Entfernung

Installiert werden:

```text
~/.local/lib/chain-input/chain_input.py
~/.config/chain-input.json
~/.config/systemd/user/chain-input.service
```

Entfernen:

```sh
systemctl --user disable --now chain-input.service
rm ~/.config/systemd/user/chain-input.service
systemctl --user daemon-reload
rm -r ~/.local/lib/chain-input
```

Die Konfiguration bleibt erhalten und kann separat gelöscht werden. Linger nicht abschalten, wenn andere Benutzerdienste darauf angewiesen sind.

Technische Details, Herstellerlinks und Tests stehen in der [englischen Anleitung](README.md) und der [Protokollbeschreibung](docs/protocol.md).
