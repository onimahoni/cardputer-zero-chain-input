# M5-Chain-Tasten und Joystick am Cardputer Zero

Ein Python-Skript liest einen **Chain Joystick und zwei Chain Keys** über UART am Grove-Port aus. Daraus erzeugt es Pfeiltasten, Enter und Esc für Zero-SL und APPLaunch. Es läuft automatisch als systemd-Benutzerdienst.

**Die Module funktionieren damit nicht ohne Einrichtung:** Python-Dienst, UART und Zugriffsrechte müssen passen. Das Projekt wurde auf einem Linux-basierten Cardputer Zero getestet. Es ist kein offizieller M5Stack-Treiber und benötigt keine pip-Pakete.

## 3D-Druck

Lade [CPZ_Chain.stl](CPZ_Chain.stl) von GitHub herunter und öffne die Datei in deinem Slicer.

## Einrichtung in APPLaunch

Führe diese Befehle auf dem CPZ als normaler Benutzer aus. Der Installer lädt das arm64-Debian-Paket, registriert **Chain Input** in APPLaunch und richtet den Benutzer für den Hintergrunddienst ein.

```sh
git clone https://github.com/onimahoni/cardputer-zero-chain-input.git
cd cardputer-zero-chain-input
./install-app.sh
```

1. Öffne **Chain Input** und wähle **Grove-Port einschalten**. Die App schaltet Grove auf UART und aktiviert 5 V.
2. Wähle **Chain-Module suchen**. Die IDs entsprechen der physischen Anschlussreihenfolge ab dem CPZ.
3. Lege in den Zeilen **Enter-Taste** und **Esc-Taste** mit Links und Rechts die IDs fest. Wählst du eine bereits belegte ID, tauschen beide Tasten ihre Rollen.
4. Wähle **Speichern und installieren**. Die App speichert die Zuordnung und startet den Dienst.

Auf Linux-Images mit den unterstützten Grove-Schaltern aktiviert der Dienst UART und 5 V auch nach dem Neustart. Über `grove_auto` in der Konfiguration kannst du das automatische Einschalten abschalten. Zum Einrichten kannst du die eingebaute CPZ-Tastatur verwenden.

Für eine Offline-Installation kannst du das Paket vorher herunterladen und `./install-app.sh /pfad/zum/cpz-chain-input_1.0.0_arm64.deb` ausführen. [GitHub-Releases](https://github.com/onimahoni/cardputer-zero-chain-input/releases)

## Anschluss

Getestete Reihenfolge:

```text
CPZ → Taste 1 (Enter) → Taste 2 (Esc) → Joystick
```

Die Geräte müssen aus der UART-**Chain-Serie** stammen. Richtung der Chain Bridges und Herstellerhinweise beachten, zum Umstecken die Versorgung ausschalten. Leuchtende Tasten bestätigen nur die Stromversorgung.

Am getesteten CPZ ist GPIO14 TX und GPIO15 RX. GPIO4 auf niedrig schaltet Grove auf UART. Die App schaltet zusätzlich die Grove-5-V-Versorgung ein. Die Gerätenummern entsprechen der Reihenfolge, beginnend mit 1.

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
cat /sys/class/leds/grove_5v_out/brightness    # größer als 0: Versorgung ein
```

Die Pfade sind firmwareabhängig. Bei anderen Images die Board-Dokumentation verwenden.

## Hintergrunddienst ohne APPLaunch installieren

Auf dem CPZ als normaler Benutzer:

```sh
git clone https://github.com/onimahoni/cardputer-zero-chain-input.git
cd cardputer-zero-chain-input
./install.sh --boot
```

Starte den Installer als normaler Benutzer. Mit `--boot` startet der Dienst auch vor der Anmeldung. Für diese Einstellung kann der Installer nach deinem sudo-Passwort fragen. `./install.sh` aktiviert den Dienst für deine Benutzersitzung. `./install.sh --check` prüft Gerätepfade, Zugriffsrechte und die systemd-Sitzung, ohne etwas zu installieren. Bei einer erneuten Installation bleibt deine Konfiguration erhalten.

Der Installer verwendet standardmäßig `/dev/serial0` und den üblichen CPZ-Tastaturpfad. Fehlt der Tastatur-Link, sucht er nach einer eindeutig erkennbaren TCA8418-Tastatur. Bei abweichenden Gerätepfaden kopiere vor der Installation die mitgelieferte `chain-input.json` nach `~/.config/chain-input.json` und passe `port` und `keyboard` an.

Den Dienst prüfst du mit diesen Befehlen.

```sh
systemctl --user status chain-input.service
journalctl --user -u chain-input.service -n 50
```

„active“ allein bestätigt noch keine funktionierende Verbindung. Alle Richtungen und beide Tasten in der gewünschten App testen.

Für einen Verbindungstest stoppe den Dienst mit `systemctl --user stop chain-input.service` und führe im Projektordner `python3 chain_input.py --probe` aus. Bei der oben gezeigten Reihenfolge meldet der Test zwei Chain Keys (Typ 3, IDs 1 und 2) und einen Joystick (Typ 4, ID 3). Starte danach den Dienst erneut.

## Belegung ändern

Datei `~/.config/chain-input.json` bearbeiten:

- `enter_id`: Nummer der Enter-Taste, aktuell 1.
- `esc_id`: Nummer der Esc-Taste, aktuell 2.
- `invert_x`: Links/Rechts spiegeln, aktuell `true`.
- `invert_y`: Hoch/Runter spiegeln, aktuell `false`.
- `port`: UART-Gerätepfad, standardmäßig `/dev/serial0`.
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
rm "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/chain-input.service"
systemctl --user daemon-reload
rm -r ~/.local/lib/chain-input
```

Die Konfiguration bleibt erhalten und kann separat gelöscht werden. Linger nicht abschalten, wenn andere Benutzerdienste darauf angewiesen sind.

Technische Details, Herstellerlinks und Tests stehen in der [englischen Anleitung](README.md) und der [Protokollbeschreibung](docs/protocol.md).
