# hori-fvcs-driver-linux

Nativer Linux-Treiber (HID-Kernelmodul) für das **HORI Farming Vehicle Control
System (HPC-043U)**: Lenkrad, Pedale und Bedienpanel. Ohne Steam Input.

> **Status: Planung (Meilenstein M0).** Es gibt noch keinen Treiber. Als Nächstes
> werden die Gerätedaten am echten Gerät gesammelt (Phase 1).

## Dokumente

| Datei | Inhalt |
|---|---|
| [docs/PLAN.md](docs/PLAN.md) | Masterplan: Architektur, 8 Phasen, Meilensteine, Risiken |
| [docs/RESEARCH.md](docs/RESEARCH.md) | Rechercheergebnisse mit Quellen (Hardware, USB-IDs, verwandter Truck-Treiber, Kernel-Grenzen) |
| [docs/PROTOCOL.md](docs/PROTOCOL.md) | Protokoll-Notizbuch: Hypothesen und Messergebnisse |
| [docs/LIMITS.md](docs/LIMITS.md) | Achsen-/Button-Grenzen in Kernel, evdev und Wine; Entscheidung: zwei evdev-Geräte + hidraw-Durchreichung |
| [tools/collect-device-info.sh](tools/collect-device-info.sh) | Skript, das alle Gerätedaten sammelt (nur lesend) |

## Kurzfassung des Plans

1. **Messen** (Phase 1): USB-IDs, HID-Report-Deskriptor, Belegung aller 76 Buttons
   und aller Achsen; Windows-USB-Mitschnitte des HORI Device Manager.
2. **Entscheiden** (Phase 2): reicht `hid-generic`, oder braucht es einen
   Deskriptor-Fix, einen eigenen Parser oder eine Init-Sequenz?
3. **Treiber** (Phase 3): `hid-hori-fvcs.ko` per DKMS, saubere evdev-Geräte,
   `hidraw` bleibt für Proton erhalten.
4. **Konfiguration** (Phase 4): Empfindlichkeit/Totzone über sysfs statt
   Windows-App (kein Firmware-Update unter Linux).
5. **Spiele** (Phase 5): Farming Simulator unter Proton/Wine mit
   deaktiviertem Steam Input – SDL-, evdev- und hidraw-Weg im Vergleich.
6. **Tests/CI, Pakete, Upstream** (Phasen 6–8).

## Schritt 1: Gerätedaten sammeln

Gerät anschließen, dann:

```shell
# optionale Werkzeuge für bessere Daten
#   Arch:   sudo pacman -S usbutils evtest && pip install hid-tools
#   Fedora: sudo dnf install usbutils evtest && pip install hid-tools
#   Debian: sudo apt install usbutils evtest && pip install hid-tools

sudo tools/collect-device-info.sh
# mit Aufnahme der Rohdaten (60 s lang alle Bedienelemente nacheinander betätigen):
sudo tools/collect-device-info.sh --record 60
```

Das Skript sendet nichts an das Gerät. Es erzeugt `hori-device-info-<zeit>/` und
ein `.tar.gz`. Das Archiv bitte unter `captures/` ins Repository legen.

## Verwandte Projekte

- [LinuxGamesTV/hori_control_systems](https://github.com/LinuxGamesTV/hori_control_systems) –
  Treiber für das HORI Truck Control System (gleiche Produktfamilie), wichtigste
  Referenz für Deskriptor-Fix und Konfigurationskanal.

## Lizenz

Geplant: GPL-2.0-or-later (Voraussetzung für ein Linux-Kernelmodul und für
eine spätere Aufnahme in den Mainline-Kernel).
