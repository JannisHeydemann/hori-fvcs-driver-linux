# Proton-Diagnose: Was kommt im Spiel an?

Ziel: herausfinden, welchen der drei Wege (SDL, evdev, hidraw) Farming Simulator
braucht, damit beide Geräte vollständig ankommen. Hintergrund: [LIMITS.md](LIMITS.md).

Vorher: Steam Input für das Spiel ausschalten (Rechtsklick auf das Spiel →
Eigenschaften → Steuerung → „Steam Input deaktivieren“), beide Geräte
anstecken, den Linux-Treiber zuerst **aus**, danach mit Treiber wiederholen.

Notiere bei jedem Lauf: Proton-Version, FS-Version, mit/ohne Treiber, Weg.

## 1. Was sieht Windows-Seite? (ohne Spiel)

Die Wine-Steuerungseinstellungen zeigen, welche Geräte, Achsen und Tasten Wine
sieht. Pfade und Namen anpassen (FS25 hat die Steam-App-ID 2300320):

```shell
export STEAM_COMPAT_CLIENT_INSTALL_PATH=~/.steam/steam
export STEAM_COMPAT_DATA_PATH=~/.steam/steam/steamapps/compatdata/2300320
# <Proton> = z. B. ~/.steam/steam/steamapps/common/"Proton - Experimental"
<Proton>/proton run control joy.cpl
```

Im Reiter „Test Joystick“ jedes Gerät auswählen und prüfen: Wie viele Achsen
und Tasten hat es? Bewegt sich jede Achse einzeln? Leuchtet jede Taste?

Drei Läufe, jeweils ein Screenshot oder Notiz:

| Lauf | Aufruf |
|---|---|
| A: SDL (Standard) | wie oben |
| B: hidraw | `PROTON_ENABLE_HIDRAW=0x0f0d/0x<PID-Lenkrad>,0x0f0d/0x<PID-Panel>` davor (ggf. nur eine ID ohne Komma probieren, falls die Liste nicht angenommen wird) |
| C: SDL, Lenkrad erzwingen | `SDL_JOYSTICK_WHEEL_DEVICES=0x0f0d/0x<PID-Lenkrad>` davor |

## 2. Im Spiel

Für denselben Weg als Startoption in Steam, z. B. für hidraw:

```
PROTON_ENABLE_HIDRAW=0x0f0d/0x<PID-Lenkrad>,0x0f0d/0x<PID-Panel> %command%
```

Im Spiel: Einstellungen → Steuerung → ein Gerät auswählen → jede Achse und jede
Taste einmal belegen. Notieren:
- Wie heißen die Geräte im Spiel? Zwei getrennte Einträge?
- Fehlen Achsen oder Tasten? Welche?
- Steht die Lenkachse auf Mitte? Springt etwas?
- Mode-Taste: Zeigt das Spiel eine neue Nummer oder eine Kombination aus zwei Tasten?
- Greift die automatische Tastenzuordnung von FS?

## 3. Wenn etwas fehlt: Logs

```
PROTON_LOG=1 WINEDEBUG=+hid,+winebus,+dinput %command%
```

Das Log landet in `~/steam-2300320.log` (wird groß, nach einem kurzen Lauf mit
Tasten- und Achsenbewegung schließen). Ich brauche dann die Zeilen mit `winebus`,
`hid` und `dinput`, zum Beispiel:

```shell
grep -iE "winebus|hidraw|0f0d|axis|axes|button" ~/steam-2300320.log | head -200 > fvcs-proton-log.txt
```

Falls Proton die `WINEDEBUG`-Angabe überschreibt, nur `PROTON_LOG=1` verwenden.
Die Datei bitte nach `captures/` legen.

## 4. Was ich daraus lese

| Beobachtung | Wahrscheinlicher Grund |
|---|---|
| Achsen fehlen bei A, sind bei B vollständig | Wine-SDL verwirft Achsen; hidraw ist der Weg |
| Bei A und B fehlt dieselbe Taste/Achse | Gerät sendet sie nicht oder anders (Mode, Vendor-Feld); Deskriptor ansehen |
| Lenkrad wird als Joystick erkannt (A), Lenkachse falsch | SDL-Wheel-Liste (Lauf C) |
| Nur ein Gerät sichtbar | Zweite PID fehlt in `PROTON_ENABLE_HIDRAW` oder `/dev/hidraw*` ohne Rechte (`udev/70-hori-fvcs.rules` installieren, Gerät neu anstecken) |
| Mit Treiber besser als ohne | Der Mapping-Fix greift (Wege A und C) |
| Mit und ohne Treiber gleich bei B | erwartbar: hidraw zeigt immer das Originalgerät |
