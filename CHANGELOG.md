# Changelog

Alle nennenswerten Änderungen an diesem Projekt. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionierung nach [SemVer](https://semver.org/lang/de/).

## [1.0.0] – 2026-12-13

Erste Veröffentlichung.

### Neu
- **9 animierte Live-Wallpaper** aus den Next-Destiny-Hintergründen: Inferno, Inferno X, Bloodfire, Torn, Shadow, Velocity, Pattern, Pattern Scroll, Leipzig.
- **WebGL2-Engine** (`engine.js`): Shader-Effekte plus GPU-instanziertes Partikelsystem, komplett offline lauffähig.
  - Hitzeflimmern, lebendes Feuer und Flammenzungen, glühender Boden
  - Glut, Funken, Bokeh-Glut, Asche, Staub und Lichtpartikel
  - pulsierender Logo-Glow, Lichtstreifen über Logo und Schrift
  - glühende Augen mit anamorphem Lens-Flare in zufälligen Abständen
  - God Rays, Nebel, Filmkörnung, Kratzer, Glitch-Bursts, Scanbalken
  - Maus-Parallax mit Tiefenkarte (Logo liegt vorne), automatische Drift im Leerlauf
  - Laufschrift aus der echten Original-Typo (Pattern Scroll), Zeilen gegenläufig
  - Leipzig: nacheinander aufleuchtende Pfeile, funkelnde Skyline-Fenster, Lichtsaum an der Silhouette
- **Pro-Bild-Masken** (Feuer, Logo, Augen, Schrift, Tiefe) werden vorab mit Python berechnet und sind in `assets.js` eingebettet. Dadurch funktioniert alles über `file://`, ohne Server.
- **Galerie** (`live/index.html`) mit Umschalten, Vollbild und Tastatursteuerung.
- **Fertig für Lively Wallpaper und Wallpaper Engine**: `LivelyInfo.json` und `project.json` in jedem Ordner.
- **Vorschauen**: nahtlos loopende `showcase.gif` (960×540), `preview.gif` (Workshop) und `showcase.mp4` (1080p) für jedes Wallpaper.
- URL-Optionen `?fps=`, `?scale=`, `?particles=`, `?nomouse`, `?off=` (Effekte zum Debuggen abschalten) und `?capture` (bildgenaue Aufnahme).

### Qualität
- Schrift bleibt gestochen scharf: Schärfeausgleich für das Subpixel-Sampling, keine chromatische Aberration außerhalb von Glitches, Masken in voller Auflösung, kein Hitzeflimmern auf Logo und Schrift, Weiß bleibt Weiß.
