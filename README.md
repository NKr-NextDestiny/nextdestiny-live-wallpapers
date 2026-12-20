<div align="center">

# Next Destiny eSports – Live Wallpapers

**9 animierte Desktop-Hintergründe im NDE-Look.** Glut, Hitzeflimmern, glühende Augen, Lichtstrahlen und Laufschrift, gerendert in Echtzeit mit WebGL2.
Läuft offline in **Lively Wallpaper**, **Wallpaper Engine** und jedem Browser.

<img src="live/inferno/showcase.gif" alt="NDE Inferno – Live Wallpaper" width="100%">

</div>

## Galerie

Klick auf ein Wallpaper öffnet die große Vorschau (`showcase.gif`). Das 1080p-Video liegt jeweils daneben als `showcase.mp4`.

| | | |
|:---:|:---:|:---:|
| [<img src="live/inferno/preview.gif" width="100%">](live/inferno/showcase.gif)<br>**Inferno** | [<img src="live/inferno-x/preview.gif" width="100%">](live/inferno-x/showcase.gif)<br>**Inferno X** | [<img src="live/bloodfire/preview.gif" width="100%">](live/bloodfire/showcase.gif)<br>**Bloodfire** |
| [<img src="live/torn/preview.gif" width="100%">](live/torn/showcase.gif)<br>**Torn** | [<img src="live/shadow/preview.gif" width="100%">](live/shadow/showcase.gif)<br>**Shadow** | [<img src="live/velocity/preview.gif" width="100%">](live/velocity/showcase.gif)<br>**Velocity** |
| [<img src="live/pattern/preview.gif" width="100%">](live/pattern/showcase.gif)<br>**Pattern** | [<img src="live/pattern-scroll/preview.gif" width="100%">](live/pattern-scroll/showcase.gif)<br>**Pattern Scroll** | [<img src="live/leipzig/preview.gif" width="100%">](live/leipzig/showcase.gif)<br>**Leipzig** |

## Was sich bewegt

| Wallpaper | Effekte |
|---|---|
| **Inferno / Inferno X** | Hitzeflimmern über den Flammen, flackerndes Feuer in Wellen, aufsteigende Glut mit Leuchtspuren, Funken, Bokeh-Glut, Asche, pulsierender Logo-Glow, Lichtstreifen über Logo und Schrift |
| **Bloodfire** | Wie Inferno, in Blutrot |
| **Torn** | Alter Film mit Körnung, Kratzern und Flackern, silberner Lichtstreifen, Glitch-Bursts, Staub |
| **Shadow** | Bewegte God Rays, ziehender Nebel, Staub nur im Lichtkegel, orange glühende Augen aus dem Dunkeln |
| **Velocity** | Schimmernde, fließende Lichtbögen, Scanbalken, Glitches, Funken aus dem orangen Glühen |
| **Pattern** | Orange Lichtwelle über der Hintergrundschrift, die Eule liegt als eigene Ebene vorne |
| **Pattern Scroll** | Wie Pattern, dazu läuft die Hintergrundschrift Zeile für Zeile gegenläufig durch (aus der echten Original-Typo), hinter Eule, Titel und Pinselstrichen |
| **Leipzig** | Pfeile leuchten nacheinander auf, Skyline-Fenster funkeln, warmer Lichtsaum, Sonnenstrahlen, Staub |

Überall gilt: Die Augen blitzen in zufälligen Abständen mit einem Lens-Flare auf, und das Bild bewegt sich mit der Maus in die Tiefe. Steht die Maus still, driftet es von selbst.

## Installation

### Lively Wallpaper (kostenlos)
1. [Lively Wallpaper](https://www.rocksdanister.com/lively/) installieren (z. B. über den Microsoft Store).
2. **„+ Wallpaper hinzufügen“** und die `index.html` eines Ordners auswählen, z. B. `live/inferno/index.html`.

### Wallpaper Engine
1. **Wallpaper Editor → Create Wallpaper** und die `index.html` des gewünschten Ordners wählen.
2. Speichern, fertig.

**Im Steam Workshop veröffentlichen:** Nicht die Ordner aus `live/` nehmen, deren `preview.gif` ist größer als die 1 MB, die Steam erlaubt. Stattdessen `python live/_build/workshop.py` ausführen. Das legt unter `workshop/<wallpaper>/` schlanke Upload-Ordner an (ohne `showcase.*`), mit quadratischer `preview.gif` unter 1 MB. Daraus wie oben ein Wallpaper anlegen, dann **Workshop → Share Wallpaper on Workshop**. Titel, Beschreibung (Englisch und Deutsch), Genre, Altersfreigabe, Sichtbarkeit (öffentlich) und Farbschema stehen schon in der `project.json` und sind im Dialog vorausgefüllt.

Damit der Parallax-Effekt auf die Maus reagiert, muss in Wallpaper Engine die Mauseingabe für Wallpaper aktiviert sein. Die Bildrate richtet sich nach dem FPS-Limit aus den Einstellungen von Wallpaper Engine.

### Im Browser ansehen
[`live/index.html`](live/index.html) öffnen: Galerie mit allen Wallpapern. `F` schaltet Vollbild, `H` blendet die Leiste aus, `←`/`→` wechselt.

Zum Herunterladen: **Code → Download ZIP** oder `git clone`.

## Optionen

Parameter einfach an die `index.html` anhängen, z. B. `index.html?fps=30&scale=0.75`:

| Parameter | Wirkung |
|---|---|
| `fps=30` | Bildrate begrenzen (Standard 60) |
| `scale=0.75` | Renderauflösung (spart GPU-Leistung) |
| `particles=0.5` | Anzahl der Partikel |
| `nomouse` | Maus-Parallax aus |
| `off=heat,fog` | Einzelne Effekte abschalten |

## Selbst bauen

Die Wallpaper liegen fertig gebaut im Repo. Zum Anpassen:

**Voraussetzungen:** Python 3 mit `numpy`, `scipy` und `Pillow`, Node.js 22+, Google Chrome und `ffmpeg`.

```bash
cd live/_build
python masks.py          # Masken + eingebettete Assets aus source/*.png berechnen
python build.py          # Wallpaper-Ordner zusammenbauen (Effekt-Einstellungen stehen hier)
node capture.mjs inferno # Bildgenaue Aufnahme (headless Chrome)
python makegif.py inferno # showcase.gif, preview.gif, showcase.mp4
python workshop.py       # Upload-Ordner für den Steam Workshop unter workshop/
```

Die Effektstärken pro Wallpaper stehen in `live/_build/build.py` (`WALLS`).

## Aufbau

```
source/              Original-Hintergründe (PNG)
live/
  index.html         Galerie
  <wallpaper>/       ein Ordner pro Wallpaper, eigenständig lauffähig
    index.html       Konfiguration
    engine.js        WebGL2-Engine
    assets.js        Bild + Masken als Data-URLs
    project.json     Wallpaper Engine
    LivelyInfo.json  Lively Wallpaper
    showcase.gif / preview.gif / showcase.mp4
  _build/            Build- und Aufnahme-Skripte
```

## Technik

- **Ein Fullscreen-Shader** setzt alle Bildeffekte zusammen, gesteuert über vorab berechnete Masken (Feuer, Logo-Halo, Augen, Logo/Schrift, Tiefe, Zusatzkanäle).
- **Partikel** werden auf der CPU simuliert und GPU-instanziert gezeichnet, mit additivem Blending und Bewegungsstreckung. Glut startet dort, wo im Bild tatsächlich Feuer ist.
- **Ebenen-Modus** (Pattern, Pattern Scroll): Das Logo wird freigestellt und liegt als starre Ebene über einem Hintergrund, aus dem es herausgerechnet ist (Inpainting per normalisierter Faltung). Beim Parallax verschiebt es sich als Ganzes, statt sich zu verzerren.
- **Laufschrift**: Die Zeile „NEXT DESTINY“ wird aus Montserrat neu gezeichnet (1-px-Kontur im Originalgrau). Größe, Strichstärke und jeder Buchstabe sind auf die Originalzeile gefittet. Die Kachel liegt in 4-facher Auflösung mit Mipmaps vor. Jede Zeile hat ihren eigenen Versatz und ihre eigene Skalierung wie im Original. Die eingebrannte Schrift wird über die volle Bildhöhe herausgerechnet, die dunkle Eule hinter dem Logo wird als vergrößerte Kopie des Logos exakt nachgebaut.
- Alle Assets sind als Data-URLs eingebettet, damit WebGL auch über `file://` laden darf.

## Rechte

Logo, Name und Hintergrundmotive gehören **Next Destiny eSports**. Nutzung als persönliches Wallpaper ist ausdrücklich erwünscht. Eine Weiterverbreitung oder kommerzielle Nutzung der Motive nur nach Absprache mit Next Destiny eSports.
