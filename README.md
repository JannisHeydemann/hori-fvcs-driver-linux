# hori-fvcs-driver-linux

Nativer Linux-Treiber (HID-Kernelmodul) für das **HORI Farming Vehicle Control
System (HPC-043U)**: Lenkrad, Pedale und Bedienpanel. Ohne Steam Input.

> **Status: Treiber v0.1.** Er korrigiert die evdev-Zuordnung beider Geräte
> (doppelte Achsen, zweiter Hat, Kupplung, Vendor-Müll, Totzone) und ist mit
> künstlichen HID-Geräten in einer VM getestet. Am echten Gerät lief er noch nicht,
> und die USB-Produkt-IDs fehlen noch.
>
> Das FVCS besteht aus zwei USB-Geräten: Lenkrad + Pedale (8 Achsen, 21 Tasten) und
> Panel (7 Achsen, ~38–40 Tasten). Details: [docs/FACTSHEET.md](docs/FACTSHEET.md).

## Dokumente

| Datei | Inhalt |
|---|---|
| [docs/FACTSHEET.md](docs/FACTSHEET.md) | Beide Geräte: alle Achsen und Tasten, Verdachtsfälle V1–V6 |
| [docs/PLAN.md](docs/PLAN.md) | Masterplan: Architektur, 8 Phasen, Meilensteine, Risiken |
| [docs/RESEARCH.md](docs/RESEARCH.md) | Rechercheergebnisse mit Quellen (Hardware, USB-IDs, verwandter Truck-Treiber, Kernel-Grenzen) |
| [docs/PROTOCOL.md](docs/PROTOCOL.md) | Protokoll-Notizbuch: Hypothesen und Messergebnisse |
| [docs/LIMITS.md](docs/LIMITS.md) | Achsen-/Button-Grenzen in Kernel, evdev und Wine; Entscheidung: zwei evdev-Geräte + hidraw-Durchreichung |
| [docs/PROTON-DIAG.md](docs/PROTON-DIAG.md) | Anleitung: Was kommt in Proton/FS an? Drei Wege im Vergleich, Logs |
| [tools/collect-device-info.sh](tools/collect-device-info.sh) | Skript, das alle Gerätedaten sammelt (nur lesend) |
| [driver/](driver/) | Kernel-Modul `hid-hori-fvcs` (Kbuild, Makefile, DKMS) |
| [tools/fvcs-bind.sh](tools/fvcs-bind.sh) | Geräte zur Laufzeit an den Treiber binden (solange die PIDs nicht fest eingebaut sind) |
| [tests/](tests/) | uhid-Test in einer VM, synthetische Deskriptoren für V1–V5 |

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
6. **Pflege und Weitergabe** (Phase 6): DKMS, Installationsanleitung, Testfixtures. Kein Einreichen in den offiziellen Kernel, dafür ist das Problem zu speziell.

## Treiber bauen und ausprobieren

```shell
sudo apt install build-essential linux-headers-$(uname -r)   # bzw. Paketnamen der Distro
make -C driver
sudo make -C driver load

lsusb | grep -i 0f0d                          # PIDs der beiden Geräte ablesen
sudo tools/fvcs-bind.sh <PID-Lenkrad> <PID-Panel>
evtest                                         # beide Geräte prüfen
```

Mit bekannten PIDs fest einbauen: `make -C driver FVCS_WHEEL_PID=0x… FVCS_PANEL_PID=0x…`.
Für Spiele unter Proton zusätzlich `udev/70-hori-fvcs.rules` nach `/etc/udev/rules.d/`
kopieren und `PROTON_ENABLE_HIDRAW=0x0f0d/0x<PID>` setzen (siehe
[docs/LIMITS.md](docs/LIMITS.md)). Steam Input für das Spiel ausschalten.

Test ohne Hardware (braucht `qemu-system-x86`, `virtme-ng`, Kernel-Image und -Header):

```shell
tests/run-vm-test.sh            # baut das Modul und prüft es per uhid in einer VM
```

## Gerätedaten sammeln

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

GPL-2.0-or-later (SPDX-Header in jeder Datei; Voraussetzung für ein Kernelmodul und für
eine spätere Aufnahme in den Mainline-Kernel).
