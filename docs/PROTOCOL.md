# Protokoll-Notizbuch: HORI FVCS (HPC-043U)

Dieses Dokument sammelt alles, was über das USB/HID-Protokoll des Geräts
bekannt ist. Jede Aussage bekommt einen Status:

- **[gemessen]** – am eigenen Gerät beobachtet (mit Verweis auf Datei in `captures/`)
- **[Mitschnitt]** – aus einem Windows-USB-Mitschnitt mit HORI Device Manager
- **[Hypothese]** – abgeleitet, noch nicht bestätigt

## 1. Hypothesen aus dem Truck Control System

Das Truck Control System (`0f0d:017a`/`0186`) stammt aus derselben Produktlinie
und ist im Treiber [LinuxGamesTV/hori_control_systems](https://github.com/LinuxGamesTV/hori_control_systems)
dokumentiert. Daraus folgen Hypothesen, die in Phase 1 zu prüfen sind:

| ID | Hypothese | Prüfung |
|---|---|---|
| H1 | Lenkrad und Panel sind zwei getrennte USB-Geräte mit eigener PID (wie Lenkrad/Shifter beim Truck) | **bestätigt** vom Besitzer (2026-12-10); PIDs noch offen |
| H2 | Eingabe-Report hat Report-ID `0x01`: Hat (4 Bit), dann Buttons (1 Bit je Button), Padding, dann 16-Bit-Achsen little endian | Deskriptor + `hid-recorder` |
| H3 | Pedale werden im Original-Deskriptor als **eine** kombinierte Throttle-Achse gemeldet, getrennte Werte stecken in einer Vendor-Usage-Page | Deskriptor lesen, `evtest` bei Gas/Bremse gleichzeitig |
| H4 | Vendor-Report `0x21` (64 Byte IN/OUT) ist der Konfigurationskanal des HORI Device Manager, Befehle beginnen mit `A2` | Deskriptor (Report-ID 0x21?), Windows-Mitschnitt |
| H5 | Einstellungen liegen blockweise im aktiven Profil; Lesen mit `A2 <0x08\|cmd\|slot>`, Schreiben in Edit-Session (`A2 <slot> 01` = Session öffnen) | Mitschnitt beim Ändern der Empfindlichkeit |
| H6 | Kein FFB-Kanal (`0x20`), da das FVCS kein Force Feedback hat | Deskriptor: keine 0x20-Collection bzw. ungenutzt |
| H7 | Lenkrad-Wertebereich 0–65535 (Hall-Sensor, 16 Bit), Mitte 32768 | `evtest` |
| H8 | Kein Init-Befehl nötig; Reports kommen sofort nach Enumeration | `hid-recorder` direkt nach Anstecken |
| H9 | Panel: Die Mode-Taste ist ein Toggle in der Firmware; HORIs „55 Tasten“ = 39 physische + 16 Mode-Belegungen. Offen ist, ob Mode eigene Tastennummern (A, ~55 Bits) oder Mode-Bit + Taste (B, 39 Bits) liefert. FS-Beobachtung: Mit Mode an bleiben manche Tasten unverändert, Mode wirkt nur auf eine Teilmenge (passt zu A und zu einem selektiven B) | `Usage Maximum` im Deskriptor; `evtest` mit Mode an; FS-Anzeige: eine Nummer (A) oder Kombination (B) |

## 2. Geräteidentität

| Teil | VID | PID | Produktstring | bcdDevice / Firmware | Status |
|---|---|---|---|---|---|
| Lenkrad (+Pedale?) | 0x0F0D | ? | ? | ? | offen |
| Bedienpanel | 0x0F0D | ? | ? | ? | offen |

## 3. Report-Deskriptor(en)

Rohdaten: `captures/<datum>/hid/*/report_descriptor.bin`
Dekodiert: `captures/<datum>/hid/*/report_descriptor.txt`

| Report-ID | Richtung | Länge | Inhalt | Status |
|---|---|---|---|---|
| ? | IN | ? | Eingaben | offen |

## 4. Eingabe-Report: Bit-Layout

Format: Byte-Offset (Report-ID = Byte 0), Bit, Element, Beschriftung am Gerät.

| Byte | Bits | Element | Beschriftung | Wertebereich | Status |
|---|---|---|---|---|---|
| | | | | | |

Die vollständige Button-Tabelle (76 Einträge) kommt nach `docs/BUTTONS.md`.

## 5. Konfigurationskanal

| Befehl (hex) | Antwort (hex) | Bedeutung | Quelle |
|---|---|---|---|
| | | | |

## 6. Entscheidung (Phase 2)

- Gewählter Fall (A–E, siehe [PLAN.md](PLAN.md#phase-2--analyse-und-entscheidung-entscheidungsbaum)): **offen**
- Begründung:
- Nötige Deskriptor-Änderungen:
