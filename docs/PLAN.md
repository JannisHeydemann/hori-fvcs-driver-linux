# Masterplan: Nativer Linux-Treiber für das HORI Farming Vehicle Control System

**Gerät:** HORI Farming Vehicle Control System (HPC-043U) – Lenkrad (900°, Federrückstellung),
3 Pedale, Bedienpanel mit Joystick und Fahrhebel, 76 Buttons.
**Ziel:** Das komplette Gerät funktioniert unter Linux **ohne Steam Input**, über einen
nativen Kernel-Treiber (HID), in nativen Linux-Programmen und in Windows-Spielen
(Farming Simulator 22/25) unter Proton/Wine.

Grundlage: [RESEARCH.md](RESEARCH.md) (Fakten mit Quellen),
[PROTOCOL.md](PROTOCOL.md) (Protokoll-Hypothesen und Notizbuch fürs Reverse Engineering) und
[LIMITS.md](LIMITS.md) (Achsen-/Button-Grenzen, Entscheidung „aufteilen + hidraw“).

---

## 0. Leitlinien

1. **Evidenz vor Code.** USB-ID, Report-Deskriptor und Button-Belegung sind
   öffentlich nicht dokumentiert. Bevor eine Zeile Treibercode entsteht, werden sie
   am echten Gerät gemessen (Phase 1). Der Umfang des Treibers hängt vom Ergebnis ab
   (Entscheidungsbaum in Phase 2).
2. **So wenig Kernel wie möglich, so viel wie nötig.** Wenn `hid-generic` plus ein
   Deskriptor-Fix reicht, wird kein eigener Report-Parser geschrieben.
3. **Kein Steam Input, keine Userspace-Emulation als Kernlösung.** Kein `xboxdrv`,
   kein `input-remapper`, kein uinput-Daemon im Pflichtpfad. Der Kernel stellt
   saubere evdev-Geräte bereit; `hidraw` bleibt erhalten, damit Proton das Gerät
   wahlweise 1:1 durchreichen kann.
4. **Gerät nie gefährden.** Keine Firmware-Updates unter Linux. Schreibende
   Config-Befehle erst, wenn sie per Mitschnitt verstanden sind; Schreibzugriffe
   bündeln (Flash-Verschleiß).
5. **Upstream-fähig von Anfang an.** Kernel-Coding-Style, `checkpatch.pl`-sauber,
   GPL-2.0, dokumentierte sysfs-ABI. Ziel: Aufnahme in den Mainline-Kernel.
6. **Zusammenarbeit statt Fork-Wildwuchs.** Mit dem Projekt
   [LinuxGamesTV/hori_control_systems](https://github.com/LinuxGamesTV/hori_control_systems)
   (Truck Control System, gleiche Firmware-Familie) Kontakt aufnehmen. Gemeinsamer
   Config-Kanal-Code ist ein Kandidat für ein gemeinsames Modul.

---

## 1. Architektur-Überblick (Zielbild)

```
 ┌──────────────────────── HORI FVCS (USB, VID 0x0F0D) ────────────────────────┐
 │  Lenkrad + Pedale  [PID ?]          Bedienpanel [PID ? / gleiches Gerät?]   │
 └──────────────┬──────────────────────────────────────┬───────────────────────┘
                │ USB HID (Interrupt IN/OUT)            │
 ┌──────────────▼──────────────────────────────────────▼───────────────────────┐
 │ Kernel: usbhid → hid-core → hid-hori-fvcs.ko                                │
 │   • HID_CONNECT_HIDRAW only, Deskriptor bleibt original (siehe LIMITS.md)   │
 │   • raw_event()      Reports lesen (nie verändern) → 2 eigene input_devs:   │
 │                      „Wheel“ (Lenkrad, Pedale) + „Panel“ (Joystick, Hebel)  │
 │   • Config-Kanal     Report 0x21 (Hypothese) → sysfs-Attribute              │
 └───────┬──────────────────────────┬───────────────────────────┬──────────────┘
         │ /dev/input/eventX (evdev) │ /dev/hidrawX (unverändert) │ /sys/.../hori_*
 ┌───────▼──────────┐   ┌───────────▼───────────────┐   ┌───────▼───────────────┐
 │ native Programme │   │ Proton/Wine winebus       │   │ hori-fvcs-ctl (CLI)   │
 │ SDL3/SDL2, jstest│   │ (SDL-, evdev- oder        │   │ optional GUI später   │
 │ evtest, Spiele   │   │  hidraw-Backend)          │   │                       │
 └──────────────────┘   └───────────┬───────────────┘   └───────────────────────┘
                                    │ DirectInput / RawInput / XInput
                          ┌─────────▼─────────┐
                          │ Farming Simulator │
                          └───────────────────┘
```

Repository-Layout (Ziel):

```
driver/            Kernel-Modul hid-hori-fvcs (Kbuild, Makefile, dkms.conf)
  hid-hori-fvcs.c
udev/              udev-Regeln (Rechte für sysfs/hidraw, uaccess)
hwdb/              optional: 60-evdev-/70-joystick-Einträge
tools/             collect-device-info.sh, Analyse-Skripte, hori-fvcs-ctl
tests/             hid-recorder-Aufnahmen + uhid-Replay-Tests (pytest/hid-tools)
captures/          Deskriptoren und Mitschnitte (nur eigene, keine HORI-Binaries)
docs/              PLAN, RESEARCH, PROTOCOL, BUTTONS (Belegungstabelle), ABI
packaging/         AUR PKGBUILD, Fedora akmod/COPR spec, Debian dkms
.github/workflows/ CI: Build gegen mehrere Kernel, checkpatch, Replay-Tests
```

---

## 2. Phasen

### Phase 1 – Bestandsaufnahme am echten Gerät (Hardware nötig) 🔴 Blocker für alles Weitere

**Ziel:** Alle offenen Fakten messen. Ergebnis landet in `captures/` und
`docs/PROTOCOL.md`.

| # | Arbeitspaket | Werkzeug | Ergebnis / Abnahme |
|---|---|---|---|
| 1.1 | USB-Topologie: ein oder mehrere USB-Geräte? Hängt das Panel am Lenkrad oder hat es ein eigenes Kabel? Hub im Lenkrad? | `lsusb -t`, `lsusb -v -d 0f0d:` | VID:PID jedes Teils, Interfaces, Endpoints, `bInterval` dokumentiert |
| 1.2 | HID-Report-Deskriptoren sichern | `tools/collect-device-info.sh`, `hid-decode` (hid-tools) | Roh-Deskriptor (`.bin`) + dekodiert (`.txt`) in `captures/` |
| 1.3 | Verhalten mit `hid-generic` ohne eigenen Treiber | `evtest`, `jstest-gtk`, `sdl3-gamepad-tester`/`sdl2-jstest`, `/proc/bus/input/devices` | Liste: welche Achsen/Buttons kommen an, welche fehlen, welche sind falsch skaliert |
| 1.4 | Button-Kartierung: jeden der 76 Buttons einzeln drücken, Bit im Report notieren | `hid-recorder` + `tools/` Auswerte-Skript (Phase 1b) | `docs/BUTTONS.md`: Beschriftung ↔ Report-Bit ↔ HID-Usage ↔ evdev-Code |
| 1.5 | Achsen-Kartierung: Lenkrad (voller Ausschlag, Mitte), 3 Pedale, Joystick (X/Y/Rotation), Fahrhebel, weitere Hebel/Drehregler | `hid-recorder`, `evtest` | Byte-Offset, Bitbreite, Min/Max/Mitte, Richtung, Rauschen |
| 1.6 | Sonderelemente: Drehencoder (melden sie Pulse oder Position?), Schalter mit Rastung (Dauer-Bit?), Modus-/Shift-Taste, LEDs am Panel? | Handbuch + Mitschnitt | Verhalten dokumentiert |
| 1.7 | Windows-Referenz: USB-Mitschnitt, während HORI Device Manager Einstellungen liest/schreibt (Empfindlichkeit, Totzone, Firmware-Version) | Windows (Bare Metal oder VM mit USB-Passthrough) + USBPcap + Wireshark | `.pcapng` je Aktion, Befehls-Tabelle in PROTOCOL.md |
| 1.8 | Windows-Referenz: wie sieht FS25 das Gerät? (Gerätename, Achsen-/Button-Anzahl in `joy.cpl`, FS25 Auto-Mapping-Datei im Profilordner) | `joy.cpl`, FS25-`inputBinding.xml` | Referenz für „sieht unter Proton aus wie unter Windows“ |
| 1.9 | Firmware-Version notieren (Device Manager zeigt sie an); Phase 1 möglichst mit aktueller Firmware wiederholen | Device Manager | Version in jeder Aufnahme vermerkt |

**Wichtig bei 1.7:** Nur Mitschnitte eigener Geräte-Kommunikation werden
veröffentlicht – keine Binaries/DLLs von HORI ins Repo. Reverse Engineering zur
Herstellung von Interoperabilität ist in der EU durch Art. 6 der
Software-Richtlinie 2009/24/EG gedeckt; trotzdem sauber dokumentieren, woher
jede Erkenntnis stammt.

**Was der Nutzer dafür jetzt tun kann:** `tools/collect-device-info.sh` mit
angeschlossenem Gerät ausführen und das erzeugte Archiv ins Repo (`captures/`)
legen. Details: [README](../README.md#schritt-1-gerätedaten-sammeln).

---

### Phase 2 – Analyse und Entscheidung (Entscheidungsbaum)

Anhand der Daten aus Phase 1:

```
Kommen unter hid-generic alle 76 Buttons und alle Achsen korrekt an?
├─ JA  → Fall A: Kein eigener Input-Code. Nur udev/hwdb + Doku + ggf.
│        Config-Treiber (Phase 4) als kleines Modul. Weiter mit Phase 5.
└─ NEIN → Warum?
    ├─ Achsen in Vendor-Usage-Page / kombinierte Pedale / falsche Usages,
    │  doppelte Usages, > 8 Achsen oder > 56 Buttons pro Gerät
    │   → Fall B/C/D (zusammengelegt): eigener raw_event()-Parser, zwei eigene
    │     input_devs „Wheel“ + „Panel“, Deskriptor unverändert (Standardweg,
    │     Begründung in LIMITS.md)
    │   → nur als Fallback: report_fixup()/HID-BPF – verändert auch hidraw!
    └─ Gerät sendet nichts, bis ein Befehl kommt
        → Fall E: Init-Sequenz in probe() (aus Windows-Mitschnitt)
```

**Abnahme Phase 2:** Entscheidungsdokument (Abschnitt in PROTOCOL.md) mit
gewähltem Fall und Begründung; Liste der nötigen Deskriptor-Änderungen.

---

### Phase 3 – Kernel-Treiber MVP (`hid-hori-fvcs`)

**Ziel:** Alle Achsen und Buttons erscheinen korrekt als evdev-Gerät(e), ohne
Konfiguration, ab Kernel 6.1 LTS.

#### 3.1 Grundgerüst
- `driver/hid-hori-fvcs.c`, `Kbuild`, `Makefile` (Targets: `all`, `debug`,
  `clean`, `load`, `unload`, `install`), `dkms.conf`.
- `hid_driver` mit `id_table` (nur die in Phase 1 gemessenen PIDs),
  `probe`/`remove`, `hid_parse()`, `hid_hw_start(HID_CONNECT_HIDRAW)` –
  **ohne** hid-input, eigene `input_dev`s (Muster `hid-playstation`). So greifen
  die hid-input-Grenzen nicht, und hidraw bleibt identisch zu Windows
  (Details: [LIMITS.md](LIMITS.md)).
- Kompatibilitäts-Makros für Kernel-API-Änderungen (z. B. `report_fixup` gibt in
  neueren Kernen `const __u8 *` zurück; `timer_container_of` ab 6.16;
  `<linux/unaligned.h>` statt `<asm/unaligned.h>` ab 6.12) – genaue Versionen beim
  CI-Build gegen alle Zielkerne prüfen.

#### 3.2 Report-Parser (Standard) und Deskriptor-Fix (nur Fallback)
- Standard: `raw_event()` prüft Report-ID und Länge, liest die Felder anhand
  einer Offset-Tabelle aus Phase 1 und meldet sie an die zwei `input_dev`s.
  Es gibt immer 0 zurück und **verändert `data` nie**, denn `raw_event()` läuft vor
  `hidraw_report_event()`. Änderungen kämen sonst auch bei Proton an.
- Der Deskriptor wird beim Probe gegen bekannte Größe + CRC32 geprüft. Bei
  unbekanntem Deskriptor (neue Firmware) bindet der Treiber nicht, Warnung im
  Log, `hid-generic` übernimmt.
- Fallback nur, falls Phase 5 zeigt, dass kein Spiel hidraw braucht:
  `report_fixup()` ersetzt den Deskriptor **nur**, wenn Länge *und* eine
  Prüfsumme (CRC32) zum bekannten Original passen; sonst Original + Warnung
  im Log (Schutz bei Firmware-Änderungen).
- Korrigierter Deskriptor als kommentiertes Byte-Array mit Offsets
  (Stil wie `hid-hori` / `hid-thrustmaster`).
- Versionstabelle: Deskriptor je Firmware-Version, falls sich diese unterscheiden.

#### 3.3 Achsen-Mapping (Vorschlag, wird nach Phase 1 finalisiert)

| Element | evdev-Code | Begründung |
|---|---|---|
| Lenkrad | `ABS_X` | Größte Kompatibilität (SDL, Wine, jstest); kein FFB, also kein Grund für `ABS_WHEEL` |
| Gaspedal | `ABS_GAS` | semantisch korrekt, SDL kennt es |
| Bremspedal | `ABS_BRAKE` | dito |
| 3. Pedal (Kupplung/Inching) | `ABS_RZ` | wie hid-hori (`ABS_CLUTCH`-Alias), kein eigener Code im Kernel |
| Joystick X / Y / Drehung | Panel-Gerät: `ABS_X` / `ABS_Y` / `ABS_RZ` | eigenes Gerät „Panel“, siehe 3.4 |
| Fahrhebel (Throttle) | `ABS_THROTTLE` | semantisch korrekt |
| weitere Hebel/Drehregler | `ABS_RUDDER`, `ABS_MISC`, `ABS_TILT_*`… | erst nach Phase 1 |
| Hat/D-Pad | `ABS_HAT0X/Y` | Standard |

Regeln: Auflösung des Geräts unverändert durchreichen (Hall-Sensoren, vermutlich
16 Bit); `fuzz`/`flat` = 0 (Totzone gehört ins Gerät bzw. Spiel);
`input_abs_set_res()` für das Lenkrad (Einheiten pro Grad, bei 900°).

#### 3.4 Buttons
- Lückenlose Nummerierung: Buttons 1–16 → `BTN_TRIGGER..BTN_DEAD`,
  17–56 → `BTN_TRIGGER_HAPPY1..40`, 57–80 → `0x2e8..0x2ff`.
- **Aufteilung in zwei `input_dev`s** (Wheel: 21 Buttons, Panel: 55 Buttons):
  Jedes Gerät bleibt unter 56 Buttons, also nur benannte Codes, und unter
  8 Achsen (Grenze von Wine-SDL und DirectInput). Begründung und Zahlen stehen in
  [LIMITS.md](LIMITS.md). Falls das FVCS schon zwei USB-Geräte sind, ergibt sich
  die Aufteilung von selbst.
- Drehencoder: ein Rastschritt = kurzer Button-Puls (press + release mit
  Mindestdauer ~10–20 ms via `delayed_work`), da viele Spiele kurze Events
  verpassen.
- Gerätenamen: „HORI Farming Vehicle Control System Wheel“ / „… Panel“
  (wichtig für SDL-GUID, Wine und Spielprofile).

#### 3.5 Robustheit
- Nur `report->id == <Eingabe-Report>` parsen, Längen prüfen, nie über
  `size` hinaus lesen.
- Sauberes Verhalten bei Unplug, Suspend/Resume (`reset_resume`), mehreren
  gleichzeitig angeschlossenen Geräten (kein globaler Zustand).
- `hid_dbg`/dynamic debug statt `printk`-Spam.

**Abnahme Phase 3:**
- `evtest` zeigt alle 76 Buttons und alle Achsen mit korrekten Wertebereichen.
- `jstest`/SDL-Testtool erkennt Gerät(e) als Joystick/Lenkrad.
- `checkpatch.pl --strict` ohne Fehler; Build gegen 6.1, 6.6, 6.12 und aktuelles
  Mainline grün.
- Unplug/Replug 50× ohne Oops; `kmemleak` sauber.

---

### Phase 4 – Gerätekonfiguration unter Linux (Ersatz für HORI Device Manager)

**Ziel:** Die Einstellungen, die der Device Manager auf dem Gerät speichert,
von Linux aus lesen und setzen. **Ohne Firmware-Update.**

| # | Arbeitspaket | Abnahme |
|---|---|---|
| 4.1 | Config-Kanal identifizieren (Hypothese: Report `0x21`, 64 Byte, Befehle `A2 …` wie beim Truck-Lenkrad) | Lesebefehl liefert reproduzierbare Antwort; in PROTOCOL.md dokumentiert |
| 4.2 | Read-only zuerst: Firmware-Version, aktuelle Empfindlichkeit/Totzone/Profil auslesen | sysfs `firmware_version`, `wheel_sensitivity` … lesbar, Werte stimmen mit Device Manager überein |
| 4.3 | Schreiben in Edit-Session, gebündelt (Commit nach 500 ms Ruhe) | Wert überlebt Replug und ist unter Windows im Device Manager sichtbar |
| 4.4 | sysfs-ABI dokumentieren (`Documentation/ABI/testing/sysfs-driver-hid-hori-fvcs`) | Datei vorhanden, jedes Attribut beschrieben |
| 4.5 | udev-Regel: Attribute für `uaccess`-Nutzer schreibbar | Nicht-root-Nutzer kann Werte setzen |
| 4.6 | `tools/hori-fvcs-ctl`: CLI (`show`, `set`, `profile save/load` als Datei) | `hori-fvcs-ctl show` zeigt alle Werte |
| 4.7 | (optional) Integration in Oversteer oder eigene kleine GUI | – |

Falls kein Config-Kanal existiert oder nur über Firmware-Update erreichbar ist:
Phase 4 entfällt, dokumentieren und Windows-VM mit USB-Passthrough als Weg für
Einstellungen/Firmware beschreiben.

---

### Phase 5 – Spiele-Integration ohne Steam Input

**Ziel:** Farming Simulator 22/25 unter Proton (Steam) und Wine (GIANTS-Store)
erkennt das Gerät vollständig, am besten inkl. FS-Auto-Mapping.

#### 5.1 Steam Input konsequent aus
- Steam → Einstellungen → Controller: „Steam Input für generische Controller“
  aus; pro Spiel: Eigenschaften → Controller → „Steam Input deaktivieren“.
- Dokumentieren, wie man prüft, dass Steam das Gerät nicht greift (kein
  virtuelles „Steam Virtual Gamepad“ in `/proc/bus/input/devices`).

#### 5.2 Die drei Wege, wie Wine/Proton das Gerät sieht – alle testen

| Backend in `winebus.sys` | Wie aktivieren | Vorteil | Risiko |
|---|---|---|---|
| **SDL** (Proton-Standard) | Standard | einfach | Achsreihenfolge, Button-Limit, Lenkrad-Erkennung nur mit `SDL_JOYSTICK_WHEEL_DEVICES=0x0f0d/0x<PID>` |
| **evdev** (`lnxev`) | Wine-Registry `HKLM\System\CurrentControlSet\Services\winebus` → `Enable SDL`=0 | nutzt unseren Kernel-Mapping 1:1 | Proton bevorzugt SDL; je nach Version |
| **hidraw** (Durchreichen des echten HID-Geräts) | Proton: `PROTON_ENABLE_HIDRAW=0x0f0d/0x<PID>` (bzw. `=1`); Wine: `DisableHidraw`=0 | Spiel sieht **exakt** das Windows-Gerät (Name, VID/PID, Deskriptor) → FS-Auto-Mapping greift wahrscheinlich | hidraw liefert den Deskriptor *nach* einem `report_fixup()` und Daten *nach* `raw_event()`. Deshalb verändert unser Treiber beides nicht (LIMITS.md). Braucht Leserechte auf `/dev/hidrawX` (udev `uaccess`); Wine-Alternative: Registry `winebus\EnableHidraw` = `0F0D:<PID>` |

**Hypothese:** Für Farming Simulator ist **hidraw** der beste Weg, weil das
Spiel dann denselben Deskriptor sieht wie unter Windows (das Gerät wurde mit
GIANTS gemeinsam entwickelt, FS kennt es). Der Kernel-Treiber bleibt für
native Linux-Programme und als Fallback (evdev/SDL) zuständig.

#### 5.3 Testmatrix (jede Zelle: erkannt? alle Achsen? alle Buttons? Auto-Mapping?)

| Spiel / Laufzeit | SDL | evdev | hidraw |
|---|---|---|---|
| FS25 – Proton Experimental | | | |
| FS25 – Proton 9.x / 10.x | | | |
| FS25 – GE-Proton | | | |
| FS22 – Proton | | | |
| FS25 GIANTS-Version – Wine (Lutris/Heroic) | | | |
| ETS2/ATS nativ (Vergleich) | – | ✓ | – |
| SDL3-Testprogramm nativ | ✓ | – | – |

#### 5.4 Ergebnisse festschreiben
- `docs/GAMES.md` mit funktionierenden Launch-Optionen pro Spiel, z. B.
  `PROTON_ENABLE_HIDRAW=0x0f0d/0x<PID> %command%`.
- udev-Regel für `hidraw`-Zugriff (`TAG+="uaccess"`) ausliefern.
- Optional: kleines Hilfsskript `hori-fvcs-proton-env`, das die nötigen
  Variablen setzt.
- SDL-Upstream: PIDs in SDLs Wheel-Liste (`SDL_joystick.c`, `wheel_joysticks[]`)
  eintragen lassen, damit `SDL_JOYSTICK_WHEEL_DEVICES` überflüssig wird.
- Wine-Upstream: FVCS-PIDs in `is_hidraw_enabled()` (`dlls/winebus.sys/main.c`)
  eintragen lassen, wie bei Thrustmaster, Fanatec und VKB; dann geht hidraw ohne Einstellungen.

**Abnahme Phase 5:** FS25 unter Proton mit deaktiviertem Steam Input: alle
76 Buttons und alle Achsen im Spiel-Mapping-Menü belegbar; dokumentierter
Weg in GAMES.md.

---

### Phase 6 – Tests und CI

| # | Arbeitspaket |
|---|---|
| 6.1 | Aufnahmen aus Phase 1 (`hid-recorder`-Format) als Testfixtures in `tests/recordings/` |
| 6.2 | Replay-Tests über **uhid** mit `hid-tools`/pytest (Vorbild: `tools/testing/selftests/hid/` im Kernel): Deskriptor rein, Reports rein, erwartete evdev-Events prüfen – **ohne echte Hardware** |
| 6.3 | GitHub Actions: Modul gegen Kernel-Header 6.1 / 6.6 / 6.12 / latest bauen; `checkpatch.pl --strict`; `sparse` (`make C=1`); Replay-Tests in `virtme-ng`-VM |
| 6.4 | Hardware-Checkliste (manuell) pro Release: Unplug-Stress, Suspend/Resume, zwei Geräte, alle Spiele aus der Testmatrix |
| 6.5 | `shellcheck` für alle Skripte |

---

### Phase 7 – Paketierung und Verteilung

| # | Arbeitspaket |
|---|---|
| 7.1 | DKMS (`dkms.conf`, `AUTOINSTALL=yes`), `make install` inkl. udev-Regeln |
| 7.2 | Arch: AUR `hid-hori-fvcs-dkms` |
| 7.3 | Fedora: akmod/COPR |
| 7.4 | Debian/Ubuntu: `-dkms`-Paket (`dh-dkms`) |
| 7.5 | Secure Boot: Anleitung zum Signieren mit MOK (`mokutil`); DKMS kann das automatisch |
| 7.6 | SteamOS/Steam Deck: read-only Root → Anleitung (Desktop-Modus, `steamos-readonly disable`) oder Hinweis auf Upstream-Kernel abwarten |
| 7.7 | Releases mit Changelog und SemVer; Tag = DKMS-Version |

---

### Phase 8 – Upstream (Mainline-Kernel)

| # | Arbeitspaket |
|---|---|
| 8.1 | Code an Kernel-Stil anpassen, Kompatibilitäts-Makros entfernen |
| 8.2 | IDs in `drivers/hid/hid-ids.h`, Kconfig-Eintrag `HID_HORI_FVCS` (oder gemeinsamer `HID_HORI` mit dem Truck-Treiber), Makefile |
| 8.3 | sysfs-ABI-Dokumentation, ggf. `Documentation/hid/`-Seite |
| 8.4 | Selftests unter `tools/testing/selftests/hid/` (uhid-basiert) |
| 8.5 | Patch-Serie an `linux-input@vger.kernel.org`, Maintainer Jiri Kosina / Benjamin Tissoires (`scripts/get_maintainer.pl`) |
| 8.6 | Alternativ/zusätzlich: Deskriptor-Fix als **HID-BPF**-Programm (udev-hid-bpf) – Upstream bevorzugt kleine Deskriptor-Fixes inzwischen so; kein Modul nötig. Für Config-Kanal/sysfs bleibt ein Modul nötig. |

---

## 3. Meilensteine

| Meilenstein | Inhalt | Ergebnis |
|---|---|---|
| **M0** ✅ | Recherche, Plan, Datensammel-Skript | dieses Repo |
| **M1** | Phase 1 abgeschlossen | `captures/` mit Deskriptor(en), `BUTTONS.md`, Entscheidung Fall A–E |
| **M2** | Treiber-MVP (Phase 3) | DKMS-Modul, alle Eingaben in `evtest` |
| **M3** | Spiele (Phase 5) | FS25 unter Proton ohne Steam Input voll belegbar, `GAMES.md` |
| **M4** | Konfiguration (Phase 4) | sysfs + `hori-fvcs-ctl` |
| **M5** | Qualität (Phase 6/7) | CI, Replay-Tests, Pakete |
| **M6** | Upstream (Phase 8) | Patch eingereicht |

M3 vor M4, weil „im Spiel benutzbar“ den größten Nutzen hat; die Gerätekonfiguration
kann übergangsweise einmalig unter Windows erfolgen (Einstellungen liegen im Gerät).

---

## 4. Risiken und Gegenmaßnahmen

| Risiko | Wahrscheinlichkeit | Auswirkung | Gegenmaßnahme |
|---|---|---|---|
| Firmware-Update ändert Deskriptor/Protokoll | mittel | Treiber-Fix greift nicht | CRC-geprüfter Fixup, Fallback auf Original, Firmware-Version loggen |
| Achsen/Buttons über den Grenzen von hid-input, evdev oder Wine-SDL (80 Buttons, doppelte Usages, 8 Achsen) | hoch | Eingaben fehlen still | eigener Parser + Split in Wheel/Panel (Phase 3.4, LIMITS.md); hidraw-Durchreichung für Spiele |
| Proton-Versionen ändern winebus-Verhalten | hoch | Regressionen in Spielen | Testmatrix pro Proton-Version, hidraw-Weg als stabiler Pfad |
| Config-Schreibbefehl falsch verstanden → Gerät in falschem Zustand | niedrig | Einstellungen kaputt | Nur mitgeschnittene Befehle, erst read-only, Werkreset-Befehl aus Mitschnitt kennen; Windows-VM als Rettung |
| Firmware-Update/Bootloader-Befehle versehentlich ausgelöst | sehr niedrig | Gerät unbrauchbar | Bootloader-/DFU-Befehle explizit sperren (Blocklist im Treiber) |
| Kein Zugriff auf Windows für Mitschnitte | mittel | Phase 4 blockiert | Windows-VM (QEMU/virt-manager) mit USB-Passthrough reicht |
| Lenk-Drift (bekanntes HW/FW-Problem laut Forum) | – | wird dem Treiber angelastet | In FAQ dokumentieren; nicht im Treiber „wegfiltern“ |

---

## 5. Offene Fragen (werden in Phase 1 beantwortet)

1. VID:PID von Lenkrad und Panel – ein oder zwei USB-Geräte?
2. Report-Deskriptor(en): Application-Typ (Joystick/Gamepad/Multi-Axis), Anzahl
   Reports, Vendor-Pages, Report-IDs `0x20`/`0x21` vorhanden?
3. Exakte Achsenliste (Joystick-Achsen, Fahrhebel, weitere Hebel? Drehregler?)
4. Sind Drehregler Encoder (Pulse) oder Potis/Hall (Achse)?
5. Gibt es LEDs/Anzeigen, die der Host setzen kann (Output-Reports)?
6. Wird ein Init-Befehl benötigt, bevor das Gerät Reports sendet?
7. Wo liegt die Lenk-Empfindlichkeit/Totzone – im Gerät (Flash) oder nur in der App?
8. Gibt es einen „Modus“-Schalter, der Buttons doppelt belegt (Shift-Ebene) – im
   Gerät oder nur im Spiel?

---

## 6. Nächste konkrete Schritte

1. Gerät an Linux anschließen, `tools/collect-device-info.sh` ausführen
   (optional mit `--record 60` und dabei alle Bedienelemente nacheinander betätigen).
2. Archiv in `captures/` committen.
3. Danach: Auswertung, Entscheidung Fall A–E, Beginn Treiber-MVP.
