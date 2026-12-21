# Changelog

Alle nennenswerten Änderungen an diesem Projekt. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionierung nach [SemVer](https://semver.org/lang/de/).

## [1.2.1] – 2026-12-21

Leipzig: Skyline und Vögel sauber.

### Behoben
- **Leipzig, Skyline und Vögel**: Die Tiefenkarte hing an einem schmalen Saum entlang der Silhouette. Beim Maus-Parallax verzerrte sie die Kanten, dehnte Vögel, Antennen und Brückenbögen und zog Treppenstufen in die Konturen. Jetzt ist die Skyline samt Vögeln eine starre Ebene über einem Hintergrund, aus dem sie herausgerechnet ist (wie bei Pattern). Die weiche Kante wird gegen den Hintergrund entmischt, und auch die feinen, nie ganz dunklen Linien (Brückenfachwerk, Umriss-Hochhaus) gehören zur Ebene. Im Stand gleicht das Bild dem Original.
- **Leipzig, Fenster**: Die Fenster-Maske griff Kantenpixel von Vögeln, Brücke und Hochhaus-Umriss ab, und das Funkeln lief in 4-px-Blöcken. Das gab pixeliges Geglitzer auf Vögeln und Brücke. Jetzt funkeln nur echte, geschlossene Fensteröffnungen, jedes Fenster als Ganzes und weich.
- **Leipzig, Lichtsaum**: Der Saum liegt nur noch an der Stadt, nicht mehr als Ring um die Vögel. Er bewegt sich mit der Skyline mit.
- Leipzig: Nachschärfen aus. Es ließ die Kanten der Silhouette ausfransen.

### Geändert
- Leipzig: Vorschauen (`showcase.gif`, `showcase.mp4`, `preview.gif`) und Workshop-Ordner komplett neu gerendert.
- Engine: neuer Ebenen-Modus `front: "skyline"`. Fenster und Lichtsaum liegen auf der vorderen Ebene, die Augen bleiben hinten. Die anderen Wallpaper sind unverändert.

## [1.2.0] – 2026-12-20

Pattern und Pattern Scroll überarbeitet, Workshop-Angaben vorausgefüllt.

### Neu
- **Workshop-Angaben in der `project.json`**: Beschreibung (Englisch und Deutsch, mit den Effekten des jeweiligen Wallpapers), Genre „Game“, Altersfreigabe „Everyone“, Sichtbarkeit „public“ und ein Farbschema aus der Akzentfarbe des Bildes. Wallpaper Engine füllt damit den Dialog zum Teilen im Workshop vor.
- **Ebenen-Modus** in der Engine: Das Logo liegt als starre Ebene über einem Hintergrund, aus dem es herausgerechnet ist. Genutzt von Pattern und Pattern Scroll.
- `live/_build/fonts/`: Montserrat (SIL Open Font License, Lizenz liegt bei) für die Laufschrift.

### Behoben
- **Pattern / Pattern Scroll, Eule**: Die Logo-Maske erfasste auch die dunkle Hintergrund-Eule und gefüllte Buchstaben der Hintergrundschrift. Das gab Buchstaben-Löcher im Glow, halb beleuchtete Wörter und eine ausgefranste Kante. Jetzt umfasst die Maske genau die Eule samt Rand.
- **Pattern / Pattern Scroll, Parallax**: Die Eule wurde beim Maus-Parallax gedehnt und verbog die Schrift daneben. Jetzt verschiebt sie sich starr als eigene Ebene.
- **Pattern / Pattern Scroll, Flügel**: Das Rauschen des orangen Pinselstrichs lag auch auf den Flügeln und machte sie fleckig.
- **Pattern / Pattern Scroll, unterer Bildrand**:
  - Der Effekt auf dem weißen Rasterpinsel hellte ihn mit wanderndem Rauschen auf. Dabei liefen die Rasterpunkte zu, und es entstanden verwaschene, wandernde Flecken. Der Effekt ist jetzt aus, die Punkte bleiben wie im Original.
  - Die Lichtwelle brach bei der untersten Schriftzeile an einer geraden Linie ab und ließ die Rasterpunkte mitleuchten. Jetzt läuft sie vor den Pinselstrichen weich aus.
- **Pattern Scroll, Laufschrift**:
  - Gestochen scharf: Die Schrift wird jetzt aus dem Font gezeichnet statt aus dem Bild ausgeschnitten, als Montserrat-Kontur, 1 px breit, im Originalgrau #3B3B3B. Größe, Strichstärke und die Position jedes Buchstabens sind auf die Originalzeile gefittet. Die Kachel liegt in 4-facher Auflösung mit Mipmaps vor, und jede Zeile sitzt auf ganzen Pixeln wie im Original. Bisher war sie hart abgeschnitten, um Bruchteile eines Pixels versetzt und zu hell.
  - Die eingebrannte Schrift wird über die volle Bildhöhe entfernt. Bisher blieben die oberste und die unterste Zeile stehen, und die Laufschrift lief doppelt darüber.
  - Keine Schrift mehr in der Eule: Die dunkle Eule hinter dem Logo ist eine vergrößerte (×1,48), abgedunkelte Kopie des Logos. Sie wird jetzt exakt daraus nachgebaut, ohne die Schriftreste, die vorher darauf stehen blieben. Die Laufschrift läuft hinter ihr, dem Titel und den Pinselstrichen entlang.
  - Die dunkle Kontur der Eule bleibt erhalten, statt mit der Schrift herausgerechnet zu werden.
- **Pattern / Pattern Scroll, hinter dem Logo**: Wenn sich das Logo beim Parallax verschiebt, kommt dahinter jetzt die nachgebaute Eule zum Vorschein statt einer verschmierten Füllung.
- Pattern: Glow etwas schwächer. Pattern / Pattern Scroll: Dauerleuchten der Augen schwächer, vorher ein grauer Schleier.

### Geändert
- Build-Skripte schreiben LF-Zeilenenden, wie `.gitattributes` es vorgibt.

## [1.1.0] – 2026-12-20

Bereit für den Steam Workshop.

### Neu
- **FPS-Limit aus Wallpaper Engine**: Die Engine übernimmt die Bildrate, die in Wallpaper Engine unter Einstellungen → Leistung gesetzt ist. Bisher lief sie dort immer mit bis zu 60 fps. Ein `?fps=` in der URL hat weiter Vorrang.
- **Workshop-Upload-Ordner** (`live/_build/workshop.py`): legt unter `workshop/<wallpaper>/` schlanke Ordner für den Upload an. Darin liegt nur, was das Wallpaper braucht, ohne `showcase.*` (1,3–2,4 MB statt bis zu 28 MB).
  - Neue quadratische `preview.gif` (256×256) aus der `showcase.mp4`, automatisch unter 1 MB, dem Limit von Steam für Workshop-Vorschauen.
  - Bildausschnitt pro Wallpaper: Bei Bloodfire und Leipzig passt der Schriftzug vollständig ins Quadrat, bei Velocity sitzt der Ausschnitt rechts beim Logo.

### Geändert
- README: Anleitung zum Veröffentlichen im Workshop. Die `preview.gif` aus `live/` ist dafür zu groß.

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
