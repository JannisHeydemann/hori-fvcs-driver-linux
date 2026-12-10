# Fact Sheet: HORI Farming Vehicle Control System (HPC-043U)

Stand: 2026-12-10.
Quellen: Angaben des Besitzers (Chat), Produktfotos, HORI- und Händlerseiten
(siehe [RESEARCH.md](RESEARCH.md)). Werte, die erst am Gerät gemessen werden
können, sind als **offen** markiert.

## Überblick

| | Gerät 1: Lenkrad + Pedale | Gerät 2: Bedienpanel |
|---|---|---|
| USB | eigenes USB-HID-Gerät | eigenes USB-HID-Gerät (eigenes Kabel) |
| VID:PID | `0f0d:` **offen** | `0f0d:` **offen** |
| Achsen | **8** | **7** |
| Buttons | **21** | **39** physisch (38 + Mode-Toggle); HORI: 55 = 39 + 16 Mode-Belegungen |
| Force Feedback | nein (Federrückstellung) | – |
| Linux-Grenzen (80 Buttons, 8 Achsen in Wine-SDL) | eingehalten, aber genau 8 Achsen | eingehalten |

Die Aufteilung in zwei Geräte gibt es also schon in der Hardware. Ein Split im
Treiber ist nicht nötig. Warum die Geräte unter Linux trotzdem schlecht
funktionieren, ist noch nicht gemessen. Die wahrscheinlichsten Ursachen stehen
unten unter „Verdacht“.

## Gerät 1: Lenkrad mit Pedalen

### Achsen (8)

| # | Element | Bemerkung |
|---|---|---|
| 1 | Lenkung | 900°, Hall-Sensor, selbstzentrierend (Feder) |
| 2 | Mini-Joystick links, X | auf der linken Speiche, unter dem 5-Wege-Kreuz |
| 3 | Mini-Joystick links, Y | |
| 4 | Mini-Joystick rechts, X | auf der rechten Speiche |
| 5 | Mini-Joystick rechts, Y | |
| 6 | Pedal 1 | drei Pedale, am Lenkrad angeschlossen |
| 7 | Pedal 2 | Belegung (Kupplung/Bremse/Gas) **offen** |
| 8 | Pedal 3 | |

### Buttons (21)

| Gruppe | Anzahl | Elemente |
|---|---|---|
| Hupe | 1 | Lenkradmitte |
| Mini-Joysticks drücken | 2 | links, rechts |
| Schaltwippen hinter dem Lenkrad | 2 | links, rechts |
| 5-Wege-Kreuz links | 5 | oben, unten, links, rechts, Mitte |
| 5-Wege-Kreuz rechts | 5 | oben, unten, links, rechts, Mitte |
| Lenkstockhebel: Blinker | 2 | links, rechts |
| Lenkstockhebel: Fahrtrichtung | 2 | vorwärts, rückwärts |
| Lenkstockhebel: drehbares Ende | 2 | vor, zurück (selbstzentrierend, vermutlich zwei Taster) |
| **Summe** | **21** | stimmt mit HORIs Angabe „21 Tasten am Lenkrad“ überein |

Ohne elektrische Funktion (vermutlich): Lenkknauf (Spinner) oben am Kranz.

Offen: Ob die 5-Wege-Kreuze als einzelne Buttons oder als Hat-Switch gemeldet
werden. Ob die Lenkstock-Schalter rasten, also ein Dauer-Bit liefern, solange
der Blinker an ist, oder nur einen Impuls.

## Gerät 2: Bedienpanel (Side Panel)

### Achsen (7)

| # | Element | Sicherheit |
|---|---|---|
| 1 | Joystick vor/zurück | sicher (Hersteller: „forward, backward, left, right, rotation“) |
| 2 | Joystick links/rechts | sicher |
| 3 | Joystick Drehung (Twist) | sicher |
| 4 | Fahrhebel (Throttle, links) | sicher |
| 5–7 | **offen**; Kandidaten: analoge Funktion der beiden Kreuze am Joystick-Kopf, Scrollwalze rechts | Besitzer: insgesamt 7 Achsen |

### Buttons (~38, aus den Fotos gezählt)

| Gruppe | Anzahl | Elemente |
|---|---|---|
| Joystick-Kopf: Kreuz links | 5 | 4 Richtungen + Mitte |
| Joystick-Kopf: Kreuz rechts | 5 | 4 Richtungen + Mitte |
| Joystick-Kopf: seitliche Tasten | 2 | am Gerät mit **31** und **32** beschriftet |
| Joystick-Kopf: rote Taste | 1 | vermutlich die **Mode-Taste** (Toggle, siehe unten) |
| Joystick-Kopf: orange Tasten | 2 | unter der roten Taste |
| Fahrhebel-Griff | 4 | orange, 2×2 |
| Grüne Tastenreihe | 6 | vor dem Joystick |
| Gelbe Tasten | 3 | rechter Block oben |
| Blaue Tasten | 4 | rechter Block, 2×2 |
| Scrollwalze | 2 | auf, ab; am Gerät mit **37 ▲** und **38 ▼** beschriftet |
| Kleine dunkle Tasten | 4 | neben der Scrollwalze |
| **Summe** | **38** | Besitzer: ca. 38; zur Sicherheit 40 einplanen |

Die aufgedruckten Nummern (31, 32, 37, 38) sind sehr wahrscheinlich die
Button-Nummern, die das Panel als HID-Gerät meldet. Dann geht die Zählung des
Panels bis etwa 40 und beginnt bei 1. Sie setzt also nicht die Nummern des
Lenkrads fort.

**55 laut HORI vs. 39 physisch – Erklärung über die Mode-Taste (Besitzer):**
Die Mode-Taste oben am Joystick ist ein Toggle. Ist Mode an, liefert ein
Tastendruck nicht „Taste 3“, sondern „Mode + Taste 3“. Mode selbst wird dabei
nicht dauerhaft als gedrückt gemeldet. HORI zählt also die Belegungen, die der
Nutzer hat: 39 physische Tasten (38 + Mode) und 16 zusätzliche Belegungen
(55 − 39 = 16) über die Mode-Ebene.

Die Fotozählung von 38 enthält die rote Taste schon. Wenn die rote Taste die
Mode-Taste ist, fehlt in der Fotozählung eine Taste, z. B. ein Trigger an der
Vorderseite des Griffs, der auf den Bildern nicht zu sehen ist. **Offen.**

Wie die Firmware die Mode-Ebene meldet, ist noch offen. Es gibt zwei Varianten:

| | Variante A: eigene Tastennummern | Variante B: Mode-Bit + Taste |
|---|---|---|
| Mit Mode an, Taste 3 drücken | ein anderes Bit, z. B. Taste 42 | zwei Bits gleichzeitig: Mode und Taste 3 |
| Tasten im HID-Deskriptor | ~55 (`Usage Maximum` ≈ 55) | 39 |
| Was das Spiel sieht | 55 einzelne Tasten | 39 Tasten, „Mode + 3“ ist eine Kombination |
| Linux-Grenze (56 benannte Codes) | passt knapp (55) | passt locker |

Beobachtung des Besitzers in Farming Simulator: Auch mit Mode an liefern manche
Panel-Tasten nur sich selbst. Mode wirkt also nur auf eine Teilmenge der Tasten,
vermutlich genau 16. Das passt zu beiden Varianten:
- A: Die Firmware vergibt nur für diese 16 Tasten eigene Nummern (40–55).
  Alle anderen bleiben unverändert. Das wäre die naheliegende Bauweise.
- B: Die Firmware setzt das Mode-Bit nur bei diesen 16 Tasten mit. Das ist
  möglich, aber ungewöhnlich. Bei einem Mode-Bit für alle Tasten müssten
  dagegen alle als Kombination erscheinen; diese Form ist damit
  unwahrscheinlich.

Entscheidend ist, was FS bei einer Mode-Taste anzeigt: **ein** Eintrag mit
neuer Nummer (A) oder **zwei** Tasten als Kombination (B).

So unterscheidet man die Varianten:
1. `report_descriptor.txt` aus `tools/collect-device-info.sh`: Wert von `Usage Maximum` auf der Button-Page.
2. `evtest` auf dem Panel, Mode an, eine Taste drücken: Ein neuer Code heißt
   Variante A, zwei Codes gleichzeitig heißen Variante B.

**Für den Treiber ändert beides nichts.** Er übernimmt die Tastenzahl aus dem
Deskriptor. Der uhid-Test prüft deshalb zusätzlich ein Panel mit 55 Tasten
(`panel_mode`), und alle 55 kommen mit benannten Codes an. Erst ab 57 Tasten
bekämen die oberen Tasten Codes ohne Namen.

Unklar: Kleines oranges Feld neben der Fahrhebel-Kulisse und kleines blaues Feld
vor dem Joystick-Sockel. Das sind vermutlich LEDs oder Markierungen.

## Verdacht: Warum die Geräte unter Linux schlecht funktionieren

Ohne Messung sind das Hypothesen, aber jede ist im Kernel-Quelltext belegt
(Details in [LIMITS.md](LIMITS.md)):

| # | Verdacht | Betroffen | Wirkung unter `hid-generic` |
|---|---|---|---|
| V1 | Eine Achsen-Usage kommt doppelt vor (z. B. zwei `Slider` für zwei Pedale) | Lenkrad (8 Achsen, aber nur 6 „X…Rz“-Usages) | Die zweite Achse **fehlt** einfach |
| V2 | Pedale als Simulation-Usages, Kupplung = `Clutch` (0x02/0xC6) | Lenkrad | `Clutch` wird von hid-input **ignoriert** |
| V3 | Zwei Hat-Switches (beide 5-Wege-Kreuze) | Lenkrad, Panel-Joystick-Kopf | Der zweite Hat **fehlt** (beide wollen `ABS_HAT0X`) |
| V4 | Vendor-Felder (HORI-Konfigurationskanal) in Input-Reports | beide | Erscheinen als Müll-Achse `ABS_MISC` bzw. Button `BTN_MISC`; beim Lenkrad schiebt das die Achsenzahl über 8, und Wine-SDL verwirft dann eine Achse |
| V5 | Joystick-Totzone `flat` = 1/16 des Bereichs | beide | ±56° tote Zone am Lenkrad in Programmen, die `flat` beachten |
| V6 | SDL erkennt das Lenkrad nicht als Lenkrad | Lenkrad | Spiele behandeln es als Joystick |

Der Treiber `driver/hid-hori-fvcs.c` behebt V1–V5, ohne den Deskriptor oder die
Rohdaten zu verändern (hidraw bleibt identisch zu Windows). V6 ist Sache von
SDL (`SDL_JOYSTICK_WHEEL_DEVICES`, später ein Upstream-Eintrag).

## Was noch gemessen werden muss

```shell
lsusb | grep -i 0f0d                 # PIDs beider Geräte
sudo tools/collect-device-info.sh    # Deskriptoren, evdev-Ansicht
```
