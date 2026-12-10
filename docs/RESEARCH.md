# Rechercheergebnisse: HORI Farming Vehicle Control System (HPC-043U)

Stand: 2026-12-10. Alles hier stammt aus öffentlichen Quellen (Links unten).
Was **nicht** belegt ist, steht ausdrücklich als „unbekannt“ oder „Hypothese“ da.
Ohne das echte Gerät am Linux-Rechner sind die wichtigsten technischen Fakten
(USB-ID, Report-Deskriptor, Button-Belegung) noch offen; Phase 1 des
[Plans](PLAN.md) schließt diese Lücke.

## 1. Das Produkt

| Eigenschaft | Wert | Sicherheit |
|---|---|---|
| Modell | HPC-043U („Farming Vehicle Control System for Windows 11/10“) | sicher |
| Hersteller | HORI, entwickelt zusammen mit GIANTS Software (Farming Simulator) | sicher |
| Plattform laut Hersteller | nur Windows 10/11 (kein Xbox/PlayStation) | sicher |
| Anschluss | USB-A, kabelgebunden | sicher |
| Komponenten | Lenkrad-Einheit, Bedienpanel (Control Panel / „Side Panel Unit“) mit Joystick und Fahrhebel, 3 Pedale | sicher |
| Lenkrad | ca. 34–35 cm Durchmesser, gummiert, abnehmbarer Lenkknauf (Spinner) | sicher |
| Drehwinkel | 900° | sicher |
| Rückstellung | Federrückstellung, **kein Force Feedback, keine Vibration** (HORI-FAQ; ein Händler behauptet FFB – widerspricht dem Hersteller) | ziemlich sicher |
| Sensoren | Hall-Sensoren in Lenkrad, Pedalen, Sticks und Hebeln | sicher |
| Buttons | 76 insgesamt: 21 am Lenkrad, 55 am Bedienpanel | sicher (Herstellerangabe) |
| Joystick am Panel | vor/zurück, links/rechts, Drehung | Händlerangabe |
| Software | „HORI Device Manager“ (Windows) – Firmware-Update, Lenk-Empfindlichkeit (seit App 1.1.24), Totzone war 2023 angekündigt | sicher |
| Firmware | Updates nur über HORI Device Manager; Nutzer berichten von Firmware 1.3.3 | Nutzerberichte |
| USB-Topologie | **unbekannt** – ob Panel und Lenkrad ein gemeinsames USB-Gerät sind oder zwei getrennte, ist nicht dokumentiert | offen |
| USB VID | `0x0F0D` (HORI CO., LTD.) | sicher |
| USB PID | **unbekannt** | offen |

## 2. USB-IDs verwandter HORI-Geräte

| Gerät | VID:PID | Quelle |
|---|---|---|
| HORI Truck Control System – Lenkrad | `0f0d:017a` | GIANTS-Forum, LinuxGamesTV-Treiber |
| HORI Truck Control System – Shifter | `0f0d:0186` | GIANTS-Forum, LinuxGamesTV-Treiber |
| Farming „Wheel“ (Platzhalter?) | `0f0d:0001` | nur als `#define` in `hid-ids.h` des LinuxGamesTV-Treibers, nirgends benutzt |
| Farming „Multistick“ (Platzhalter?) | `0f0d:0002` | dito |

Die IDs `0x0001`/`0x0002` sehen nach Platzhaltern aus und dürfen **nicht**
ungeprüft übernommen werden. Im GIANTS-Forum fragt ein Linux-Nutzer explizit nach
den USB-IDs des FVCS – ohne sichtbare Antwort. Das Truck-System besteht aus **zwei**
USB-Geräten (Lenkrad + Shifter); beim FVCS ist das Panel möglicherweise ebenfalls
ein eigenes Gerät (Hypothese H1 in [PROTOCOL.md](PROTOCOL.md)).

Im Upstream-Kernel (`drivers/hid/hid-ids.h`, master) gibt es für HORI nur
`USB_VENDOR_ID_HORI 0x0f0d` und `USB_DEVICE_ID_HORI_WIRELESS_SWITCH_PAD 0x00f6`;
weder FVCS noch Truck-System haben einen Upstream-Treiber oder eine Quirk.

## 3. Vorhandene Linux-Arbeit: `LinuxGamesTV/hori_control_systems`

<https://github.com/LinuxGamesTV/hori_control_systems> – Beta-Kernel-Treiber
`hid-hori` (Treibername `hid-hori-control-systems`), GPL-2.0-or-later,
DKMS-Installation, Kernel ≥ 6.12. Unterstützt **nur** das Truck Control System
(`017a`, `0186`). Das FVCS ist nicht in der `id_table`.

Relevant für uns, weil es sehr wahrscheinlich dieselbe HORI-Firmware-Familie ist:

- **Report-Deskriptor-Fix** (`report_fixup`): Der Original-Deskriptor des
  Truck-Lenkrads versteckt Gas und Bremse in einer Vendor-Usage-Page und meldet
  nur eine kombinierte `GenericDesktop.Throttle`-Achse. Der Treiber ersetzt den
  155-Byte-Deskriptor (nur bei exakt passender Größe) durch einen korrigierten.
- **Report 1 (Input)**: Hat (4 Bit) + 54 Buttons + 6 Bit Padding, dann
  8 × 16-Bit-Achsen (0–65535), dann 4 Vendor-Bytes. Shifter: 43 Buttons.
- **Report 0x20 (Vendor, 32 Byte)**: Force-Feedback-Kanal, Effekte in 16 Slots
  auf dem Gerät; jede Anfrage wird auf dem IN-Endpoint mit `Klasse | 0x80`
  quittiert. Rekonstruiert aus HORIs DirectInput-Treiber `HoriWFfb.dll`.
- **Report 0x21 (Vendor, 64 Byte)**: Konfigurationskanal des
  HORI Device Manager. Befehle `A2 <cmd>`; Einstellungsblöcke des aktiven
  Profils werden mit `A2 <0x08|cmd|slot>` gelesen und in einer
  „Edit-Session“ mit `A2 <cmd|slot> <data>` geschrieben. Blöcke beim Truck:
  Lenkrad `0x50` (Winkel/10, Totzone 0..6, Empfindlichkeit 0..6),
  Pedale `0x60`, FFB `0x70`, Stick `0x90`. Der Treiber bündelt Schreibzugriffe
  (500 ms), damit der Flash nicht bei jedem Slider-Schritt beschrieben wird.
- **sysfs-Attribute** für alle Device-Manager-Einstellungen, udev-Regeln für
  Nutzerrechte, ein „swap“-Modus für die Achsreihenfolge unter Wine/Proton
  (SDL ordnet Achsen in Code-Reihenfolge zu), virtuelle Maus/Tastatur.
- Spiele mit SDL brauchen ggf. `SDL_JOYSTICK_WHEEL_DEVICES=0x0f0d/0x017a`,
  damit das Gerät als Lenkrad erkannt wird.

Schlussfolgerung: Der Config-Kanal (0x21) und die Deskriptor-Eigenheiten sind die
wahrscheinlichsten Gemeinsamkeiten mit dem FVCS. Der FFB-Kanal (0x20) entfällt
vermutlich, weil das FVCS kein FFB hat – das ist am Deskriptor zu prüfen.

## 4. Kernel-Fakten (geprüft im Upstream-Quelltext)

`drivers/hid/hid-input.c`, `HID_UP_BUTTON` in einer Joystick- oder
Gamepad-Application:

```c
if (code <= 0xf)
        code += BTN_JOYSTICK;            /* Buttons 1..16  -> 0x120..0x12f */
else
        code += BTN_TRIGGER_HAPPY - 0x10; /* Buttons 17..  -> ab 0x2c0     */
```

`BTN_TRIGGER_HAPPY1 = 0x2c0`, `BTN_TRIGGER_HAPPY40 = 0x2e7`, `KEY_MAX = 0x2ff`.
Daraus folgt: **pro HID-Application höchstens 80 Buttons** (Button 80 → `0x2ff`);
alles darüber verwirft hid-input. Buttons 57–80 landen auf Codes ohne Namen
(`0x2e8..0x2ff`), die manche Userspace-Bibliotheken ignorieren. Mit 76 Buttons
passt das FVCS knapp hinein – aber nur, wenn die Usage-Nummern lückenlos sind
und nicht alles in einer Application mit höherer `Usage Maximum` steckt.

## 5. Farming Simulator unter Linux

- FS22 und FS25 gibt es nur für Windows (und macOS); unter Linux laufen sie über
  Proton (Steam) oder Wine (GIANTS-Store-Version, z. B. via Lutris/Heroic).
- HORI: In FS25 werden die Buttons nach dem Anschließen automatisch zugeordnet
  (unter Windows). Die automatische Zuordnung hängt an der Geräteerkennung –
  unter Proton muss das Gerät dafür möglichst identisch zu Windows erscheinen.
- Berichte aus der Community (FS22/FS25 unter Linux): Achsen falsch erkannt
  oder vertauscht mit neueren Proton-Versionen, Probleme mit Steam Input,
  Ursache oft im SDL-Pfad; Linux-Tools sehen das Gerät, Wines Controller-Test
  nicht. Im GIANTS-Forum gibt es Berichte, dass FVCS-Lenkachsen in FS22 auch
  unter Windows nicht registriert wurden und Lenk-Drift nach rechts trotz
  Firmware 1.3.3.

## 6. Quellen

- HORI USA, Produkt und FAQ: <https://stores.horiusa.com/HPC-043U>,
  <https://stores.horiusa.com/HPC-043U/FAQ>
- HORI Europe: <https://horieurope.com/products/hpc-043u>,
  <https://horieurope.com/pages/hpc-043u-support>,
  <https://horieurope.com/pages/farming-vehicle-control-system-app>,
  <https://horieurope.com/pages/hori-device-manager>,
  Kompatibilitätsliste: <https://horieurope.com/pages/farming-vehicle-control-system-for-windows-11-10-compatibility-list>
- HORI UK: <https://hori.co.uk/hpc-043u/>, <https://hori.co.uk/hpc-043u/app>
- HORI Europe auf X (Device Manager 1.1.24, Lenk-Empfindlichkeit):
  <https://x.com/HORI_Europe/status/1770161854872007153>
- Handbuch (HORI 230824): <https://manuals.plus/hori/230824-farming-vehicle-control-system-manual>
- Test: <https://www.shacknews.com/article/140442/hori-farming-vehicle-control-system-review>
- Händler mit Spezifikationen: <https://www.ldlc.com/en/product/PB00714741.html>,
  <https://www.galaxus.ch/en/s1/product/hori-farming-vehicle-control-system-pc-game-controllers-37668263>,
  <https://www.bestbuy.com/site/hori-farming-control-system-for-pc-windows-11-10-black/6567964.p>
- GIANTS-Forum: <https://forum.giants-software.com/viewtopic.php?t=201565&start=75>,
  <https://forum.giants-software.com/viewtopic.php?t=208377>
- Farming-Simulator-News: <https://www.farming-simulator.com/newsArticle.php?news_id=489>
- USB-ID-Datenbanken: <https://the-sz.com/products/usbid/index.php?v=0x0F0D>,
  <https://devicehunt.com/view/type/usb/vendor/0F0D>
- Linux-Treiber Truck Control System: <https://github.com/LinuxGamesTV/hori_control_systems>
- Linux-Kernel: <https://github.com/torvalds/linux/blob/master/drivers/hid/hid-input.c>,
  <https://github.com/torvalds/linux/blob/master/include/uapi/linux/input-event-codes.h>
- Community zu FS unter Linux: <https://steamcommunity.com/app/2300320/discussions/0/596263353496665380>,
  <https://redlib.reallyaweso.me/r/linux_gaming/comments/1jbsoov/farming_simulator_2225_controller_issues_steering>

Hinweis: Mehrere dieser Seiten (HORI, GIANTS-Forum, Handbuch) waren aus der
Recherche-Umgebung nicht direkt abrufbar; ihre Inhalte stammen aus
Suchmaschinen-Auszügen. Das Handbuch (Button-Beschriftungen, Modus-Schalter)
sollte noch einmal vollständig gelesen werden.
