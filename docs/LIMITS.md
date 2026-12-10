# Achsen- und Button-Limits: ein Gerät oder aufteilen?

> **Update 2026-12-10:** Das FVCS besteht laut Besitzer schon aus **zwei
> USB-Geräten** (Lenkrad + Pedale: 8 Achsen, 21 Tasten; Panel: 7 Achsen,
> ~38–40 Tasten, siehe [FACTSHEET.md](FACTSHEET.md)). Die Frage „aufteilen?“ ist
> damit erledigt. Weiter gültig sind die Grenzen in Abschnitt 2 und die
> hidraw-Empfehlung. Der Treiber setzt die Korrekturen über die
> hid-input-Hooks um, nicht mit einem eigenen Parser (siehe PLAN.md, Phase 3).

Frage: Das FVCS ist ein HID-Gerät, und Linux hat Grenzen für Achsen und Buttons.
Teilen wir auf mehrere Geräte auf, oder umgehen wir die Grenzen?

**Kurzantwort:** Beides, aber nicht über virtuelle uinput-Geräte. Der Treiber
lässt den HID-Deskriptor **unverändert**. Er legt selbst zwei evdev-Geräte an
(„Wheel“ und „Panel“). Für Farming Simulator unter Proton wird das rohe
HID-Gerät per `hidraw` durchgereicht. Dort gelten die Linux-Grenzen gar nicht.

Alle Aussagen unten sind im Quelltext von Linux (master) und Wine (master)
nachgeprüft, Stand 2026-12-10. Ausnahmen sind als „zu prüfen“ markiert.

---

## 1. Ist das Lenkrad ein HID-Gerät?

Ja, mit an Sicherheit grenzender Wahrscheinlichkeit. Es läuft unter Windows
ohne eigenen Eingabetreiber, und der HORI Device Manager spricht über
HID-Vendor-Reports. Das muss trotzdem in Phase 1 bestätigt werden
(`bInterfaceClass 3` in `lsusb -v`).

Unter Linux gibt es drei Schichten, und jede hat eigene Grenzen:

```
USB  →  HID (hid-core)  →  ① hid-input: Deskriptor → evdev-Codes   →  /dev/input/eventX
                        →  hidraw: rohe Reports + Deskriptor        →  /dev/hidrawX
                                                    ↓                       ↓
                            ② evdev-Codeumfang     ③ Userspace: SDL, Wine winebus, DirectInput
```

HID selbst hat praktisch keine relevante Grenze (bis zu 65535 Usages).
Die Grenzen liegen in ①, ② und ③.

## 2. Die Grenzen im Einzelnen

### ① hid-input, die automatische Zuordnung im Kernel

Sie gilt nur, wenn man `hid-generic` oder `HID_CONNECT_HIDINPUT` nutzt.

| Grenze | Ursache im Code | Folge fürs FVCS |
|---|---|---|
| **80 Buttons pro Application-Collection** | `hid-input.c`: Button 1–16 → `BTN_JOYSTICK+n`, ab 17 → `BTN_TRIGGER_HAPPY+n-16`; Codes über `KEY_MAX` (0x2ff) werden verworfen | 76 passt knapp. Lücken in der Usage-Nummerierung oder eine höhere `Usage Maximum` schieben Buttons über die Grenze. |
| **Doppelte Usages werden verworfen** | `test_and_set_bit(...)` → ohne `HID_QUIRK_INCREMENT_USAGE_ON_DUPLICATE` gilt `goto ignore` | Zwei `Slider` werden beide auf `ABS_THROTTLE` abgebildet, der zweite **fehlt**. Doppelte Slider sind bei HORI wahrscheinlich: Der Truck-Deskriptor im LinuxGamesTV-Treiber enthält `Slider, Slider`. |
| Unbekannte Achsen-Usages → `ABS_MISC` | `map_abs(ABS_MISC)` | Mehrere davon kollidieren, Folge wie oben |
| Standard-Totzone bei Joystick-Applications | `input_set_abs_params(..., (b-a)>>8, (b-a)>>4)`, also `flat` = 1/16 des Bereichs | Ein 900°-Lenkrad bekommt in Programmen, die `flat` beachten (z. B. joydev/jstest), eine Totzone von ±1/16 des Bereichs, also etwa ±56° |
| Ein input-Gerät pro Application | `hid-generic` setzt `HID_QUIRK_INPUT_PER_APP` | Hat der Deskriptor zwei Top-Level-Collections, entstehen automatisch zwei Geräte |

**Diese Grenzen umgeht ein eigener Treiber vollständig.** Er nutzt dann nur
`HID_CONNECT_HIDRAW`, wertet die Reports in `raw_event()` selbst aus und
registriert seine `input_dev`s selbst. Genau so macht es `hid-playstation`:
Gamepad, Touchpad und Bewegungssensoren sind dort drei getrennte evdev-Geräte.

### ② Der Codeumfang von evdev, gilt für jeden Treiber

| Ressource | Umfang | Praktisch nutzbar für ein Lenkrad/Panel |
|---|---|---|
| Achsen (`ABS_*`) | 64 Codes (0x00–0x3f) | 0x2f–0x3e sind Multitouch (`ABS_MT_*`). `ABS_PRESSURE`, `ABS_DISTANCE`, `ABS_TILT_*` lassen udev das Gerät als Tablet/Touchpad einstufen. **Realistisch nutzbar: ~11** (`X Y Z RX RY RZ THROTTLE RUDDER WHEEL GAS BRAKE`) + Hats + `ABS_MISC` |
| Tasten (`KEY_*`/`BTN_*`) | 768 Codes (bis 0x2ff) | Codes im Tastaturbereich führen dazu, dass udev das Gerät als **Tastatur** markiert (`ID_INPUT_KEYBOARD`), und der Desktop wertet die Tasten aus. **Sauber nutzbar: 16 `BTN_JOYSTICK` + 40 `BTN_TRIGGER_HAPPY` = 56**; 0x2e8–0x2ff gehen technisch, haben aber keine Namen |

Diese Grenzen kann man nicht umgehen. Man kann sie nur mit mehreren
input-Geräten vervielfachen.

### ③ Userspace, oft die engste Stelle

| Abnehmer | Grenze pro Gerät | Quelle |
|---|---|---|
| **Wine winebus, SDL-Backend** (Proton-Standard) | **8 absolute Achsen**: X, Y, Z, RX, RY, RZ, Slider, Dial. Weitere: `FIXME("More than %zu absolute axes found, ignoring.")`. Mit Registry-Option `Split Controllers` wird in 6-Achsen-Häppchen aufgeteilt | `dlls/winebus.sys/bus_sdl.c` |
| DirectInput `DIJOYSTATE2` (was die meisten Windows-Spiele lesen) | 8 Achsen (X, Y, Z, Rx, Ry, Rz, 2 Slider), 4 POV, 128 Buttons | DirectInput-API |
| SDL2/SDL3 unter Linux | zählt alle evdev-Achsen außer Hats und alle Button-Codes. Ein Lenkrad wird nur erkannt, wenn die VID/PID in SDLs Wheel-Liste steht oder `SDL_JOYSTICK_WHEEL_DEVICES` gesetzt ist | SDL-Quelltext |
| Wine winebus, evdev-Backend | **zu prüfen**, wie viele ABS-Codes es in HID-Usages übersetzt | `bus_udev.c` |
| Wine winebus, **hidraw-Backend** | **keine eigene Grenze**: Wine reicht den Deskriptor durch, und das Spiel sieht das Gerät wie unter Windows | `bus_udev.c`, `main.c` |

## 3. Was heißt das fürs FVCS?

Schätzung nach Herstellerangaben (Phase 1 liefert die echten Zahlen):

| Teil | Achsen | Buttons |
|---|---|---|
| Lenkrad + Pedale | Lenkrad, Gas, Bremse, 3. Pedal = **4** | 21 + ggf. Hat |
| Bedienpanel | Joystick X/Y/Drehung, Fahrhebel, ggf. weitere Hebel/Drehregler = **≥ 4** | 55 |
| **Summe** | **≥ 8** | **76** |

- **Als ein Gerät** liegt das FVCS genau an der 8-Achsen-Grenze von
  Wine-SDL/DirectInput und knapp unter der 80-Button-Grenze von hid-input.
  Jede zusätzliche Achse fällt still weg. Die Buttons 57–76 bekommen namenlose Codes.
- **Aufgeteilt in Wheel und Panel** ist jedes Teil weit unter allen Grenzen
  (≤ 8 Achsen, ≤ 56 Buttons, alle mit Namen).

## 4. Die Optionen im Vergleich

| Option | Wie | Bewertung |
|---|---|---|
| **A: Ein großes evdev-Gerät** | hid-generic oder Treiber mit einer `input_dev` | ❌ liegt an allen Grenzen, Achsen gehen still verloren |
| **B: Aufteilen im Kernel-Treiber** | `HID_CONNECT_HIDRAW` + eigene `input_dev`s „HORI FVCS Wheel“ und „HORI FVCS Panel“, Reports in `raw_event()` auswerten (Muster `hid-playstation`) | ✅ alle Grenzen eingehalten, volle Kontrolle über Codes und Totzone, **Deskriptor und hidraw bleiben original** |
| C: Aufteilen per Deskriptor-Umbau | `report_fixup()` oder HID-BPF erzeugt zwei Application-Collections, hid-input macht daraus zwei Geräte | ⚠️ weniger Code, aber **verändert auch, was hidraw liefert**: `HIDIOCGRDESC` gibt `hid->rdesc` zurück, also den *korrigierten* Deskriptor. Damit sieht Proton nicht mehr das Windows-Gerät. Nur als Fallback |
| D: uinput-Daemon im Userspace | Dienst liest hidraw und legt virtuelle Geräte an | ❌ kein nativer Treiber, zusätzlicher Dienst, Latenz, Rechteprobleme; widerspricht dem Projektziel |
| **E: Grenzen ganz umgehen: hidraw-Durchreichung** | Wine/Proton liest `/dev/hidrawX` direkt | ✅ für Windows-Spiele der beste Weg: Das Spiel sieht exakt das Gerät, für das es gebaut wurde (FS-Auto-Mapping). Linux-Grenzen spielen keine Rolle |

Hätte HORI das FVCS schon als zwei USB-Geräte oder als zwei Top-Level-Collections
gebaut (Hypothese H1), entfiele die Aufteilung. Dann entstünden die zwei Geräte
schon von selbst.

## 5. Empfehlung

**B + E zusammen:**

1. **Kernel-Treiber nach dem `hid-playstation`-Muster:**
   - `hid_hw_start(hdev, HID_CONNECT_HIDRAW)`, also **kein** hid-input und **kein** `report_fixup`.
   - Zwei `input_dev`s mit festen, dokumentierten Codes:
     - *Wheel*: `ABS_X` Lenkrad, `ABS_GAS`, `ABS_BRAKE`, `ABS_RZ` (3. Pedal), Hat, 21 Buttons
     - *Panel*: `ABS_X/ABS_Y/ABS_RZ` Joystick, `ABS_THROTTLE` Fahrhebel, weitere Achsen, 55 Buttons
   - `flat = 0`, `fuzz = 0`. Die Totzone macht das Gerät bzw. das Spiel.
   - `raw_event()` liest die Daten nur und gibt 0 zurück. Es **verändert sie nie**,
     weil Änderungen in `raw_event()` auch bei hidraw ankämen (`raw_event` läuft vor
     `hidraw_report_event`).
   - Stabile Namen und `phys`-Pfade, damit SDL-GUIDs und Spielprofile nach einem
     Neustart gleich bleiben.
2. **Für Proton/Wine-Spiele die hidraw-Durchreichung als Hauptweg:**
   - Proton: `PROTON_ENABLE_HIDRAW=0x0f0d/0x<PID>`
   - Wine (GIANTS-Version): Registry `HKLM\System\CurrentControlSet\Services\winebus`,
     Mehrfach-String `EnableHidraw` = `0F0D:<PID>`, oder
     `…\winebus\Devices\0F0D:<PID>` → `Hidraw` = 1
   - Optional: Die FVCS-PIDs stehen nicht in Wines `is_hidraw_enabled()`-Liste
     (wie bei Thrustmaster, Fanatec, VKB). Ohne den Eintrag braucht es die
     Einstellung oben.
   - udev-Regel mit `TAG+="uaccess"` für `/dev/hidrawX`.
3. **Fallback**, falls hidraw in einem Spiel nicht geht: Wine-SDL- oder evdev-Backend
   auf den zwei aufgeteilten Geräten. Jedes liegt unter 8 Achsen.

Offene Punkte zum Prüfen in Phase 1/5:
- Kann Wine ein hidraw-Gerät mit mehreren Top-Level-Collections korrekt als
  mehrere Windows-HID-Geräte abbilden? Das ist nur relevant, falls der
  FVCS-Deskriptor mehrere hat.
- Wie viele Achsen übersetzt Wines evdev-Backend?
- Sieht FS25 unter Proton bei hidraw wirklich dieselbe Geräte-ID wie unter
  Windows, sodass das Auto-Mapping greift?
